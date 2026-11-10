"""Cérebro v2: aprender pela autoridade da fonte, corrigir sem perder o histórico e a "foto" estável do cérebro.

Regras (docs/MIRA_BRAIN_PLAN.md, seção 2):
- Quem vale mais: dono > conexão oficial > nota fiscal validada > site ou Google Maps > dedução da Mira. Mensagem de
  cliente nunca vira fato da empresa.
- O dono, a conexão oficial e o site (ou o Maps) confirmam na hora; o que se deduz de uma nota e a dedução da Mira
  ficam propostos, esperando o ok do dono.
- Um lugar (`key`, como "hours.sat") tem no máximo um valor confirmado. Valor novo de fonte igual ou mais forte
  encerra o antigo (valid_to, superseded_by_id) e passa a valer. De fonte mais fraca, não sobrescreve: fica
  proposto e o resultado é um conflito, para a Mira perguntar.
- Os lugares que são lista (`many: true` no roteiro do ramo: os serviços e preços, as formas de pagamento...) somam:
  cada item novo entra ao lado dos outros, numa chave numerada ("services.prices", "services.prices.2"...), e nunca
  troca a lista inteira. O mesmo item (sem diferença de acento, maiúsculas e espaços) não entra duas vezes. Para
  mudar ou tirar um item, corrige-se ou apaga-se aquele item.
- Corrigir encerra o fato antigo e cria outro, sem perder o histórico. Apagar tira o fato e as versões antigas dele,
  de verdade (pode ser de um cliente).
- A foto é determinística: o mesmo cérebro dá o mesmo texto, byte a byte, e o mesmo hash. A versão pública nunca
  leva fato interno, nem a camada Clientes, nem Rotinas.
- O que falta saber (gap_report) junta os lugares essenciais do roteiro do ramo (app/playbooks) que ainda não sei e as
  lacunas que a Mira anotou (note_gap). É calculado na hora, por código; só as lacunas anotadas ficam no banco.

A empresa vem sempre de quem chama (a sessão), nunca do modelo. Quem chama faz o commit. O histórico (Histórico
da empresa) diz a camada, nunca o texto.
"""

import hashlib
import logging
import re
import unicodedata
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models.business_brain import (
    BRAIN_LAYERS,
    CURRENT_FACT_STATUSES,
    FACT_VISIBILITIES,
    PRIVATE_LAYERS,
    SNAPSHOT_AUDIENCES,
    AgentThread,
    BrainFact,
    BrainGap,
    BrainSnapshot,
)
from app.models.workspace import Workspace
from app.services.business import company, playbooks
from app.services.business.activity import Actor, log_activity
from app.services.business.catalog import LAYERS
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

SourceType = Literal["owner", "connection", "document", "site", "maps", "inference", "customer"]
Audience = Literal["owner", "public"]
LearnOutcome = Literal["confirmed", "proposed", "superseded", "unchanged", "conflict", "refused"]

SOURCE_TYPES: tuple[str, ...] = ("owner", "connection", "document", "site", "maps", "inference", "customer")
# Quanto vale cada origem. "customer" não está aqui de propósito: nunca vira fato da empresa.
AUTHORITY: dict[str, int] = {"owner": 5, "connection": 4, "document": 3, "site": 2, "maps": 2, "inference": 1}
# Origens gravadas antes da 0024 (e pelo cadastro e pela tela Cérebro): todas são o dono falando.
LEGACY_AUTHORITY: dict[str, int] = {"owner_edit": 5, "signup": 5, "agent": 5}
# Confirmam na hora quando não há fato confirmado de fonte mais forte no mesmo lugar; as outras só propõem.
CONFIRMING_SOURCES = frozenset({"owner", "connection", "site", "maps"})
OWNER_EDIT_SOURCE = "owner_edit"  # o dono corrigiu (na tela aparece "Você corrigiu")
LEARNABLE_LAYERS = tuple(layer for layer in BRAIN_LAYERS if layer != "routines")  # Rotinas espelha as rotinas aprovadas
MAX_FACT_LENGTH = 500
MAX_EVIDENCE_LENGTH = 300
MAX_SOURCE_REF_LENGTH = 500
MAX_KEY_LENGTH = 80
# O cérebro inteiro vai para a IA em toda conversa: um teto por camada, como o "Ensinar" da tela Cérebro.
MAX_FACTS_PER_LAYER = 50
SNAPSHOT_VERSION = 1
MAX_SNAPSHOT_GAPS = 10
_MAX_ID = 2**63 - 1
_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)*$")
_LAYER_TITLES = {layer["id"]: layer["title"] for layer in LAYERS}


class FactNotFound(LookupError):
    """Não existe, não está mais valendo, ou é de outra empresa (as três coisas respondem igual, 404)."""


class FactLocked(Exception):
    """Informação da camada Rotinas: ela muda na tela Rotinas, não no Cérebro."""


class DuplicateFact(Exception):
    """A camada já tem essa informação valendo (sem diferença de maiúsculas e espaços)."""


class LayerFull(Exception):
    """A camada chegou ao teto de informações vigentes."""


class InvalidFactState(Exception):
    """A operação não vale para o estado do fato (ex.: recusar um fato que não está proposto)."""


