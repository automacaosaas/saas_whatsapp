"""Limite de tentativas em memória, com janela deslizante.

Vale por processo: com vários workers cada um conta separado, o que basta para conter abuso e custo de IA.
As chaves levam o nome do uso na frente ("assist_reply:12", "login:email:ip") para não se misturarem.
A memória tem teto: passando de _MAX_KEYS chaves, saem as usadas há mais tempo.
"""

import threading
import time
from collections import OrderedDict, deque

_MAX_KEYS = 50_000
_SWEEP_EVERY = 30.0  # segundos entre as limpezas das chaves vencidas (no máximo uma a cada intervalo)

_clock = time.monotonic
_lock = threading.Lock()
# chave -> (janela em segundos, instantes das tentativas), da usada há mais tempo para a mais recente
_buckets: OrderedDict[str, tuple[float, deque[float]]] = OrderedDict()
_last_sweep = float("-inf")


def hit(key: str, limit: int, window_seconds: float) -> bool:
    """Conta uma tentativa. Devolve False, sem contar, quando a chave já chegou ao limite dentro da janela."""
    now = _clock()
    with _lock:
        _sweep_if_due(now)
        _, stamps = _buckets.get(key, (window_seconds, deque()))
        while stamps and stamps[0] <= now - window_seconds:
            stamps.popleft()
        allowed = len(stamps) < limit
        if allowed:
            stamps.append(now)
        _buckets[key] = (window_seconds, stamps)
        _buckets.move_to_end(key)
        while len(_buckets) > _MAX_KEYS:
            _buckets.popitem(last=False)
        return allowed


def full(key: str, limit: int, window_seconds: float) -> bool:
    """Sem contar nada: a chave já chegou ao limite dentro da janela? (Para limites que só contam o que deu errado:
    quem confere antes do trabalho e só conta, com `hit`, quando ele falha.)"""
    now = _clock()
    with _lock:
        entry = _buckets.get(key)
        if entry is None:
            return limit <= 0
        stamps = entry[1]
        while stamps and stamps[0] <= now - window_seconds:
            stamps.popleft()
        return len(stamps) >= limit


def refund(key: str) -> None:
    """Devolve a tentativa mais recente da chave (ex.: a IA nem chegou a gerar nada)."""
    with _lock:
        entry = _buckets.get(key)
        if entry and entry[1]:
            entry[1].pop()


def reset(key: str) -> None:
    """Zera a contagem da chave (ex.: login certo depois de algumas falhas)."""
    with _lock:
        _buckets.pop(key, None)


def _sweep_if_due(now: float) -> None:
    global _last_sweep
    if now - _last_sweep < _SWEEP_EVERY:
        return
    _last_sweep = now
    _sweep(now)


def _sweep(now: float) -> None:
    expired = [key for key, (window, stamps) in _buckets.items() if not stamps or stamps[-1] <= now - window]
    for key in expired:
        del _buckets[key]
