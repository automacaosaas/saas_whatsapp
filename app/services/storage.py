"""Arquivos que a Mira guarda (notas e comprovantes), por empresa.

Hoje ficam no disco local, em FILES_DIR (`settings.files_path`); na Fase 2, um armazenamento compatível com S3 entra
no lugar com a mesma interface (`Storage`), sem mudar quem usa. O caminho é sempre relativo, com "/", e só tem nomes
gerados pelo servidor (o nome que o dono deu ao arquivo nunca vira caminho): `<empresa>/documents/<id>.<extensão>`.
Nada sai da pasta raiz, nem com um caminho estranho vindo do banco.

Quem guarda um arquivo grava a linha que aponta para ele na mesma transação: apagar a conta só tira do disco os
arquivos que alguma linha aponta (app/api/account.py).
"""

import os
import re
import stat
import time
import uuid
from pathlib import Path
from typing import Protocol

from app.core.config import settings

_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
# Uma pasta que sumiu no meio da gravação (outra remoção tirou a pasta vazia) é criada de novo, até este tanto de vezes,
# com uma pausa curta antes de cada nova tentativa (só nesse caso raro).
_SAVE_ATTEMPTS = 3
_RETRY_PAUSE_SECONDS = 0.02
# Junção do Windows (IO_REPARSE_TAG_MOUNT_POINT). O módulo stat só traz essa constante no Windows; no Linux, o
# os.lstat nem tem st_reparse_tag.
_WINDOWS_JUNCTION = 0xA0000003


class StorageError(OSError):
    """Caminho inválido ou fora da pasta raiz."""


def _is_link(path: Path) -> bool:
    """Um atalho que leva para outra pasta: symlink ou, no Windows, junção. O app nunca cria um dentro da raiz."""
    try:
        info = os.lstat(path)
    except OSError:  # ainda não existe: não é atalho (se faltar algo, a própria operação é que falha)
        return False
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == _WINDOWS_JUNCTION


def _discard(temporary: Path) -> None:
    """Tira o temporário de uma gravação que não deu certo, sem trocar o erro dela por outro: no Windows, apagar dentro
    de uma pasta que está saindo também dá "acesso negado", e isso não pode impedir a próxima tentativa."""
    try:
        temporary.unlink(missing_ok=True)
    except OSError:
        pass


class Storage(Protocol):
    def save(self, relative_path: str, data: bytes) -> None: ...

    def read(self, relative_path: str) -> bytes: ...

    def delete(self, relative_path: str) -> None: ...

    def exists(self, relative_path: str) -> bool: ...


class LocalStorage:
    """Disco local. Gravar é atômico (arquivo temporário na mesma pasta e troca no fim): quem lê nunca vê metade."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def _resolve(self, relative_path: str) -> Path:
        segments = relative_path.split("/") if isinstance(relative_path, str) else []
        if not segments or not all(_SEGMENT.match(part) and part not in (".", "..") for part in segments):
            raise StorageError("caminho de arquivo inválido")
        root = self.root.resolve()
        # Só a raiz é resolvida no disco. Cada parte já passou pelo filtro (sem "..", "." nem barra), então o caminho
        # montado fica dentro da raiz pelo próprio texto. Resolver o arquivo inteiro falhava à toa no Windows: com outra
        # thread criando a pasta da empresa, o resolve() às vezes voltava com o prefixo \\?\ e parecia "fora" (K2).
        target = root.joinpath(*segments)
        if target == root or not target.is_relative_to(root):
            raise StorageError("caminho fora da pasta dos arquivos")
        # O que ainda levaria para fora é um atalho dentro da raiz; o app nunca cria um, então nenhum é seguido.
        if any(_is_link(root.joinpath(*segments[:depth])) for depth in range(1, len(segments) + 1)):
            raise StorageError("caminho fora da pasta dos arquivos")
        return target

    def save(self, relative_path: str, data: bytes) -> None:
        target = self._resolve(relative_path)
        for attempt in range(1, _SAVE_ATTEMPTS + 1):
            # Nome novo a cada tentativa: no Windows, o temporário apagado pode ficar preso por um instante.
            temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                with open(temporary, "wb") as handle:
                    handle.write(data)
                os.replace(temporary, target)
                return
            except (FileNotFoundError, FileExistsError, PermissionError):
                # Quem apagou a última nota da empresa tirou a pasta vazia no meio do caminho: entre o mkdir e a
                # gravação, dentro do próprio mkdir (que então diz que a pasta "já existe") ou, no Windows, enquanto a
                # pasta ainda está saindo (acesso negado por um instante). Espera um pouco e cria de novo.
                _discard(temporary)
                if attempt == _SAVE_ATTEMPTS:
                    raise
                time.sleep(_RETRY_PAUSE_SECONDS * attempt)
            except BaseException:
                _discard(temporary)
                raise

    def read(self, relative_path: str) -> bytes:
        return self._resolve(relative_path).read_bytes()

    def delete(self, relative_path: str) -> None:
        """Tira o arquivo (se ainda existir) e as pastas que ficarem vazias, nunca a raiz."""
        target = self._resolve(relative_path)
        target.unlink(missing_ok=True)
        # As pastas entre a raiz e o arquivo, da mais funda para cima (a raiz nunca entra na conta).
        for folder in list(target.parents)[: relative_path.count("/")]:
            try:
                folder.rmdir()  # só sai se estiver vazia
            except OSError:  # tem outro arquivo, ou outra remoção ao mesmo tempo já tirou a pasta: para por aqui
                break

    def exists(self, relative_path: str) -> bool:
        return self._resolve(relative_path).is_file()


def get_storage() -> Storage:
    """O armazenamento configurado. Lido a cada uso, para FILES_DIR valer mesmo depois de trocado (testes)."""
    return LocalStorage(settings.files_path)
