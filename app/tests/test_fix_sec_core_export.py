"""Baixar meus dados (rodada de segurança, A10): os avisos da Mira e o resumo deles escrito pela IA também saem no
arquivo, só os da própria empresa."""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select, update

from app.models.account import Account
from app.models.agent_notice import AgentNotice
from app.tests.business_support import signup
from app.utils.datetime_utils import now_utc

EMAIL = "luiz@example.com"


def add_notice(session_factory, email: str, key: str, title: str, **dates) -> None:
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id).where(Account.email == email))
        db.add(
            AgentNotice(
                workspace_id=workspace_id,
                kind="usage",
                severity="warning",
                title=title,
                body=f"Corpo de {title}",
                dedupe_key=key,
                **dates,
            )
        )
        db.commit()


def test_export_has_every_notice_and_the_brief_of_the_own_company(client: TestClient, session_factory) -> None:
    signup(client, email="b@example.com", company="Outra")
    add_notice(session_factory, "b@example.com", "b:aviso", "Aviso da outra empresa")
    client.post("/api/auth/logout")
    signup(client)
    moment = now_utc()
    add_notice(session_factory, EMAIL, "aberto", "Aviso aberto")
    add_notice(session_factory, EMAIL, "dispensado", "Aviso dispensado", dismissed_at=moment)
    add_notice(session_factory, EMAIL, "resolvido", "Aviso resolvido", resolved_at=moment + timedelta(minutes=1))
    with session_factory() as db:
        db.execute(
            update(Account)
            .where(Account.email == EMAIL)
            .values(watch_brief="Separei 1 aviso para você: o uso do mês.", watch_brief_at=moment)
        )
        db.commit()

    data = client.get("/api/account/export").json()

    by_title = {n["title"]: n for n in data["notices"]}
    assert {"Aviso aberto", "Aviso dispensado", "Aviso resolvido"} <= set(by_title)
    assert "Aviso da outra empresa" not in by_title and "Outra" not in str(data["notices"])
    assert set(by_title["Aviso aberto"]) == {"kind", "severity", "title", "body", "createdAt", "dismissedAt", "resolvedAt"}
    assert by_title["Aviso aberto"]["body"] == "Corpo de Aviso aberto"
    assert (by_title["Aviso aberto"]["dismissedAt"], by_title["Aviso aberto"]["resolvedAt"]) == (None, None)
    assert by_title["Aviso dispensado"]["dismissedAt"] == moment.isoformat()
    assert by_title["Aviso resolvido"]["resolvedAt"] == (moment + timedelta(minutes=1)).isoformat()
    assert data["watchBrief"] == {"text": "Separei 1 aviso para você: o uso do mês.", "writtenAt": moment.isoformat()}


def test_without_a_brief_the_export_says_null(client: TestClient) -> None:
    signup(client)
    data = client.get("/api/account/export").json()
    assert data["watchBrief"] is None
    assert isinstance(data["notices"], list)