@dataclass(frozen=True)
class LearnResult:
    """O que aconteceu com a informação.

    outcome: confirmed (nova e valendo), proposed (nova, esperando o ok do dono), superseded (valendo; encerrou
    `replaced`), unchanged (o cérebro já sabia: `fact` é o que já existia), conflict (não sobrescreveu
    `conflict_with`, confirmado por fonte mais forte; o valor novo ficou proposto em `fact`) ou refused (mensagem
    de cliente: nada gravado).
    """

    outcome: LearnOutcome
    fact: BrainFact | None
    replaced: BrainFact | None = None
    conflict_with: BrainFact | None = None


# ---------- validação ----------

def clean_text(raw: Any, limit: int = MAX_FACT_LENGTH) -> str:
    """Uma linha só, sem espaços sobrando e no tamanho da coluna."""
    return " ".join(str(raw or "").split())[:limit]


def normalize_key(key: str | None) -> str | None:
    """"Horário Sábado" não é chave; "hours.sat" e "service.corte-masculino.price" são. Sem acento, minúsculas, com
    pontos entre as partes. Chave vazia vira None (fato sem lugar); chave inválida levanta ValueError."""
    if key is None:
        return None
    ascii_key = unicodedata.normalize("NFKD", key).encode("ascii", "ignore").decode("ascii")
    normalized = "-".join(ascii_key.strip().lower().split())
    if not normalized:
        return None
    if len(normalized) > MAX_KEY_LENGTH or not _KEY_RE.match(normalized):
        raise ValueError(f"chave de fato inválida: {key!r}")
    return normalized


def authority(source: str) -> int:
    """Quanto vale a origem gravada em `source` (inclusive as de antes da 0024). Origem desconhecida vale o mínimo."""
    if source in AUTHORITY:
        return AUTHORITY[source]
    if source in LEGACY_AUTHORITY:
        return LEGACY_AUTHORITY[source]
    if source.startswith("connector:"):
        return AUTHORITY["connection"]
    return AUTHORITY["inference"]


def _check_layer(layer: str) -> None:
    if layer == "routines":
        raise FactLocked(layer)
    if layer not in LEARNABLE_LAYERS:
        raise ValueError(f"camada inválida: {layer!r}")


def _visibility(layer: str, requested: str) -> str:
    if layer in PRIVATE_LAYERS:
        return "internal"  # Clientes e Rotinas nunca vão para clientes, peça quem pedir
    if requested not in FACT_VISIBILITIES:
        raise ValueError(f"visibilidade inválida: {requested!r}")
    return requested


def _optional(raw: str | None, limit: int) -> str | None:
    return clean_text(raw, limit) or None


# ---------- leitura ----------

def get_current_fact(db: Session, workspace_id: int, fact_id: int) -> BrainFact:
    """O fato vigente (proposto ou confirmado) desta empresa; o resto é FactNotFound."""
    fact = db.get(BrainFact, fact_id) if 0 < fact_id <= _MAX_ID else None
    if fact is None or fact.workspace_id != workspace_id or fact.status not in CURRENT_FACT_STATUSES:
        raise FactNotFound(fact_id)
    return fact


def current_facts(db: Session, workspace_id: int, *, statuses: tuple[str, ...] = ("confirmed",)) -> list[BrainFact]:
    return list(
        db.scalars(
            select(BrainFact)
            .where(BrainFact.workspace_id == workspace_id, BrainFact.status.in_(statuses))
            .order_by(BrainFact.id)
        )
    )


def _with_text(db: Session, workspace_id: int, layer: str, text: str, skip_id: int | None = None) -> BrainFact | None:
    key = text.casefold()
    rows = db.scalars(
        select(BrainFact).where(
            BrainFact.workspace_id == workspace_id,
            BrainFact.layer == layer,
            BrainFact.status.in_(CURRENT_FACT_STATUSES),
        )
    )
    return next((row for row in rows if row.id != skip_id and row.text.casefold() == key), None)


def _confirmed_for_key(db: Session, workspace_id: int, key: str) -> BrainFact | None:
    return db.scalar(
        select(BrainFact).where(
            BrainFact.workspace_id == workspace_id, BrainFact.key == key, BrainFact.status == "confirmed"
        )
    )


def replaced_by(db: Session, workspace_id: int, key: str | None) -> BrainFact | None:
    """O fato confirmado que uma informação nova com esta chave trocaria: o do lugar de um valor só (num lugar que é
    lista, um item novo soma e não troca nada)."""
    try:
        key = normalize_key(key)
    except ValueError:
        return None
    if not key or list_place(key) is not None:
        return None
    return _confirmed_for_key(db, workspace_id, key)


def _proposed_for_key(db: Session, workspace_id: int, key: str) -> list[BrainFact]:
    return list(
        db.scalars(
            select(BrainFact)
            .where(BrainFact.workspace_id == workspace_id, BrainFact.key == key, BrainFact.status == "proposed")
            .order_by(BrainFact.id)
        )
    )


def _layer_count(db: Session, workspace_id: int, layer: str) -> int:
    return len(
        db.scalars(
            select(BrainFact.id).where(
                BrainFact.workspace_id == workspace_id,
                BrainFact.layer == layer,
                BrainFact.status.in_(CURRENT_FACT_STATUSES),
            )
        ).all()
    )


# ---------- lugares que são lista ----------

_ITEM_NUMBER = re.compile(r"^[0-9]+$")


def _list_keys() -> frozenset[str]:
    try:
        return playbooks.list_keys()
    except playbooks.PlaybookError:
        # Um roteiro com defeito (os testes leem todos) não pode derrubar o Cérebro: nenhum lugar conta como lista.
        logger.exception("roteiro do ramo inválido; nenhum lugar do Cérebro conta como lista")
        return frozenset()


