"""Escrita dos carrosséis do Criar (plano Studio): com a IA ou com modelos de texto no modo demonstração.

Com a IA, o carrossel comum sai do Opus 5.5 e o "capricho máximo" (até 5 por mês) do Fable 5.1, a IA mais capaz
(veja ai_router.py). A empresa entra pela foto pública do cérebro. As instruções estão em app/prompts/carousel.md.
"""

import unicodedata
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app import prompts
from app.schemas.business import CarouselDraft, CarouselIn, Slide
from app.services.business.ai_router import AIInvalidOutput, run_structured

MIN_SLIDES = 3

_SLIDE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["cover", "content", "list", "quote", "cta"]},
        "headline": {"type": "string", "description": "Até 60 caracteres."},
        "body": {"type": "string", "description": "Até 220 caracteres. Pode ficar vazio."},
        "bullets": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Até 5 itens curtos, só na lâmina list. Nas outras, [].",
        },
        "emoji": {"anyOf": [{"type": "string"}, {"type": "null"}], "description": "Um emoji ou null."},
    },
    "required": ["kind", "headline", "body", "bullets", "emoji"],
    "additionalProperties": False,
}

CAROUSEL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "Nome curto para o dono achar o carrossel depois."},
        "caption": {"type": "string", "description": "Legenda do Instagram terminando com 3 a 6 hashtags."},
        "slides": {"type": "array", "items": _SLIDE_SCHEMA},
    },
    "required": ["title", "caption", "slides"],
    "additionalProperties": False,
}

PROMPT = prompts.load("carousel")
CREATIVE_SYSTEM = PROMPT.text

GOAL_NAMES = {"sell": "vender", "teach": "ensinar", "engage": "engajar"}


def write_with_ai(
    request: CarouselIn,
    snapshot: str,
    *,
    premium: bool = False,
    plan: str | None = None,
    db: Session | None = None,
    workspace_id: int | None = None,
    on_downgrade: Callable[[str], None] | None = None,
) -> CarouselDraft:
    """`snapshot`: o nome da empresa e a foto pública do cérebro (veja assist.public_snapshot). `on_downgrade`: o
    capricho máximo não pôde usar o modelo mais capaz (a organização não tem a retenção que ele exige) e saiu do
    modelo comum."""
    ask = f"Tema: {request.topic}\nObjetivo: {GOAL_NAMES[request.goal]}\nNúmero de lâminas: {request.slides}"
    draft = run_structured(
        "carousel_premium" if premium else "carousel",
        system_fixed=CREATIVE_SYSTEM,
        context=None,
        snapshot=snapshot,
        messages=[{"role": "user", "content": ask}],
        schema=CAROUSEL_SCHEMA,
        model_cls=CarouselDraft,
        prompt_version=PROMPT.ref,
        plan=plan,
        db=db,
        workspace_id=workspace_id,
        on_downgrade=on_downgrade,
    )
    return normalize(draft, request.slides)


def _kind(index: int, last: int, kind: str) -> str:
    if index == 0:
        return "cover"
    if index == last:
        return "cta"
    return "content" if kind in ("cover", "cta") else kind


def normalize(draft: CarouselDraft, count: int) -> CarouselDraft:
    """Formato que a tela espera: no máximo `count` lâminas, capa na frente e chamada para ação no fim."""
    slides = draft.slides
    if len(slides) > count:
        slides = [*slides[: count - 1], slides[-1]]  # a última é a chamada final; ela fica
    if len(slides) < MIN_SLIDES:
        raise AIInvalidOutput("Não consegui montar as lâminas do carrossel. Tenta de novo?")
    last = len(slides) - 1
    fixed = [slide.model_copy(update={"kind": _kind(i, last, slide.kind)}) for i, slide in enumerate(slides)]
    return draft.model_copy(update={"slides": fixed})


# ---------- modo demonstração (sem IA) ----------

