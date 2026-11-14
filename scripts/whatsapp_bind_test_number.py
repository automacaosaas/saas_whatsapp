"""Liga o número de teste do WhatsApp (da Meta) a UMA empresa, para ela receber as mensagens desse número no
/webhooks/whatsapp. Só para a equipe: nenhuma tela nem rota da API faz isto. Veja docs/WHATSAPP_TESTE.md.

    python scripts/whatsapp_bind_test_number.py --list                      # as empresas (id, nome, plano, número)
    python scripts/whatsapp_bind_test_number.py --workspace-id 3            # liga o WHATSAPP_PHONE_NUMBER_ID do .env
    python scripts/whatsapp_bind_test_number.py --workspace-id 3 --phone-number-id 1234567890 --waba-id 987
    python scripts/whatsapp_bind_test_number.py --workspace-id 4 --move     # o número passa da outra empresa para a 4
    python scripts/whatsapp_bind_test_number.py --workspace-id 3 --unbind   # desliga (o histórico fica)
    python scripts/whatsapp_bind_test_number.py --workspace-id 3 --dry-run  # mostra o que faria, sem gravar

Lê o banco do DATABASE_URL (ou --database-url). Nunca mostra o token, o segredo do app nem o token de verificação: no
máximo diz se estão configurados. O número aparece só com os 4 últimos dígitos. Banco sem as migrações novas: uma
linha pedindo o `alembic upgrade head` e o código de saída 2, sem gravar nada.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.exc import OperationalError, ProgrammingError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.config import settings, whatsapp_real_send_problems  # noqa: E402
from app.core.database import build_engine  # noqa: E402
from app.core.logging import mask_phone  # noqa: E402
from app.models.account import Account  # noqa: E402
from app.models.whatsapp_account import WhatsAppAccount  # noqa: E402
from app.models.workspace import Workspace  # noqa: E402
from app.services.business import quota  # noqa: E402
from app.services.whatsapp import accounts  # noqa: E402

BINDING_FAILED = 2


def _plan(db: Session, workspace_id: int) -> str | None:
    return db.scalar(select(Account.plan).where(Account.workspace_id == workspace_id))


def _describe(account: WhatsAppAccount | None) -> str:
    if account is None:
        return "sem número"
    return f"número {mask_phone(account.phone_number_id)} ({account.mode}, {account.status})"


def _list(db: Session) -> None:
    rows = db.execute(select(Workspace.id, Workspace.name).order_by(Workspace.id)).all()
    if not rows:
        print("Nenhuma empresa no banco.")
        return
    for workspace_id, name in rows:
        plan = _plan(db, workspace_id) or "sem dono"
        print(f"{workspace_id:>5}  {name}  [plano {plan}]  {_describe(accounts.for_workspace(db, workspace_id))}")


def _switches() -> list[str]:
    """Como está o envio, sem nenhum valor secreto: só ligado/desligado e configurado/vazio."""
    lines = [
        f"WHATSAPP_ACCESS_TOKEN: {'configurado' if settings.whatsapp_access_token else 'vazio'}",
        f"WHATSAPP_APP_SECRET: {'configurado' if settings.whatsapp_app_secret else 'vazio (assinatura não conferida)'}",
        f"WHATSAPP_MOCK_MODE: {'ligado (nada sai de verdade)' if settings.whatsapp_mock_mode else 'desligado'}",
        f"WHATSAPP_REAL_SEND_ENABLED: {'ligado' if settings.whatsapp_real_send_enabled else 'desligado'}",
    ]
    problems = whatsapp_real_send_problems()
    if problems:
        lines.append(f"envio real ainda bloqueado por {len(problems)} item(ns) de segurança (veja docs/WHATSAPP_TESTE.md)")
    return lines


def _report(db: Session, workspace_id: int, account: WhatsAppAccount | None, verb: str) -> None:
    workspace = db.get(Workspace, workspace_id)
    plan = _plan(db, workspace_id)
    print(f"{verb}: empresa {workspace_id} - {workspace.name if workspace else '?'} [plano {plan or 'sem dono'}]")
    print(f"  {_describe(account)}")
    if plan is None:
        print("  Atenção: essa empresa não tem dono (conta); as mensagens ficam guardadas, sem cartão para ninguém.")
    elif quota.limit_for(plan, "customer_replies") == 0:
        print(
            f"  Atenção: no plano {plan} a Luvela não prepara respostas a clientes (customer_replies = 0). "
            "As mensagens chegam, mas sem rascunho. Use uma empresa no plano Pro ou Studio para o teste."
        )
    for line in _switches():
        print(f"  {line}")


def run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Liga o número de teste do WhatsApp a uma empresa.")
    parser.add_argument("--workspace-id", type=int, help="a empresa (veja --list)")
    parser.add_argument("--phone-number-id", default=None, help="padrão: WHATSAPP_PHONE_NUMBER_ID do ambiente")
    parser.add_argument("--waba-id", default=None, help="o id da conta do WhatsApp Business (opcional)")
    parser.add_argument("--move", action="store_true", help="tira o número de outra empresa e liga a esta")
    parser.add_argument("--unbind", action="store_true", help="desliga o número desta empresa")
    parser.add_argument("--list", action="store_true", help="lista as empresas e os números ligados")
    parser.add_argument("--dry-run", action="store_true", help="mostra o que faria, sem gravar nada")
    parser.add_argument("--database-url", default=None, help="o banco (padrão: DATABASE_URL)")
    args = parser.parse_args(argv)
    if not args.list and args.workspace_id is None:
        parser.error("informe --workspace-id (veja os ids com --list)")

    engine = build_engine(args.database_url or settings.database_url)
    try:
        with Session(bind=engine, autoflush=False, future=True) as db:
            return _run(db, args)
    except (OperationalError, ProgrammingError) as error:
        if not accounts.database_behind(error):
            raise
        print(accounts.DATABASE_BEHIND_MESSAGE, file=sys.stderr)
        return accounts.DATABASE_BEHIND
    finally:
        engine.dispose()


def _run(db: Session, args: argparse.Namespace) -> int:
    """O trabalho no banco. Um erro de tabela ou coluna que falta sobe para run(), que pede o alembic."""
    if args.list:
        _list(db)
        return 0
    try:
        if args.unbind:
            if not accounts.unbind(db, args.workspace_id):
                print(f"A empresa {args.workspace_id} não tem número ligado. Nada a fazer.")
                return 0
            verb = "Desligado"
        else:
            number = (args.phone_number_id or settings.whatsapp_phone_number_id or "").strip()
            if not number:
                raise accounts.BindingError(
                    "Falta o id do número: passe --phone-number-id ou configure WHATSAPP_PHONE_NUMBER_ID."
                )
            accounts.bind_test_number(db, args.workspace_id, number, waba_id=args.waba_id, move=args.move)
            verb = "Ligado"
    except accounts.BindingError as exc:
        db.rollback()
        print(f"Não deu: {exc}", file=sys.stderr)
        return BINDING_FAILED
    account = accounts.for_workspace(db, args.workspace_id)
    if args.dry_run:
        _report(db, args.workspace_id, account, f"{verb} (simulação, nada foi gravado)")
        db.rollback()
        return 0
    db.commit()
    _report(db, args.workspace_id, account, verb)
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