def list_place(key: str | None) -> str | None:
    """O lugar-lista de uma chave: "services.prices" para ele mesmo e para os itens numerados dele
    ("services.prices.2"). None para os lugares de um valor só e para as chaves fora dos roteiros."""
    if not key:
        return None
    lists = _list_keys()
    if key in lists:
        return key
    parent, _, last = key.rpartition(".")
    return parent if parent in lists and _ITEM_NUMBER.match(last) else None


def _items(
    db: Session, workspace_id: int, place: str, *, statuses: tuple[str, ...] = CURRENT_FACT_STATUSES
) -> list[BrainFact]:
    rows = db.scalars(
        select(BrainFact)
        .where(BrainFact.workspace_id == workspace_id, BrainFact.status.in_(statuses), BrainFact.key.is_not(None))
        .order_by(BrainFact.id)
    )
    return [row for row in rows if list_place(row.key) == place]


def _free_item_key(db: Session, workspace_id: int, place: str) -> str:
    """A chave do próximo item de uma lista: o próprio lugar, se nenhum item valendo está nele, ou o próximo número
    livre ("services.prices.2", ".3"...). O histórico não segura chave."""
    used = {fact.key for fact in _items(db, workspace_id, place, statuses=("confirmed",))}
    if place not in used:
        return place
    number = 2
    while f"{place}.{number}" in used:
        number += 1
    return f"{place}.{number}"


def _same_item(db: Session, workspace_id: int, place: str, text: str) -> BrainFact | None:
    """O item da lista com o mesmo texto, sem diferença de acento, maiúsculas e espaços."""
    wanted = playbooks.plain(text)
    return next((fact for fact in _items(db, workspace_id, place) if playbooks.plain(fact.text) == wanted), None)


def _place_known(db: Session, workspace_id: int, key: str) -> bool:
    """O lugar já tem valor confirmado? Numa lista, basta um item."""
    if list_place(key) == key:
        return bool(_items(db, workspace_id, key, statuses=("confirmed",)))
    return _confirmed_for_key(db, workspace_id, key) is not None


# ---------- escrita ----------

def _close(facts: list[BrainFact], status: str) -> None:
    """Encerra os fatos (eles ficam como histórico). Os índices únicos só olham os vigentes, então isso vem antes de
    gravar o valor novo."""
    now = now_utc()
    for fact in facts:
        fact.status = status
        fact.valid_to = now


def _point_to(db: Session, facts: list[BrainFact], newer: BrainFact) -> None:
    for fact in facts:
        fact.superseded_by_id = newer.id
    db.flush()


def _answer_gap(db: Session, workspace_id: int, key: str | None) -> None:
    if key is None:
        return
    db.execute(
        update(BrainGap)
        .where(BrainGap.workspace_id == workspace_id, BrainGap.key == key, BrainGap.status == "open")
        .values(status="answered", updated_at=now_utc())
        .execution_options(synchronize_session=False)
    )


def _log(db: Session, workspace_id: int, actor: Actor, action: str, summary: str, layer: str) -> None:
    log_activity(db, workspace_id, actor, action, f"{summary}: {_LAYER_TITLES[layer]}")
    db.flush()


def learn(
    db: Session,
    workspace_id: int,
    *,
    layer: str,
    text: str,
    key: str | None = None,
    source_type: SourceType,
    source_ref: str | None = None,
    evidence: str | None = None,
    visibility: str = "public",
    actor: Actor,
    log: bool = True,
    propose: bool = False,
) -> LearnResult:
    """Guarda uma informação com a regra de autoridade da fonte (veja o topo do módulo).

    Levanta ValueError (camada, origem, chave ou texto inválidos), FactLocked (camada Rotinas) e LayerFull (camada
    cheia, só quando o fato seria novo). `log=False` deixa o Histórico para quem chama (ex.: uma leitura do site
    registra uma linha só para todas as informações). `propose=True`: mesmo de quem confirmaria, a informação fica
    proposta, esperando o ok do dono (o dado de pagamento e o Financeiro que vieram de um site)."""
    _check_layer(layer)
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"origem inválida: {source_type!r}")
    if source_type == "customer":
        return LearnResult("refused", None)
    text = clean_text(text)
    if not text:
        raise ValueError("fato sem texto")
    key = normalize_key(key)
    visibility = _visibility(layer, visibility)
    source_ref = _optional(source_ref, MAX_SOURCE_REF_LENGTH)
    evidence = _optional(evidence, MAX_EVIDENCE_LENGTH)
    confirms = source_type in CONFIRMING_SOURCES and not propose
    strength = authority(source_type)
    db.flush()  # o que quem chama ainda não gravou também conta (as sessões do app não fazem autoflush)

    place = list_place(key)
    same = _with_text(db, workspace_id, layer, text)
    if same is None and place is not None:
        same = _same_item(db, workspace_id, place, text)
    if same is not None:
        item_place = list_place(same.key) or place
        if item_place is not None:
            return _learn_known_item(
                db, workspace_id, same, place=item_place, source_type=source_type, source_ref=source_ref,
                evidence=evidence, actor=actor, log=log, confirms=confirms,
            )
        return _learn_known_text(
            db, workspace_id, same, key=key, source_type=source_type, source_ref=source_ref, evidence=evidence,
            actor=actor, log=log, confirms=confirms,
        )
    if place is not None:
        return _add_item(
            db, workspace_id, place=place, layer=layer, text=text, source_type=source_type, source_ref=source_ref,
            evidence=evidence, visibility=visibility, actor=actor, log=log, confirms=confirms,
        )

    current = _confirmed_for_key(db, workspace_id, key) if key else None
    wins = current is None or strength >= authority(current.source)
    status = "confirmed" if confirms and wins else "proposed"
    if current is None or status == "proposed":  # o fato novo ocupa uma vaga na camada
        if _layer_count(db, workspace_id, layer) >= MAX_FACTS_PER_LAYER:
            raise LayerFull(layer)

    # Quem sai do lugar: o confirmado (se o novo ganhou) e as propostas antigas que valem menos que o novo.
    to_close: list[BrainFact] = []
    if key:
        to_close = [fact for fact in _proposed_for_key(db, workspace_id, key) if authority(fact.source) <= strength]
        if status == "confirmed" and current is not None:
            to_close.insert(0, current)
    _close(to_close, "superseded")
    db.flush()
    fact = BrainFact(
        workspace_id=workspace_id,
        layer=layer,
        key=key,
        text=text,
        source=source_type,
        source_ref=source_ref,
        evidence=evidence,
        status=status,
        visibility=visibility,
        confirmed_at=now_utc() if status == "confirmed" else None,
    )
    db.add(fact)
    db.flush()
    _point_to(db, to_close, fact)

    if status == "proposed":
        if log:
            _log(db, workspace_id, actor, "brain_fact_proposed", "Informação para confirmar no Cérebro", layer)
        if current is not None:
            return LearnResult("conflict", fact, conflict_with=current)
        return LearnResult("proposed", fact)
    _answer_gap(db, workspace_id, key)
    if current is not None:
        if log:
            _log(db, workspace_id, actor, "brain_fact_corrected", "Informação atualizada no Cérebro", layer)
        return LearnResult("superseded", fact, replaced=current)
    if log:
        _log(db, workspace_id, actor, "brain_fact_added", "Informação nova no Cérebro", layer)
    return LearnResult("confirmed", fact)


