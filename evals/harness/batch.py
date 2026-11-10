"""A rodada paga em lote (Batch API): metade do preço, sem ninguém esperando (docs/MIRA_IA_EVOLUCAO.md, anexo A.6).

Os casos rodam pelo app de verdade, como na rodada ao vivo, mas em rodadas ("replay em rodadas"):
1. cada (caso, repetição) roda com a `BatchSource`: o pedido que já tem resposta guardada recebe a resposta; o
   primeiro pedido sem resposta vai para a lista da rodada e o caso fica adiado (não é erro, não vira nota);
2. a lista vira um lote só, com custom_id "r<rodada>-<chave[:40]>" (a chave junta o caso, a repetição e o hash do
   pedido: duas repetições do mesmo caso são duas amostras, como ao vivo), sem `fallbacks` (o lote não aceita: a
   recusa fica como recusa) e com os betas que sobram no lote inteiro;
3. espera o lote terminar (quase sempre menos de 1 hora; até 24 h), guarda as respostas e pede à Anthropic para
   apagar o lote (entrada e saída ficariam lá 29 dias);
4. roda de novo só os casos adiados, até não sobrar nenhum (ou MAX_ROUNDS).

Quem chama o juiz também entra no lote (metade do preço); a conferência do juiz antes da rodada (3 chamadas) continua
síncrona. As gravações ficam iguais às do modo ao vivo (o replay de graça funciona igual); o tempo de resposta não é
medido (a linha leva latency_s nulo e o portão avisa: para medir o tempo, rode um piloto ao vivo). Erro passageiro de
um pedido (api_error, overloaded_error, expired, canceled) volta no lote seguinte, até MAX_FAILURES vezes.

Tudo o que precisa para continuar depois de uma queda fica em <variante>/batch/ (o lote em andamento, as respostas já
recebidas e as falhas, sem nada além do que as gravações já guardam); rodar o mesmo comando continua de onde parou,
sem criar outro lote. A pasta some quando a rodada termina. Nada aqui roda sem a aprovação, MIRA_EVALS_PAID=1 e a chave:
quem confere é o `cli`.
"""

import copy
import hashlib
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic

from app.services.business import ai_router
from evals.harness import clients
from evals.harness.clients import HarnessError, Source
from evals.harness.cost import Estimate
from evals.harness.flowbase import Case, FlowSpec
from evals.harness.judge import Judge, JudgeError
from evals.harness.runner import RunOptions, RunReport, priced_cost, run_flow
from evals.harness.store import _refuse_links, read_json, write_json

BATCH_DIR = "batch"
STATE_FILE = "state.json"
KEY_CHARS = 40  # do hash da chave, no custom_id e no nome do arquivo (caminhos curtos: o Windows limita a 260)
MAX_ROUNDS = 8  # o caso mais longo de hoje tem 3 chamadas em sequência (mais o juiz)
MAX_FAILURES = 3  # o mesmo pedido com erro passageiro, expirado ou cancelado, até virar erro do caso
POLL_SECONDS = 60.0
MAX_WAIT_SECONDS = 25 * 3600  # o lote expira em 24 h
PROGRESS_EVERY_SECONDS = 300.0
RETRYABLE_ERRORS = frozenset({"api_error", "overloaded_error", "rate_limit_error", "timeout_error"})
JUDGE_CALL = 10_000  # a posição do juiz no caso: depois de todas as chamadas do app
PREFLIGHT_CALLS = 3  # a conferência do juiz (judge.preflight) roda ao vivo, no preço normal
ADOPT_WINDOW = timedelta(minutes=15)  # a criação cuja resposta se perdeu: o lote nasce logo depois


class BatchDeferred(HarnessError):
    """O pedido vai no lote desta rodada: o caso volta na próxima, com a resposta."""

    failure_class = "batch_deferred"


class BatchNondeterministic(HarnessError):
    """O app montou outro pedido para o mesmo caso entre uma rodada e outra (um relógio que não está parado, um id
    aleatório...): em lote, esse caso nunca terminaria. Rode-o ao vivo."""

    failure_class = "batch_nondeterministic"


class BatchStopped(Exception):
    """A rodada em lote parou no meio (criação recusada, espera longa demais). O que já voltou está guardado: rodar o
    mesmo comando de novo continua de onde parou."""


def task_key(safe_id: str, rep: int, request_sha: str) -> str:
    """A chave de um pedido de um (caso, repetição): o mesmo pedido em duas repetições são duas amostras."""
    return hashlib.sha256(f"{safe_id}\0{rep}\0{request_sha}".encode("utf-8")).hexdigest()


