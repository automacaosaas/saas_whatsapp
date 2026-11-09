"""Guardador de arquivos local (F1.7): grava inteiro ou nada, lê, apaga com as pastas vazias e nunca sai da raiz."""

import pytest

from app.core.config import settings
from app.services.storage import LocalStorage, StorageError, get_storage


def test_save_read_exists_delete(tmp_path) -> None:
    store = LocalStorage(tmp_path / "files")
    store.save("7/documents/abc.xml", b"<nfeProc/>")

    assert store.exists("7/documents/abc.xml")
    assert store.read("7/documents/abc.xml") == b"<nfeProc/>"
    assert not list((tmp_path / "files" / "7" / "documents").glob(".*.tmp"))  # nada de temporário sobrando

    store.save("7/documents/abc.xml", b"<novo/>")  # trocar o conteúdo é atômico
    assert store.read("7/documents/abc.xml") == b"<novo/>"

    store.delete("7/documents/abc.xml")
    assert not store.exists("7/documents/abc.xml")
    assert not (tmp_path / "files" / "7").exists()  # as pastas vazias saem
    assert (tmp_path / "files").is_dir()  # a raiz fica
    store.delete("7/documents/abc.xml")  # apagar de novo não dá erro


def test_delete_keeps_folders_with_other_files(tmp_path) -> None:
    store = LocalStorage(tmp_path)
    store.save("7/documents/a.xml", b"a")
    store.save("7/documents/b.xml", b"b")
    store.delete("7/documents/a.xml")
    assert store.read("7/documents/b.xml") == b"b"


@pytest.mark.parametrize(
    "path",
    ["../fora.txt", "7/../../fora.txt", "/etc/passwd", "C:/Windows/x", "7\\documents\\a.xml", "", "7//a", ".", "7/.oculto"],
)
def test_paths_never_leave_the_root(tmp_path, path) -> None:
    store = LocalStorage(tmp_path / "files")
    with pytest.raises(StorageError):
        store.save(path, b"x")
    with pytest.raises(StorageError):
        store.read(path)
    assert not (tmp_path / "fora.txt").exists()


def test_failed_write_leaves_nothing(tmp_path, monkeypatch) -> None:
    store = LocalStorage(tmp_path)

    def boom(*_args, **_kwargs):
        raise OSError("disco cheio")

    monkeypatch.setattr("app.services.storage.os.replace", boom)
    with pytest.raises(OSError):
        store.save("7/documents/a.xml", b"x")
    assert not list((tmp_path / "7" / "documents").iterdir())


def test_get_storage_follows_files_dir(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "files_dir", str(tmp_path / "outra"))
    store = get_storage()
    store.save("1/documents/x.pdf", b"%PDF-")
    assert (tmp_path / "outra" / "1" / "documents" / "x.pdf").read_bytes() == b"%PDF-"
