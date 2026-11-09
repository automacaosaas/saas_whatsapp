"""Senhas e tokens de sessão, só com a biblioteca padrão."""

import base64
import contextvars
import functools
import hashlib
import hmac
import re
import secrets
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import TypeVar

# scrypt com N=2^17, r=8, p=1: o mínimo da OWASP (Password Storage Cheat Sheet). Cada cálculo usa ~128 MiB de memória
# e ~0,3 s. Os hashes antigos (N=2^14) continuam valendo e são regravados no próximo login certo (needs_rehash).
_SCRYPT_N = 2**17
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64
_SALT_BYTES = 16
# Os cálculos rodam numa fila própria, com 2 linhas: com ~128 MiB cada, uma rajada de logins não derruba o servidor por
# memória, e as linhas do servidor, que atendem todo o resto do app, não ficam presas fazendo a conta.
HASH_WORKERS = 2
# Quantos pedidos podem esperar a vez além dos que já calculam (~0,3 s cada, então a espera passa pouco de 0,5 s).
# Passou disso, o pedido é recusado na hora (PasswordCheckBusy vira 429), em vez de entrar numa fila sem fim que
# segurava as linhas do servidor e travava o app inteiro (uma rajada de 95 logins errados deixava o /api/me em 22 s).
HASH_WAITING = 4
_hash_pool = ThreadPoolExecutor(max_workers=HASH_WORKERS, thread_name_prefix="mira-senha")
_hash_admission = threading.BoundedSemaphore(HASH_WORKERS + HASH_WAITING)
_holding_slot: contextvars.ContextVar[bool] = contextvars.ContextVar("mira_password_slot", default=False)
_T = TypeVar("_T")

COMMON_PASSWORDS_FILE = Path(__file__).with_name("common_passwords.txt")


class PasswordCheckBusy(Exception):
    """Cálculos de senha demais na fila agora: o pedido é recusado na hora, sem esperar (429, app/api/deps.py)."""


@contextmanager
def password_check_slot() -> Iterator[None]:
    """Um lugar na fila das senhas para este pedido (no máximo HASH_WORKERS + HASH_WAITING de uma vez); com a fila
    cheia, PasswordCheckBusy na hora. O login pega o lugar antes de ir ao banco, para um pedido recusado não custar
    nem a consulta; os cálculos feitos dentro dele usam o mesmo lugar."""
    if _holding_slot.get():
        yield
        return
    if not _hash_admission.acquire(blocking=False):
        raise PasswordCheckBusy()
    token = _holding_slot.set(True)
    try:
        yield
    finally:
        _holding_slot.reset(token)
        _hash_admission.release()


def _run_hash(function: Callable[..., _T], *args) -> _T:
    """Roda o cálculo na fila das senhas e espera o resultado; com a fila cheia, PasswordCheckBusy na hora."""
    with password_check_slot():
        return _hash_pool.submit(function, *args).result()


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _memory(n: int, r: int, p: int) -> int:
    """Memória que o OpenSSL pede para o scrypt (EVP_PBE_scrypt): a tabela de 128·r·(N+2) bytes mais os blocos."""
    return 128 * r * (n + 2) + 128 * r * p


# Um hash guardado nunca pede mais que o dobro da memória do atual: um valor estranho no banco não derruba o servidor.
_MAX_MEMORY = 2 * _memory(_SCRYPT_N, _SCRYPT_R, _SCRYPT_P)


def _scrypt_now(secret: bytes, salt: bytes, n: int, r: int, p: int, dklen: int, maxmem: int) -> bytes:
    return hashlib.scrypt(secret, salt=salt, n=n, r=r, p=p, dklen=dklen, maxmem=maxmem)


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
    # surrogatepass: um texto com caractere inválido vira bytes do mesmo jeito sempre, em vez de quebrar o pedido.
    secret = password.encode("utf-8", "surrogatepass")
    maxmem = _memory(n, r, p) + 1024 * 1024  # o padrão do OpenSSL (32 MiB) não cabe o N=2^17
    return _run_hash(_scrypt_now, secret, salt, n, r, p, dklen, maxmem)


def _parse(stored: str) -> tuple[int, int, int, bytes, bytes]:
    scheme, n_text, r_text, p_text, salt_b64, digest_b64 = stored.split("$")
    if scheme != "scrypt":
        raise ValueError("unknown password scheme")
    n, r, p = int(n_text), int(r_text), int(p_text)
    if n < 2 or n & (n - 1) or r < 1 or p < 1 or _memory(n, r, p) > _MAX_MEMORY:
        raise ValueError("unsupported scrypt parameters")
    salt = base64.b64decode(salt_b64, validate=True)
    digest = base64.b64decode(digest_b64, validate=True)
    if not salt or not 16 <= len(digest) <= 128:
        raise ValueError("malformed scrypt hash")
    return n, r, p, salt, digest