def _add_item(
    db: Session,
    workspace_id: int,
    *,
    place: str,
    layer: str,
    text: str,
    source_type: str,
    source_ref: str | None,
    evidence: str | None,
    visibility: str,
    actor: Actor,
    log: bool,
    confirms: bool,
) -> LearnResult:
    """Um item novo num lugar que é lista: entra ao lado dos que já estão lá (nada é encerrado). Quem confirma (o
    dono, uma conexão, o site) confirma na hora; o resto fica proposto, no próprio lugar, até o dono dizer."""
    if _layer_count(db, workspace_id, layer) >= MAX_FACTS_PER_LAYER:
        raise LayerFull(layer)
    confirmed = confirms
    fact = BrainFact(
        workspace_id=workspace_id,
        layer=layer,
        key=_free_item_key(db, workspace_id, place) if confirmed else place,
        text=text,
        source=source_type,
        source_ref=source_ref,
        evidence=evidence,
        status="confirmed" if confirmed else "proposed",
        visibility=visibility,
        confirmed_at=now_utc() if confirmed else None,
    )
    db.add(fact)
    db.flush()
    if not confirmed:
        if log:
            _log(db, workspace_id, actor, "brain_fact_proposed", "Informação para confirmar no Cérebro", layer)
        return LearnResult("proposed", fact)
    _answer_gap(db, workspace_id, place)
    if log:
        _log(db, workspace_id, actor, "brain_fact_added", "Informação nova no Cérebro", layer)
    return LearnResult("confirmed", fact)


def _learn_known_item(
    db: Session,
    workspace_id: int,
    same: BrainFact,
    *,
    place: str,
    source_type: str,
    source_ref: str | None,
    evidence: str | None,
    actor: Actor,
    log: bool,
    confirms: bool,
) -> LearnResult:
    """A lista já tem esse item (ou o Cérebro tem esse texto sem lugar): nada sai da lista. Valendo, fica como está (e
    ganha a chave de um item, se não tinha lugar); proposto, passa a valer quando vem de quem confirma."""
    if same.status == "confirmed":
        if same.key is None:
            same.key = _free_item_key(db, workspace_id, place)
            db.flush()
            _answer_gap(db, workspace_id, place)
        return LearnResult("unchanged", same)
    if not confirms:
        return LearnResult("unchanged", same)
    same.key = _free_item_key(db, workspace_id, place)
    same.status, same.confirmed_at = "confirmed", now_utc()
    same.source, same.source_ref = source_type, source_ref or same.source_ref
    same.evidence = evidence or same.evidence
    db.flush()
    _answer_gap(db, workspace_id, place)
    if log:
        _log(db, workspace_id, actor, "brain_fact_confirmed", "Informação confirmada no Cérebro", same.layer)
    return LearnResult("confirmed", same)


