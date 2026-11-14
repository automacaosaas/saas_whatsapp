"""Contadores do WhatsApp de uma empresa no mês (fatia H1.08): mensagens recebidas, enviadas, simuladas, modelos,
entregues, lidas, falhas, cobradas e grátis pela Meta, e os clientes atendidos no mês.

Só números: nenhum telefone, nenhum texto de cliente e nenhum segredo do .env aparecem.

    python scripts/whatsapp_usage.py --workspace-id 1                 # mês de agora (São Paulo)
    python scripts/whatsapp_usage.py --workspace-id 1 --month 2026-11
    python scripts/whatsapp_usage.py --workspace-id 1 --include-test  # o número de teste entra nos clientes atendidos
    python scripts/whatsapp_usage.py --workspace-id 1 --json

"Clientes atendidos" = telefones distintos que receberam pelo menos uma mensagem da Luvela pela API, com a entrega
confirmada pelo WhatsApp, no mês de São Paulo. Sem --include-test, o número de teste fica fora SÓ dos clientes
atendidos: os contadores de mensagens (recebidas, enviadas, entregues...) sempre contam tudo, inclusive o número de
teste. O cabeçalho diz isso.

Banco sem as migrações novas: uma linha pedindo o `alembic upgrade head` e o código de saída 2.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session  # noqa: E402

LABELS = {
    "received": "Recebidas",
    "sent": "Enviadas de verdade",
    "simulated": "Simuladas (não saíram)",
    "templates": "Modelos (dentro das enviadas ou simuladas)",
    "delivered": "Entregues",
    "read": "Lidas",
    "failed": "Com falha",
    "billable": "Cobradas pela Meta",
    "free": "Grátis pela Meta",
}


def render(report: dict) -> str:
    lines = [
        f"WhatsApp da empresa {report['workspaceId']} em {report['month']}"
        + (
            " (com o número de teste)"
            if report["includeTest"]
            else " (clientes atendidos sem o número de teste; as mensagens contam tudo)"
        ),
        "",
    ]
    width = max(len(label) for label in LABELS.values())
    for name, label in LABELS.items():
        lines.append(f"  {label.ljust(width)}  {report['counters'][name]}")
    lines += ["", f"  {'Clientes atendidos no mês'.ljust(width)}  {report['customersServed']}"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Contadores do WhatsApp de uma empresa no mês (sem telefones).")
    parser.add_argument(
        "--workspace-id", type=int, required=True, help="id da empresa (veja whatsapp_bind_test_number.py --list)"
    )
    parser.add_argument("--month", help="mês AAAA-MM (padrão: o mês de agora em São Paulo)")
    parser.add_argument(
        "--include-test", action="store_true",
        help="o número de teste da Meta entra nos clientes atendidos (as mensagens sempre contam tudo)",
    )
    parser.add_argument("--database-url", help="banco a ler (padrão: DATABASE_URL do .env)")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    args = parser.parse_args(argv)

    from sqlalchemy.exc import OperationalError, ProgrammingError

    from app.core.config import settings
    from app.core.database import build_engine
    from app.models.workspace import Workspace
    from app.services.whatsapp import accounts, meter

    try:
        month = meter.parse_month(args.month)
    except ValueError:
        parser.error("use o mês no formato AAAA-MM")

    engine = build_engine(args.database_url or settings.database_url)
    try:
        with Session(engine) as db:
            if db.get(Workspace, args.workspace_id) is None:
                print(f"A empresa {args.workspace_id} não existe neste banco.", file=sys.stderr)
                return 1
            report = meter.report(db, args.workspace_id, month=month, include_test=args.include_test)
    except (OperationalError, ProgrammingError) as error:
        if not accounts.database_behind(error):
            raise
        print(accounts.DATABASE_BEHIND_MESSAGE, file=sys.stderr)
        return accounts.DATABASE_BEHIND
    finally:
        engine.dispose()
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
