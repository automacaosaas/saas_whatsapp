"""Baixar os dados e apagar a conta com as tabelas da Fase 1 (F1.0): tudo da empresa sai, inclusive os arquivos das
notas; os registros de acesso ficam (Marco Civil, art. 15)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.account import WORKSPACE_TABLES, remove_stored_files
from app.core.config import settings
from app.models.access_log import AccessLog
from app.models.account import Account
from app.models.ai_usage import AIUsage, UsageCounter
from app.models.business_brain import AgentThread, BrainFact, BrainGap, BrainSnapshot
from app.models.document import Document
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.services.business import actions, brain, quota, reminders
from app.tests.business_support import signup
from app.tests.mira_phase1_support import sp

PASSWORD = "senha-segura"  # a de business_support.signup
PHASE1_TABLES = (BrainSnapshot, BrainGap, MiraAction, OwnerReminder, AIUsage, UsageCounter, MiraSignal, Document)


@pytest.fixture()
def files_root(tmp_path, monkeypatch):
    root = tmp_path / "files"
    monkeypatch.setattr(settings, "files_dir", str(root))
    return root


def fill_phase1(session_factory, email: str, files_root) -> int:
    """Pelo menos uma linha em cada tabela nova da empresa (e um arquivo de nota no disco)."""
    with session_factory() as db:
        account = db.scalar(select(Account).where(Account.email == email))
        wid = account.workspace_id
        old = brain.learn(db, wid, layer="identity", text="Sábado: 9h às 12h", key="hours.sat", source_type="site", actor="agent").fact
        brain.correct(db, wid, old.id, text="Sábado: 9h às 13h")
        brain.learn(db, wid, layer="identity", text="Atende delivery", source_type="inference", actor="agent")
        brain.note_gap(db, wid, key="hours.sun", question="Vocês abrem no domingo?", reason="playbook")
        thread = AgentThread(id=f"thread-{wid}", workspace_id=wid, title="Oi")
        db.add(thread)
        db.flush()
        brain.freeze_for_thread(db, thread)
        action = actions.register(
            db, wid, thread_id=thread.id, message_id=None, type="create_reminder", payload={"title": "Pagar o João"},
            level="N3", idempotency_key=f"k-{wid}",
        ).action
        reminders.create(
            db, wid, title="Pagar o João", due_at=sp(2030, 1, 10), source_action_id=action.id, now=sp(2026, 11, 8)
        )
        quota.consume(db, wid, "owner_requests", plan="studio")
        db.add(AIUsage(workspace_id=wid, task="owner_chat", tier="deep", model_requested="claude-opus-5-5", outcome="ok"))
        actions.record_signal(db, wid, kind="action_dismissed", reason="not_now", value="create_reminder")
        folder = files_root / str(wid) / "documents"
        folder.mkdir(parents=True)
        (folder / "nota.xml").write_text("<nfeProc/>", encoding="utf-8")
        db.add(
            Document(
                id=f"doc-{wid}", workspace_id=wid, kind="nfe", access_key="3" * 44, issuer_name="Distribuidora Boa",
                total_cents=125000, issued_on=date(2026, 11, 3), file_path=f"{wid}/documents/nota.xml",
                file_name="nota.xml", content_type="application/xml", size_bytes=10, status="review",
                fields={"installments": [{"due": "2026-12-10", "amountCents": 62500}]}, uncertain=["category"],
            )
        )
        db.add(AccessLog(account_id=account.id, event="login", ip="203.0.113.7", user_agent="Navegador de teste"))
        db.commit()
        return wid


def counts(session_factory, wid: int) -> dict[str, int]:
    with session_factory() as db:
        return {
            model.__tablename__: db.scalar(select(func.count()).select_from(model).where(model.workspace_id == wid))
            for model in WORKSPACE_TABLES
        }


def test_workspace_tables_cover_every_new_table() -> None:
    assert set(PHASE1_TABLES) <= set(WORKSPACE_TABLES)
    assert AccessLog not in WORKSPACE_TABLES
    order = list(WORKSPACE_TABLES)
    # Quem aponta para outra vem antes dela: lembrete → ação → conversa → foto.
    assert order.index(OwnerReminder) < order.index(MiraAction) < order.index(AgentThread) < order.index(BrainSnapshot)


def test_export_has_the_new_tables_of_the_own_company_only(client: TestClient, session_factory, files_root) -> None:
    signup(client, email="b@example.com", company="Outra")
    fill_phase1(session_factory, "b@example.com", files_root)
    client.post("/api/auth/logout")
    signup(client)
    client.post("/api/account/plan", json={"plan": "studio"})
    wid = fill_phase1(session_factory, "luiz@example.com", files_root)

    data = client.get("/api/account/export").json()

    statuses = {(f["text"], f["status"]) for f in data["brain"]}
    assert {("Sábado: 9h às 12h", "superseded"), ("Sábado: 9h às 13h", "confirmed"), ("Atende delivery", "proposed")} <= statuses
    assert [g["key"] for g in data["brainGaps"]] == ["hours.sun"]
    assert len(data["brainSnapshots"]) == 1 and set(data["brainSnapshots"][0]) == {"audience", "hash", "createdAt"}
    assert [a["type"] for a in data["actions"]] == ["create_reminder"]
    assert [r["title"] for r in data["reminders"]] == ["Pagar o João"]
    [document] = data["documents"]
    assert (document["issuerName"], document["totalCents"], document["issuedOn"]) == ("Distribuidora Boa", 125000, "2026-11-03")
    assert "filePath" not in document and "file_path" not in document  # o caminho no disco não sai
    assert [(u["metric"], u["used"]) for u in data["usage"]] == [("owner_requests", 1)]
    assert [(u["task"], u["outcome"]) for u in data["aiUsage"]] == [("owner_chat", "ok")]
    assert [(s["kind"], s["reason"]) for s in data["signals"]] == [("action_dismissed", "not_now")]
    # Só os desta conta: a outra empresa tem uma linha igual. O cadastro também deixa a dele (F1.8).
    logins = [(a["event"], a["ip"]) for a in data["accessLogs"] if a["ip"] == "203.0.113.7"]
    assert logins == [("login", "203.0.113.7")]
    assert all(m.get("via") == "text" for t in data["threads"] for m in t["messages"])
    assert "Outra" not in str(data) and f"doc-{wid}" == document["id"]


def test_delete_account_erases_the_new_tables_and_the_stored_files(client: TestClient, session_factory, files_root) -> None:
    signup(client)
    wid = fill_phase1(session_factory, "luiz@example.com", files_root)
    assert all(counts(session_factory, wid)[model.__tablename__] >= 1 for model in PHASE1_TABLES)
    stored = files_root / str(wid) / "documents" / "nota.xml"
    assert stored.is_file()
    outside = files_root.parent / "nao-e-da-mira.txt"
    outside.write_text("fica", encoding="utf-8")
    with session_factory() as db:
        logs_before = db.scalar(select(func.count()).select_from(AccessLog))

    assert client.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 204

    assert all(value == 0 for value in counts(session_factory, wid).values())
    assert not stored.exists() and not (files_root / str(wid)).exists()  # a pasta vazia também saiu
    assert outside.read_text(encoding="utf-8") == "fica"
    with session_factory() as db:
        # O registro de acesso fica (e ganha a linha da exclusão, F1.8).
        assert db.scalar(select(func.count()).select_from(AccessLog)) >= logs_before + 1
        assert db.scalar(select(func.count()).select_from(BrainFact).where(BrainFact.workspace_id == wid)) == 0

    signup(client, email="b@example.com", company="Empresa B")
    layers = client.get("/api/brain").json()["layers"]
    assert [fact for layer in layers for fact in layer["facts"]] == ["Nome: Empresa B"]


def test_remove_stored_files_never_leaves_files_dir(files_root, tmp_path) -> None:
    (files_root / "7").mkdir(parents=True)
    inside = files_root / "7" / "a.pdf"
    inside.write_bytes(b"%PDF")
    outside = tmp_path / "segredo.txt"
    outside.write_text("fica", encoding="utf-8")

    removed = remove_stored_files(["7/a.pdf", "../segredo.txt", str(outside), "", "7/nao-existe.pdf"])

    assert removed == 1 and not inside.exists() and outside.exists()
    assert files_root.exists()  # a raiz nunca sai
