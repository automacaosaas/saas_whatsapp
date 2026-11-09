"""O guardador de arquivos com várias gravações ao mesmo tempo (K2) e com atalhos dentro da pasta dos arquivos.

No Windows, resolver no disco o caminho de um arquivo cuja pasta outra thread está criando volta, às vezes, com o
prefixo \\\\?\\ (o os.path.realpath do Python compara dois erros diferentes e não tira o prefixo). O caminho parecia
"fora da pasta dos arquivos" e a nota não era guardada: 16 de 20 rodadas falhavam com 8 threads na primeira nota de
uma empresa. Agora o caminho do arquivo é conferido no texto (cada parte já passou pelo filtro) e só a raiz é resolvida.
"""

import os
import threading
import uuid
from pathlib import Path

import pytest

from app.services import storage
from app.services.storage import LocalStorage, StorageError

THREADS = 8
ROUNDS = 20


def run_together(workers) -> list[BaseException]:
    """Roda as funções em threads que começam juntas (barreira) e devolve os erros que aconteceram."""
    barrier = threading.Barrier(len(workers))
    errors: list[BaseException] = []

    def run(work) -> None:
        barrier.wait()
        try:
            work()
        except BaseException as exc:  # noqa: BLE001 - o teste quer ver qualquer erro
            errors.append(exc)

    threads = [threading.Thread(target=run, args=(work,)) for work in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert not any(thread.is_alive() for thread in threads)
    return errors


def test_first_saves_of_a_new_company_at_the_same_time_all_succeed(tmp_path) -> None:
    store = LocalStorage(tmp_path / "files")
    for round_number in range(1, ROUNDS + 1):
        paths = [f"{round_number}/documents/{uuid.uuid4()}.pdf" for _ in range(THREADS)]  # a pasta ainda não existe
        errors = run_together([lambda path=path: store.save(path, path.encode()) for path in paths])
        assert errors == [], f"rodada {round_number}: {errors[:3]}"
        assert all(store.read(path) == path.encode() for path in paths)


def test_the_file_path_is_checked_without_resolving_it_on_disk(tmp_path, monkeypatch) -> None:
    """A causa do K2, sem depender da sorte das threads: o resolve() de um arquivo que ainda não existe volta com o
    prefixo \\\\?\\. Só a raiz pode ser resolvida no disco."""
    root = tmp_path / "files"
    real_resolve = Path.resolve

    def resolve_like_the_race(self, strict=False):
        resolved = real_resolve(self, strict=strict)
        if resolved != real_resolve(root) and resolved.is_relative_to(real_resolve(root)):
            return Path("\\\\?\\" + str(resolved))  # o que o Windows devolve no meio da corrida
        return resolved

    monkeypatch.setattr(Path, "resolve", resolve_like_the_race)
    store = LocalStorage(root)
    store.save("7/documents/a.pdf", b"%PDF-")
    assert store.exists("7/documents/a.pdf")
    assert store.read("7/documents/a.pdf") == b"%PDF-"
    store.delete("7/documents/a.pdf")
    assert not store.exists("7/documents/a.pdf")
    assert not (root / "7").exists()


def test_save_and_delete_in_the_same_folder_at_the_same_time(tmp_path) -> None:
    """Apagar a última nota de uma empresa tira as pastas vazias; uma nota nova chegando na mesma hora continua guardada."""
    store = LocalStorage(tmp_path / "files")
    for round_number in range(1, ROUNDS * 2 + 1):
        old = f"{round_number}/documents/old.pdf"
        new = f"{round_number}/documents/{uuid.uuid4()}.pdf"
        store.save(old, b"old")
        errors = run_together([lambda: store.delete(old), lambda: store.save(new, b"new")])
        assert errors == [], f"rodada {round_number}: {errors[:3]}"
        assert store.read(new) == b"new"
        assert not store.exists(old)


def test_a_folder_that_vanishes_mid_save_is_created_again(tmp_path, monkeypatch) -> None:
    """O que a corrida acima provoca, sem depender da sorte: a pasta some antes da gravação (e, no Windows, apagar o
    temporário dentro dela também dá "acesso negado"). A gravação tenta de novo e guarda a nota."""
    store = LocalStorage(tmp_path / "files")
    failures = iter([FileNotFoundError(2, "pasta sumiu"), PermissionError(13, "pasta saindo")])
    real_open = open

    def flaky_open(path, *args, **kwargs):
        failure = next(failures, None)
        if failure is not None:
            raise failure
        return real_open(path, *args, **kwargs)

    real_unlink = Path.unlink

    def stuck_unlink(self, missing_ok=False):
        if self.name.endswith(".tmp"):
            raise PermissionError(13, "acesso negado")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(storage, "open", flaky_open, raising=False)
    monkeypatch.setattr(Path, "unlink", stuck_unlink)
    monkeypatch.setattr(storage.time, "sleep", lambda _seconds: None)
    store.save("7/documents/a.pdf", b"%PDF-")
    monkeypatch.undo()
    assert store.read("7/documents/a.pdf") == b"%PDF-"


def test_a_save_that_keeps_failing_still_raises(tmp_path, monkeypatch) -> None:
    store = LocalStorage(tmp_path / "files")
    calls = []

    def denied(path, *args, **kwargs):
        calls.append(path)
        raise PermissionError(13, "sem permissão")

    monkeypatch.setattr(storage, "open", denied, raising=False)
    monkeypatch.setattr(storage.time, "sleep", lambda _seconds: None)
    with pytest.raises(PermissionError):
        store.save("7/documents/a.pdf", b"x")
    assert len(calls) == storage._SAVE_ATTEMPTS and len(set(calls)) == len(calls)  # um temporário novo por tentativa
    assert not list((tmp_path / "files" / "7" / "documents").iterdir())


def test_many_deletes_in_the_same_folder_at_the_same_time(tmp_path) -> None:
    """Várias notas da mesma empresa apagadas juntas: as pastas vazias saem uma vez só, sem erro para ninguém."""
    store = LocalStorage(tmp_path / "files")
    for round_number in range(1, ROUNDS + 1):
        paths = [f"{round_number}/documents/{n}.pdf" for n in range(THREADS)]
        for path in paths:
            store.save(path, b"x")
        errors = run_together([lambda path=path: store.delete(path) for path in paths])
        assert errors == [], f"rodada {round_number}: {errors[:3]}"
        assert not (tmp_path / "files" / str(round_number)).exists()


@pytest.mark.parametrize("depth", [1, 2, 3])
def test_a_link_at_any_level_inside_the_root_is_refused(tmp_path, monkeypatch, depth) -> None:
    """Cada parte do caminho é conferida: um atalho na pasta da empresa, em documents ou no próprio arquivo é recusado."""
    root = tmp_path / "files"
    store = LocalStorage(root)
    store.save("8/documents/ok.pdf", b"ok")  # a raiz existe
    link = root.resolve().joinpath(*["7", "documents", "a.pdf"][:depth])
    real_is_link = storage._is_link
    monkeypatch.setattr(storage, "_is_link", lambda path: path == link or real_is_link(path))
    for call in (lambda: store.save("7/documents/a.pdf", b"x"), lambda: store.read("7/documents/a.pdf"),
                 lambda: store.exists("7/documents/a.pdf"), lambda: store.delete("7/documents/a.pdf")):
        with pytest.raises(StorageError):
            call()
    assert store.read("8/documents/ok.pdf") == b"ok"  # o resto continua normal


def make_link(link: Path, target: Path) -> None:
    """Symlink; no Windows sem privilégio, uma junção (que não exige administrador e também leva para outra pasta)."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        import _winapi

        _winapi.CreateJunction(str(target), str(link))


def test_a_real_link_to_outside_the_root_is_refused(tmp_path) -> None:
    root = tmp_path / "files"
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "segredo.txt").write_bytes(b"segredo")
    root.mkdir()
    try:
        make_link(root / "7", outside)
    except (OSError, NotImplementedError):
        pytest.skip("este sistema não deixa criar atalho de pasta")
    assert storage._is_link(root / "7")
    store = LocalStorage(root)
    with pytest.raises(StorageError):
        store.read("7/segredo.txt")
    with pytest.raises(StorageError):
        store.exists("7/segredo.txt")
    with pytest.raises(StorageError):
        store.save("7/novo.txt", b"x")
    with pytest.raises(StorageError):
        store.delete("7/segredo.txt")
    assert (outside / "segredo.txt").read_bytes() == b"segredo"
    assert not (outside / "novo.txt").exists()


def test_link_check_does_not_need_windows_only_constants(tmp_path, monkeypatch) -> None:
    """No Linux (a imagem Docker), o módulo stat não tem as constantes de junção do Windows: nada pode depender delas."""
    import stat

    monkeypatch.delattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", raising=False)
    monkeypatch.delattr(stat, "IO_REPARSE_TAG_SYMLINK", raising=False)
    store = LocalStorage(tmp_path / "files")
    store.save("7/documents/a.pdf", b"%PDF-")
    assert store.exists("7/documents/a.pdf") and store.read("7/documents/a.pdf") == b"%PDF-"
    store.delete("7/documents/a.pdf")
    assert not (tmp_path / "files" / "7").exists()


def test_the_root_itself_may_be_a_link(tmp_path) -> None:
    """FILES_DIR pode apontar para outro disco por um atalho: a raiz é resolvida antes, e tudo fica dentro dela."""
    real_root = tmp_path / "disco"
    real_root.mkdir()
    try:
        make_link(tmp_path / "files", real_root)
    except (OSError, NotImplementedError):
        pytest.skip("este sistema não deixa criar atalho de pasta")
    store = LocalStorage(tmp_path / "files")
    store.save("7/documents/a.pdf", b"%PDF-")
    assert (real_root / "7" / "documents" / "a.pdf").read_bytes() == b"%PDF-"
    store.delete("7/documents/a.pdf")
    assert real_root.is_dir() and not (real_root / "7").exists()
