"""Ligar o número de teste a uma empresa (app/services/whatsapp/accounts.py e scripts/whatsapp_bind_test_number.py): um
número numa empresa só, trocar só com --move, desligar sem perder o histórico, o rótulo do cliente e o script, que nunca
mostra token, segredo nem token de verificação."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.database import Base, build_engine
from app.models.customer_conversation import CustomerConversation
from app.models.whatsapp_account import WhatsAppAccount
from app.services.whatsapp import accounts
from app.tests.whatsapp_support import make_company

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PROJECT_ROOT / "scripts" / "whatsapp_bind_test_number.py"
NUMBER = "1000000000000001"
OTHER = "2000000000000002"


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


def test_bind_creates_an_active_test_account_from_env(db) -> None:
    company = make_company(db, name="Pizzaria Aurora")
    account = accounts.bind_test_number(db, company.workspace_id, f" {NUMBER} ", waba_id="555")
    db.commit()
    assert (account.workspace_id, account.phone_number_id, account.waba_id) == (company.workspace_id, NUMBER, "555")
    assert (account.mode, account.credential_source, account.status) == ("test", "env", "active")
    assert accounts.for_phone_number_id(db, NUMBER).id == account.id
    assert accounts.for_workspace(db, company.workspace_id).id == account.id
    assert accounts.for_phone_number_id(db, "") is None
    assert accounts.for_phone_number_id(db, OTHER) is None


def test_bind_is_idempotent_and_reactivates(db) -> None:
    company = make_company(db, name="Pizzaria Aurora")
    first = accounts.bind_test_number(db, company.workspace_id, NUMBER)
    assert accounts.unbind(db, company.workspace_id) is True
    again = accounts.bind_test_number(db, company.workspace_id, NUMBER)
    db.commit()
    assert again.id == first.id and again.status == "active"
    assert db.scalar(select(WhatsAppAccount.id).where(WhatsAppAccount.workspace_id == company.workspace_id)) == first.id


def test_a_number_bound_elsewhere_needs_move(db) -> None:
    a = make_company(db, name="Pizzaria Aurora")
    b = make_company(db, name="Salão Bela")
    accounts.bind_test_number(db, a.workspace_id, NUMBER)
    db.commit()
    with pytest.raises(accounts.BindingError, match="já está ligado à empresa .* --move"):
        accounts.bind_test_number(db, b.workspace_id, NUMBER)
    db.rollback()
    assert accounts.for_phone_number_id(db, NUMBER).workspace_id == a.workspace_id


def test_move_takes_the_number_and_leaves_the_old_company_history_alone(db) -> None:
    a = make_company(db, name="Pizzaria Aurora")
    b = make_company(db, name="Salão Bela")
    old = accounts.bind_test_number(db, a.workspace_id, NUMBER)
    db.flush()
    conversation = CustomerConversation(
        workspace_id=a.workspace_id, whatsapp_account_id=old.id, customer_phone="5511987654321"
    )
    db.add(conversation)
    db.commit()

    moved = accounts.bind_test_number(db, b.workspace_id, NUMBER, move=True)
    db.commit()
    assert moved.workspace_id == b.workspace_id and moved.id != old.id
    assert accounts.for_phone_number_id(db, NUMBER).workspace_id == b.workspace_id
    db.refresh(old)
    # A linha antiga continua da empresa A (com a conversa dela), desligada e sem casar com nenhum número da Meta.
    assert (old.workspace_id, old.status) == (a.workspace_id, "disabled")
    assert old.phone_number_id != NUMBER and not old.phone_number_id.isdigit()
    assert db.get(CustomerConversation, conversation.id).whatsapp_account_id == old.id

    back = accounts.bind_test_number(db, a.workspace_id, NUMBER, move=True)  # e volta, com o mesmo histórico
    db.commit()
    assert back.id == old.id and back.status == "active" and back.phone_number_id == NUMBER


def test_binding_a_new_number_reuses_the_company_row(db) -> None:
    company = make_company(db, name="Pizzaria Aurora")
    first = accounts.bind_test_number(db, company.workspace_id, NUMBER)
    first.display_phone_last4 = "1234"
    second = accounts.bind_test_number(db, company.workspace_id, OTHER)
    db.commit()
    assert second.id == first.id and second.phone_number_id == OTHER and second.display_phone_last4 is None


@pytest.mark.parametrize("bad", ["", "   ", "abc", "123-456", "1" * 41])
def test_bind_refuses_ids_that_are_not_digits(db, bad) -> None:
    company = make_company(db, name="Pizzaria Aurora")
    with pytest.raises(accounts.BindingError, match="só números"):
        accounts.bind_test_number(db, company.workspace_id, bad)


def test_bind_refuses_an_unknown_company(db) -> None:
    with pytest.raises(accounts.BindingError, match="Não achei a empresa 999"):
        accounts.bind_test_number(db, 999, NUMBER)


def test_unbind_without_a_number_is_false(db) -> None:
    company = make_company(db, name="Pizzaria Aurora")
    assert accounts.unbind(db, company.workspace_id) is False


@pytest.mark.parametrize(
    ("phone", "label"),
    [
        ("5511987654321", "cliente final 4321"),
        ("+55 (11) 98765-0007", "cliente final 0007"),
        ("1234", "cliente final"),
        ("", "cliente final"),
    ],
)
def test_customer_label(phone, label) -> None:
    assert accounts.customer_label(phone) == label


# ---------- o script ----------

TOKEN = "EAAG-sentinela-do-token-0001"
APP_SECRET = "sentinela-do-segredo-0002"
VERIFY = "sentinela-da-verificacao-0003"


@pytest.fixture()
def script_db(tmp_path):
    path = tmp_path / "script.db"
    engine = build_engine(f"sqlite:///{path.as_posix()}")
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import Session

    with Session(engine) as session:
        pro = make_company(session, name="Pizzaria Aurora", plan="pro")
        free = make_company(session, name="Salão Bela", plan="free")
        ids = (pro.workspace_id, free.workspace_id)
    engine.dispose()
    return path, ids


def _run_script(path: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "MIRA_ENV_FILE": "",
        "DATABASE_URL": f"sqlite:///{path.as_posix()}",
        "WHATSAPP_ACCESS_TOKEN": TOKEN,
        "WHATSAPP_APP_SECRET": APP_SECRET,
        "WHATSAPP_VERIFY_TOKEN": VERIFY,
        "WHATSAPP_PHONE_NUMBER_ID": NUMBER,
        "ANTHROPIC_API_KEY": "",
        "DEEPGRAM_API_KEY": "",
        "PYTHONIOENCODING": "utf-8",
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT), *arguments],
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )


def _no_secrets(result: subprocess.CompletedProcess[str]) -> None:
    combined = result.stdout + result.stderr
    for secret in (TOKEN, APP_SECRET, VERIFY, NUMBER):
        assert secret not in combined, secret


def _bound(path: Path) -> list[tuple[int, str, str]]:
    engine = build_engine(f"sqlite:///{path.as_posix()}")
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                select(WhatsAppAccount.workspace_id, WhatsAppAccount.phone_number_id, WhatsAppAccount.status).order_by(
                    WhatsAppAccount.id
                )
            ).all()
    finally:
        engine.dispose()
    return [tuple(row) for row in rows]


def test_script_binds_lists_moves_and_unbinds_without_printing_secrets(script_db) -> None:
    path, (pro, free) = script_db

    dry = _run_script(path, "--workspace-id", str(pro), "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert "simulação" in dry.stdout and _bound(path) == []
    _no_secrets(dry)

    bound = _run_script(path, "--workspace-id", str(pro))  # o número vem do WHATSAPP_PHONE_NUMBER_ID
    assert bound.returncode == 0, bound.stderr
    assert "Pizzaria Aurora" in bound.stdout and "plano pro" in bound.stdout and "***0001" in bound.stdout
    assert "WHATSAPP_ACCESS_TOKEN: configurado" in bound.stdout
    assert _bound(path) == [(pro, NUMBER, "active")]
    _no_secrets(bound)

    listed = _run_script(path, "--list")
    assert listed.returncode == 0 and "Salão Bela" in listed.stdout and "***0001" in listed.stdout
    _no_secrets(listed)

    refused = _run_script(path, "--workspace-id", str(free))
    assert refused.returncode != 0
    assert "já está ligado" in refused.stderr and "--move" in refused.stderr
    _no_secrets(refused)

    moved = _run_script(path, "--workspace-id", str(free), "--move")
    assert moved.returncode == 0, moved.stderr
    assert "customer_replies = 0" in moved.stdout  # o plano grátis não ganha rascunhos
    assert [row[0] for row in _bound(path) if row[2] == "active"] == [free]
    _no_secrets(moved)

    off = _run_script(path, "--workspace-id", str(free), "--unbind")
    assert off.returncode == 0 and "Desligado" in off.stdout
    assert all(row[2] == "disabled" for row in _bound(path))
    _no_secrets(off)


def test_script_fails_for_an_unknown_company(script_db) -> None:
    path, _ = script_db
    result = _run_script(path, "--workspace-id", "999")
    assert result.returncode != 0 and "Não achei a empresa 999" in result.stderr
    _no_secrets(result)