def _learn_known_text(
    db: Session,
    workspace_id: int,
    same: BrainFact,
    *,
    key: str | None,
    source_type: str,
    source_ref: str | None,
    evidence: str | None,
    actor: Actor,
    log: bool,
    confirms: bool,
) -> LearnResult:
    """A camada já tem esse texto valendo ou proposto."""
    place = key or same.key
    current = _confirmed_for_key(db, workspace_id, place) if place else None
    if same.status == "confirmed":
        if not key or same.key is not None:
            return LearnResult("unchanged", same)
        # O mesmo fato, agora com o lugar dele. Se o lugar já tinha outro valor, ele sai, se a fonte pode.
        if current is not None:
            if not confirms or authority(current.source) > authority(source_type):
                return LearnResult("unchanged", same)
            _close([current], "superseded")
            db.flush()
        same.key = key
        db.flush()
        if current is not None:
            _point_to(db, [current], same)
        _answer_gap(db, workspace_id, key)
        if current is None:
            return LearnResult("unchanged", same)
        if log:
            _log(db, workspace_id, actor, "brain_fact_corrected", "Informação atualizada no Cérebro", same.layer)
        return LearnResult("superseded", same, replaced=current)
    if not confirms:
        return LearnResult("unchanged", same)
    # Estava proposto e agora veio de quem confirma: passa a valer, se não perder para o confirmado do lugar.
    if current is not None and authority(current.source) > authority(source_type):
        return LearnResult("conflict", same, conflict_with=current)
    replaced = [current] if current is not None else []
    stale = [fact for fact in (_proposed_for_key(db, workspace_id, place) if place else []) if fact.id != same.id]
    _close(replaced + stale, "superseded")
    db.flush()
    same.key, same.status, same.confirmed_at = place, "confirmed", now_utc()
    same.source, same.source_ref = source_type, source_ref or same.source_ref
    same.evidence = evidence or same.evidence
    db.flush()
    _point_to(db, replaced + stale, same)
    _answer_gap(db, workspace_id, place)
    if log:
        _log(db, workspace_id, actor, "brain_fact_confirmed", "Informação confirmada no Cérebro", same.layer)
    return LearnResult("superseded" if replaced else "confirmed", same, replaced=replaced[0] if replaced else None)


def correct(
    db: Session,
    workspace_id: int,
    fact_id: int,
    *,
    text: str,
    actor: Actor = "owner",
    source_ref: str | None = None,
    evidence: str | None = None,
) -> LearnResult:
    """O dono corrige uma informação: o fato antigo é encerrado (valid_to e superseded_by_id apontando para o novo)
    e o novo vale, com origem "owner_edit". No mesmo lugar (`key`), o que ainda valia ou estava proposto também é
    encerrado. Texto igual não muda nada (outcome "unchanged").

    Levanta FactNotFound (inclusive de outra empresa ou já encerrado), FactLocked (Rotinas), DuplicateFact e
    ValueError (texto vazio)."""
    db.flush()
    old = get_current_fact(db, workspace_id, fact_id)
    if old.layer not in LEARNABLE_LAYERS:
        raise FactLocked(old.layer)
    text = clean_text(text)
    if not text:
        raise ValueError("fato sem texto")
    if text == old.text:
        return LearnResult("unchanged", old)
    if _with_text(db, workspace_id, old.layer, text, skip_id=old.id) is not None:
        raise DuplicateFact(old.layer)
    others: list[BrainFact] = []
    if old.key and list_place(old.key) is None:  # numa lista, os outros itens (e as propostas deles) ficam
        current = _confirmed_for_key(db, workspace_id, old.key)
        candidates = [current, *_proposed_for_key(db, workspace_id, old.key)]
        others = [fact for fact in candidates if fact is not None and fact.id != old.id]
    _close([old, *others], "superseded")
    db.flush()
    new = BrainFact(
        workspace_id=workspace_id,
        layer=old.layer,
        key=old.key,
        text=text,
        source=OWNER_EDIT_SOURCE,
        source_ref=_optional(source_ref, MAX_SOURCE_REF_LENGTH),
        evidence=_optional(evidence, MAX_EVIDENCE_LENGTH),
        status="confirmed",
        visibility=old.visibility,
        confirmed_at=now_utc(),
    )
    db.add(new)
    db.flush()
    _point_to(db, [old, *others], new)
    _answer_gap(db, workspace_id, list_place(old.key) or old.key)
    _log(db, workspace_id, actor, "brain_fact_corrected", "Informação corrigida no Cérebro", old.layer)
    return LearnResult("superseded", new, replaced=old)


def confirm(db: Session, workspace_id: int, fact_id: int, *, actor: Actor = "owner") -> LearnResult:
    """O dono confirma um fato proposto: ele passa a valer como dele (origem "owner"; `source_ref` e `evidence`
    continuam dizendo de onde veio) e encerra o que valia no mesmo lugar e as outras propostas dele."""
    db.flush()
    fact = get_current_fact(db, workspace_id, fact_id)
    if fact.status == "confirmed":
        return LearnResult("unchanged", fact)
    replaced: list[BrainFact] = []
    stale: list[BrainFact] = []
    place = list_place(fact.key)
    if place is not None:  # um item a mais na lista: os outros ficam
        fact.key = _free_item_key(db, workspace_id, place)
    elif fact.key:
        current = _confirmed_for_key(db, workspace_id, fact.key)
        replaced = [current] if current is not None else []
        stale = [other for other in _proposed_for_key(db, workspace_id, fact.key) if other.id != fact.id]
    _close(replaced + stale, "superseded")
    db.flush()
    fact.status, fact.source, fact.confirmed_at = "confirmed", "owner", now_utc()
    db.flush()
    _point_to(db, replaced + stale, fact)
    _answer_gap(db, workspace_id, place or fact.key)
    _log(db, workspace_id, actor, "brain_fact_confirmed", "Informação confirmada no Cérebro", fact.layer)
    return LearnResult("superseded" if replaced else "confirmed", fact, replaced=replaced[0] if replaced else None)


