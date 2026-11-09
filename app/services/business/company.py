"""O ramo da empresa, que escolhe o roteiro (playbook) da Mira: o que perguntar, que rotinas propor, o que medir.

Fase 1: restaurante e delivery, beleza (salão, barbearia, estética) e serviços e autônomos, mais um genérico.
Clínicas e negócios para crianças ficam para depois, com modo próprio (dados sensíveis): o palpite nunca os põe num
ramo piloto. O ramo só é gravado com o ok do dono (na tela ou no cartão "Acertei?"); o palpite por palavras é do
modo demonstração e da leitura do site, e nunca grava nada. Quem chama faz o commit.
"""

import re
import unicodedata
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.business_brain import BrainFact
from app.models.workspace import Workspace
from app.services.business.activity import log_activity

Segment = Literal["restaurante_delivery", "beleza", "servicos", "generico"]
SegmentSource = Literal["owner", "mira", "signup"]
# De onde veio o palpite: das informações lidas no site, das outras informações do Cérebro ou do nome da empresa.
GuessBasis = Literal["site", "brain", "name"]

SEGMENTS: tuple[str, ...] = ("restaurante_delivery", "beleza", "servicos", "generico")
SEGMENT_LABELS: dict[str, str] = {
    "restaurante_delivery": "Restaurante e delivery",
    "beleza": "Beleza",
    "servicos": "Serviços e autônomos",
    "generico": "Outro tipo de negócio",
}
# Exemplos que ajudam o dono a se achar na lista (tela Cérebro e cartão "Primeiros passos").
SEGMENT_HINTS: dict[str, str] = {
    "restaurante_delivery": "Restaurante, lanchonete, pizzaria, marmitaria, padaria, delivery",
    "beleza": "Salão, barbearia, esmalteria, sobrancelha e cílios, estética",
    "servicos": "Eletricista, diarista, técnico, fotógrafo, professor, consultor",
    "generico": "Loja, ateliê, escola livre e outros negócios",
}
# Para a pergunta "Pelo seu site, vocês são ... Acertei?" (o genérico nunca é palpite).
SEGMENT_PHRASES: dict[str, str] = {
    "restaurante_delivery": "um restaurante ou delivery",
    "beleza": "um salão, barbearia ou estética",
    "servicos": "prestadores de serviço",
}
# owner: o dono escolheu na tela; mira: o dono confirmou o palpite da Mira ("Acertei?"); signup: no cadastro.
SEGMENT_SOURCES: tuple[str, ...] = ("owner", "mira", "signup")
DEFAULT_SEGMENT = "generico"

# Palavras sem acento, em minúsculas, comparadas como palavras inteiras ("bar" não acha "barbearia").
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "restaurante_delivery": (
        "restaurante", "delivery", "lanchonete", "pizzaria", "pizza", "hamburgueria", "hamburguer", "cardapio",
        "marmita", "marmitex", "comida", "acai", "sushi", "temakeria", "padaria", "confeitaria", "doceria", "bar",
        "boteco", "ifood", "cafeteria", "pastelaria", "churrascaria", "espetinho", "food truck", "self-service",
        "pedido minimo", "taxa de entrega", "pastel", "salgados", "bolos",
    ),
    "beleza": (
        "salao", "salao de beleza", "cabeleireiro", "cabeleireira", "barbearia", "barbeiro", "manicure", "pedicure",
        "estetica", "esteticista", "unhas", "sobrancelha", "sobrancelhas", "cilios", "depilacao", "maquiagem",
        "spa", "massagem", "beleza", "nail", "corte de cabelo", "escova", "coloracao", "mechas", "alisamento",
        "lash", "design de sobrancelha",
    ),
    "servicos": (
        "eletricista", "encanador", "pedreiro", "diarista", "faxina", "limpeza", "conserto", "manutencao",
        "reforma", "reformas", "pintor", "pintura", "marceneiro", "marcenaria", "assistencia tecnica", "frete",
        "mudanca", "mudancas", "jardinagem", "jardineiro", "dedetizacao", "chaveiro", "consultoria", "fotografo",
        "fotografia", "freelancer", "autonomo", "instalacao", "instalacoes", "aulas particulares",
        "professor particular", "personal trainer", "costureira", "costura", "lavanderia", "vidraceiro",
        "serralheiro", "serralheria", "montador de moveis",
    ),
}
_PATTERNS = {
    segment: re.compile(r"\b(" + "|".join(re.escape(word) for word in words) + r")\b")
    for segment, words in _KEYWORDS.items()
}


class InvalidSegment(ValueError):
    pass


def _plain(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_text.lower().split())


def guess_segment_from_text(text: str | None) -> str | None:
    """Palpite simples por palavras (modo demonstração): o ramo com mais palavras achadas. Empate ou nada achado:
    None (a Mira não chuta). Nunca devolve "generico"."""
    if not text:
        return None
    plain = _plain(text)
    scores = {segment: len(pattern.findall(plain)) for segment, pattern in _PATTERNS.items()}
    best = max(scores.values())
    if best == 0:
        return None
    winners = [segment for segment, score in scores.items() if score == best]
    return winners[0] if len(winners) == 1 else None


def segment_of(workspace: Workspace) -> str:
    """O ramo para escolher o roteiro: o confirmado pelo dono ou o genérico."""
    return workspace.segment if workspace.segment in SEGMENTS else DEFAULT_SEGMENT


def segment_out(workspace: Workspace) -> dict[str, Any]:
    """O ramo confirmado e o nome dele na tela, para o `company` do GET /me (null quando o dono ainda não escolheu)."""
    chosen = workspace.segment if workspace.segment in SEGMENTS else None
    return {"segment": chosen, "segmentLabel": SEGMENT_LABELS[chosen] if chosen else None}


def guess_segment(db: Session, account: Account) -> tuple[str, GuessBasis] | None:
    """Palpite do ramo, por palavras: primeiro o que eu li no site, depois o resto da camada Identidade e, por último,
    o nome da empresa. Sem palpite (empate ou nada achado), None. Só um palpite: nunca grava nada."""
    rows = db.execute(
        select(BrainFact.text, BrainFact.source).where(
            BrainFact.workspace_id == account.workspace_id,
            BrainFact.layer == "identity",
            BrainFact.status == "confirmed",
        )
    ).all()
    site = " ".join(text for text, source in rows if source == "site")
    others = " ".join(text for text, source in rows if source not in ("site", "signup"))
    for text, basis in ((site, "site"), (others, "brain"), (account.workspace.name, "name")):
        segment = guess_segment_from_text(text)
        if segment is not None:
            return segment, basis
    return None


def set_segment(db: Session, account: Account, segment: str, *, source: SegmentSource) -> bool:
    """Grava o ramo da empresa da conta (sempre a da sessão). Devolve False quando já era esse (nada muda nem vai
    para o Histórico). Levanta InvalidSegment para ramo ou origem fora da lista."""
    if segment not in SEGMENTS:
        raise InvalidSegment(segment)
    if source not in SEGMENT_SOURCES:
        raise InvalidSegment(f"origem: {source}")
    workspace = account.workspace
    if workspace.segment == segment:
        return False
    workspace.segment = segment
    label = SEGMENT_LABELS[segment]
    summary = f"Ramo confirmado: {label}" if source == "mira" else f"Ramo da empresa: {label}"
    log_activity(db, account.workspace_id, "owner", "segment_set", summary)
    db.flush()
    return True
