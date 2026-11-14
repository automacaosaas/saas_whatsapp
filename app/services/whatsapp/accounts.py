"""Qual número de WhatsApp é de qual empresa.

O webhook acha a empresa só pelo `metadata.phone_number_id` da Meta (for_phone_number_id), nunca pelo que o cliente
escreveu. Ligar o número de teste a uma empresa é coisa da equipe (scripts/whatsapp_bind_test_number.py): nenhuma rota
da API mexe nisto. Nada aqui faz commit: quem chama decide.
"""

import re

from sqlalchemy import select
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from app.models.whatsapp_account import WhatsAppAccount
from app.models.workspace import Workspace
from app.utils.datetime_utils import now_utc

_ID = re.compile(r"\d{1,40}")
_DIGITS = re.compile(r"\d")

# Para os scripts da equipe (whatsapp_bind_test_number.py e whatsapp_usage.py): um banco que ainda não passou pelas
# migrações do WhatsApp dá uma linha que diz o que fazer, não um traceback.
DATABASE_BEHIND = 2
DATABASE_BEHIND_MESSAGE = (
    "O banco ainda não está na versão mais nova. Rode: .\\.venv\\Scripts\\python.exe -m alembic upgrade head"
)
_MISSING_SQLSTATES = ("42P01", "42703")  # PostgreSQL: tabela e coluna que não existem


class BindingError(Exception):
    """Não deu para ligar o número: a mensagem (em português) explica por quê."""


def database_behind(error: Exception) -> bool:
    """O erro do banco é de tabela ou coluna que ainda não existe (faltou rodar o alembic)? Outros erros (banco
    travado, sem conexão) não entram: esses o script deixa subir como são."""
    if not isinstance(error, (OperationalError, ProgrammingError)):
        return False
    original = error.orig
    code = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    if code in _MISSING_SQLSTATES:
        return True
    message = str(original).lower()
    return "no such table" in message or "no such column" in message


def for_phone_number_id(db: Session, phone_number_id: str) -> WhatsAppAccount | None:
    value = (phone_number_id or "").strip()
    if not value:
        return None
    return db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.phone_number_id == value))


def for_workspace(db: Session, workspace_id: int) -> WhatsAppAccount | None:
    return db.scalar(select(WhatsAppAccount).where(WhatsAppAccount.workspace_id == workspace_id))


def _moved_marker(account: WhatsAppAccount) -> str:
    """O id que fica na linha antiga quando o número muda de empresa. A linha não muda de dono (as conversas da empresa
    antiga continuam presas a ela e saem com a conta dela) e nunca mais casa com um número da Meta (não é só dígitos)."""
    return f"moved-{account.id}-{account.phone_number_id}"[:40]


def bind_test_number(
    db: Session, workspace_id: int, phone_number_id: str, *, waba_id: str | None = None, move: bool = False
) -> WhatsAppAccount:
    """Liga o número de teste à empresa (modo teste, credencial do .env, ativo). Se a empresa já tinha um número, a
    mesma linha passa a ser deste. Se o número está em outra empresa, só com `move=True`: a linha da outra empresa fica
    desligada, com o histórico dela."""
    number = (phone_number_id or "").strip()
    if not _ID.fullmatch(number):
        raise BindingError("O id do número do WhatsApp (phone_number_id) precisa ter só números, como no painel da Meta.")
    waba = (waba_id or "").strip() or None
    if waba is not None and not _ID.fullmatch(waba):
        raise BindingError("O id da conta do WhatsApp Business (WABA) precisa ter só números.")
    if db.get(Workspace, workspace_id) is None:
        raise BindingError(f"Não achei a empresa {workspace_id}. Veja os ids com --list.")

    holder = for_phone_number_id(db, number)
    if holder is not None and holder.workspace_id != workspace_id:
        if not move:
            raise BindingError(
                f"Esse número já está ligado à empresa {holder.workspace_id}. Para passar para a empresa "
                f"{workspace_id}, rode de novo com --move."
            )
        holder.phone_number_id = _moved_marker(holder)
        holder.status = "disabled"
        holder.updated_at = now_utc()
        db.flush()

    account = for_workspace(db, workspace_id)
    if account is None:
        account = WhatsAppAccount(workspace_id=workspace_id, phone_number_id=number)
        db.add(account)
    elif account.phone_number_id != number:
        account.phone_number_id = number
        account.display_phone_last4 = None  # outro número: os dígitos aparecem de novo no primeiro aviso da Meta
    if waba is not None:
        account.waba_id = waba
    account.mode = "test"
    account.credential_source = "env"
    account.status = "active"
    account.updated_at = now_utc()
    db.flush()
    return account


def unbind(db: Session, workspace_id: int) -> bool:
    """Desliga o número da empresa (o histórico fica). Devolve False quando a empresa não tinha número."""
    account = for_workspace(db, workspace_id)
    if account is None:
        return False
    account.status = "disabled"
    account.updated_at = now_utc()
    db.flush()
    return True


def customer_label(phone: str) -> str:
    """Como o cliente aparece para o dono e para a IA do dono: "cliente final 1234" (os 4 últimos dígitos). É o único
    jeito de nomear o cliente no texto da conversa do dono, nos recibos, no describe() dos cartões e nos avisos: nunca
    o nome do perfil, nunca o que ele escreveu. Com menos de 8 dígitos não dá para saber o que é: "cliente final"."""
    digits = _DIGITS.findall(str(phone or ""))
    return f"cliente final {''.join(digits[-4:])}" if len(digits) >= 8 else "cliente final"