def reject(db: Session, workspace_id: int, fact_id: int, *, actor: Actor = "owner") -> BrainFact:
    """O dono recusa um fato proposto. Ele fica como histórico ("rejected"), para a Mira não propor o mesmo de novo
    sem motivo. Levanta InvalidFactState se o fato não estiver proposto."""
    fact = get_current_fact(db, workspace_id, fact_id)
    if fact.status != "proposed":
        raise InvalidFactState(fact.status)
    _close([fact], "rejected")
    db.flush()
    _log(db, workspace_id, actor, "brain_fact_rejected", "Sugestão recusada no Cérebro", fact.layer)
    return fact


def forget(db: Session, workspace_id: int, fact_id: int, *, actor: Actor = "owner") -> None:
    """O dono apaga uma informação. Saem ela e as versões antigas dela (o histórico também guardava o texto)."""
    fact = get_current_fact(db, workspace_id, fact_id)
    if fact.layer not in LEARNABLE_LAYERS:
        raise FactLocked(fact.layer)
    layer = fact.layer
    erase_fact(db, workspace_id, fact)
    _log(db, workspace_id, actor, "brain_fact_deleted", "Informação apagada do Cérebro", layer)


def erase_fact(db: Session, workspace_id: int, fact: BrainFact) -> None:
    """Tira o fato do banco de verdade: ele, as versões antigas dele e as fotos guardadas que ainda têm o texto (a
    conversa que tinha uma delas congelada tira outra na próxima mensagem). Sem Histórico: quem chama registra."""
    db.flush()
    chain, frontier = [fact.id], [fact.id]
    while frontier:  # quem foi substituído por este, e quem foi substituído por esses...
        frontier = list(db.scalars(select(BrainFact.id).where(BrainFact.superseded_by_id.in_(frontier))))
        chain.extend(frontier)
    texts = list(db.scalars(select(BrainFact.text).where(BrainFact.id.in_(chain))))
    stale: set[int] = set()
    for text in texts:
        stale.update(
            db.scalars(
                select(BrainSnapshot.id).where(
                    BrainSnapshot.workspace_id == workspace_id, BrainSnapshot.text.contains(text, autoescape=True)
                )
            )
        )
    if stale:
        db.execute(
            update(AgentThread)
            .where(AgentThread.workspace_id == workspace_id, AgentThread.snapshot_id.in_(stale))
            .values(snapshot_id=None)
        )
        db.execute(delete(BrainSnapshot).where(BrainSnapshot.id.in_(stale)))
    # Um DELETE só: a chave estrangeira (ON DELETE CASCADE) também apagaria as versões antigas, e apagar uma a uma
    # pelo ORM correria atrás de linhas que o banco já tirou.
    db.execute(delete(BrainFact).where(BrainFact.workspace_id == workspace_id, BrainFact.id.in_(chain)))


def fact_dict(fact: BrainFact) -> dict[str, Any]:
    """Todos os campos do fato, para o arquivo de dados do dono e para as telas que mostram origem e validade."""
    return {
        "id": str(fact.id),
        "layer": fact.layer,
        "key": fact.key,
        "text": fact.text,
        "source": fact.source,
        "sourceRef": fact.source_ref,
        "evidence": fact.evidence,
        "status": fact.status,
        "visibility": fact.visibility,
        "createdAt": fact.created_at.isoformat(),
        "confirmedAt": fact.confirmed_at.isoformat() if fact.confirmed_at else None,
        "verifiedAt": fact.verified_at.isoformat() if fact.verified_at else None,
        "validTo": fact.valid_to.isoformat() if fact.valid_to else None,
        "supersededById": str(fact.superseded_by_id) if fact.superseded_by_id else None,
    }


# ---------- lacunas ----------

def note_gap(db: Session, workspace_id: int, *, key: str, question: str, reason: str) -> BrainGap:
    """Anota o que a Mira ainda não sabe (uma lacuna por lugar). Repetir soma uma ocorrência; uma lacuna já
    respondida volta a ficar aberta se o lugar não tiver mais valor confirmado. A que o dono dispensou fica
    dispensada."""
    normalized = normalize_key(key)
    if normalized is None:
        raise ValueError("lacuna sem chave")
    question = clean_text(question, 300)
    if not question:
        raise ValueError("lacuna sem pergunta")
    reason = clean_text(reason, 40) or "unknown"
    now = now_utc()
    created = insert_once(
        db,
        BrainGap,
        {
            "workspace_id": workspace_id,
            "key": normalized,
            "question": question,
            "reason": reason,
            "occurrences": 1,
            "status": "open",
            "created_at": now,
            "updated_at": now,
        },
        ["workspace_id", "key"],
    )
    gap = db.scalar(select(BrainGap).where(BrainGap.workspace_id == workspace_id, BrainGap.key == normalized))
    assert gap is not None
    if not created:
        db.refresh(gap)
        gap.occurrences += 1
        if gap.status == "answered" and not _place_known(db, workspace_id, normalized):
            gap.status = "open"
        db.flush()
    return gap


def open_gaps(db: Session, workspace_id: int, *, limit: int | None = None) -> list[BrainGap]:
    """As lacunas abertas, as mais pedidas primeiro."""
    query = (
        select(BrainGap)
        .where(BrainGap.workspace_id == workspace_id, BrainGap.status == "open")
        .order_by(BrainGap.occurrences.desc(), BrainGap.key)
    )
    if limit is not None:
        query = query.limit(limit)
    return list(db.scalars(query))


