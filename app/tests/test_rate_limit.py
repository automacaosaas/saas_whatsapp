import threading
from collections import OrderedDict

import pytest

from app.core import rate_limit


@pytest.fixture(autouse=True)
def clock(monkeypatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(rate_limit, "_buckets", OrderedDict())
    monkeypatch.setattr(rate_limit, "_last_sweep", float("-inf"))
    monkeypatch.setattr(rate_limit, "_clock", lambda: now[0])
    return now


def test_allows_up_to_the_limit_then_blocks() -> None:
    assert [rate_limit.hit("k", 3, 60) for _ in range(4)] == [True, True, True, False]


def test_window_slides(clock: list[float]) -> None:
    assert rate_limit.hit("k", 2, 10)
    clock[0] += 4
    assert rate_limit.hit("k", 2, 10)
    clock[0] += 5
    assert not rate_limit.hit("k", 2, 10)
    clock[0] += 1  # a primeira tentativa saiu da janela
    assert rate_limit.hit("k", 2, 10)
    assert not rate_limit.hit("k", 2, 10)


def test_refused_attempts_do_not_count(clock: list[float]) -> None:
    assert rate_limit.hit("k", 1, 10)
    for _ in range(5):
        clock[0] += 1
        assert not rate_limit.hit("k", 1, 10)
    clock[0] += 5
    assert rate_limit.hit("k", 1, 10)


def test_full_only_looks_and_follows_the_window(clock: list[float]) -> None:
    """Para os limites que só contam o que deu errado: `full` confere antes do trabalho, sem gastar uma tentativa."""
    assert not rate_limit.full("k", 2, 10)  # chave nunca usada
    assert "k" not in rate_limit._buckets  # conferir não cria nem conta nada
    assert rate_limit.hit("k", 2, 10)
    assert [rate_limit.full("k", 2, 10) for _ in range(5)] == [False] * 5
    clock[0] += 4
    assert rate_limit.hit("k", 2, 10)
    assert rate_limit.full("k", 2, 10) and rate_limit.full("k", 2, 10)
    assert not rate_limit.hit("k", 2, 10)
    clock[0] += 6  # a primeira saiu da janela
    assert not rate_limit.full("k", 2, 10)
    rate_limit.refund("k")  # devolvida a que sobrou, a chave fica vazia
    assert not rate_limit.full("k", 1, 10)
    assert rate_limit.full("nunca", 0, 10)  # limite zero: sempre cheio


def test_keys_are_independent_and_reset_clears_one() -> None:
    assert rate_limit.hit("a", 1, 60)
    assert not rate_limit.hit("a", 1, 60)
    assert rate_limit.hit("b", 1, 60)

    rate_limit.reset("a")
    rate_limit.reset("nunca-usada")
    assert rate_limit.hit("a", 1, 60)
    assert not rate_limit.hit("b", 1, 60)


def test_expired_keys_are_swept_at_most_once_per_interval(clock: list[float]) -> None:
    for key in ("a", "b", "c"):
        rate_limit.hit(key, 5, 10)
    clock[0] += 25
    rate_limit.hit("c", 5, 10)  # "c" continua ativa
    rate_limit.hit("d", 5, 10)
    assert set(rate_limit._buckets) == {"a", "b", "c", "d"}  # a última limpeza foi há menos de 30 s

    clock[0] += rate_limit._SWEEP_EVERY
    rate_limit.hit("nova", 5, 10)
    assert set(rate_limit._buckets) == {"nova"}  # "c" e "d" também venceram nesse meio-tempo

    rate_limit.hit("e", 5, 60)
    clock[0] += 15
    rate_limit.hit("f", 5, 60)
    assert set(rate_limit._buckets) == {"nova", "e", "f"}


def test_many_new_keys_do_not_trigger_a_sweep_each(monkeypatch, clock: list[float]) -> None:
    sweeps: list[float] = []
    monkeypatch.setattr(rate_limit, "_sweep", sweeps.append)
    for n in range(1000):
        clock[0] += 0.01
        rate_limit.hit(f"login:{n}@example.com:203.0.113.9", 5, 900)
    assert len(sweeps) == 1  # a primeira chamada limpa; as outras 999 caem dentro do intervalo


def test_memory_is_capped_and_the_least_recently_used_keys_leave_first(monkeypatch) -> None:
    monkeypatch.setattr(rate_limit, "_MAX_KEYS", 3)
    assert rate_limit.hit("bloqueada", 1, 60)
    assert not rate_limit.hit("bloqueada", 1, 60)
    for key in ("a", "b"):
        rate_limit.hit(key, 5, 60)
    assert not rate_limit.hit("bloqueada", 1, 60)  # usada de novo: vai para o fim da fila
    rate_limit.hit("c", 5, 60)  # passa do teto: sai "a", a usada há mais tempo

    assert list(rate_limit._buckets) == ["b", "bloqueada", "c"]
    assert not rate_limit.hit("bloqueada", 1, 60)  # a chave ativa continua limitando
    for n in range(50):
        rate_limit.hit(f"x{n}", 5, 60)
    assert len(rate_limit._buckets) == 3


def test_refund_gives_back_the_latest_attempt() -> None:
    assert rate_limit.hit("k", 2, 60)
    assert rate_limit.hit("k", 2, 60)
    assert not rate_limit.hit("k", 2, 60)
    rate_limit.refund("k")
    assert rate_limit.hit("k", 2, 60)
    assert not rate_limit.hit("k", 2, 60)
    rate_limit.refund("nunca-usada")  # sem efeito


def test_concurrent_hits_never_pass_the_limit() -> None:
    results: list[bool] = []
    lock = threading.Lock()

    def worker() -> None:
        for _ in range(20):
            allowed = rate_limit.hit("compartilhada", 50, 60)
            with lock:
                results.append(allowed)

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 50
    assert len(results) == 200