_DEMO: dict[str, dict[str, Any]] = {
    "teach": {
        "hook": "Salve para consultar quando precisar.",
        "emoji": "💡",
        "points": [
            ("Comece pelo básico", "Pequenos cuidados todo dia valem mais do que grandes mudanças de vez em quando."),
            ("Crie uma rotina", "Escolha um horário fixo. O hábito fica mais fácil quando vira parte do dia."),
            ("Fuja do erro mais comum", "Deixar para depois. Quanto antes você começa, menos trabalho dá."),
            ("Conte com quem entende", "Na dúvida, pergunte a um profissional antes de decidir sozinho."),
            ("Acompanhe o resultado", "Depois de algumas semanas, veja o que mudou e ajuste o que for preciso."),
            ("Faça do seu jeito", "Adapte as dicas à sua realidade. O melhor plano é o que você consegue seguir."),
            ("Ensine alguém", "Explicar para outra pessoa é o melhor jeito de não esquecer."),
            ("Revise de vez em quando", "O que funcionou no começo pode pedir ajustes com o tempo."),
        ],
        "cta": ("Salve e compartilhe", "Guarde este post e mande para quem também precisa ver."),
        "caption": "Salve este post para consultar quando precisar.",
        "tags": ["#dicas", "#aprenda", "#ficaadica"],
    },
    "sell": {
        "hook": "Feito para facilitar o seu dia.",
        "emoji": "✨",
        "points": [
            ("Pensado para você", "Cada detalhe é feito para resolver o que você precisa, sem complicação."),
            ("Sem dor de cabeça", "Você conta o que quer e a gente cuida do resto."),
            ("Atendimento de perto", "Ficou com dúvida? A gente responde com atenção, do começo ao fim."),
            ("Feito com cuidado", "Atenção em cada etapa para você ficar tranquilo com o resultado."),
            ("Do seu jeito", "Escolha o que faz mais sentido para a sua rotina."),
            ("Tudo combinado antes", "Você sabe o que esperar antes de decidir."),
            ("Vale conhecer", "Descubra como a gente pode te ajudar no dia a dia."),
            ("Fale com quem entende", "Conte o que você precisa e receba uma orientação sincera."),
        ],
        "cta": ("Chama a gente", "Mande uma mensagem no direct e tire suas dúvidas."),
        "caption": "Quer saber mais? Chama a gente no direct.",
        "tags": ["#atendimento", "#novidade", "#confira"],
    },
    "engage": {
        "hook": "Queremos ouvir você.",
        "emoji": "💬",
        "points": [
            ("Conta pra gente", "Você já passou por isso? Responde nos comentários."),
            ("Qual é a sua?", "Cada pessoa tem um jeito. A gente quer conhecer o seu."),
            ("Verdade ou mito?", "Muita gente acredita em coisas que não são bem assim. E você?"),
            ("Marque alguém", "Sabe quem precisa ver isso? Marque nos comentários."),
            ("Sua experiência importa", "A sua história pode ajudar outra pessoa."),
            ("O que você faria?", "Imagine a situação e conte como resolveria."),
            ("Sim ou não?", "Responda com uma palavra. A gente lê todas."),
            ("Vamos conversar", "A gente lê os comentários e responde cada um."),
        ],
        "cta": ("Comenta aqui", "Deixe sua resposta nos comentários e marque um amigo."),
        "caption": "Conta pra gente nos comentários!",
        "tags": ["#comunidade", "#conversa", "#participe"],
    },
}

# Fatos que o próprio sistema grava no cadastro e na leitura do site; não dizem nada ao cliente.
_SYSTEM_FACT_PREFIXES = ("Nome:", "Site:")


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return f"{text[: limit - 1].rsplit(' ', 1)[0]}…"


def _tag(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()
    word = "".join(ch for ch in plain if ch.isalnum())
    return f"#{word}" if word else ""


def write_demo(request: CarouselIn, company: str, layers: list[dict]) -> CarouselDraft:
    copy = _DEMO[request.goal]
    topic = request.topic[:1].upper() + request.topic[1:]
    middle = [Slide(kind="content", headline=h, body=b) for h, b in copy["points"][: request.slides - 2]]

    identity = next((layer["facts"] for layer in layers if layer["id"] == "identity"), [])
    facts = [fact for fact in identity if not fact.startswith(_SYSTEM_FACT_PREFIXES)][:3]
    if facts and len(middle) >= 2:
        middle[-1] = Slide(kind="list", headline="Quem somos", bullets=[_clip(fact, 120) for fact in facts])

    cta_headline, cta_body = copy["cta"]
    slides = [
        Slide(kind="cover", headline=_clip(topic, 60), body=copy["hook"], emoji=copy["emoji"]),
        *middle,
        Slide(kind="cta", headline=cta_headline, body=cta_body, emoji="👉"),
    ]
    topic_tags = [_tag(word) for word in request.topic.split() if len(word) >= 5][:2]
    tags = list(dict.fromkeys(t for t in [*copy["tags"], _tag(company), *topic_tags] if t))
    return CarouselDraft(
        title=_clip(f"Exemplo: {topic}", 200),
        caption=f"{topic}\n{copy['caption']}\n\n{' '.join(tags)}",
        slides=slides,
    )
