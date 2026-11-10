"""O freio de mão da IA em segundo plano: os lotes da Batch API (docs/MIRA_IA_EVOLUCAO.md, seção 6).

    python scripts/ai_background.py status           # o estado agora, sem chamar a Anthropic
    python scripts/ai_background.py status --json
    python scripts/ai_background.py cancel           # cancela na Anthropic os lotes que ainda estão rodando
    python scripts/ai_background.py drain            # uma passada do ciclo sem enviar nada novo

status: a chave mestra (AI_BACKGROUND_ENABLED), qual chave da Anthropic os lotes usam, o orçamento do mês (valor, gasto,
nível e o que está reservado), os lotes abertos por estado, os pedidos esperando para sair (e desde quando), se a
criação de lotes está esperando (limite de gasto da chave ou recusas seguidas) e as falhas de criação das últimas 24
horas. Lê só o banco (--database-url; sem ele, o DATABASE_URL do ambiente). Não chama a Anthropic.

cancel: o que ainda não rodou não é cobrado; o que já rodou chega no próximo poll e é registrado em ai_usage. Os itens
cancelados assim não voltam. drain: aplica o que terminou, marca o que ficou preso e apaga na Anthropic o que já foi
resolvido, sem mandar nada novo. Os dois precisam da chave da Anthropic (cancelar e consultar não gastam).

Para parar de vez: AI_BACKGROUND_ENABLED=false (o poll do servidor também cancela o que está rodando) e, se não der
para esperar o próximo poll, este cancel.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.database import build_engine  # noqa: E402
from app.models.ai_batch import AIBatch, AIBatchItem  # noqa: E402
from app.services.business import ai_budget, batches, pricing  # noqa: E402
from app.utils.datetime_utils import now_utc  # noqa: E402

OPEN_BATCH_STATUSES = ("creating", "submitted", "canceling", "ended")
NO_KEY = "Sem ANTHROPIC_API_KEY: não dá para falar com a Anthropic (o status funciona sem ela)."
LEVEL_NAMES = {"ok": "ok", "warn": "aviso (80%)", "soft_stop": "parada parcial (100%)", "hard_stop": "parada total (120%)"}
SLOT_NAMES = {"main": "principal", "background": "separada de segundo plano"}
PAUSE_NAMES = {"spend_limit": "a chave bateu no limite de gasto da Anthropic", "backoff": "recusas seguidas da criação"}


def status_report(db: Session, *, now: datetime | None = None) -> dict[str, Any]:
    """O estado do segundo plano, só do banco (sem conteúdo: contagens, valores e datas)."""
    moment = now or now_utc()
    open_batches = {
        status: count
        for status, count in db.execute(
            select(AIBatch.status, func.count(AIBatch.id))
            .where(AIBatch.status.in_(OPEN_BATCH_STATUSES))
            .group_by(AIBatch.status)
        )
        if count
    }
    pending, oldest = db.execute(
        select(func.count(AIBatchItem.id), func.min(AIBatchItem.created_at)).where(
            AIBatchItem.status == "pending", AIBatchItem.batch_id.is_(None)
        )
    ).one()
    slot = settings.background_key_slot
    pause = batches.creation_paused(db, kind=None, slot=slot, now=moment)
    failures = db.scalar(
        select(func.count(AIBatch.id)).where(
            AIBatch.status == "create_failed", AIBatch.updated_at >= moment - batches.CREATE_FAILURE_WINDOW
        )
    )
    budget_set = ai_budget.budget_set()
    return {
        "at": moment.isoformat(),
        "switch": settings.ai_background_enabled,
        "active": settings.ai_background_active,
        "keySlot": slot,
        "budget": {
            "set": budget_set,
            "budgetMicroUsd": settings.ai_monthly_budget_micro_usd,
            "spentMicroUsd": ai_budget.month_spent_micro(db, now=moment) if budget_set else None,
            "level": ai_budget.level(db, now=moment) if budget_set else None,
            "openReservationsMicroUsd": ai_budget.open_reservations_micro(db, now=moment),
        },
        "openBatches": open_batches,
        "pendingItems": int(pending or 0),
        "oldestPending": oldest.isoformat() if oldest is not None else None,
        "createPause": {"reason": pause.reason, "until": pause.until.isoformat()} if pause is not None else None,
        "createFailures24h": int(failures or 0),
    }


def _usd(micro: int | None) -> str:
    return f"{pricing.usd(micro or 0):.2f}"


def render(report: dict[str, Any]) -> str:
    switch = "ligada" if report["switch"] else "desligada"
    usable = "" if report["active"] or not report["switch"] else " (sem a chave da Anthropic: nada roda)"
    lines = [
        f"IA em segundo plano: {switch} (AI_BACKGROUND_ENABLED){usable}; os lotes usam a chave "
        f"{SLOT_NAMES.get(report['keySlot'], report['keySlot'])}."
    ]
    budget = report["budget"]
    if not budget["set"]:
        lines.append("Orçamento do mês: sem valor (AI_MONTHLY_BUDGET_USD=0): o segundo plano e as avaliações não rodam.")
    else:
        lines.append(
            f"Orçamento do mês: US$ {_usd(budget['spentMicroUsd'])} de US$ {_usd(budget['budgetMicroUsd'])}, nível "
            f"{LEVEL_NAMES.get(budget['level'], budget['level'])}."
        )
    if budget["openReservationsMicroUsd"]:
        lines.append(f"Reservado por lotes abertos: US$ {_usd(budget['openReservationsMicroUsd'])}.")
    opened = report["openBatches"]
    detail = ", ".join(f"{status}: {count}" for status, count in sorted(opened.items()))
    lines.append(f"Lotes abertos: {sum(opened.values())}" + (f" ({detail})." if detail else "."))
    since = f" (o mais velho desde {report['oldestPending']})" if report["oldestPending"] else ""
    lines.append(f"Pedidos esperando para sair: {report['pendingItems']}{since}.")
    pause = report["createPause"]
    if pause is not None:
        lines.append(f"Criação de lotes esperando até {pause['until']}: {PAUSE_NAMES.get(pause['reason'], pause['reason'])}.")
    if report["createFailures24h"]:
        lines.append(f"Falhas de criação nas últimas 24 horas: {report['createFailures24h']}.")
    return "\n".join(lines)


def _factory(database_url: str | None) -> Callable[[], Session]:
    engine = build_engine(database_url or settings.database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def main(
    argv: list[str] | None = None,
    *,
    session_factory: Callable[[], Session] | None = None,
    client: Any | None = None,
    now: datetime | None = None,
) -> int:
    parser = argparse.ArgumentParser(description="O freio de mão da IA em segundo plano (lotes da Batch API).")
    parser.add_argument("command", choices=("status", "cancel", "drain"))
    parser.add_argument("--json", action="store_true", help="status em JSON")
    parser.add_argument("--database-url", default=None, help="o banco (padrão: DATABASE_URL)")
    args = parser.parse_args(argv)
    factory = session_factory or _factory(args.database_url)
    moment = now or now_utc()
    if args.command == "status":
        with factory() as db:
            report = status_report(db, now=moment)
        print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
        return 0
    if client is None and not settings.anthropic_api_key:
        print(NO_KEY)
        return 2
    if args.command == "cancel":
        with factory() as db:
            count = batches.cancel_open(db, reason="manual", client=client, now=moment)
        print(
            f"Cancelei {count} lote{'s' if count != 1 else ''} na Anthropic. O que já rodou chega no próximo poll e é "
            "registrado; o resto não é cobrado."
        )
        return 0
    result = batches.poll(factory, client=client, now=moment, send=False)
    print(
        f"Passada feita: {result.batches_checked} lote(s) consultado(s), {result.items_applied} resultado(s) "
        f"aplicado(s), {result.batches_deleted} lote(s) apagado(s) na Anthropic, {result.batches_canceled} cancelado(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
