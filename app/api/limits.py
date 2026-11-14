"""Limites de uso: por conta nas rotas que chamam a IA e nas que conferem a senha, por e-mail e IP no login."""

import ipaddress
import threading
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Request, status

from app.core import rate_limit
from app.core.security import PasswordCheckBusy

TOO_MANY = "Você pediu muitas vezes seguidas. Tente de novo daqui a pouco."
TOO_MANY_ATTEMPTS = "Muitas tentativas. Tente de novo em alguns minutos."

# Limites por conta. A chave leva o id da conta; quando a conta é apagada, todas são zeradas (forget_account).
ASSIST_REPLY = "assist_reply"
CAROUSEL = "carousel"
OWNER_CHAT = "owner_chat"
SITE_READ = "site_read"
SITE_READ_FAILED = "site_read_failed"  # leituras do site que não deram certo (e custaram), por dia
PASSWORD = "password"
VOICE = "voice"  # áudios para transcrever, por minuto
DOCUMENTS = "documents"  # notas enviadas, por hora (contra abuso; a franquia do mês fica no banco)
ACCOUNT_LIMITS = (ASSIST_REPLY, CAROUSEL, OWNER_CHAT, SITE_READ, SITE_READ_FAILED, PASSWORD, VOICE, DOCUMENTS)


def client_ip(request: Request) -> str:
    """O IP de quem pede, como chave dos limites (veja limit_ip)."""
    # Atrás de proxy, o uvicorn (--proxy-headers) já troca este endereço pelo do X-Forwarded-For, mas só quando a
    # conexão vem de um IP listado em FORWARDED_ALLOW_IPS (nunca "*": o aviso de produção cobra). Fora dessa lista, o
    # cabeçalho é ignorado. Quando todos os endereços do cabeçalho são de proxies confiáveis, o uvicorn deixa o
    # endereço vazio (None): conta como "desconhecido", nunca derruba o pedido (achado R9).
    host = request.client.host if request.client is not None else None
    return limit_ip(host if isinstance(host, str) else "")


def limit_ip(host: str) -> str:
    """IPv6 conta pela rede /64, o pedaço que o provedor entrega a cada cliente: trocar de endereço dentro dela não
    escapa dos limites. Um IPv4 escrito como IPv6 (::ffff:203.0.113.7) vale como o IPv4. O que não é IP fica como veio,
    curto (ou "desconhecido")."""
    try:
        address = ipaddress.ip_address(host.strip().split("%", 1)[0])  # sem a zona (fe80::1%eth0)
    except ValueError:
        return host.strip()[:64] or "desconhecido"
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    return str(address)


def account_key(kind: str, account_id: int) -> str:
    return f"{kind}:{account_id}"


def forget_account(account_id: int) -> None:
    for kind in ACCOUNT_LIMITS:
        rate_limit.reset(account_key(kind, account_id))


def enforce(key: str, limit: int, window_seconds: int, message: str = TOO_MANY) -> None:
    if not rate_limit.hit(key, limit, window_seconds):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message)


# Conferências de senha de cada IP agora (na fila ou rodando). Vale por processo, como o resto deste arquivo.
PASSWORD_CHECKS_PER_IP = 2
_checking: dict[str, int] = {}
_checking_lock = threading.Lock()


@contextmanager
def password_check_slot(ip: str) -> Iterator[None]:
    """Cada IP confere no máximo PASSWORD_CHECKS_PER_IP senhas ao mesmo tempo: uma rajada de um IP só ocupa no máximo
    essa parte da fila das senhas, e o login de quem está em outro IP continua passando. Passou disso,
    PasswordCheckBusy na hora (429, "Muitas tentativas agora")."""
    with _checking_lock:
        running = _checking.get(ip, 0)
        if running >= PASSWORD_CHECKS_PER_IP:
            raise PasswordCheckBusy()
        _checking[ip] = running + 1
    try:
        yield
    finally:
        with _checking_lock:
            left = _checking.get(ip, 1) - 1
            if left > 0:
                _checking[ip] = left
            else:
                _checking.pop(ip, None)