def custom_id(round_number: int, key: str) -> str:
    return f"r{round_number}-{key[:KEY_CHARS]}"  # casa com ^[a-zA-Z0-9_-]{1,64}$


def batch_request(kwargs: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """O pedido do app no formato do lote: sem `fallbacks` nem `stream` (o lote não aceita) e com os betas que sobram
    (sem o do fallback) à parte, para o lote inteiro. O original não muda."""
    params = copy.deepcopy(dict(kwargs))
    params.pop("fallbacks", None)
    params.pop("stream", None)
    betas = [beta for beta in params.pop("betas", None) or [] if beta != ai_router.FALLBACK_BETA]
    return params, sorted(set(betas))


def batch_estimate(estimate: Estimate, *, judge_preflight: bool) -> Estimate:
    """A estimativa da rodada em lote: metade do preço em tudo, menos a conferência do juiz (3 chamadas ao vivo)."""

    def half(micro: int) -> int:
        return (micro + 1) // 2

    def judge_part(micro: int) -> int:
        calls = estimate.judge_calls
        live = micro * PREFLIGHT_CALLS // calls if judge_preflight and calls > PREFLIGHT_CALLS else 0
        return live + half(micro - live)

    notes = [
        "em lote (Batch API): metade do preço; a conferência do juiz (3 chamadas) vai ao vivo, no preço normal",
        "a resposta do lote chega em até 24 h (quase sempre em menos de 1 h); o tempo de resposta não é medido",
        *estimate.notes,
    ]
    return replace(
        estimate,
        probable_micro=half(estimate.probable_micro),
        ceiling_micro=half(estimate.ceiling_micro),
        judge_probable_micro=judge_part(estimate.judge_probable_micro),
        judge_ceiling_micro=judge_part(estimate.judge_ceiling_micro),
        models=dict(estimate.models),
        notes=notes,
    )


# ---------- o que fica guardado entre as rodadas ----------

class BatchStore:
    """<variante>/batch/: state.json (a rodada, o lote em andamento e as falhas) e <chave[:40]>.json (a resposta de
    cada pedido, igual à que vai para a gravação)."""

    def __init__(self, vdir: Path) -> None:
        self.dir = vdir / BATCH_DIR
        self._lock = threading.Lock()

    def _path(self, key: str) -> Path:
        return self.dir / f"{key[:KEY_CHARS]}.json"

    def result(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        return read_json(path) if path.exists() else None

    def save_result(self, key: str, record: dict[str, Any]) -> None:
        with self._lock:
            write_json(self._path(key), record)

    def state(self) -> dict[str, Any]:
        path = self.dir / STATE_FILE
        state = read_json(path) if path.exists() else {}
        state.setdefault("round", 0)
        state.setdefault("inflight", None)
        state.setdefault("creating", None)
        state.setdefault("previous", [])
        state.setdefault("failures", {})
        state.setdefault("batches", [])
        return state

    def save_state(self, state: dict[str, Any]) -> None:
        with self._lock:
            write_json(self.dir / STATE_FILE, state)

    def clear(self) -> None:
        if self.dir.exists():
            _refuse_links(self.dir)
            shutil.rmtree(self.dir)


# ---------- uma rodada ----------

@dataclass(frozen=True)
class Needed:
    key: str
    custom_id: str
    task: tuple[str, int]
    index: int
    request_sha: str
    tier: str
    kwargs: dict[str, Any]


class BatchRound:
    """O que uma rodada junta (compartilhado entre as threads dos casos): os pedidos que vão no lote e, por (caso,
    repetição), em que chamada ele parou (para achar o app que muda o pedido entre as rodadas)."""

    def __init__(self, number: int, store: BatchStore, previous: dict[tuple[str, int], tuple[int, str]]) -> None:
        self.number = number
        self.store = store
        self.previous = previous
        self.needed: dict[str, Needed] = {}
        self.deferred: dict[tuple[str, int], tuple[int, str]] = {}
        self._lock = threading.Lock()

    def source(self, case: Case, rep: int) -> "BatchSource":
        return BatchSource(self, (case.safe_id, rep))

    def judge_for(self, case: Case, rep: int, judge: Judge) -> Judge:
        """O mesmo juiz, respondendo pelo lote."""
        return Judge(_JudgeClient(self, (case.safe_id, rep)), model=judge.model)

    def lookup(self, task: tuple[str, int], index: int, tier: str, kwargs: dict[str, Any]) -> dict[str, Any]:
        """A resposta guardada deste pedido; sem ela, o pedido entra na lista da rodada e o caso fica adiado."""
        request_sha = clients.request_sha(kwargs)
        key = task_key(task[0], task[1], request_sha)
        record = self.store.result(key)
        if record is not None:
            return record
        with self._lock:
            before = self.previous.get(task)
            if before is not None and (index < before[0] or (index == before[0] and key != before[1])):
                raise BatchNondeterministic(
                    f"o app montou outro pedido na chamada {index + 1} deste caso entre as rodadas: em lote ele nunca "
                    "terminaria (rode este caso ao vivo)"
                )
            self.deferred[task] = (index, key)
            self.needed.setdefault(key, Needed(key, custom_id(self.number, key), task, index, request_sha, tier, kwargs))
        raise BatchDeferred(f"a chamada {index + 1} vai no lote da rodada {self.number}")


class BatchSource(Source):
    """As respostas de um (caso, repetição) vêm do que os lotes já trouxeram; a primeira que falta adia o caso."""

    def __init__(self, round_: BatchRound, task: tuple[str, int]) -> None:
        self.round = round_
        self.task = task
        self.calls = 0

    def create(self, tier: str, kwargs: dict[str, Any]) -> Any:
        index = self.calls
        self.calls += 1
        record = self.round.lookup(self.task, index, tier, kwargs)
        if record.get("error"):
            raise clients.rebuild_error(record["error"])
        return copy.deepcopy(record["response"])


class _JudgeClient:
    """Faz o papel de `client.messages` para o juiz de um (caso, repetição), pelo lote."""

    def __init__(self, round_: BatchRound, task: tuple[str, int]) -> None:
        self.round = round_
        self.task = task
        self.messages = self

    def create(self, **kwargs: Any) -> Any:
        record = self.round.lookup(self.task, JUDGE_CALL, "judge", kwargs)
        if record.get("error"):
            raise JudgeError(f"o juiz falhou no lote ({record['error'].get('type')})")
        return clients.to_namespace(copy.deepcopy(record["response"]))


# ---------- o lote na Anthropic ----------

def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _plain(value: Any) -> Any:
    """A mensagem do SDK (ou o objeto falso dos testes) como dicionário de JSON."""
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, SimpleNamespace):
        return {key: _plain(item) for key, item in vars(value).items()}
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _aware(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _error_type(result: Any) -> str:
    error = _get(result, "error")
    for candidate in (_get(_get(error, "error"), "type"), _get(error, "type")):
        if isinstance(candidate, str) and candidate and candidate != "error":
            return candidate
    return "unknown_error"


def _final_error(result_type: str, error_type: str) -> dict[str, Any]:
    """O erro guardado de um pedido que não volta mais: o app vê o erro da API equivalente (como ao vivo)."""
    if error_type == "invalid_request_error":
        return {"type": "BadRequestError", "status": 400, "message": f"o lote recusou o pedido ({error_type})"}
    return {"type": "InternalServerError", "status": 500, "message": f"o lote não trouxe resposta ({result_type}: {error_type})"}


def _without_retries(client: Any) -> Any:
    with_options = getattr(client, "with_options", None)
    return with_options(max_retries=0) if callable(with_options) else client


@dataclass
class _Run:
    flow: FlowSpec
    variant: str
    client: Any
    store: BatchStore
    state: dict[str, Any]
    say: Callable[[str], None]
    poll_s: float
    max_wait_s: float
    sleep: Callable[[float], None]
    spent_micro: int = 0
    batch_ids: list[str] = field(default_factory=list)

    @property
    def api(self) -> Any:
        return self.client.beta.messages.batches

    def label(self) -> str:
        return f"[{self.flow.name}/{self.variant}]"

    def submit(self, rnd: BatchRound) -> None:
        needed = sorted(rnd.needed.values(), key=lambda item: item.custom_id)
        requests, betas = [], set()
        for item in needed:
            params, extra = batch_request(item.kwargs)
            betas.update(extra)
            requests.append({"custom_id": item.custom_id, "params": params})
        meta = {
            item.custom_id: {
                "key": item.key,
                "request_sha": item.request_sha,
                "model": item.kwargs.get("model"),
                "tier": item.tier,
                "case": item.task[0],
                "rep": item.task[1],
            }
            for item in needed
        }
        self.state["creating"] = {
            "round": rnd.number,
            "at": datetime.now(timezone.utc).isoformat(),
            "count": len(requests),
            "requests": meta,
        }
        self.store.save_state(self.state)
        try:
            created = _without_retries(self.client).beta.messages.batches.create(
                requests=requests, **({"betas": sorted(betas)} if betas else {})
            )
        except anthropic.APIStatusError as exc:
            self.state["creating"] = None
            self.store.save_state(self.state)
            raise BatchStopped(f"a Anthropic recusou o lote ({exc.status_code} {type(exc).__name__})") from exc
        except anthropic.APIError as exc:
            # A resposta se perdeu: o lote pode ter nascido. Rodar de novo procura por ele antes de criar outro.
            raise BatchStopped(
                f"não sei se o lote foi criado ({type(exc).__name__}): rode o mesmo comando de novo para conferir e "
                "continuar (ele procura o lote antes de criar outro)"
            ) from exc
        self._inflight(str(_get(created, "id")), self.state.pop("creating"))
        self.say(
            f"{self.label()} lote {self.state['inflight']['id']}: {len(requests)} pedido(s) da rodada {rnd.number}; a "
            "Anthropic responde em até 24 h (quase sempre em menos de 1 h)"
        )

    def _inflight(self, batch_id: str, creating: dict[str, Any]) -> None:
        self.state["creating"] = None
        self.state["inflight"] = {"id": batch_id, "round": creating["round"], "requests": creating["requests"]}
        self.store.save_state(self.state)

    def adopt_lost_creation(self) -> None:
        """Uma criação de antes ficou sem resposta: um lote nosso (mesmo número de pedidos, criado logo depois) vira
        o lote em andamento; sem ele, a rodada é refeita."""
        creating = self.state.get("creating")
        if not creating:
            return
        at = _aware(creating.get("at"))
        found = None
        if at is not None:
            for remote in self.api.list(limit=100):
                created = _aware(_get(remote, "created_at"))
                if created is not None and created < at - timedelta(minutes=2):
                    break
                counts = _get(remote, "request_counts")
                total = sum(
                    value
                    for name in ("processing", "succeeded", "errored", "canceled", "expired")
                    if isinstance(value := _get(counts, name, 0), int)
                )
                if created is not None and created <= at + ADOPT_WINDOW and total == creating.get("count"):
                    found = str(_get(remote, "id"))
                    break
        if found is None:
            self.say(f"{self.label()} a criação anterior do lote não chegou a acontecer: a rodada vai de novo")
            self.state["creating"] = None
            self.store.save_state(self.state)
            return
        self.say(f"{self.label()} achei o lote {found}, criado antes da queda: continuo com ele")
        self._inflight(found, creating)

    def collect(self) -> None:
        """Espera o lote em andamento terminar, guarda as respostas, apaga o lote na Anthropic."""
        inflight = self.state["inflight"]
        waited = noted = 0.0
        while True:
            try:
                remote = self.api.retrieve(inflight["id"])
            except anthropic.NotFoundError:
                # Já apagado lá (a queda veio depois do DELETE): o que voltou está guardado; o resto vai de novo.
                self.say(f"{self.label()} o lote {inflight['id']} já não existe na Anthropic: sigo com o que foi guardado")
                self.state["round"] = inflight["round"]
                self.state["inflight"] = None
                self.store.save_state(self.state)
                return
            if _get(remote, "processing_status") == "ended":
                break
            if waited >= self.max_wait_s:
                raise BatchStopped(
                    f"o lote {inflight['id']} ainda não terminou: rode o mesmo comando mais tarde para continuar"
                )
            if waited - noted >= PROGRESS_EVERY_SECONDS:
                counts = _get(remote, "request_counts")
                self.say(
                    f"{self.label()} lote {inflight['id']}: {_get(counts, 'processing', '?')} pedido(s) ainda na fila, "
                    f"{waited / 60:.0f} min de espera"
                )
                noted = waited
            self.sleep(self.poll_s)
            waited += self.poll_s
        failures: dict[str, int] = self.state["failures"]
        requests = inflight["requests"]
        for raw in self.api.results(inflight["id"]):
            meta = requests.get(_get(raw, "custom_id"))
            if meta is None:
                continue
            key = meta["key"]
            result = _get(raw, "result")
            result_type = _get(result, "type")
            record = {"key": key, "case": meta["case"], "rep": meta["rep"], "tier": meta["tier"],
                      "request_sha": meta["request_sha"], "custom_id": _get(raw, "custom_id")}
            if result_type == "succeeded":
                response = _plain(_get(result, "message"))
                usage = response.get("usage")
                if isinstance(usage, dict):
                    usage.setdefault("service_tier", "batch")
                self.store.save_result(key, {**record, "response": response})
                self.spent_micro += priced_cost(response.get("model"), response, meta.get("model")) or 0
                continue
            error_type = _error_type(result) if result_type == "errored" else str(result_type)
            failures[key] = failures.get(key, 0) + 1
            permanent = result_type == "errored" and error_type not in RETRYABLE_ERRORS
            if permanent or failures[key] >= MAX_FAILURES:
                self.store.save_result(key, {**record, "error": _final_error(str(result_type), error_type)})
            # senão, o pedido volta no lote da próxima rodada
        try:
            self.api.delete(inflight["id"])
        except anthropic.APIError:
            self.say(f"{self.label()} não consegui apagar o lote {inflight['id']} na Anthropic (ele some em 29 dias)")
        self.batch_ids.append(inflight["id"])
        self.state["batches"].append(inflight["id"])
        self.state["round"] = inflight["round"]
        self.state["inflight"] = None
        self.store.save_state(self.state)


def _encode(previous: dict[tuple[str, int], tuple[int, str]]) -> list[list[Any]]:
    return [[safe_id, rep, index, key] for (safe_id, rep), (index, key) in sorted(previous.items())]


def _decode(raw: list[list[Any]]) -> dict[tuple[str, int], tuple[int, str]]:
    return {(str(item[0]), int(item[1])): (int(item[2]), str(item[3])) for item in raw if len(item) == 4}


@dataclass
class BatchReport:
    run: RunReport
    rounds: int = 0  # rodadas desta vez
    batch_ids: list[str] = field(default_factory=list)
    pending: int = 0  # (caso, repetição) que ainda esperam um lote (rode de novo para continuar)
    completed: bool = False


def run_batches(
    flow: FlowSpec,
    options: RunOptions,
    *,
    client: Any,
    poll_s: float = POLL_SECONDS,
    max_wait_s: float = MAX_WAIT_SECONDS,
    max_rounds: int = MAX_ROUNDS,
    sleep: Callable[[float], None] = time.sleep,
) -> BatchReport:
    """A rodada paga em lote (veja o topo do módulo). `options` é a da rodada ao vivo (variante, repetições, limite,
    orçamento, juiz, gravações); o modo vira "batch". `client`: o cliente da Anthropic (os testes passam um falso).
    Para antes de um lote novo quando o gasto medido (pela metade) passa do orçamento. Levanta BatchStopped quando a
    criação é recusada ou a espera passa de `max_wait_s` (rodar de novo continua)."""
    out_dir = options.out_dir or (flow.dir / options.variant)
    store = BatchStore(out_dir)
    say = options.progress or print
    run = _Run(flow, options.variant, client, store, store.state(), say, poll_s, max_wait_s, sleep)
    total = RunReport(out_dir=out_dir)
    report = BatchReport(run=total, batch_ids=run.batch_ids)
    run.adopt_lost_creation()
    if run.state["inflight"]:
        say(f"{run.label()} retomando o lote {run.state['inflight']['id']} (rodada {run.state['inflight']['round']})")
        run.collect()
    previous = _decode(run.state["previous"])
    only: set[tuple[str, int]] | None = None
    rounds = 0
    try:
        while True:
            rnd = BatchRound(run.state["round"] + 1, store, previous)
            current = run_flow(flow, replace(options, mode="batch", batch=rnd, tasks=only, out_dir=out_dir))
            total.rows += current.rows
            total.errors += current.errors
            total.stale += current.stale
            if rounds == 0:
                total.skipped = current.skipped
            total.deferred = report.pending = len(rnd.deferred)
            if not rnd.needed:
                report.completed = True
                break
            if rounds >= max_rounds:
                say(f"{run.label()} parei depois de {rounds} rodada(s): rode o mesmo comando para continuar")
                break
            if options.budget_micro is not None and run.spent_micro >= options.budget_micro:
                total.stopped_for_budget = True
                break
            previous = dict(rnd.deferred)
            only = set(rnd.deferred)
            run.state["previous"] = _encode(previous)  # vai junto com o lote: quem retoma confere contra esta rodada
            run.submit(rnd)
            run.collect()
            rounds += 1
    finally:
        total.spent_micro = run.spent_micro
        report.rounds = rounds
    if report.completed:
        store.clear()
    return report