# ---------- o que falta saber: roteiro do ramo + lacunas anotadas ----------

@dataclass(frozen=True)
class Gap:
    """Uma peça que falta. Do roteiro do ramo (reason "playbook") ou anotada pela Mira (o dono perguntou e eu não
    sabia: reason "owner_chat"; depois, os clientes). `label` completa "Ainda não sei ..."; sem ele, vale a
    pergunta."""

    key: str
    layer: str
    question: str
    label: str | None
    importance: str
    reason: str
    occurrences: int


@dataclass(frozen=True)
class GapReport:
    """O que falta, na ordem em que vale a pena perguntar, e a cobertura do roteiro (lugares essenciais que eu já sei
    ÷ todos; os que o dono disse que não valem para a empresa ficam fora da conta)."""

    segment: str
    playbook: playbooks.Playbook
    gaps: tuple[Gap, ...]
    known: int
    total: int

    @property
    def percent(self) -> int:
        return round(100 * self.known / self.total) if self.total else 100


# Pedidas mais de uma vez vêm primeiro; depois o essencial do roteiro, o que o dono perguntou, o resto do roteiro.
_GAP_BUCKETS = {"repeated": 0, "high": 1, "asked": 2, "medium": 3, "low": 4}
_KEY_LAYER_HINTS = (
    ("payment", "finance"), ("prices", "finance"), ("price", "finance"), ("order.minimum", "finance"),
    ("plan", "finance"), ("contact", "channels"), ("channel", "channels"), ("booking", "channels"),
    ("customer", "customers"),
)


def layer_for_key(key: str) -> str:
    """Em que camada mora a resposta de um lugar: a do roteiro que tem a chave ou, sem roteiro, pelo começo dela."""
    for playbook in playbooks.all_playbooks().values():
        place = playbook.place(key)
        if place is not None:
            return place.layer
    for prefix, layer in _KEY_LAYER_HINTS:
        if key == prefix or key.startswith(prefix + ".") or key.startswith(prefix + "s."):
            return layer
    return "identity"


def known_places(
    db: Session, workspace_id: int, playbook: playbooks.Playbook, facts: list[BrainFact] | None = None
) -> set[str]:
    """Os lugares do roteiro que eu já sei: um fato confirmado com a chave (ou com uma chave mais detalhada dela, como
    "menu.items.pizza" para "menu.items"), ou um fato confirmado, nas camadas do lugar, com um dos sinais dele."""
    facts = current_facts(db, workspace_id) if facts is None else facts
    keys = {fact.key for fact in facts if fact.key}
    texts: dict[str, list[str]] = {}
    for fact in facts:
        texts.setdefault(fact.layer, []).append(playbooks.plain(fact.text))
    known: set[str] = set()
    for place in playbook.places:
        keyed = any(key == place.key or key.startswith(place.key + ".") for key in keys)
        if keyed or any(place.matches(text) for layer in place.match_layers for text in texts.get(layer, ())):
            known.add(place.key)
    return known


def _bucket(importance: str, occurrences: int) -> int:
    return _GAP_BUCKETS["repeated"] if occurrences > 1 else _GAP_BUCKETS[importance]


def gap_report(db: Session, workspace_id: int) -> GapReport:
    """O que falta saber da empresa: os lugares essenciais do roteiro do ramo que ainda não sei, mais as lacunas que
    a Mira anotou. Tudo calculado na hora, pelo código, a partir do que está guardado."""
    db.flush()
    workspace = db.get(Workspace, workspace_id)
    segment = company.segment_of(workspace) if workspace is not None else company.DEFAULT_SEGMENT
    playbook = playbooks.for_segment(segment)
    facts = current_facts(db, workspace_id)
    known = known_places(db, workspace_id, playbook, facts)
    confirmed_keys = {fact.key for fact in facts if fact.key}
    stored = {
        row.key: row
        for row in db.scalars(
            select(BrainGap).where(BrainGap.workspace_id == workspace_id, BrainGap.status.in_(("open", "dismissed")))
        )
    }
    dismissed = {key for key, row in stored.items() if row.status == "dismissed"}

    ranked: list[tuple[tuple, Gap]] = []
    for index, place in enumerate(playbook.places):
        if place.key in known or place.key in dismissed:
            continue
        row = stored.get(place.key)
        occurrences = row.occurrences if row is not None else 1
        reason = row.reason if row is not None else "playbook"
        gap = Gap(place.key, place.layer, place.question, place.label, place.importance, reason, occurrences)
        ranked.append(((_bucket(place.importance, occurrences), -occurrences, index, place.key), gap))
    for key, row in sorted(stored.items()):
        if row.status != "open" or playbook.place(key) is not None or key in confirmed_keys:
            continue
        gap = Gap(key, layer_for_key(key), row.question, None, "medium", row.reason, row.occurrences)
        bucket = _GAP_BUCKETS["repeated"] if row.occurrences > 1 else _GAP_BUCKETS["asked"]
        ranked.append(((bucket, -row.occurrences, len(playbook.places), key), gap))
    ranked.sort(key=lambda item: item[0])

    counted = [place for place in playbook.places if place.key not in dismissed]
    return GapReport(
        segment=segment,
        playbook=playbook,
        gaps=tuple(gap for _, gap in ranked),
        known=sum(1 for place in counted if place.key in known),
        total=len(counted),
    )


