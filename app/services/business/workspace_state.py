"""Leitura e escrita do estado da empresa: cérebro, conectores e automações."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.business_brain import AgentAutomation, BrainFact, Connection
from app.services.business.catalog import CHANNEL_TO_CONNECTOR, CONNECT_FACTS, CONNECTORS, CONNECTORS_BY_ID, LAYERS

MAX_FACT_LENGTH = 500


class PlanRequired(Exception):
    pass


class ConnectorUnavailable(Exception):
    pass


def add_facts(db: Session, workspace_id: int, layer: str, texts: list[str], source: str) -> int:
    existing = set(
        db.scalars(select(BrainFact.text).where(BrainFact.workspace_id == workspace_id, BrainFact.layer == layer))
    )
    added = 0
    for raw in texts:
        text = " ".join(str(raw).split())[:MAX_FACT_LENGTH]
        if not text or text in existing:
            continue
        db.add(BrainFact(workspace_id=workspace_id, layer=layer, text=text, source=source))
        existing.add(text)
        added += 1
    return added


def brain_layers(db: Session, workspace_id: int) -> list[dict]:
    facts = db.scalars(
        select(BrainFact).where(BrainFact.workspace_id == workspace_id).order_by(BrainFact.id)
    ).all()
    by_layer: dict[str, list[str]] = {layer["id"]: [] for layer in LAYERS}
    for fact in facts:
        by_layer.setdefault(fact.layer, []).append(fact.text)
    return [{**layer, "facts": by_layer[layer["id"]]} for layer in LAYERS]


def _connection_rows(db: Session, workspace_id: int) -> dict[str, Connection]:
    rows = db.scalars(select(Connection).where(Connection.workspace_id == workspace_id)).all()
    return {row.connector: row for row in rows}


def connections(db: Session, workspace_id: int) -> list[dict]:
    rows = _connection_rows(db, workspace_id)
    result = []
    for info in CONNECTORS:
        row = rows.get(info.id)
        result.append(
            {
                "id": info.id,
                "name": info.name,
                "description": info.description,
                "feeds": info.feeds,
                "proOnly": info.pro_only,
                "comingSoon": info.coming_soon,
                "connected": bool(row and row.connected),
                "permission": row.permission if row else info.default_permission,
            }
        )
    return result


def connected_ids(db: Session, workspace_id: int) -> set[str]:
    return {cid for cid, row in _connection_rows(db, workspace_id).items() if row.connected}


def set_connection(db: Session, account: Account, connector: str, connected: bool, permission: str) -> None:
    info = CONNECTORS_BY_ID.get(connector)
    if info is None or info.coming_soon:
        raise ConnectorUnavailable(connector)
    if connected and info.pro_only and account.plan != "pro":
        raise PlanRequired(connector)

    rows = _connection_rows(db, account.workspace_id)
    row = rows.get(connector)
    was_connected = bool(row and row.connected)
    if row is None:
        row = Connection(workspace_id=account.workspace_id, connector=connector, permission=permission, connected=connected)
        db.add(row)
    else:
        row.permission = permission
        row.connected = connected

    if connected and not was_connected and connector in CONNECT_FACTS:
        layer, text = CONNECT_FACTS[connector]
        add_facts(db, account.workspace_id, layer, [text], source=f"connector:{connector}")


def automations(db: Session, workspace_id: int) -> list[dict]:
    rows = db.scalars(
        select(AgentAutomation).where(AgentAutomation.workspace_id == workspace_id).order_by(AgentAutomation.id.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "title": r.title,
            "description": r.description,
            "schedule": r.schedule,
            "channel": r.channel,
            "active": r.active,
        }
        for r in rows
    ]


def required_connector_for_channel(channel: str | None) -> str | None:
    if not channel:
        return None
    return CHANNEL_TO_CONNECTOR.get(channel.strip().lower())
