"""Leitura e escrita do estado da empresa: cérebro, conectores e automações."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.business_brain import (
    CURRENT_FACT_STATUSES,
    AgentAutomation,
    AgentMessage,
    AgentThread,
    BrainFact,
    BrainGap,
    Connection,
)
from app.models.workspace import Workspace
from app.services.business import brain, company, plans, playbooks
from app.services.business.activity import log_activity
from app.services.business.catalog import (
    CHANNEL_TO_CONNECTOR,
    CONNECT_FACTS,
    CONNECTORS,
    CONNECTORS_BY_ID,
    LAYERS,
    PERMISSION_LABELS,
)
from app.utils.datetime_utils import now_utc

MAX_FACT_LENGTH = 500
# Camadas que podem aparecer para clientes e no Instagram; Clientes e Rotinas ficam só entre a Mira e o dono. Dentro
# delas, um fato "internal" também fica de fora (brain_lines).
PUBLIC_LAYERS = ("identity", "channels", "finance")
# Onde o dono ensina, corrige e apaga na tela Cérebro. Rotinas fica de fora: ela espelha as rotinas aprovadas no chat
# e muda na tela Rotinas (apagar daqui não tiraria a rotina, só a lembrança dela).
TEACHABLE_LAYERS = ("identity", "channels", "customers", "finance")
# O cérebro inteiro vai no contexto da IA em toda conversa: sem um teto, cada informação a mais encarece todas.
# Ensinar para quando a camada chega a este tanto de informações, venham de onde vierem (site, conexões, o dono).
MAX_TAUGHT_PER_LAYER = brain.MAX_FACTS_PER_LAYER
# Origem de um fato que o dono me contou na tela Cérebro, e de um que ele corrigiu.
OWNER_SOURCE = "owner"
OWNER_EDIT_SOURCE = brain.OWNER_EDIT_SOURCE
_LAYER_TITLES = {layer["id"]: layer["title"] for layer in LAYERS}

# Os mesmos erros do cérebro (brain.py): quem chama por aqui ou por lá pega a mesma coisa.
FactNotFound = brain.FactNotFound
DuplicateFact = brain.DuplicateFact
LayerFull = brain.LayerFull
FactLocked = brain.FactLocked
InvalidFactState = brain.InvalidFactState


class ConnectorUnavailable(Exception):
    pass


class UnknownPlace(ValueError):
    """O dono respondeu a um lugar do cérebro que a Mira não perguntou (nem o roteiro do ramo, nem uma lacuna)."""


class AccountGone(Exception):
    """A conta foi apagada enquanto um pedido longo (a IA lendo o site, escrevendo um carrossel...) ainda rodava."""


def lock_account(db: Session, account_id: int) -> None:
    """Primeira escrita da transação que grava o resultado de uma chamada longa: segura a conta até o commit (no
    SQLite, o banco inteiro), e quem apaga a conta espera. Se ela já foi apagada, desfaz tudo e levanta AccountGone:
    nada fica órfão, nem passa para a empresa que se cadastrar depois."""
    with db.no_autoflush:
        result = db.execute(
            update(Account)
            .where(Account.id == account_id)
            .values(updated_at=now_utc())
            .execution_options(synchronize_session=False)
        )
    if result.rowcount != 1:
        db.rollback()
        raise AccountGone(account_id)


def clean_fact(raw: str) -> str:
    """Um fato é uma linha só, sem espaços sobrando e no tamanho da coluna."""
    return " ".join(str(raw).split())[:MAX_FACT_LENGTH]


def add_facts(db: Session, workspace_id: int, layer: str, texts: list[str], source: str) -> int:
    existing = set(
        db.scalars(
            select(BrainFact.text).where(
                BrainFact.workspace_id == workspace_id,
                BrainFact.layer == layer,
                BrainFact.status.in_(CURRENT_FACT_STATUSES),
            )
        )
    )
    added = 0
    for raw in texts:
        text = clean_fact(raw)
        if not text or text in existing:
            continue
        db.add(BrainFact(workspace_id=workspace_id, layer=layer, text=text, source=source))
        existing.add(text)
        added += 1
    return added


def fact_out(fact: BrainFact) -> dict:
    """Um fato para a tela Cérebro. `key` é o lugar dele no cérebro (ou null); `sourceRef` diz de onde exatamente veio
    ("thread:<id>/message:<id>" quando o dono contou no chat, o link do site...); `visibility` "internal" nunca vai para
    clientes."""
    return {
        "id": str(fact.id),
        "text": fact.text,
        "source": fact.source,
        "createdAt": fact.created_at.isoformat(),
        "key": fact.key,
        "sourceRef": fact.source_ref,
        "visibility": fact.visibility,
        "status": fact.status,
    }


def _first_versions(db: Session, workspace_id: int) -> dict[int, int]:
    """Para cada fato que substituiu outros, o id da primeira versão: corrigir não tira a informação do lugar dela na
    tela (o fato corrigido ganha um id novo)."""
    rows = db.execute(
        select(BrainFact.id, BrainFact.superseded_by_id).where(
            BrainFact.workspace_id == workspace_id, BrainFact.superseded_by_id.is_not(None)
        )
    ).all()
    older: dict[int, list[int]] = {}
    for old_id, new_id in rows:
        older.setdefault(new_id, []).append(old_id)
    first: dict[int, int] = {}
    for newest in older:
        seen, frontier = {newest}, [newest]
        while frontier:
            frontier = [old for fact_id in frontier for old in older.get(fact_id, []) if old not in seen]
            seen.update(frontier)
        first[newest] = min(seen)
    return first


def brain_layers(db: Session, workspace_id: int) -> list[dict]:
    """Cada camada traz `facts` (só os textos, como sempre: é o que vai para a IA), `items` (os mesmos fatos, na
    mesma ordem, com id, origem, data e lugar, para o dono ver de onde veio cada um e corrigir ou apagar) e `proposals`
    (o que ainda espera o ok do dono: uma dedução, um dado de nota fiscal, um valor em conflito). O histórico
    (substituídos, recusados) fica de fora."""
    facts = db.scalars(
        select(BrainFact)
        .where(BrainFact.workspace_id == workspace_id, BrainFact.status.in_(CURRENT_FACT_STATUSES))
        .order_by(BrainFact.id)
    ).all()
    first = _first_versions(db, workspace_id)
    ordered = sorted(facts, key=lambda fact: (first.get(fact.id, fact.id), fact.id))
    confirmed: dict[str, list[BrainFact]] = {layer["id"]: [] for layer in LAYERS}
    proposed: dict[str, list[BrainFact]] = {layer["id"]: [] for layer in LAYERS}
    for fact in ordered:
        (confirmed if fact.status == "confirmed" else proposed).setdefault(fact.layer, []).append(fact)
    return [
        {
            **layer,
            "facts": [fact.text for fact in confirmed[layer["id"]]],
            "items": [fact_out(fact) for fact in confirmed[layer["id"]]],
            "proposals": [fact_out(fact) for fact in proposed[layer["id"]]],
        }
        for layer in LAYERS
    ]


def get_fact(db: Session, workspace_id: int, fact_id: int) -> BrainFact:
    return brain.get_current_fact(db, workspace_id, fact_id)


def _same_text(db: Session, workspace_id: int, layer: str, text: str) -> BrainFact | None:
    """O fato vigente da camada com esse texto, sem diferença de maiúsculas ("aceita pix" e "Aceita Pix")."""
    wanted = text.casefold()
    rows = db.scalars(
        select(BrainFact).where(
            BrainFact.workspace_id == workspace_id,
            BrainFact.layer == layer,
            BrainFact.status.in_(CURRENT_FACT_STATUSES),
        )
    )
    return next((row for row in rows if row.text.casefold() == wanted), None)


def askable_key(db: Session, workspace_id: int, key: str, layer: str) -> str:
    """A chave de um lugar que a Mira perguntou (o roteiro do ramo da empresa ou uma lacuna anotada), já normalizada.
    A resposta precisa ir para a camada desse lugar. Levanta UnknownPlace."""
    try:
        normalized = brain.normalize_key(key)
    except ValueError as exc:
        raise UnknownPlace(key) from exc
    if normalized is None:
        raise UnknownPlace(key)
    workspace = db.get(Workspace, workspace_id)
    place = playbooks.for_segment(company.segment_of(workspace)).place(normalized) if workspace else None
    if place is not None:
        expected = place.layer
    elif db.scalar(select(BrainGap.id).where(BrainGap.workspace_id == workspace_id, BrainGap.key == normalized)):
        expected = brain.layer_for_key(normalized)
    else:
        raise UnknownPlace(key)
    if layer != expected:
        raise UnknownPlace(f"{key} fica em {expected}")
    return normalized


def teach_fact(db: Session, workspace_id: int, layer: str, text: str, key: str | None = None) -> BrainFact:
    """O dono me ensina uma informação na tela Cérebro (fonte "owner": vale na hora, pela regra de autoridade). Com
    `key`, é a resposta a um lugar que eu perguntei ("Ainda não sei seus horários"): ela ocupa esse lugar e a lacuna
    fica respondida. Quem chama faz o commit.

    Levanta FactLocked (Rotinas), DuplicateFact (eu já sei disso), LayerFull e UnknownPlace."""
    if layer not in TEACHABLE_LAYERS:
        raise FactLocked(layer)
    text = clean_fact(text)
    if key is not None:
        key = askable_key(db, workspace_id, key, layer)
    known = _same_text(db, workspace_id, layer, text)
    # Já valendo, e sem um lugar novo para ganhar: é repetição.
    if known is not None and known.status == "confirmed" and (key is None or known.key is not None):
        raise DuplicateFact(layer)
    result = brain.learn(db, workspace_id, layer=layer, text=text, key=key, source_type="owner", actor="owner")
    if result.fact is None or result.outcome == "conflict":  # o dono é a fonte mais forte: não acontece
        raise DuplicateFact(layer)
    return result.fact


def correct_fact(db: Session, workspace_id: int, fact_id: int, text: str) -> BrainFact | None:
    """O dono corrige uma informação: a antiga é encerrada (fica no histórico) e a nova vale, com outro id. Devolve o
    fato novo, ou None quando o texto já era esse (nada muda nem vai para o histórico). Quem chama faz o commit."""
    result = brain.correct(db, workspace_id, fact_id, text=clean_fact(text), actor="owner")
    return None if result.outcome == "unchanged" else result.fact


def forget_fact(db: Session, workspace_id: int, fact_id: int) -> None:
    """O dono apaga uma informação (e as versões antigas dela, e as fotos do cérebro com o texto). O texto sai também
    dos recibos das anotações da Mira e das notas guardadas nas conversas, como quando ela apaga pelo chat. Quem chama
    faz o commit."""
    from app.services.business import actions  # aqui: actions usa este módulo

    fact = brain.get_current_fact(db, workspace_id, fact_id)
    chain, frontier = [fact.id], [fact.id]
    while frontier:  # as versões antigas dela (quem ela substituiu, e quem esses substituíram...)
        frontier = list(db.scalars(select(BrainFact.id).where(BrainFact.superseded_by_id.in_(frontier))))
        chain.extend(frontier)
    texts = list(db.scalars(select(BrainFact.text).where(BrainFact.id.in_(chain))))
    brain.forget(db, workspace_id, fact_id, actor="owner")
    actions.forget_everywhere(db, workspace_id, texts)


def confirm_fact(db: Session, workspace_id: int, fact_id: int) -> BrainFact:
    """O dono confirma uma informação proposta ("Está certo"). Quem chama faz o commit."""
    fact = brain.get_current_fact(db, workspace_id, fact_id)
    if fact.layer not in TEACHABLE_LAYERS:
        raise FactLocked(fact.layer)
    if fact.status != "proposed":
        raise InvalidFactState(fact.status)
    return brain.confirm(db, workspace_id, fact_id, actor="owner").fact or fact


def reject_fact(db: Session, workspace_id: int, fact_id: int) -> None:
    """O dono recusa uma informação proposta ("Não está certo"): ela sai da tela e fica só no histórico."""
    fact = brain.get_current_fact(db, workspace_id, fact_id)
    if fact.layer not in TEACHABLE_LAYERS:
        raise FactLocked(fact.layer)
    brain.reject(db, workspace_id, fact_id, actor="owner")


def brain_lines(layers: list[dict], only: tuple[str, ...] | None = None) -> list[str]:
    """O cérebro (saída de brain_layers) em texto simples, para o contexto da IA. Com `only` (o que pode ir para
    clientes e carrosséis), os fatos internos ficam de fora mesmo nessas camadas."""
    lines: list[str] = []
    for layer in layers:
        if only is not None and layer["id"] not in only:
            continue
        texts = layer["facts"]
        if only is not None and "items" in layer:
            texts = [item["text"] for item in layer["items"] if item.get("visibility", "public") == "public"]
        lines.append(f"## {layer['title']}")
        if texts:
            lines.extend(f"- {fact}" for fact in texts)
        else:
            lines.append("- (vazio)")
    return lines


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
                # A ligação de verdade existe? Hoje nenhuma: conectar só guarda a permissão.
                "live": info.live,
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
    if connected and info.pro_only:
        plans.require(account.plan, "pro")

    rows = _connection_rows(db, account.workspace_id)
    row = rows.get(connector)
    was_connected = bool(row and row.connected)
    if connected != was_connected:
        action, state = ("connection_on", "ligada") if connected else ("connection_off", "desligada")
        log_activity(db, account.workspace_id, "owner", action, f"Conexão {state}: {info.name}")
    if permission != (row.permission if row else info.default_permission):
        log_activity(
            db,
            account.workspace_id,
            "owner",
            "connection_permission",
            f"Nova permissão para {info.name}: {PERMISSION_LABELS[permission]}",
        )
    if row is None:
        row = Connection(workspace_id=account.workspace_id, connector=connector, permission=permission, connected=connected)
        db.add(row)
    else:
        row.permission = permission
        row.connected = connected

    if connected and not was_connected:
        _complete_connect_proposals(db, account.workspace_id, connector)
    # Conectar não grava nada no Cérebro: sem a ligação de verdade, "WhatsApp Business conectado" seria mentira. A
    # frase que versões antigas gravavam sai na primeira mudança desta conexão (conectar, desligar ou trocar a
    # permissão), e em especial ao desconectar.
    _forget_connect_fact(db, account.workspace_id, connector)


def _forget_connect_fact(db: Session, workspace_id: int, connector: str) -> None:
    """Tira do Cérebro a frase "X conectado" que versões antigas gravavam ao conectar. Se o dono reescreveu essa
    frase, ela é dele (origem "owner_edit", outro texto) e fica."""
    if connector not in CONNECT_FACTS:
        return
    layer, text = CONNECT_FACTS[connector]
    db.flush()
    fact = db.scalar(
        select(BrainFact).where(
            BrainFact.workspace_id == workspace_id,
            BrainFact.layer == layer,
            BrainFact.text == text,
            BrainFact.source == f"connector:{connector}",
            BrainFact.status.in_(CURRENT_FACT_STATUSES),
        )
    )
    if fact is not None:
        brain.erase_fact(db, workspace_id, fact)


def _complete_connect_proposals(db: Session, workspace_id: int, connector: str) -> None:
    """Pedidos da Mira para conectar esta ferramenta ("connect") estão feitos quando o dono a conecta."""
    pending = db.scalars(
        select(AgentMessage)
        .join(AgentThread, AgentThread.id == AgentMessage.thread_id)
        .where(AgentThread.workspace_id == workspace_id, AgentMessage.proposal_status == "pending")
        .order_by(AgentMessage.created_at)
    )
    for message in pending:
        proposal = message.proposal or {}
        if proposal.get("kind") == "connect" and proposal.get("connector_id") == connector:
            message.proposal_status = "accepted"
            log_activity(db, workspace_id, "owner", "proposal_accepted", f"Proposta aprovada: {proposal.get('title', '')}")


def apply_plan_limits(db: Session, account: Account) -> None:
    """Fora do Pro, rotinas e conexões do Pro não ficam ligadas: ao trocar de plano, o que sobrou é pausado ou
    desligado, cada um com sua linha no histórico (feito pelo sistema). Quem chama faz o commit."""
    if plans.includes(account.plan, "pro"):
        return
    plan = plans.PLAN_NAMES[account.plan]
    routines = db.scalars(
        select(AgentAutomation)
        .where(AgentAutomation.workspace_id == account.workspace_id, AgentAutomation.active.is_(True))
        .order_by(AgentAutomation.id)
    )
    for routine in routines:
        routine.active = False
        log_activity(db, account.workspace_id, "system", "automation_paused", f"Rotina pausada: {routine.title} (plano {plan})")
    for connector, row in sorted(_connection_rows(db, account.workspace_id).items()):
        info = CONNECTORS_BY_ID.get(connector)
        if row.connected and info is not None and info.pro_only:
            row.connected = False
            _forget_connect_fact(db, account.workspace_id, connector)
            log_activity(db, account.workspace_id, "system", "connection_off", f"Conexão desligada: {info.name} (plano {plan})")


def automations(db: Session, workspace_id: int) -> list[dict]:
    """`connectorId` é a conexão de que o canal da rotina precisa (ou None); `blockedBy` é essa mesma conexão quando
    ela não está ligada, e aí a rotina está parada. Nada aqui diz quando ela rodou ou vai rodar: nada executa as
    rotinas ainda, e um horário de mentira quebraria o "nunca inventa"."""
    rows = db.scalars(
        select(AgentAutomation).where(AgentAutomation.workspace_id == workspace_id).order_by(AgentAutomation.id.desc())
    ).all()
    connected = connected_ids(db, workspace_id)
    result = []
    for r in rows:
        needed = required_connector_for_channel(r.channel)
        result.append(
            {
                "id": str(r.id),
                "title": r.title,
                "description": r.description,
                "schedule": r.schedule,
                "channel": r.channel,
                "active": r.active,
                "connectorId": needed,
                "blockedBy": needed if needed and needed not in connected else None,
            }
        )
    return result


def required_connector_for_channel(channel: str | None) -> str | None:
    if not channel:
        return None
    return CHANNEL_TO_CONNECTOR.get(channel.strip().lower())