def gap_dict(gap: Gap) -> dict[str, Any]:
    return {
        "key": gap.key,
        "layer": gap.layer,
        "question": gap.question,
        "label": gap.label,
        "importance": gap.importance,
        "reason": gap.reason,
        "occurrences": gap.occurrences,
    }


def report_dict(report: GapReport) -> dict[str, Any]:
    """O que a rota GET /brain/gaps devolve (e a tela Cérebro mostra numa linha só: a primeira lacuna)."""
    return {
        "segment": report.segment,
        "segmentLabel": company.SEGMENT_LABELS[report.segment],
        "playbook": {"name": report.playbook.name, "version": report.playbook.version},
        "known": report.known,
        "total": report.total,
        "percent": report.percent,
        "gaps": [gap_dict(gap) for gap in report.gaps],
    }


# ---------- a foto ----------

def _order(fact: BrainFact) -> tuple:
    # Só o conteúdo decide a ordem (lugares primeiro, em ordem; depois o texto): o mesmo cérebro, o mesmo texto.
    return (fact.key is None, fact.key or "", fact.text.casefold(), fact.text)


def render_snapshot(db: Session, workspace_id: int, *, audience: Audience = "owner") -> str:
    """O texto da foto. Sem data, hora ou id: o mesmo cérebro dá o mesmo texto, byte a byte."""
    if audience not in SNAPSHOT_AUDIENCES:
        raise ValueError(f"público inválido: {audience!r}")
    db.flush()
    owner = audience == "owner"
    facts = current_facts(db, workspace_id, statuses=CURRENT_FACT_STATUSES)
    confirmed = [f for f in facts if f.status == "confirmed"]
    if not owner:
        confirmed = [f for f in confirmed if f.visibility == "public" and f.layer not in PRIVATE_LAYERS]
    title = "versão do dono" if owner else "versão pública"
    lines = [f"# Cérebro da empresa (foto v{SNAPSHOT_VERSION}, {title})"]
    if owner:
        workspace = db.get(Workspace, workspace_id)
        chosen = workspace.segment if workspace is not None and workspace.segment in company.SEGMENTS else None
        unknown = "Ramo: ainda não confirmado pelo dono (vale o roteiro geral)"
        lines.append(f"Ramo: {company.SEGMENT_LABELS[chosen]}" if chosen else unknown)
    for layer in LAYERS:
        if not owner and layer["id"] in PRIVATE_LAYERS:
            continue
        lines.append(f"## {layer['title']}")
        layer_facts = sorted((f for f in confirmed if f.layer == layer["id"]), key=_order)
        if not layer_facts:
            lines.append("- (vazio)")
        for fact in layer_facts:
            lines.append(f"- {fact.text} [{fact.key}]" if owner and fact.key else f"- {fact.text}")
    if owner:
        proposed = sorted((f for f in facts if f.status == "proposed"), key=lambda f: (f.layer, *_order(f)))
        if proposed:
            lines.append("## Para confirmar com o dono (ainda não valem)")
            for fact in proposed:
                place = f" [{fact.key}]" if fact.key else ""
                lines.append(f"- {fact.text} ({_LAYER_TITLES[fact.layer]}){place}")
        # O roteiro do ramo e as lacunas anotadas, na ordem em que vale a pena perguntar (gap_report).
        try:
            gaps: list[Any] = list(gap_report(db, workspace_id).gaps[:MAX_SNAPSHOT_GAPS])
        except playbooks.PlaybookError:
            # Um roteiro com defeito (os testes leem todos) não pode derrubar a conversa: ficam as lacunas anotadas.
            logger.exception("roteiro do ramo inválido; a foto segue só com as lacunas anotadas")
            gaps = open_gaps(db, workspace_id, limit=MAX_SNAPSHOT_GAPS)
        if gaps:
            lines.append("## O que eu ainda não sei")
            lines.extend(f"- {gap.question} [{gap.key}]" for gap in gaps)
    return "\n".join(lines) + "\n"


def snapshot_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot(db: Session, workspace_id: int, *, audience: Audience = "owner") -> BrainSnapshot:
    """Monta a foto e guarda em brain_snapshots (uma linha por texto: o mesmo cérebro reaproveita a mesma)."""
    text = render_snapshot(db, workspace_id, audience=audience)
    digest = snapshot_hash(text)
    insert_once(
        db,
        BrainSnapshot,
        {"workspace_id": workspace_id, "audience": audience, "hash": digest, "text": text, "created_at": now_utc()},
        ["workspace_id", "audience", "hash"],
    )
    row = db.scalar(
        select(BrainSnapshot).where(
            BrainSnapshot.workspace_id == workspace_id,
            BrainSnapshot.audience == audience,
            BrainSnapshot.hash == digest,
        )
    )
    assert row is not None
    return row


def freeze_for_thread(db: Session, thread: AgentThread) -> BrainSnapshot:
    """A foto do dono congelada nesta conversa: a primeira vez, tira e guarda; depois, devolve sempre a mesma. O que
    mudar no meio da conversa entra como mensagem (F1.3), nunca no prefixo em cache."""
    if thread.snapshot_id is not None:
        frozen = db.get(BrainSnapshot, thread.snapshot_id)
        if frozen is not None and frozen.workspace_id == thread.workspace_id and frozen.audience == "owner":
            return frozen
    frozen = snapshot(db, thread.workspace_id, audience="owner")
    thread.snapshot_id = frozen.id
    db.flush()
    return frozen