def hash_password(password: str) -> str:
    """O hash novo da senha. Com a fila das senhas cheia, PasswordCheckBusy (o pedido vira 429)."""
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _scrypt(password, salt, _SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SCRYPT_DKLEN)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """A senha confere com o hash guardado? Com a fila das senhas cheia, PasswordCheckBusy (o pedido vira 429)."""
    try:
        n, r, p, salt, expected = _parse(stored)
        actual = _scrypt(password, salt, n, r, p, len(expected))
    except (ValueError, TypeError):  # binascii.Error e UnicodeError também são ValueError
        return False
    return hmac.compare_digest(actual, expected)


def needs_rehash(stored: str) -> bool:
    """O hash guardado foi feito com outros parâmetros (o N=2^14 de antes, por exemplo)? Depois de um login certo,
    a senha que a pessoa acabou de digitar é regravada com os atuais, sem ela perceber."""
    try:
        n, r, p, salt, digest = _parse(stored)
    except (ValueError, TypeError):
        return True
    return (n, r, p, len(salt), len(digest)) != (_SCRYPT_N, _SCRYPT_R, _SCRYPT_P, _SALT_BYTES, _SCRYPT_DKLEN)


@functools.cache
def dummy_password_hash() -> str:
    """Hash de uma senha aleatória, com os parâmetros atuais. Conferir contra ele quando o e-mail não existe gasta o
    mesmo tempo de uma conta de verdade (ninguém descobre contas pelo tempo de resposta). Feito no primeiro uso, e não
    ao importar o módulo: cada cálculo custa ~0,3 s."""
    return hash_password(secrets.token_urlsafe(16))


@functools.cache
def _common_passwords() -> frozenset[str]:
    lines = COMMON_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().casefold() for line in lines if line.strip() and not line.startswith("#"))


def is_common_password(password: str) -> bool:
    """A senha está na lista das mais usadas (ASVS 5.0, 6.2.4)? Sem diferença de maiúsculas nem de espaços nas
    pontas: "Senha123 " vale como "senha123"."""
    return password.strip().casefold() in _common_passwords()


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- cookie de aparelho ----------
# O navegador onde o dono já entrou guarda um cookie assinado ("conta.emitido.acaso.assinatura"). Ele não abre sessão
# nenhuma: só tira esse navegador do teto de falhas por e-mail, para quem chuta a senha de vários IPs não trancar o dono
# do lado de fora (app/api/business.py). A chave da assinatura sai do hash da senha guardado, que só o servidor
# conhece: trocar a senha invalida todos os cookies de aparelho de uma vez.
DEVICE_TOKEN_TTL_SECONDS = 180 * 24 * 3600
_DEVICE_TOKEN = re.compile(r"([0-9]{1,19})\.([0-9]{1,12})\.([A-Za-z0-9_-]{12})\.([A-Za-z0-9_-]{43})")
_CLOCK_SKEW_SECONDS = 300


def _device_signature(password_hash: str, account_id: int, issued: int, nonce: str) -> str:
    key = hashlib.sha256(b"mira-device-token\x00" + password_hash.encode("utf-8")).digest()
    message = f"{account_id}.{issued}.{nonce}".encode("ascii")
    return base64.urlsafe_b64encode(hmac.new(key, message, hashlib.sha256).digest()).decode("ascii").rstrip("=")


def new_device_token(account_id: int, password_hash: str, *, now: float | None = None) -> str:
    issued = int(time.time() if now is None else now)
    nonce = secrets.token_urlsafe(9)  # 12 caracteres
    return f"{account_id}.{issued}.{nonce}.{_device_signature(password_hash, account_id, issued, nonce)}"


def device_token_valid(token: str | None, account_id: int, password_hash: str, *, now: float | None = None) -> bool:
    """O cookie de aparelho é desta conta, com a senha de agora, e tem menos de 180 dias?"""
    match = _DEVICE_TOKEN.fullmatch(token or "")
    if match is None or int(match[1]) != account_id:
        return False
    issued = int(match[2])
    age = (time.time() if now is None else now) - issued
    if not -_CLOCK_SKEW_SECONDS <= age <= DEVICE_TOKEN_TTL_SECONDS:
        return False
    return hmac.compare_digest(match[4], _device_signature(password_hash, account_id, issued, match[3]))
