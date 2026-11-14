"""Mira de demonstração: regras simples, usadas quando não há ANTHROPIC_API_KEY.

Devolve exatamente o mesmo formato da IA (AgentTurn v2 no chat com o dono, texto na sugestão para clientes), para a
interface não mudar. As ações são as mesmas da IA e passam pelo mesmo executor por código (níveis de autonomia, plano
e datas são decididos lá): o lembrete, a conta a pagar e a anotação do modo demonstração são de verdade. Nunca afirma
fatos da empresa que não estejam no cérebro, nunca diz que mandou, cobrou ou pagou nada e diz que é uma IA quando
perguntam.

Entende, por regras:
- quem é a Mira ("você é uma pessoa ou uma IA?", "com quem eu falo?"): a assistente virtual, uma inteligência
  artificial; no modo demonstração, só pedidos simples;
- lembretes e contas a pagar do dono ("me lembre de pagar o freelancer sexta", "R$ 1.200 pra Ana na quinta, dia 12",
  "todo dia 5 me lembra do aluguel", "amanhã às 9h", "daqui a 2 horas"), na hora de Brasília (as datas também pelo
  entendedor do motor antigo, app/services/parser_service.py); sem o dia, pergunta e espera a resposta;
- abrir telas ("quero ver meus lembretes", "abre o cérebro", "minhas notas");
- anotações no Cérebro, com ou sem "anota que": horários, taxa de entrega, pedido mínimo, endereço, WhatsApp, formas
  de pagamento, preços e o que um cliente prefere (em Clientes, que é interna);
- "corrige aí…" e "pode apagar…": acha a única informação do Cérebro que bate e usa correct_fact ou forget_fact; na
  dúvida, pergunta qual;
- "o que falta para …" (o cartão calculado pelo código) e, com sinceridade, o que ela ainda não faz (mandar mensagem a
  clientes, cobrar, mexer em dinheiro, publicar, emitir nota);
- as ideias de rotina do painel (cobrar, lembrar clientes, chamar quem sumiu, avaliações) e o link do site.

`layers` é o Cérebro da empresa, no formato de workspace_state.brain_layers. Sem ele, as regras que precisam ver o
Cérebro (corrigir, apagar, não duplicar o horário, responder o que a Mira sabe) mostram o caminho pela tela Cérebro
em vez de chutar.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import Field

from app.schemas.business import AgentTurn, Proposal, TurnAction, TurnGap
from app.services.business.company import SEGMENT_PHRASES, guess_segment_from_text
from app.services.business.workspace_state import PUBLIC_LAYERS
from app.services.parser_service import ParserService
from app.utils.datetime_utils import next_weekday_date, now_utc

URL_RE = re.compile(r"https?://[^\s]+|[\w-]+(\.[\w-]+)*\.(com|com\.br|net|app|site|io|br)(/[^\s]*)?", re.IGNORECASE)
TIMEZONE = ZoneInfo("America/Sao_Paulo")
DEFAULT_HOUR = 9  # o dono disse o dia e não a hora: 9h, como no roteiro de demonstração (e no roteiro da IA)

WEEKDAYS = {"segunda": 0, "terca": 1, "quarta": 2, "quinta": 3, "sexta": 4, "sabado": 5, "domingo": 6}
WEEKDAY_TITLES = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo")
WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_MONTHS = {
    "janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7, "agosto": 8,
    "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12,
}
# Onde o dono ensina, corrige e apaga (Rotinas espelha as rotinas aprovadas e fica de fora).
EDITABLE_LAYERS = ("identity", "channels", "customers", "finance")
DEMO_MODE = "Agora estou no modo demonstração, com a IA completa ainda desligada"
DEMO_LIMITS = "lembretes, contas a pagar, anotações no Cérebro, abrir uma tela e o que falta para cada coisa"


class DemoTurn(AgentTurn):
    """A resposta do modo demonstração. `pending` é o lembrete que ficou esperando o dia (ou o que lembrar), para a
    próxima mensagem completar; nunca vai para a tela."""

    pending: dict[str, Any] | None = Field(default=None, exclude=True)


# ---------- pessoa em perigo ----------
#
# A mesma regra das instruções da IA (app/prompts/owner_chat.md e customer_reply.md): quem diz que está em perigo ou
# pensando em se machucar não recebe uma frase da empresa. A resposta é curta, com cuidado, e indica ajuda de verdade: o
# CVV (188, de graça, 24 horas, ou cvv.org.br), numa emergência o SAMU (192) e, para quem está em perigo agora ou
# sendo ameaçado, a Polícia (190). Vem antes de qualquer outra regra.
# As expressões do dia a dia ("me matando de trabalhar", "morrer de rir") não contam.

_NOT_LITERAL = (
    r"(?!\s+(?:de|com)\s+(?:trabalh\w*|rir|riso|estud\w*|cansa\w*|fome|sede|sono|calor|frio|vergonha|saudade\w*|"
    r"inveja|tedio|raiva|medo|preguica|curiosidade|ansiedade|tanto|tanta|correr|corrida|academia|treino))"
)
_CRISIS = re.compile(
    r"\b(?:"
    rf"me mat(?:ar|o|ando|aria){_NOT_LITERAL}|suicid\w*|"
    r"tirar (?:a )?(?:minha )?(?:propria )?vida|acabar com (?:a )?minha vida|"
    r"(?:nao|nem) (?:quero|aguento|consigo|vale a pena) (?:mais )?viver|nao vejo (?:mais )?sentido em viver|"
    rf"(?:quero|queria|vontade de|prefiro|melhor eu|pensando em|penso em) morrer{_NOT_LITERAL}|"
    r"me (?:machucar|ferir|cortar|machuco|corto)\b(?! (?:o cabelo|a franja|do grupo))|"
    r"(?:sumir e |pensando em |penso em |vontade de |quero )acabar com tudo|"
    r"(?:estou|to|tou|estamos|me sinto|fiquei|ficamos) em perigo|"
    r"(?:corr(?:o|endo)|corremos) (?:risco|perigo) de vida|"
    r"(?:alguem|ele|ela) (?:quer|vai|ta|esta|tentou|tentando|ameacou|ameacando) me (?:matar|machucar|agredir|bater)"
    r")"
)
CRISIS_OWNER_REPLY = (
    "Sinto muito que você esteja passando por isso. Agora o mais importante é você: fale com o CVV, no telefone 188 "
    "(de graça, 24 horas), ou em cvv.org.br. Numa emergência, ligue para o SAMU, no 192. Se alguém estiver te "
    "ameaçando ou você estiver em perigo agora, ligue para a Polícia, no 190. Se quiser conversar mais, eu continuo "
    "aqui."
)
CRISIS_CUSTOMER_REPLY = (
    "Sinto muito que você esteja passando por isso. Você merece apoio agora: fale com o CVV, no telefone 188 (de graça, "
    "24 horas), ou em cvv.org.br. Numa emergência, ligue para o SAMU, no 192; se alguém estiver te ameaçando ou você "
    "estiver em perigo agora, ligue para a Polícia, no 190."
)


def in_crisis(text: str) -> bool:
    """A mensagem diz que a pessoa está em perigo ou pensando em se machucar?"""
    return bool(_CRISIS.search(_norm(text)))


# ---------- texto ----------

def _norm(text: str) -> str:
    return unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()


def _has(text: str, *words: str) -> bool:
    t = _norm(text)
    return any(w in t for w in words)


def _cap(text: str) -> str:
    text = " ".join(str(text).split()).strip(" .;:!?,-")
    return text[:1].upper() + text[1:] if text else text


def _sentence(text: str) -> str:
    """Uma frase com a primeira letra maiúscula e ponto no fim (sem duplicar a pontuação que já veio)."""
    text = " ".join(str(text).split()).strip(" ;:,-")
    if not text:
        return text
    text = text[:1].upper() + text[1:]
    return text if text[-1] in ".!?" else f"{text}."


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:] if text[:2] != text[:2].upper() else text


def _original_prefix(text: str, plain_end: int) -> str:
    """O trecho do texto original que corresponde aos primeiros `plain_end` caracteres sem acento."""
    count = 0
    for index, char in enumerate(text):
        if count >= plain_end:
            return text[:index]
        count += len(_norm(char)) if _norm(char) else 0
    return text


def _original(text: str, start: int, end: int) -> str:
    """O pedaço do texto original que corresponde a [start, end) do texto sem acento."""
    return text[len(_original_prefix(text, start)):len(_original_prefix(text, end))]


def _original_words(original: str) -> list[tuple[str, str]]:
    """(sem acento, como o dono escreveu) para cada palavra; nomes próprios ("João", no meio da frase) ficam com a
    maiúscula, o resto em minúsculas."""
    words = []
    for match in re.finditer(r"[\wÀ-ÿ]+", original):
        word = match.group(0)
        before = original[: match.start()].rstrip()
        proper = word[:1].isupper() and bool(before) and before[-1] not in ".!?:"
        words.append((_norm(word), word if proper else word.lower()))
    return words


def _restore_accents(plain_title: str, original: str) -> str:
    """Devolve os acentos, palavra por palavra e na ordem em que o dono escreveu ("às 15h de buscar as caixas" fica
    "buscar as caixas", sem pegar o "às" de antes)."""
    words, position, restored = _original_words(original), 0, []
    for word in plain_title.split():
        index = next((i for i in range(position, len(words)) if words[i][0] == word), None)
        if index is None:
            restored.append(word)
        else:
            restored.append(words[index][1])
            position = index + 1
    return " ".join(restored)


# Palavras que aparecem com maiúscula e não são nome de gente.
_BRAND_WORDS = frozenset(
    """pix whatsapp instagram facebook google maps ifood cerebro luvela mira rotinas conexoes cnpj cpf mei nfe nf-e
    nfse""".split()
)


def _has_proper_name(text: str) -> bool:
    """Um nome próprio no meio da frase ("o João", "a Joana Prado"), fora as marcas ("Pix", "WhatsApp")."""
    return any(word[:1].isupper() and plain not in _BRAND_WORDS for plain, word in _original_words(text))


_STOPWORDS = frozenset(
    """a o as os um uma uns umas de do da dos das em no na nos nas num numa por pelo pela pelos pelas para pra pro
    pras pros com sem e ou que se mas ja nao sim eu voce voces vc vcs ele ela eles elas gente me te lhe mim meu minha
    meus minhas seu sua seus suas nosso nossa nossos nossas isso isto aquilo esse essa esses essas este esta estes
    estas aquele aquela aqueles aquelas ai aqui la agora tambem so muito mais menos ate entao quando onde como qual
    quais quanto quanta quantos quantas eh sao foi era ser estar estao tem tenho temos tinha ter ha vai vou vamos faz
    fazer fazem fazemos pode podem posso poderia oi ola bom boa dia noite tarde obrigado obrigada favor tipo coisa
    coisas informacao informacoes anotacao anotacoes parte sobre sabe saber quero queria preciso precisa precisar
    gostaria ta to pois porque mesmo alguma algum algo tudo todo toda todos todas cada outro outra""".split()
)


def _singular(word: str) -> str:
    """Um plural simples vira singular ("cartões" e "cartão", "domingos" e "domingo" contam igual)."""
    if len(word) <= 4:
        return word
    if word.endswith(("oes", "aes")):
        return word[:-3] + "ao"
    if word.endswith("ns"):
        return word[:-2] + "m"
    if word.endswith("is") and len(word) > 5:
        return word[:-2] + "l"
    if word.endswith("es") and word[-3] in "rsz":
        return word[:-2]
    return word[:-1] if word.endswith("s") else word


def _tokens(text: str) -> list[str]:
    return [_singular(word) for word in re.findall(r"[a-z0-9]+", _norm(text))]


def _content(text: str, extra_stop: frozenset[str] = frozenset()) -> list[str]:
    """As palavras que dizem do que se trata (sem as de ligação, números e as de `extra_stop`), na ordem."""
    seen: list[str] = []
    for raw in re.findall(r"[a-z0-9]+", _norm(text)):
        word = _singular(raw)
        skip = {raw, word} & (_STOPWORDS | extra_stop)
        if skip or raw.isdigit() or len(raw) < 2 or word in seen:
            continue
        seen.append(word)
    return seen


def _same(a: str, b: str) -> bool:
    """A mesma palavra, com outra terminação ("entrega" e "entregamos", "instalar" e "instalação")."""
    if a == b:
        return True
    shorter = min(len(a), len(b))
    if shorter < 4:
        return False
    need = min(6, shorter)
    return a[:need] == b[:need]


def _overlap(query: list[str], target: list[str]) -> int:
    return sum(1 for word in query if any(_same(word, other) for other in target))


def _article(noun: str) -> str:
    first = _norm(noun.split()[0]) if noun.split() else ""
    if first.endswith("as"):
        return "as"
    if first.endswith("os"):
        return "os"
    return "a" if first.endswith(("a", "gem", "dade", "cao", "sao")) else "o"


# ---------- o Cérebro (no formato de workspace_state.brain_layers) ----------

@dataclass(frozen=True)
class _Fact:
    layer: str
    key: str | None
    text: str


def _facts(layers: list[dict] | None, *, public_only: bool = False) -> list[_Fact]:
    """As informações confirmadas. `public_only`: só o que pode ir para clientes (as camadas públicas, sem as
    marcadas como internas: a mesma regra da foto pública que a IA recebe)."""
    found: list[_Fact] = []
    for layer in layers or []:
        layer_id = layer.get("id")
        if layer_id not in EDITABLE_LAYERS or (public_only and layer_id not in PUBLIC_LAYERS):
            continue
        items = layer.get("items")
        if not isinstance(items, list):
            items = [{"text": text} for text in layer.get("facts") or []]
        for item in items:
            text = " ".join(str(item.get("text") or "").split())
            if not text or item.get("status", "confirmed") != "confirmed":
                continue
            if public_only and item.get("visibility", "public") != "public":
                continue
            key = item.get("key") if isinstance(item.get("key"), str) else None
            found.append(_Fact(layer_id, key, text))
    return found


# Do que trata cada informação: pelo lugar (a chave) ou pelas palavras.
_TOPIC_KEYS: dict[str, tuple[str, ...]] = {
    "hours": ("hours",),
    "minimum": ("order.minimum",),
    "delivery": ("delivery.area", "delivery.fee"),
    "delivery_time": ("delivery.time",),
    "address": ("address",),
    "whatsapp": ("contact",),
    "payment": ("payment",),
    "prices": ("prices", "services.prices", "price"),
    "menu": ("menu",),
    "area": ("service.area",),
    "booking": ("booking",),
    "policy": ("policy",),
    "quote": ("quote",),
}
_TOPIC_WORDS: dict[str, re.Pattern[str]] = {
    "hours": re.compile(r"\bhorarios?\b|\bfuncionamos\b|\babrimos\b|\bfechad[oa]s?\b|\bexpediente\b"),
    "minimum": re.compile(r"\b(?:pedido|valor|compra) minim[oa]\b|\bminimo (?:de|para|pra)\b"),
    "delivery": re.compile(r"\btaxa de entrega\b|\bentregamos\b|\bentrega gratis\b|\bfrete\b|\barea de entrega\b"),
    "delivery_time": re.compile(r"\btempo (?:de entrega|medio)\b|\b\d+\s*(?:a|-)\s*\d+\s*min"),
    "address": re.compile(r"^\s*(?:endereco|rua|avenida|av\.?|alameda|travessa|estrada|rodovia|praca)\b|\bendereco\b"),
    "whatsapp": re.compile(r"\b(?:whatsapp|zap|wpp|telefone|celular)\b"),
    "payment": re.compile(
        r"\bpix\b|\bcart(?:ao|oes)\b|\bcredito\b|\bdebito\b|\bdinheiro\b|\bboletos?\b|\bcheques?\b|\bparcel\w*|"
        r"\bvale[- ](?:refeicao|alimentacao)\b|\bforma(?:s)? de pagamento\b"
    ),
    "prices": re.compile(r"r\$\s*\d|\bprecos?\b|\breais\b"),
    "menu": re.compile(r"\bcardapio\b|\bmenu\b|\bsabores\b|\bpizzas?\b|\bpratos?\b|\blanches?\b"),
    "area": re.compile(r"\batend(?:emos|o) em\b|\bcidades?\b|\bregiao\b"),
    "booking": re.compile(r"\bagend\w*|\bmarcad[oa]s\b|\bantecedencia\b"),
    "policy": re.compile(r"\bcancel\w*|\bremarc\w*|\batraso\b|\btoleranc\w*|\bdesmarc\w*"),
    "quote": re.compile(r"\borcamentos?\b|\bvisita tecnica\b|\bsem compromisso\b"),
}


def _key_in(key: str | None, prefixes: tuple[str, ...]) -> bool:
    return bool(key) and any(key == prefix or key.startswith(prefix + ".") for prefix in prefixes)


def _about(fact: _Fact, topic: str) -> bool:
    return _key_in(fact.key, _TOPIC_KEYS[topic]) or bool(_TOPIC_WORDS[topic].search(_norm(fact.text)))


def _about_all(facts: list[_Fact], topic: str) -> list[_Fact]:
    return [fact for fact in facts if _about(fact, topic)]


# ---------- datas ("sexta", "dia 10", "amanhã às 15h") ----------

_AMOUNT = re.compile(
    r"(?:\b(?:de|no valor de|valor de|por)\s+)?(?:r\$\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?(\s*mil\b)?|"
    r"\b(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{2}))?\s*(mil\s+)?reais\b)"
)
_TIME_AT = re.compile(r"\b(?:as|a partir das|por volta das|la pelas|pelas)\s+(\d{1,2})(?:(?::|h)(\d{2}))?\s*(?:h|horas?)?\b")
_TIME_H = re.compile(r"\b(\d{1,2})h(\d{2})?\b")
_RELATIVE = re.compile(
    r"\b(?:daqui|dentro de|em)\s+(?:a\s+|uns\s+|umas\s+)?(\d+|uma|um|duas|dois|tres|meia)\s+"
    r"(hora|horas|minuto|minutos|dia|dias|semana|semanas)\b"
)
_HOURS_RANGE = re.compile(
    r"\b(?:das|de)\s+(\d{1,2})(?:(?::|h)(\d{2}))?\s*h?\s+(?:as|a|ate)\s+(\d{1,2})(?:(?::|h)(\d{2}))?\s*h?\b"
)
_LEADING_DATE = re.compile(
    r"^\s*(?:na|no|nesta|neste|esta|este|proxima|proximo|todo|toda|todos|todas|dia|amanha|hoje|depois|daqui|"
    r"segunda|terca|quarta|quinta|sexta|sabado|domingo|as|em)\b"
)
_DATE_WORDS = re.compile(
    r"\b(?:hoje(?: mais tarde)?|depois de amanha|amanha|semana que vem|mais tarde|(?:na|no|nesta|neste|esta|este|"
    r"proxima|proximo)\s+(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)(?:-feira)?|(?:segunda|terca|quarta|"
    r"quinta|sexta|sabado|domingo)(?:-feira)?(?:\s+que\s+vem)?|tod[oa]s?\s+(?:os\s+|as\s+)?(?:santo\s+)?(?:dias?|mes|"
    r"meses|ano|anos|semana|semanas|segunda|terca|quarta|quinta|sexta|sabado|domingo)s?(?:\s+\d{1,2})?|"
    r"(?:no\s+|o\s+)?dia\s+\d{1,2}(?:\s+de\s+(?:cada\s+mes|todo\s+mes|janeiro|fevereiro|marco|abril|maio|junho|julho|"
    r"agosto|setembro|outubro|novembro|dezembro))?|\d{1,2}\s+de\s+(?:janeiro|fevereiro|marco|abril|maio|junho|julho|"
    r"agosto|setembro|outubro|novembro|dezembro)|\d{1,2}/\d{1,2}(?:/\d{2,4})?|"
    r"(?:daqui|dentro de)\s+(?:a\s+)?(?:\d+|uma|um|duas|dois|tres|meia)\s+(?:horas?|minutos?|dias?|semanas?)|"
    r"em\s+(?:\d+|uma|um|duas|dois|tres|meia)\s+(?:horas?|minutos?|dias?|semanas?)|de manha(?: cedo)?|"
    r"pela manha|cedinho|bem cedo|a tarde|de tarde|a noite|de noite|cedo|fim do dia|final do dia|"
    r"(?:no\s+)?fim da tarde|nesse dia(?: mesmo)?|neste dia|mensalmente|semanalmente|diariamente|anualmente)\b"
)
_WORD_NUMBERS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3}


def _local(now: datetime) -> datetime:
    return now.astimezone(TIMEZONE)


def _time_of(text: str) -> time | None:
    """A hora dita: "às 15h", "15h30", "às 9", "meio-dia". Sem hora, None."""
    if "meio-dia" in text or "meio dia" in text:
        return time(12, 0)
    for pattern in (_TIME_AT, _TIME_H):
        match = pattern.search(text)
        if match:
            hour, minute = int(match.group(1)), int(match.group(2) or 0)
            if hour <= 23 and minute <= 59:
                return time(hour, minute)
    return None


def _period_time(text: str) -> time | None:
    """O período sem a hora exata ("de manhã cedo" é 8h, "à tarde" é 14h, "à noite" é 19h)."""
    if re.search(r"\bcedinho\b|\bbem cedo\b|\bde manha cedo\b|\bcedo\b", text):
        return time(8, 0)
    if re.search(r"\bfim do dia\b|\bfinal do dia\b|\bfim da tarde\b", text):
        return time(18, 0)
    if re.search(r"\ba noite\b|\bde noite\b", text):
        return time(19, 0)
    if re.search(r"\ba tarde\b|\bde tarde\b", text):
        return time(14, 0)
    return None


def _parser(current: datetime) -> ParserService:
    parser = ParserService()
    parser.now_provider = lambda: current
    return parser


def _repeat_of(text: str) -> tuple[str, int | None, int | None]:
    """A repetição pedida: (none|daily|weekly|monthly|yearly, dia do mês, dia da semana)."""
    monthly = re.search(r"\btodo (?:santo )?dia (\d{1,2})\b|\bdia (\d{1,2}) de (?:todo|cada) mes\b", text)
    if monthly:
        day = int(monthly.group(1) or monthly.group(2))
        if 1 <= day <= 31:
            return "monthly", day, None
    weekly = re.search(r"\btod[ao]s? (?:as |os )?(segunda|terca|quarta|quinta|sexta|sabado|domingo)s?\b", text)
    if weekly:
        return "weekly", None, WEEKDAYS[weekly.group(1)]
    if re.search(r"\btoda semana\b|\bsemanalmente\b", text):
        return "weekly", None, None
    if re.search(r"\btodo dia\b|\btodos os dias\b|\bdiariamente\b", text):
        return "daily", None, None
    if re.search(r"\btodo mes\b|\bmensalmente\b", text):
        return "monthly", None, None
    if re.search(r"\btodo ano\b|\banualmente\b", text):
        return "yearly", None, None
    return "none", None, None


def _next_month_day(today: date, day: int) -> date:
    """A próxima vez do "todo dia N", a partir de hoje. Num mês sem o dia N vale o último dia dele ("todo dia 31" pedido
    em fevereiro cai no dia 28, como a repetição do lembrete faz nos meses seguintes), em vez de pular o mês."""
    year, month = today.year, today.month
    for _ in range(13):
        following = date(year + (month == 12), month % 12 + 1, 1)
        candidate = date(year, month, min(day, (following - timedelta(days=1)).day))
        if candidate >= today:
            return candidate
        year, month = following.year, following.month
    return today


def _explicit_date(plain: str, today: date) -> date | None:
    """"20/12", "dia 20 de dezembro", "20 de dezembro": a data com o mês (a próxima vez que ela vier)."""
    match = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", plain)
    if match:
        day, month = int(match.group(1)), int(match.group(2))
        year = int(match.group(3)) if match.group(3) else None
        if year is not None and year < 100:
            year += 2000
    else:
        named = re.search(r"\b(?:dia\s+)?(\d{1,2})\s+de\s+(" + "|".join(_MONTHS) + r")\b", plain)
        if not named:
            return None
        day, month, year = int(named.group(1)), _MONTHS[named.group(2)], None
    for candidate_year in [year] if year else [today.year, today.year + 1]:
        try:
            candidate = date(candidate_year, month, day)
        except ValueError:
            return None
        if year or candidate >= today:
            return candidate
    return None


def _relative(plain: str, current: datetime, at: time | None) -> datetime | None:
    """"daqui a 2 horas", "em 30 minutos", "daqui a 3 dias", "daqui a meia hora"."""
    match = _RELATIVE.search(plain)
    if not match:
        return None
    raw, unit = match.group(1), match.group(2)
    if raw == "meia":
        return current + timedelta(minutes=30) if unit.startswith("hora") else None
    amount = int(raw) if raw.isdigit() else _WORD_NUMBERS.get(raw)
    if amount is None:
        return None
    if unit.startswith("hora"):
        return current + timedelta(hours=amount)
    if unit.startswith("minuto"):
        return current + timedelta(minutes=amount)
    days = amount * (7 if unit.startswith("semana") else 1)
    return datetime.combine(current.date() + timedelta(days=days), at or time(DEFAULT_HOUR, 0), tzinfo=TIMEZONE)


def when_from_text(text: str, now: datetime | None = None, *, at: time | None = None) -> tuple[datetime | None, str]:
    """A data e a hora de um pedido ("sexta", "dia 10 às 15h", "daqui a 2 horas", "todo dia 5"), na hora de Brasília,
    e a repetição. Sem dia, (None, repetição). `at`: a hora já dita antes, para quando a mensagem só traz o dia. Usa
    o entendedor de datas do motor antigo para "amanhã", "sexta que vem" e "dia 10"."""
    current = _local(now or now_utc())
    plain = _norm(text)
    repeat, month_day, weekday = _repeat_of(plain)
    said = _time_of(plain) or _period_time(plain) or at
    relative = _relative(plain, current, said)
    if relative is not None:
        return relative, repeat
    parser = _parser(current)
    moment_at = said or time(DEFAULT_HOUR, 0)
    explicit = _explicit_date(plain, current.date())
    target: date | None
    if explicit is not None:
        target = explicit
    elif re.search(r"\bdepois de amanha\b", plain):
        target = current.date() + timedelta(days=2)
    elif month_day is not None:
        target = _next_month_day(current.date(), month_day)
    elif weekday is not None:
        target = next_weekday_date(current.date(), weekday)
    elif repeat == "daily" and not parser.extract_date_part(plain, current):
        target = current.date()
    else:
        target = parser.extract_date_part(plain, current)
    if target is None:
        return None, repeat
    moment = datetime.combine(target, moment_at, tzinfo=TIMEZONE)
    if moment <= current and "hoje" not in plain and explicit is None:
        # "sexta" dito numa sexta depois da hora, "todo dia 8" no dia 8 à noite: a próxima vez que esse dia vier.
        if month_day is not None:
            nxt = _next_month_day(target + timedelta(days=1), month_day)
            moment = datetime.combine(nxt, moment_at, tzinfo=TIMEZONE)
        elif repeat == "daily":
            moment += timedelta(days=1)
        elif any(name in plain for name in WEEKDAYS):
            moment += timedelta(days=7)
    if re.search(r"\bum dia antes\b|\b1 dia antes\b|\bna vespera\b", plain):
        moment -= timedelta(days=1)
    return moment, repeat


# ---------- lembretes e contas a pagar do dono ----------

# "me lembre de…", "me avisa de…", "lembre-me de…", "não me deixa esquecer de…": um lembrete para o próprio dono
# (nunca para clientes). O conector que vem depois ("do aluguel") fica guardado para o título não perder o artigo.
_REMINDER_TRIGGER = re.compile(
    r"\b(?:me\s+(?:lembre|lembra|lembrar|avise|avisa|avisar|cobre|cobra|cobrar)|lembre-me|lembra-me|avise-me|"
    r"nao\s+me\s+(?:deixe|deixa)\s+esquecer|(?:cria|crie|criar|faz|faca|marca|marque|novo)\s+(?:um\s+)?lembrete|"
    r"(?:preciso|tenho que)\s+(?:me\s+)?lembrar)"
    r"(?:\s+(?P<prep>de|do|da|dos|das|para|pra|que))?\b\s*"
)
_NOTE_TRIGGER = re.compile(
    r"\b(?:anota|anote|anotar|guarda|guarde|grava|grave|registra|registre|salva|salve|lembra|lembre)"
    r"(?:\s+(?:ai|aqui|no cerebro))?\s+que\b\s*"
)
# "Anota nosso WhatsApp: (19) 99876-5432" (sem o "que"), só no começo da mensagem.
_NOTE_PLAIN = re.compile(
    r"^\s*(?:por favor,?\s*)?(?:anota|anote|anotar|guarda|guarde|registra|registre|salva|salve)"
    r"(?:\s+(?:ai|aqui|no cerebro|pra mim|para mim))?\s*[:,-]?\s+(?=\S)"
)
_BILL_NOUN = re.compile(
    r"^(?:o |a |os |as )?(?:aluguel|conta|contas|boleto|boletos|fatura|parcela|parcelas|imposto|impostos|das|iptu|"
    r"ipva|condominio|mensalidade|salario|internet|luz|agua|energia|seguro|financiamento|emprestimo)\b"
)
_PAY_WORDS = re.compile(r"\b(?:pagar|pague|pago|pagamento|conta|contas|boleto|parcela|aluguel|fatura)\b|r\$")
_TRAILING_JUNK = re.compile(
    r"\s*(?:\b(?:que|com|cujo)\s+(?:vence|vencimento|vencem)\b.*|\b(?:vence|vencendo|vencimento|vencer)\b.*)$"
)
# "um dia antes do vencimento do IPTU": sai o "um dia antes", fica o que lembrar (o IPTU).
_BEFORE_DUE = re.compile(
    r"\b(?:um|1)\s+dia\s+antes\b(?:\s+d[oa]s?)?(?:\s+(?:vencimento|pagamento|prazo)\b(?:\s+d[oa]s?)?)?|\bna vespera\b"
    r"(?:\s+d[oa]s?)?(?:\s+(?:vencimento|pagamento|prazo)\b(?:\s+d[oa]s?)?)?|\bno vencimento\b(?:\s+d[oa]s?)?"
)
_LEAD_WORDS = r"(?:de|do|da|dos|das|que|e)"
_TAIL_WORDS = r"(?:de|do|da|dos|das|no|na|nos|nas|em|as|a|o|e|pra|para|pro|com|tipo|por|que|mais ou menos|por favor)"
_PAYEE_NAME = re.compile(
    r"\b(pra|pro|para|ao|à)\s+(?:(o|a|os|as)\s+)?((?:[A-ZÀ-Ý][\wÀ-ÿ.&'-]*)(?:\s+(?:(?:de|da|do|dos|das|e)\s+)?"
    r"[A-ZÀ-Ý][\wÀ-ÿ.&'-]*)*)"
)
_PAYEE_WORD = re.compile(
    r"\b(pra|pro|para|ao)\s+(?:(o|a)\s+)?((?:fornecedor|fornecedora|freelancer|freela|motoboy|contador|contadora|"
    r"imobiliaria|imobiliária|proprietario|proprietário|proprietaria|proprietária|eletricista|encanador|pedreiro|"
    r"diarista|funcionario|funcionário|funcionaria|funcionária|banco|prefeitura)(?:\s+(?:de|do|da)\s+[a-zà-ÿ]+)?)\b",
    re.IGNORECASE,
)
_NOT_NAMES = frozenset(list(WEEKDAYS) + list(_MONTHS) + ["hoje", "amanha", "pix", "dia", "r", "whatsapp", "instagram"])
ASK_WHEN = "Para quando eu marco?"
ASK_WHAT = "Do que eu devo te lembrar"
WHEN_SUGGESTIONS = ["Amanhã, 9h", "Sexta, 9h", "Segunda, 9h"]


def _amount_cents(plain: str) -> int | None:
    match = _AMOUNT.search(plain)
    if not match:
        return None
    if match.group(1):
        reais, cents, thousand = match.group(1), match.group(2), match.group(3)
    else:
        reais, cents, thousand = match.group(4), match.group(5), match.group(6)
    value = int(reais.replace(".", "")) * 100 + int(cents or 0)
    return value * 1000 if thousand else value


def _clean_clause(clause: str) -> str:
    plain = _norm(clause)
    plain = _AMOUNT.sub(" ", plain)
    plain = _DATE_WORDS.sub(" ", plain)
    plain = _TIME_AT.sub(" ", plain)
    plain = _TIME_H.sub(" ", plain)
    plain = re.sub(r"\b(?:meio[- ]dia|por volta das|la pelas)\b", " ", plain)
    plain = _BEFORE_DUE.sub(" ", plain)
    plain = " ".join(plain.split())
    plain = _TRAILING_JUNK.sub("", plain)
    plain = re.sub(r"^(?:eu\s+)?(?:preciso|tenho que|tenho de|vou ter que|devo)\s+", "", plain)
    for _ in range(3):
        plain = plain.strip(" ,.;:!?-")
        plain = re.sub(rf"^{_LEAD_WORDS}\s+|\s+{_TAIL_WORDS}$", "", plain)
    plain = plain.strip(" ,.;:!?-")
    # Sobrou só palavra de ligação ("Dia 25, de manhã cedo, tipo 8h"): não há o que lembrar.
    return "" if re.fullmatch(rf"(?:\b{_TAIL_WORDS}\b|[\s,.;:!?-])*", plain) else plain


def _payee(text: str) -> str | None:
    """A quem pagar: "pra Ana", "para a Distribuidora Cosméticos Sul", "pro fornecedor de queijo"."""
    for match in _PAYEE_NAME.finditer(text):
        words = match.group(3).strip(" .,").split()
        while words and _norm(words[-1]) in _NOT_NAMES | {"de", "da", "do", "dos", "das", "e"}:
            words.pop()
        if words and _norm(words[0]) not in _NOT_NAMES:
            return " ".join(words)[:80]
    match = _PAYEE_WORD.search(text)
    return match.group(3).strip()[:80] if match else None


def _title_from_clause(clause: str, payable: bool = False, prep: str | None = None) -> str:
    """O que lembrar, nas palavras do dono e com os acentos dele ("pagar a conta de luz", "o aluguel", "pagar a Ana")."""
    title = _restore_accents(_clean_clause(clause), clause)
    if not title:
        return ""
    plain = _norm(title)
    if payable:
        if re.match(r"^(?:pra|pro|para|ao|à)\s", plain):
            title = f"pagar {title}"
        title = re.sub(r"^(pagar)\s+(?:pra|para a|para)\s+", r"\1 a ", title, flags=re.IGNORECASE)
        title = re.sub(r"^(pagar)\s+(?:pro|para o)\s+", r"\1 o ", title, flags=re.IGNORECASE)
    else:
        title = re.sub(r"^(?:pra|para|pro)\s+", "", title, flags=re.IGNORECASE)
    plain = _norm(title)
    article = {"do": "o", "da": "a", "dos": "os", "das": "as"}.get(prep or "")
    if article and not re.match(r"^(?:o|a|os|as|um|uma)\b", plain):
        title, plain = f"{article} {title}", f"{article} {plain}"
    if _BILL_NOUN.match(plain):
        title = f"pagar {title}"
    return title[:160]


def _de(title: str) -> str:
    """"de" na frente do título, com a contração do português ("do aluguel", "da conta", "de pagar a Ana")."""
    for article, joined in (("os ", "dos "), ("as ", "das "), ("o ", "do "), ("a ", "da ")):
        if title.startswith(article):
            return joined + title[len(article):]
    return f"de {title}"


@dataclass
class _Reminder:
    title: str
    moment: datetime | None
    repeat: str
    amount: int | None
    payee: str | None
    at: time | None  # a hora dita quando o dia ficou faltando


def _split_tail(tail: str) -> list[str]:
    """"comprar papel A4 amanhã às 9h e de pagar o motoboy sexta às 18h" vira dois pedidos."""
    plain = _norm(tail)
    cuts = list(re.finditer(r"\s*,?\s+e\s+(?:tambem\s+)?(?=(?:de|do|da|dos|das|que)\s)", plain))
    if not cuts:
        return [tail]
    pieces, start = [], 0
    for cut in cuts:
        pieces.append(_original(tail, start, cut.start()))
        start = cut.end()
    pieces.append(_original(tail, start, len(plain)))
    return [piece for piece in pieces if piece.strip()]


def _head_when(head: str, now: datetime, at: time | None) -> tuple[datetime | None, str]:
    """A data dita antes do "me lembre": "Sexta, me lembre de…" e "A conta vence dia 20, me avisa nesse dia". Um "hoje"
    no meio ("Contratei um freelancer hoje, me lembre…") conta o que aconteceu: não é para hoje."""
    plain = _norm(head)
    if not plain.strip():
        return None, "none"
    if _LEADING_DATE.match(plain):
        return when_from_text(head, now, at=at)
    return when_from_text(re.sub(r"\bhoje\b", " ", plain), now, at=at)


def _parse_reminders(text: str, now: datetime) -> list[_Reminder]:
    """Os lembretes do pedido (até 3), cada um com o título nas palavras do dono, a data, a repetição e o valor."""
    plain = _norm(text)
    trigger = _REMINDER_TRIGGER.search(plain)
    if trigger is not None:
        head = text[: len(_original_prefix(text, trigger.start()))]
        tail = text[len(_original_prefix(text, trigger.end())):]
        prep = trigger.group("prep")
    else:
        head, tail, prep = "", text, None
    tail = re.split(r"(?<=[.!?])\s|\n", tail, maxsplit=1)[0]
    mentioned = re.search(r"\b(um|uma)\s+([a-z]+)\b", _norm(head))
    pieces = _split_tail(tail)[:3]
    found: list[_Reminder] = []
    for index, piece in enumerate(pieces):
        piece_plain = _norm(piece)
        wants_money = bool(_PAY_WORDS.search(piece_plain) or (len(pieces) == 1 and _PAY_WORDS.search(plain)))
        amount = _amount_cents(piece_plain) if wants_money else None
        if amount is None and wants_money and len(pieces) == 1:
            amount = _amount_cents(plain)
        title = _title_from_clause(piece, amount is not None, prep if index == 0 else None)
        if not title and head.strip():
            # "A conta de luz vence dia 20, me avisa nesse dia": o que lembrar veio antes do "me avisa".
            title = _title_from_clause(head, amount is not None)
        if mentioned:
            article = "o" if mentioned.group(1) == "um" else "a"
            word = _restore_accents(mentioned.group(2), head)
            title = re.sub(r"\b(ele|ela)\b", f"{article} {word}", title)
        payee = None
        if amount is not None:
            payee = _payee(piece) or (_payee(text) if len(pieces) == 1 else None)
        moment, repeat = when_from_text(piece, now)
        at = _time_of(piece_plain) or _period_time(piece_plain)
        found.append(_Reminder(title, moment, repeat, amount, payee, at))
    if found and all(item.moment is None for item in found):
        when, repeat = _head_when(head, now, found[0].at)
        if when is not None:
            for item in found:
                item.moment = when
                item.repeat = repeat if item.repeat == "none" else item.repeat
    elif len(found) > 1:
        # "me lembra de comprar pão e de pagar a luz amanhã": quem ficou sem data usa a do outro.
        known = next(item for item in found if item.moment is not None)
        for item in found:
            if item.moment is None:
                item.moment, item.repeat = known.moment, known.repeat
    return found


def _reminder_action(item: _Reminder) -> TurnAction:
    assert item.moment is not None
    action_type = "create_payable" if item.amount is not None else "create_reminder"
    return TurnAction(
        type=action_type,
        title=item.title,
        due_at=item.moment.astimezone(TIMEZONE).strftime("%Y-%m-%dT%H:%M"),
        repeat=item.repeat,
        amount_cents=item.amount,
        payee=item.payee if action_type == "create_payable" else None,
    )


def _reminder_turn(title: str, moment: datetime, repeat: str, amount: int | None, payee: str | None = None) -> DemoTurn:
    item = _Reminder(title, moment, repeat, amount, payee, None)
    return DemoTurn(reply=f"Entendi: lembrar você {_de(title)}.", actions=[_reminder_action(item)])


def _hour_text(moment: time) -> str:
    return f"{moment.hour}h{moment.minute:02d}" if moment.minute else f"{moment.hour}h"


def _when_suggestions(at: time | None, now: datetime, *, today: bool = False) -> list[str]:
    current = _local(now)
    if at is None and not today:
        return list(WHEN_SUGGESTIONS)
    later = at or time(18, 0)  # "vence hoje": hoje no fim do dia, antes de o banco fechar
    other = _hour_text(at) if at else "9h"
    options = [f"Hoje, {_hour_text(later)}"] if datetime.combine(current.date(), later, tzinfo=TIMEZONE) > current else []
    options += [f"Amanhã, {other}", f"Segunda, {other}" if current.weekday() == 4 else f"Sexta, {other}"]
    return options[:3]


def _pending(item: _Reminder) -> dict[str, Any]:
    pending: dict[str, Any] = {"type": "create_reminder", "title": item.title, "amountCents": item.amount}
    if item.payee:
        pending["payee"] = item.payee
    if item.at is not None:
        pending["at"] = item.at.strftime("%H:%M")
    return pending


def _ask_when(item: _Reminder, now: datetime, intro: str | None = None, *, today: bool = False) -> DemoTurn:
    lead = intro or f"Combinado: lembrar você {_de(item.title)}."
    return DemoTurn(
        reply=f"{lead} {ASK_WHEN}", suggestions=_when_suggestions(item.at, now, today=today), pending=_pending(item)
    )


def _ask_what(moment: datetime, repeat: str) -> DemoTurn:
    local = moment.astimezone(TIMEZONE)
    when = f"{WEEKDAY_TITLES[local.weekday()].lower()}, {local.day:02d}/{local.month:02d}, às {_hour_text(local.time())}"
    pending = {
        "type": "create_reminder",
        "title": None,
        "amountCents": None,
        "dueAt": local.strftime("%Y-%m-%dT%H:%M"),
        "repeat": repeat,
    }
    return DemoTurn(reply=f"{ASK_WHAT} ({when})?", pending=pending)


def _reminders_turn(text: str, now: datetime) -> DemoTurn:
    items = _parse_reminders(text, now)
    if not items or not items[0].title:
        moment, repeat = when_from_text(text, now)
        if moment is not None:
            return _ask_what(moment, repeat)
        return DemoTurn(reply="Claro! Do que eu devo te lembrar, e quando?")
    missing = [item for item in items if item.moment is None]
    if missing:
        return _ask_when(missing[0], now)
    said = " e ".join(_de(item.title) for item in items)
    return DemoTurn(reply=f"Entendi: lembrar você {said}.", actions=[_reminder_action(item) for item in items])


def _payable_statement(text: str, plain: str) -> bool:
    """"Preciso pagar R$ 1.200 pra Ana na quinta, dia 12", "A conta de luz de R$ 487,30 vence dia 20": uma conta do
    próprio dono (nunca uma cobrança de cliente)."""
    if _amount_cents(plain) is None or plain.rstrip().endswith("?"):
        return False
    if re.search(r"\bcobr\w*|\breceber\b|\bdevendo\b|\bme deve\b|\bdeve\b|\bfiado\b", plain):
        return False
    if re.search(r"\b(?:pagar|pago|pagamento|vence|vencimento|vencer|vencendo|boleto|fatura|parcela|aluguel)\b", plain):
        return True
    return _payee(text) is not None and when_from_text(text)[0] is not None


def awaiting_reminder(turn: AgentTurn, text: str) -> dict[str, Any] | None:
    """O lembrete que ficou esperando o dia (ou o que lembrar), para a próxima mensagem completar."""
    pending = getattr(turn, "pending", None)
    if turn.actions or not isinstance(pending, dict):
        return None
    return dict(pending)


def _complete_pending(awaiting: dict[str, Any], text: str, now: datetime) -> DemoTurn | None:
    """A resposta para "Para quando eu marco?" (o dia) ou para "Do que eu devo te lembrar?" (o que lembrar)."""
    if awaiting.get("type") != "create_reminder":
        return None
    amount = awaiting.get("amountCents") if isinstance(awaiting.get("amountCents"), int) else None
    payee = awaiting.get("payee") if isinstance(awaiting.get("payee"), str) else None
    title = awaiting.get("title")
    if isinstance(title, str) and title:
        if _REMINDER_TRIGGER.search(_norm(text)) and any(item.title for item in _parse_reminders(text, now)):
            return None  # "Me lembra de ligar pro João amanhã": um pedido novo, não a resposta do anterior
        at = None
        if isinstance(awaiting.get("at"), str):
            try:
                at = time.fromisoformat(awaiting["at"])
            except ValueError:
                at = None
        when, repeat = when_from_text(text, now, at=at)
        return _reminder_turn(title, when, repeat, amount, payee) if when is not None else None
    due = awaiting.get("dueAt")
    plain = _norm(text)
    if not isinstance(due, str) or "?" in text or len(plain.split()) > 12 or _is_other_request(plain):
        return None
    try:
        moment = datetime.fromisoformat(due).replace(tzinfo=TIMEZONE)
    except ValueError:
        return None
    payable = _amount_cents(plain) is not None and bool(_PAY_WORDS.search(plain))
    what = _title_from_clause(text, payable)
    if not what:
        return None
    repeat = awaiting.get("repeat") if awaiting.get("repeat") in ("none", "daily", "weekly", "monthly", "yearly") else "none"
    amount, payee = (_amount_cents(plain), _payee(text)) if payable else (None, None)
    return _reminder_turn(what, moment, str(repeat), amount, payee)


def _is_other_request(plain: str) -> bool:
    return bool(
        _REQUIREMENTS_TRIGGER.search(plain)
        or _FORGET_TRIGGER.search(plain)
        or _CORRECT_TRIGGER.search(plain)
        or _screen_for(plain)
        or _ASKS_IF_HUMAN.search(plain)
        or _NOTE_TRIGGER.search(plain)
    )


# ---------- horários (o que o dono conta e o que já está no Cérebro) ----------

@dataclass(frozen=True)
class _Day:
    open: time | None = None
    close: time | None = None
    closed: bool = False


_DAY = r"(segunda|terca|quarta|quinta|sexta|sabado|domingo)s?(?:-feira)?"
_DAY_RANGE = re.compile(rf"\b(?:de\s+|das\s+)?{_DAY}\s+(?:a|ate)\s+(?:o\s+|a\s+)?{_DAY}\b")
_DAY_SINGLE = re.compile(rf"\b{_DAY}\b")
_ALL_DAYS = re.compile(r"\btodos os dias\b|\btodo dia\b|\bdiariamente\b|\bde domingo a domingo\b")
_WEEK_DAYS = re.compile(r"\bdias (?:de semana|uteis)\b|\bdurante a semana\b|\bdia de semana\b")
_WEEKEND = re.compile(r"\bfins? de semana\b|\bfinais de semana\b|\bfinal de semana\b")
_CLOSED = re.compile(
    r"\bfechad[oa]s?\b|\bnao (?:abre|abrimos|abrem|atende|atendemos|atendo|funciona|funcionamos|trabalha|"
    r"trabalhamos|tem expediente)\b|\bfolga\b"
)
_T = r"(\d{1,2})(?:(?::|h)(\d{2}))?(?![.,]?\d)"
_SPAN = re.compile(rf"\b(?:das\s+|de\s+)?{_T}\s*(?:h|hs|horas)?\s*(?:as|a|ate|-)\s*{_T}\s*(?:h|hs|horas)?(?!\w)")
_UNTIL = re.compile(
    rf"\b(?:ate\s+(?:as\s+|a\s+)?|fecha(?:mos|m)?\s+(?:as\s+)?){_T}\s*(?:h|hs|horas)?(?!\w)|\bate\s+(?:o\s+)?meio[- ]dia\b"
)
_FROM = re.compile(rf"\b(?:a partir das|a partir de|desde as|abre as|abrimos as|abrem as)\s+{_T}\s*(?:h|hs|horas)?(?!\w)")
_HOURS_CLAUSES = re.compile(
    r";|\.\s+|\s+e\s+(?=(?:no |na |nos |nas |aos |as |o |a )?(?:segunda|terca|quarta|quinta|sexta|sabado|domingo|"
    r"fins? de semana|final de semana))|,\s*(?=(?:e\s+)?(?:no |na |nos |nas |aos |as |o |a )?(?:segunda|terca|quarta|"
    r"quinta|sexta|sabado|domingo)s?\b)"
)
_HOURS_CONTEXT = re.compile(
    r"\bhorario|\babr(?:e|em|imos|o)\b|\baberto|\bfuncion|\batend(?:e|em|emos|o)\b|\bfech|\bexpediente\b|"
    r"\btrabalh(?:a|amos|o)\b|\b(?:vai|vamos|fica|ficamos|vou) ate\b|\bnao abr"
)


def _clock(hour: str, minute: str | None) -> time | None:
    h, m = int(hour), int(minute or 0)
    return time(h, m) if h <= 23 and m <= 59 else None


def _wrap(first: int, last: int) -> list[int]:
    return list(range(first, last + 1)) if first <= last else list(range(first, 7)) + list(range(0, last + 1))


def _clause_days(plain: str) -> list[int]:
    if _ALL_DAYS.search(plain):
        return list(range(7))
    days: set[int] = set()
    rest = plain
    for match in _DAY_RANGE.finditer(plain):
        days |= set(_wrap(WEEKDAYS[match.group(1)], WEEKDAYS[match.group(2)]))
        rest = rest.replace(match.group(0), " ")
    if _WEEK_DAYS.search(rest):
        days |= {0, 1, 2, 3, 4}
    if _WEEKEND.search(rest):
        days |= {5, 6}
    days |= {WEEKDAYS[match.group(1)] for match in _DAY_SINGLE.finditer(rest)}
    return sorted(days)


def _clause_hours(plain: str) -> tuple[_Day | None, bool]:
    """O horário de um pedaço e se ele é confuso (dois intervalos, como "das 8h às 12h e das 14h às 18h")."""
    if _CLOSED.search(plain):
        return _Day(closed=True), False
    spans = list(_SPAN.finditer(plain))
    if spans:
        opening, closing = _clock(spans[0].group(1), spans[0].group(2)), _clock(spans[0].group(3), spans[0].group(4))
        if opening is None or closing is None:
            return None, True
        return _Day(opening, closing), len(spans) > 1
    until, start = _UNTIL.search(plain), _FROM.search(plain)
    if not until and not start:
        return None, False
    closing = (_clock(until.group(1), until.group(2)) if until.group(1) else time(12, 0)) if until else None
    opening = _clock(start.group(1), start.group(2)) if start else None
    return _Day(opening, closing), False


def _hours_model(text: str) -> tuple[dict[int, _Day], bool] | None:
    """O horário de um texto, dia a dia ({5: das 9h às 13h}), e se sobrou um pedaço que não deu para ler com certeza.
    None: não é um horário (nenhum dia com hora)."""
    model: dict[int, _Day] = {}
    loose = False
    waiting: list[int] = []
    for raw in _HOURS_CLAUSES.split(_norm(text)):
        clause = raw.strip(" ,.;:")
        if not clause:
            continue
        days = _clause_days(clause)
        hours, confusing = _clause_hours(clause)
        loose = loose or confusing
        if days and hours is None:
            waiting.extend(days)  # "terça, quarta e quinta das 9h às 18h": os dias vêm antes da hora
            continue
        if hours is not None and not (days or waiting):
            loose = True  # uma hora sem dia
            continue
        if hours is not None:
            for day in waiting + days:
                model[day] = hours
            waiting = []
    if waiting:
        loose = True
    return (model, loose) if model else None


def _day_text(day: _Day) -> str:
    if day.closed:
        return "fechado"
    if day.open and day.close:
        return f"{_hour_text(day.open)} às {_hour_text(day.close)}"
    if day.close:
        return f"até {_hour_text(day.close)}"
    return f"a partir das {_hour_text(day.open)}" if day.open else ""


def _runs(model: dict[int, _Day]) -> list[tuple[int, int, _Day]]:
    days, runs, index = sorted(model), [], 0
    while index < len(days):
        end = index
        while end + 1 < len(days) and days[end + 1] == days[end] + 1 and model[days[end + 1]] == model[days[index]]:
            end += 1
        runs.append((days[index], days[end], model[days[index]]))
        index = end + 1
    return runs


def _render_hours(model: dict[int, _Day]) -> str:
    """"Segunda a sexta, 8h às 18h; sábado, até 14h"."""
    parts = []
    for number, (first, last, day) in enumerate(_runs(model)):
        if first == 0 and last == 6:
            label = "Todos os dias"
        elif first == last:
            label = WEEKDAY_TITLES[first]
        elif last == first + 1:
            label = f"{WEEKDAY_TITLES[first]} e {WEEKDAY_TITLES[last].lower()}"
        else:
            label = f"{WEEKDAY_TITLES[first]} a {WEEKDAY_TITLES[last].lower()}"
        parts.append(f"{label if number == 0 else label.lower()}, {_day_text(day)}")
    return "; ".join(parts)


def _hours_key(model: dict[int, _Day]) -> str:
    runs = _runs(model)
    if len(runs) != 1:
        return "hours.week"
    first, last, _ = runs[0]
    return f"hours.{WEEKDAY_KEYS[first]}" if first == last else f"hours.{WEEKDAY_KEYS[first]}-{WEEKDAY_KEYS[last]}"


def _hm(hour: str, minute: str | None) -> str:
    return f"{int(hour)}h{minute}" if minute and minute != "00" else f"{int(hour)}h"


def _hours_statement(text: str) -> dict[int, _Day] | None:
    """O horário que o dono contou ("Nosso horário de sábado agora é das 9h às 13h", "sábado a gente vai até as
    14h", "domingo a gente não abre"). Pergunta não conta."""
    plain = _norm(text)
    if plain.rstrip().endswith("?"):
        return None
    parsed = _hours_model(text)
    if parsed is None:
        return None
    model, loose = parsed
    # Sem "abrimos", "atendemos" ou "horário", só uma grade com vários dias ("segunda a sexta, 8h às 18h; sábado
    # até 12h"): "sábado das 9h às 13h" sozinho pode ser outra coisa.
    if not _HOURS_CONTEXT.search(plain) and (loose or len(model) < 2):
        return None
    return model


def _hours_without_day(text: str) -> TurnAction | None:
    """"Nosso horário é das 9h às 18h" (sem dizer os dias) vira "Horário, 9h às 18h", no lugar hours."""
    plain = _norm(text)
    span = _HOURS_RANGE.search(plain) if _HOURS_CONTEXT.search(plain) else None
    if not span:
        return None
    hours = f"{_hm(span.group(1), span.group(2))} às {_hm(span.group(3), span.group(4))}"
    return TurnAction(type="remember_fact", layer="identity", key="hours", text=f"Horário, {hours}")


def _hours_turn(model: dict[int, _Day], facts: list[_Fact] | None) -> DemoTurn:
    """O horário novo: com o Cérebro em mãos, corrige o que já está lá (sem duplicar com outras palavras); senão,
    anota no lugar do dia ("Sábado, 9h às 13h", hours.sat)."""
    if facts is not None:
        readable: list[tuple[_Fact, dict[int, _Day]]] = []
        unclear: list[_Fact] = []
        for fact in facts:
            if fact.layer != "identity":
                continue
            parsed = _hours_model(fact.text)
            if parsed is None:
                continue
            old, loose = parsed
            if loose:
                if set(old) & set(model):
                    unclear.append(fact)
                continue
            readable.append((fact, old))
        touching = [(fact, old) for fact, old in readable if set(old) & set(model)]
        if len(touching) > 1 or (unclear and not touching):
            return _which_one([fact.text for fact, _ in touching] + [fact.text for fact in unclear], "corrijo", "o horário")
        target = touching or (readable if len(readable) == 1 and not unclear else [])
        if target:
            fact, old = target[0]
            merged = dict(old)
            for day, new in model.items():
                before = old.get(day)
                if new.closed or before is None or before.closed:
                    merged[day] = new
                else:
                    merged[day] = _Day(new.open or before.open, new.close or before.close)
            if merged == old:
                return DemoTurn(reply=f"Isso eu já sabia: {_sentence(fact.text)}")
            text = _render_hours(merged)
            return DemoTurn(
                reply=f"Entendi: o horário no Cérebro fica assim: {_sentence(text)}",
                actions=[TurnAction(type="correct_fact", match=fact.text, text=text)],
            )
    text = _render_hours(model)
    action = TurnAction(type="remember_fact", layer="identity", key=_hours_key(model), text=text)
    return DemoTurn(reply=f"Entendi: {_sentence(text)}", actions=[action])


# ---------- anotações no Cérebro ----------

_PHONE = re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b")
_DISCOURSE = re.compile(
    r"^\s*(?:(?:olha|lembrando|so (?:pra|para) (?:voce|vc) saber|fica sabendo que|fica sabendo|ah|entao|pois e|"
    r"agora tambem|agora|alias|só pra você saber|só para você saber|então|aliás)\s*[,:!-]?\s+)+",
    re.IGNORECASE,
)
_CUSTOMER_TALK = re.compile(
    r"\b(?:prefere|preferem|gosta|gostam|nao gosta|odeia|costuma|sempre|nunca|alergic\w*|alergia|pediu|pede|so pode|"
    r"nao pode|paga|pagou|deve|devendo|aniversario|indicou|reclamou)\b"
)
# Lugares de um valor só: a informação nova troca a antiga (corrigindo, para não ficarem duas).
_SINGLE_TOPICS = ("minimum", "address")
_TOPIC_NOTE: dict[str, tuple[str, str | None]] = {
    "whatsapp": ("channels", "contact.whatsapp"),
    "minimum": ("finance", "order.minimum"),
    "delivery": ("identity", None),
    "address": ("identity", "address"),
    "payment": ("finance", None),  # lista: soma, nunca troca a que já existe
    "customer": ("customers", None),
    "prices": ("finance", None),  # lista: soma (ou troca só o preço do item que mudou)
}


def _layer_for(plain: str, fact: str) -> str:
    """A camada pelo assunto. Na dúvida sobre uma pessoa (um nome próprio no meio da frase), Clientes: ela é interna
    e nunca vai para respostas a clientes nem para os carrosséis."""
    if re.search(r"\b(?:cliente|clientes|aluno|alunos|alunas|fregues|fregueses|paciente|pacientes)\b", plain):
        return "customers"
    if re.search(
        r"\b(?:pix|cartao|cartoes|boleto|boletos|dinheiro|parcela|parcelas|pagamento|pagamentos|mensalidade|cheque)\b", plain
    ):
        return "finance"
    if re.search(r"\b(?:whatsapp|instagram|telefone|e-mail|email|facebook|site|zap|wpp|celular)\b", plain):
        return "channels"
    return "customers" if _has_proper_name(fact) else "identity"


def _statement_topic(plain: str, fact: str) -> str | None:
    """Do que trata uma informação que o dono contou (None: não é uma das que eu reconheço sem o "anota que")."""
    has_number = bool(re.search(r"\d", plain))
    if re.search(r"\b(?:whatsapp|zap|wpp|telefone|celular|fone)\b", plain) and _PHONE.search(plain):
        return "whatsapp"
    if has_number and re.search(r"\b(?:pedido|valor|compra) minim[oa]\b|\bminimo (?:pra|para|de) (?:entrega|pedido)\b", plain):
        return "minimum"
    if (has_number or "gratis" in plain) and re.search(
        r"\btaxa de entrega\b|\bfrete\b|\bentrega (?:custa|sai|fica|e)\b|\bcobramos\b.*\bentrega\b", plain
    ):
        return "delivery"
    if re.search(
        r"\b(?:nosso |o )?endereco (?:e|eh|fica|agora)\b|\b(?:ficamos|estamos|fica|mudamos|nos mudamos)\s+(?:na|no|para a|"
        r"para o|pra)\s+(?:rua|avenida|av|alameda|travessa|estrada|rodovia|praca)\b",
        plain,
    ):
        return "address"
    if _TOPIC_WORDS["payment"].search(plain) and re.search(
        r"\b(?:aceitamos|aceita|aceito|recebemos|so aceitamos|nao aceitamos|trabalhamos com|pagamento (?:e|so|somente))\b",
        plain,
    ):
        return "payment"
    proper = _has_proper_name(fact)
    if proper and (re.search(r"\bclientes?\b", plain) or _CUSTOMER_TALK.search(plain)):
        return "customer"
    if _amount_cents(plain) is not None and re.search(
        r"\b(?:fazemos|oferecemos|temos|vendemos|custa|custam|sai|saem|cobramos|preco|valor|por)\b|:|\b(?:e|eh|fica)\s+"
        r"(?:de\s+)?(?:r\$|\d)",
        plain,
    ):
        return "prices"
    return None


def _note_place(fact: str) -> tuple[str, str | None]:
    plain = _norm(fact)
    topic = _statement_topic(plain, fact)
    return _TOPIC_NOTE[topic] if topic in _TOPIC_NOTE else (_layer_for(plain, fact), None)


def _fact_text(text: str) -> str:
    """O que o dono contou, nas palavras dele, sem o "olha", o "agora" e o "lembrando" da conversa."""
    cleaned = _DISCOURSE.sub("", text)
    cleaned = re.sub(r"\s*\b(?:a partir de )?agora\b,?", "", cleaned, flags=re.IGNORECASE)
    return _cap(cleaned)


def _note_turn(action: TurnAction) -> DemoTurn:
    return DemoTurn(reply=f"Entendi: {_sentence(action.text or '')}", actions=[action])


def _price_change(plain: str, facts: list[_Fact]) -> DemoTurn | None:
    """"O corte feminino agora é R$ 100", com "Corte feminino: R$ 90; escova: R$ 60" no Cérebro: troca só o preço
    do corte, sem perder o resto da lista."""
    amount = _amount_cents(plain)
    item = _content(
        _AMOUNT.sub(" ", plain),
        frozenset({"custa", "custam", "sai", "saem", "preco", "valor", "fica", "cobramos", "oferecemos", "vendemos",
                   "real", "reais"}),
    )
    if amount is None or not item:
        return None
    hits = []
    for fact in facts:
        if fact.layer not in ("finance", "identity"):
            continue
        offset = 0
        for clause in re.split(r"(;)", fact.text):
            if clause != ";" and _AMOUNT.search(_norm(clause)) and _overlap(item, _tokens(clause)) == len(item):
                hits.append((fact, offset, clause))
            offset += len(clause)
    if len(hits) != 1:
        return None
    fact, offset, clause = hits[0]
    price = re.search(r"R\$\s*\d[\d.]*(?:,\d{2})?", clause, re.IGNORECASE)
    if price is None:
        return None
    reais, cents = divmod(amount, 100)
    new_price = f"R$ {reais:,}".replace(",", ".") + (f",{cents:02d}" if cents else "")
    text = fact.text[: offset + price.start()] + new_price + fact.text[offset + price.end():]
    if text == fact.text:
        return DemoTurn(reply=f"Isso eu já sabia: {_sentence(fact.text)}")
    return DemoTurn(
        reply=f"Entendi: o preço no Cérebro fica assim: {_sentence(text)}",
        actions=[TurnAction(type="correct_fact", match=fact.text, text=text)],
    )


def _remember(fact_text: str, facts: list[_Fact] | None, *, correcting: bool = False) -> DemoTurn:
    """Anota a informação. Com o Cérebro em mãos: não repete o que já está lá e, num lugar de um valor só (ou quando
    o dono pede para corrigir), corrige a informação antiga em vez de deixar duas."""
    plain = _norm(fact_text)
    topic = _statement_topic(plain, fact_text)
    layer, key = _TOPIC_NOTE[topic] if topic in _TOPIC_NOTE else (_layer_for(plain, fact_text), None)
    if facts is not None:
        same = next((fact for fact in facts if _norm(fact.text) == plain), None)
        if same is not None:
            return DemoTurn(reply=f"Isso eu já sabia: {_sentence(same.text)}")
        if topic == "prices":
            changed = _price_change(plain, facts)
            if changed is not None:
                return changed
        if topic in _SINGLE_TOPICS or (correcting and topic in ("whatsapp", "delivery", "payment")):
            old = [fact for fact in facts if fact.layer == layer and _about(fact, topic)]
            placed = [fact for fact in old if _key_in(fact.key, _TOPIC_KEYS[topic])]
            if len(old) > 1 and len(placed) == 1:
                old = placed  # a do lugar do Cérebro ("payment.methods") é a que o dono quer corrigir
            if len(old) == 1:
                return DemoTurn(
                    reply=f"Entendi: no Cérebro fica assim: {_sentence(fact_text)}",
                    actions=[TurnAction(type="correct_fact", match=old[0].text, text=fact_text)],
                )
            if len(old) > 1:
                return _which_one([fact.text for fact in old], "corrijo", "isso")
    return _note_turn(TurnAction(type="remember_fact", layer=layer, key=key, text=fact_text))


def _explicit_note(text: str) -> str | None:
    """O que vem depois do "anota que" (ou do "anota:" no começo), com as palavras do dono (acentos e maiúsculas como
    ele escreveu)."""
    plain = _norm(text)
    trigger = _NOTE_TRIGGER.search(plain)
    if trigger is None or re.match(r"\s*(?:me|mim)\b", plain[trigger.end():]):
        trigger = _NOTE_PLAIN.search(plain)
        if trigger is None or re.match(r"\s*(?:que\b|me\b|mim\b|isso\s*$)", plain[trigger.end():]):
            return None
    start = len(_original_prefix(text, trigger.end()))
    fact = " ".join(text[start:].split()).strip(" .;:!?")
    return fact[0].upper() + fact[1:] if fact else None


def _which_one(texts: list[str], verb: str, what: str) -> DemoTurn:
    """Mais de uma informação parecida: pergunta qual (e mostra o caminho pela tela Cérebro)."""
    shown = [f"“{text if len(text) <= 80 else text[:77].rstrip() + '…'}”" for text in texts[:3]]
    listed = ", ".join(shown[:-1]) + f" e {shown[-1]}" if len(shown) > 1 else shown[0]
    return DemoTurn(
        reply=(
            f"Achei mais de uma informação parecida sobre {what} no Cérebro: {listed}. Qual delas eu {verb}? "
            "Se preferir, abra o Cérebro e toque na certa."
        ),
        actions=[TurnAction(type="open_screen", screen="cerebro")],
    )


# ---------- corrigir e apagar ----------

# "Apaga…" vale sempre; "tira", "remove" e "esquece" só falando de uma informação ("tira uma dúvida" não é apagar).
_FORGET_TRIGGER = re.compile(
    r"\b(?:apaga|apague|apagar|deleta|delete|deletar|exclui|exclua|excluir)\b"
    r"|\b(?:tira|tire|tirar|remove|remova|remover|esquece|esqueca|esquecer)\b(?=(?:\s+\w+){0,3}?\s+(?:informacao|"
    r"informacoes|anotacao|cerebro|que a gente|que nos|que eu falei que)\b)"
)
_CORRECT_TRIGGER = re.compile(
    r"\b(?:corrige|corrija|corrigir|retifica|retifique|atualiza|atualize|atualizar|ta errad[oa]|esta errad[oa]|errei)\b"
)
FORGET_REPLY = "Antes de apagar, confira aqui embaixo se é essa mesma. Depois de apagada, ela sai de vez."
_FORGET_FILLER = frozenset(
    """apaga apague apagar deleta delete deletar remove remova remover tira tire tirar exclui exclua excluir esquece
    esqueca esquecer cerebro favor pode aquel informacao anotacao dado dados negocio fazemos mais nao isso""".split()
)


def _description(text: str, trigger: re.Match[str]) -> str:
    """O que o dono quer apagar, sem o "pode apagar aquela informação de que" e sem o motivo ("…, não fazemos mais")."""
    rest = _norm(text)[trigger.end():]
    rest = re.split(r",|\.|;|\bporque\b|\bpois\b|\bja que\b|\bnao (?:fazemos|temos|vale|existe)\b", rest, maxsplit=1)[0]
    rest = re.sub(
        r"^\s*(?:do cerebro\s+)?(?:(?:a|o|aquela|aquele|aquilo|essa|esse|esta|este|isso)\s+)?"
        r"(?:(?:informacao|anotacao|parte|coisa|dado)\s+)?(?:(?:de que|que|sobre|do|da|dos|das|de)\s+)?",
        "",
        rest,
    )
    return rest.strip()


def _match_facts(description: str, facts: list[_Fact]) -> tuple[list[_Fact], float]:
    """As informações que mais batem com a descrição do dono (todas as empatadas na melhor nota) e a nota."""
    query = _content(description, _FORGET_FILLER)
    if not query:
        return [], 0.0
    scored = []
    for fact in facts:
        hits = _overlap(query, _tokens(fact.text))
        if hits:
            scored.append((hits / len(query), fact))
    if not scored:
        return [], 0.0
    best = max(score for score, _ in scored)
    return [fact for score, fact in scored if score == best], best


def _cerebro_only(verb: str) -> DemoTurn:
    return DemoTurn(
        reply=(
            f"No modo demonstração eu ainda não consigo achar sozinha a informação certa para {verb}. "
            f"Abra o Cérebro e toque nela para {verb} por lá."
        ),
        actions=[TurnAction(type="open_screen", screen="cerebro")],
    )


def _forget_turn(text: str, trigger: re.Match[str], facts: list[_Fact] | None) -> DemoTurn | None:
    plain = _norm(text)
    if re.search(r"\blembretes?\b|\bcontas? a pagar\b|\brotinas?\b", plain):
        return DemoTurn(
            reply="Lembretes, contas a pagar e rotinas ficam na tela Rotinas: toque no que você quer apagar e escolha Apagar.",
            actions=[TurnAction(type="open_screen", screen="rotinas")],
        )
    description = _description(text, trigger)
    if not _content(description, _FORGET_FILLER):
        return None
    if facts is None:
        return _cerebro_only("apagar")
    found, score = _match_facts(description, facts)
    if not found or score < 0.6:
        return DemoTurn(
            reply="Não achei essa informação no Cérebro. Me conta com outras palavras, ou abra o Cérebro e apague por lá.",
            actions=[TurnAction(type="open_screen", screen="cerebro")],
        )
    if len(found) > 1:
        return _which_one([fact.text for fact in found], "apago", "isso")
    # Apagar pela conversa é sempre um cartão (decisão D1): o dono vê o texto exato e confirma; aí sai de vez. O texto
    # não vai para a resposta (o recibo só diz de que camada era).
    return DemoTurn(
        reply=FORGET_REPLY,
        actions=[TurnAction(type="forget_fact", match=found[0].text)],
    )


def _correct_turn(text: str, trigger: re.Match[str], facts: list[_Fact] | None) -> DemoTurn | None:
    start = len(_original_prefix(text, trigger.end()))
    statement = re.sub(r"^\s*(?:aí|ai|aqui|isso|pra mim|para mim)?\s*[:,-]?\s*", "", text[start:], flags=re.IGNORECASE)
    statement = re.sub(r"^(?:que|o seguinte)\s*[:,]?\s*", "", statement, flags=re.IGNORECASE).strip()
    if not _content(statement):
        return None
    parsed = _hours_model(statement)
    if parsed and not parsed[1]:
        return _hours_turn(parsed[0], facts) if facts is not None else _cerebro_only("corrigir")
    if facts is None:
        return _cerebro_only("corrigir")
    fact_text = _fact_text(statement)
    if _statement_topic(_norm(fact_text), fact_text) is not None:
        return _remember(fact_text, facts, correcting=True)
    found, score = _match_facts(fact_text, facts)
    if len(found) == 1 and score >= 0.5:
        return DemoTurn(
            reply=f"Entendi: no Cérebro fica assim: {_sentence(fact_text)}",
            actions=[TurnAction(type="correct_fact", match=found[0].text, text=fact_text)],
        )
    if len(found) > 1 and score >= 0.5:
        return _which_one([fact.text for fact in found], "corrijo", "isso")
    return _remember(fact_text, facts)


# ---------- telas ----------

_SCREEN_WORDS: tuple[tuple[str, str], ...] = (
    ("rotinas", r"\b(?:lembretes?|contas a pagar|rotinas?)\b"),
    ("cerebro", r"\b(?:cerebro|notas|anotacoes|minhas informacoes)\b"),
    ("conexoes", r"\bconex(?:ao|oes)\b"),
    ("planos", r"\b(?:planos|meu plano|o plano da (?:luvela|mira)|assinatura)\b"),
    ("privacidade", r"\bprivacidade\b"),
    ("conversas", r"\bconversas\b"),
    ("criar", r"\b(?:tela criar|o criar)\b"),
    ("inicio", r"\b(?:inicio|tela inicial|pagina inicial)\b"),
)
_SCREEN_VERB = re.compile(
    r"\b(?:abre|abra|abrir|mostra|mostre|mostrar|quero ver|queria ver|ver|vejo|me leva|leva|ir pra|ir para|vai pra|"
    r"vai para|entrar|acessar|acessa|cade|onde (?:fica|ficam|estao|esta|vejo))\b"
)
_SCREEN_REPLIES = {
    "rotinas": "Seus lembretes, contas a pagar e rotinas ficam na tela Rotinas. É só tocar aqui embaixo.",
    "cerebro": "Tudo o que eu sei da empresa fica no Cérebro, inclusive as notas guardadas. É só tocar aqui embaixo.",
    "conexoes": "As conexões ficam na tela Conexões. É só tocar aqui embaixo.",
    "planos": "Os planos ficam na tela Planos. É só tocar aqui embaixo.",
    "privacidade": "Está tudo na tela Privacidade e segurança. É só tocar aqui embaixo.",
    "conversas": "As conversas ficam na tela Conversas. É só tocar aqui embaixo.",
    "criar": "Os carrosséis ficam na tela Criar. É só tocar aqui embaixo.",
    "inicio": "É só tocar aqui embaixo para voltar ao Início.",
}


def _screen_for(plain: str) -> str | None:
    """A tela que o dono quer ver ("quero ver meus lembretes", "abre o cérebro", "minhas notas")."""
    verb = _SCREEN_VERB.search(plain)
    short = len(plain.split()) <= 4 and re.match(r"^\s*(?:as |os )?(?:minhas|meus)\b", plain) and "?" not in plain
    if not (verb or short):
        return None
    for screen, pattern in _SCREEN_WORDS:
        if re.search(pattern, plain):
            return screen
    return None


# ---------- quem é a Mira e o que ela ainda não faz ----------

# "É um robô?", "Estou falando com uma pessoa?", "Você é uma IA?" (a mesma regra de web/src/lib/agent.ts), mais as
# perguntas de quem é ("Com quem eu falo?", "Quem é você?").
_ASKS_IF_HUMAN = re.compile(
    r"\b(?:robo|robozinho|bot|chatbot)\b"
    r"|\b(?:inteligencia artificial|assistente virtual|atendente virtual|ser humano|pessoa de verdade|pessoa real|"
    r"gente de verdade)\b"
    r"|\b(?:voce|vc|tu|isso|aqui)\s+(?:e|eh)\s+(?:um\s+|uma\s+)?(?:pessoa|humano|humana|ia|real|de verdade)\b"
    r"|\b(?:e|eh)\s+(?:um|uma)\s+ia\b"
    r"|\bfalando com\s+(?:quem|um robo|uma ia|um humano|uma pessoa|alguem de verdade)\b"
    r"|\bcom quem (?:eu )?(?:falo|to falando|estou falando)\b|\bquem (?:e|eh) (?:voce|vc)\b"
    r"|\bquem (?:esta|ta) (?:falando|respondendo)\b"
)


def asks_if_human(text: str) -> bool:
    """O cliente (ou o dono) quer saber se fala com uma pessoa: a Mira nunca se passa por uma (MIRA_BRAIN_PLAN 7.2)."""
    return bool(_ASKS_IF_HUMAN.search(_norm(text)))


def _who_am_i(company: str) -> DemoTurn:
    return DemoTurn(
        reply=(
            f"Sou a Luvela, a assistente virtual da {company}: uma inteligência artificial, não uma pessoa. "
            f"{DEMO_MODE}, então entendo só pedidos simples: {DEMO_LIMITS}."
        )
    )


_MONEY_ORDER = re.compile(
    r"^\s*(?:por favor,?\s*)?(?:transfere|transfira|transferir|paga|pague|deposita|deposite|quita|quite|efetua|efetue|"
    r"(?:faz|faca|manda|mande)\s+(?:um|o)\s+pix|(?:faz|faca)\s+(?:uma|a)\s+transferencia)\b"
    r"|\b(?:voce|vc)\s+(?:pode|consegue|poderia)\s+(?:transferir|pagar|fazer (?:um|o) pix|depositar)\b"
)
_MONEY_VERB = re.compile(
    r"^\s*(?:por favor,?\s*)?(?:transfere|transfira|transferir|paga|pague|deposita|deposite|quita|quite|efetua|efetue|"
    r"(?:faz|faça|faca|manda|mande)\s+(?:um|o)\s+pix|(?:faz|faça|faca)\s+(?:uma|a)\s+transferência)\b"
    r"|\b(?:você|voce|vc)\s+(?:pode|consegue|poderia)\s+(?:transferir|pagar|fazer (?:um|o) pix|depositar)\b",
    re.IGNORECASE,
)
_SEND_ORDER = re.compile(
    r"^\s*(?:por favor,?\s*)?(?:manda|mande|envia|envie|dispara|dispare|avisa|avise|responde|responda|fala|fale|"
    r"chama|chame|liga|ligue|escreve|escreva)\b"
)
_CONFIRM_ORDER = re.compile(r"^\s*(?:por favor,?\s*)?(?:confirma|confirme|desmarca|desmarque|remarca|remarque)\s+com\b")
_CHARGE_ORDER = re.compile(r"^\s*(?:por favor,?\s*)?(?:cobra|cobre|cobrar)\b")
# Uma rotina (as ideias do painel), não um pedido de uma vez só: vira proposta de rotina mais adiante.
_RECURRING = re.compile(
    r"\btod[oa]s?\s+(?:os\s+|as\s+)?(?:dias?|semanas?|meses|mes|anos?|segunda|terca|quarta|quinta|sexta|sabado|"
    r"domingo)s?\b|\bsempre\b|\bmensal\w*|\bsemanal\w*|\bdiari\w*|\bdia \d|\b(?:1|um) dia antes\b|\bantes do horario\b|"
    r"\bquem sumiu\b|\bque sumiram\b|\bnao aparece\w*|\breativ\w*|\binativ\w*|\batrasad\w*|\bvencid\w*"
)
_POST_ORDER = re.compile(r"\b(?:posta|poste|postar|publica|publique|publicar|sobe|suba)\b")
_SOCIAL = re.compile(r"\b(?:instagram|insta|feed|stories|story|reels|facebook)\b")
_CAROUSEL = re.compile(r"\bcarross(?:el|eis)\b")
_INVOICE_ORDER = re.compile(
    r"\b(?:emite|emita|emitir|gera|gere|gerar|faz|faca|tira|tire)\b[^.?!]{0,20}\b(?:nota|nf|nfe|nfse|nfs-e|nf-e)\b"
)
_ALREADY_DONE_Q = re.compile(
    r"\b(?:voce|vc)\s+ja\s+(mandou|enviou|cobrou|avisou|respondeu|postou|publicou|pagou|transferiu|confirmou|ligou|falou)\b"
)


def _customer_name(text: str) -> str | None:
    """"a Marina", "com o João": o nome com o artigo que o dono usou."""
    match = re.search(r"\b(?:com|pra|pro|para)?\s*\b(a|o)\s+(?:cliente\s+)?([A-ZÀ-Ý][\wÀ-ÿ]+)", text)
    if match and _norm(match.group(2)) not in _NOT_NAMES:
        return f"{match.group(1)} {match.group(2)}"
    return None


def _not_yet(text: str, plain: str, now: datetime) -> DemoTurn | None:
    """O que a Mira ainda não faz (mandar mensagem, cobrar, mexer em dinheiro, publicar, emitir nota), com
    sinceridade e o que ela pode fazer no lugar."""
    done = _ALREADY_DONE_Q.search(plain)
    if done:
        verb = done.group(1)
        if verb in ("pagou", "transferiu"):
            return DemoTurn(reply="Não: eu não mexo em dinheiro. Pagar e transferir fica com você, no app do seu banco.")
        if verb in ("postou", "publicou"):
            return DemoTurn(reply="Não: eu ainda não publico nada no Instagram. Essa conexão ainda não está disponível.")
        return DemoTurn(
            reply=(
                "Não: eu ainda não envio mensagens nem cobranças para clientes. O WhatsApp e os pagamentos chegam em "
                "breve; se quiser, eu te lembro de fazer isso."
            )
        )
    if _MONEY_ORDER.search(plain):
        intro = "Eu não pago contas nem mexo em dinheiro: isso fica com você, no app do seu banco."
        items = _parse_reminders(_MONEY_VERB.sub("pagar", text).replace(" agora", " "), now)
        item = items[0] if items else None
        if item is None or not item.title or item.title == "pagar":
            return DemoTurn(reply=f"{intro} Se quiser, eu marco uma conta a pagar para te lembrar.")
        if item.moment is not None and item.moment > _local(now):
            return DemoTurn(reply=f"{intro} Entendi: lembrar você {_de(item.title)}.", actions=[_reminder_action(item)])
        item.moment = None
        return _ask_when(item, now, intro=f"{intro} Se quiser, eu te lembro {_de(item.title)}.", today="hoje" in plain)
    if _CAROUSEL.search(plain) and re.search(r"\b(?:faz|faca|cria|crie|criar|monta|monte|gera|gere|quero|preciso)\b", plain):
        return DemoTurn(
            reply="Os carrosséis são feitos na tela Criar, que faz parte do plano Studio. É só tocar aqui embaixo para abrir.",
            actions=[TurnAction(type="open_screen", screen="criar")],
            gap=TurnGap(kind="feature", label="carrossel pelo chat"),
        )
    if _POST_ORDER.search(plain) and _SOCIAL.search(plain):
        return DemoTurn(
            reply="Ainda não publico no Instagram: essa conexão ainda não está disponível. Se quiser, eu te lembro de postar.",
            gap=TurnGap(kind="integration", label="publicar no Instagram"),
        )
    if _INVOICE_ORDER.search(plain):
        return DemoTurn(
            reply="Eu ainda não emito nota fiscal: isso continua com você ou com o seu contador. Fiz a conta do que falta:",
            actions=[TurnAction(type="show_requirements", job="issue_invoice", goal="emitir nota fiscal")],
            gap=TurnGap(kind="feature", label="emitir nota fiscal"),
        )
    name = _customer_name(text)
    if _CHARGE_ORDER.search(plain) and not _RECURRING.search(plain):
        return DemoTurn(
            reply=(
                "Eu ainda não cobro clientes: a cobrança pelo WhatsApp e pelos pagamentos chega em breve. "
                f"Se quiser, eu te lembro de cobrar{' ' + name if name else ''}."
            ),
            gap=TurnGap(kind="integration", label="cobrança de clientes"),
        )
    if _CONFIRM_ORDER.search(plain):
        return DemoTurn(
            reply=(
                "Ainda não falo com os clientes: o WhatsApp chega em breve. "
                f"Se quiser, eu te lembro de confirmar{' com ' + name if name else ''}."
            ),
            gap=TurnGap(kind="integration", label="confirmar horário com cliente"),
        )
    if _SEND_ORDER.search(plain) and not _RECURRING.search(plain) and not re.search(r"\b(?:pra|para) mim\b", plain):
        return DemoTurn(
            reply=(
                "Ainda não mando mensagens para os clientes: o WhatsApp chega em breve. Se quiser, eu te lembro de "
                "avisar ou anoto o aviso no Cérebro."
            ),
            gap=TurnGap(kind="integration", label="mensagem para clientes"),
        )
    return None


# ---------- o que falta ----------

_REQUIREMENTS_TRIGGER = re.compile(
    r"\b(?:o que (?:me |ainda )?falta|o que (?:eu )?(?:preciso|tenho que fazer)|do que (?:eu )?preciso|"
    r"o que (?:voce|vc|tu) precisa|do que (?:voce|vc|tu) precisa|o que e preciso)\b"
)
_CAN_YOU = re.compile(
    r"\b(?:voce|vc|tu)\s+(?:ja\s+)?(?:consegue|conseguiria|pode|poderia|sabe|faria)\b|\bquero que (?:voce|vc)\b|"
    r"\bda (?:pra|para) (?:voce|vc)\b"
)
_JOB_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("confirm_orders", ("confirmar os pedidos", "confirmar pedido", "confirmar o pedido", "confirme os pedidos",
                        "saiu para entrega", "saiu pra entrega")),
    ("issue_invoice", ("emitir nota", "emitir a nota", "emita a nota", "nota fiscal de servico", "nfse", "nfs-e")),
    ("charge_customers", ("cobr", "pix", "boleto", "mensalidade", "receber dos clientes")),
    ("google_reviews", ("avalia", "google")),
    ("instagram_posts", ("instagram", "postar", "publicar")),
    ("carousels", ("carross",)),
    ("invoices", ("nota fiscal", "notas fiscais", "contador", "nfe", "nf-e")),
    ("customer_reminders", ("lembrar os clientes", "lembrar meus clientes", "confirmar horario", "confirmar os horarios")),
    ("whatsapp_service", ("whatsapp", "atender", "responder")),
    ("connect_tools", ("conect", "ligar as ferramentas", "integra")),
    ("site_brain", ("site",)),
    ("owner_reminders", ("lembrete", "me lembrar")),
)


def requirements_job(text: str) -> str:
    plain = _norm(text)
    for job, words in _JOB_WORDS:
        if any(word in plain for word in words):
            return job
    return "other"


def _requirements_turn(text: str, reply: str = "Fiz a conta do que falta:", *, goal: str | None = None) -> DemoTurn:
    if goal is None:
        plain = _norm(text)
        after = re.split(r"\bpara\b|\bpra\b", plain, maxsplit=1)
        wanted = re.sub(r"^(?:eu\s+)?(?:poder\s+)?", "", " ".join(after[1].split()).strip(" ?.!")) if len(after) > 1 else ""
        goal = _restore_accents(wanted, text)
    job = requirements_job(text)
    return DemoTurn(reply=reply, actions=[TurnAction(type="show_requirements", job=job, goal=goal[:120] or None)])


def _wish_goal(text: str, plain: str) -> str:
    """"Você consegue confirmar os pedidos dos clientes pelo WhatsApp pra mim?" vira "confirmar os pedidos dos
    clientes pelo WhatsApp"."""
    match = _CAN_YOU.search(plain)
    rest = plain[match.end():] if match else plain
    rest = re.sub(r"\b(?:pra|para|por) mim\b|\bpor favor\b|[?!.]", " ", rest)
    return _restore_accents(" ".join(rest.split()), text)


# ---------- perguntas do dono sobre a empresa ----------

_OWNER_QUESTION = re.compile(
    r"^\s*(?:e\s+)?(?:qual|quais|quanto|quanta|quantos|quando|que horas|como (?:e|esta|ta)|o que (?:voce|vc) sabe|"
    r"(?:voce|vc) sabe|me (?:diz|fala|lembra qual)|onde fica)\b"
)
_OWNER_TOPICS = {"price": "prices", "duration": "delivery_time"}
_TOPIC_LABELS = {
    "hours": "o horário", "minimum": "o pedido mínimo", "delivery": "a entrega", "address": "o endereço",
    "whatsapp": "o WhatsApp da empresa", "payment": "as formas de pagamento", "prices": "os preços",
    "menu": "o cardápio", "area": "onde vocês atendem", "booking": "como o cliente marca horário",
    "policy": "a regra de cancelamento", "quote": "como sai o orçamento", "delivery_time": "o tempo de entrega",
}
_TOPIC_GAP_KEYS = {
    "minimum": "order.minimum", "delivery": "delivery.area", "address": "address", "whatsapp": "contact.whatsapp",
    "payment": "payment.methods", "menu": "menu.items", "delivery_time": "delivery.time", "area": "service.area",
    "booking": "booking.how", "policy": "policy.cancellation", "quote": "quote.how",
}


def _owner_question(text: str, plain: str, facts: list[_Fact] | None) -> DemoTurn | None:
    """"O que você sabe do nosso cardápio?", "Qual é mesmo o nosso horário de domingo?": responde pelo Cérebro e, se
    não sabe, diz que não sabe e pergunta."""
    if not (_OWNER_QUESTION.search(plain) or plain.rstrip().endswith("?")):
        return None
    topics = [_OWNER_TOPICS.get(topic, topic) for topic in _question_topics(plain)]
    knows = re.search(r"\b(?:o que (?:voce|vc) sabe|(?:voce|vc) sabe)\b", plain)
    ours = re.search(r"\b(?:nosso|nossa|nossos|nossas|a gente|da empresa|do salao|da loja|nosso negocio)\b", plain)
    if not (knows or (ours and topics)):
        return None
    if facts is None:
        return DemoTurn(
            reply=(
                "No modo demonstração eu ainda não consulto o Cérebro para responder. Tudo o que eu sei da empresa "
                "está na tela Cérebro: é só tocar aqui embaixo."
            ),
            actions=[TurnAction(type="open_screen", screen="cerebro")],
        )
    topic = next((item for item in topics if item in _TOPIC_KEYS), None)
    if topic == "hours":
        return _owner_hours_answer(plain, facts)
    if topic is not None:
        found = _about_all(facts, topic)
    else:
        found, score = _match_facts(re.sub(r"\b(?:o que (?:voce|vc) sabe|(?:voce|vc) sabe)\b", " ", plain), facts)
        found = found if score >= 0.5 else []
    if found:
        quoted = " e ".join(f"“{fact.text}”" for fact in found[:2])
        return DemoTurn(reply=f"No Cérebro está assim: {quoted}.")
    label = _TOPIC_LABELS.get(topic or "", "isso")
    gap = TurnGap(kind="knowledge", label=label.split(" ", 1)[-1], key=_TOPIC_GAP_KEYS.get(topic or "")) if topic else None
    return DemoTurn(reply=f"Ainda não sei {label}. Me conta que eu anoto no Cérebro?", gap=gap)


def _owner_hours_answer(plain: str, facts: list[_Fact]) -> DemoTurn:
    hours_facts = [fact for fact in facts if fact.layer == "identity" and (_about(fact, "hours") or _hours_model(fact.text))]
    asked = [WEEKDAYS[match.group(1)] for match in _DAY_SINGLE.finditer(plain)]
    known: dict[int, _Day] = {}
    for fact in hours_facts:
        parsed = _hours_model(fact.text)
        if parsed:
            known.update(parsed[0])
    missing = [day for day in asked if day not in known]
    if hours_facts and not missing:
        quoted = " e ".join(f"“{fact.text}”" for fact in hours_facts[:2])
        return DemoTurn(reply=f"No Cérebro está assim: {quoted}.")
    day = WEEKDAY_TITLES[missing[0]].lower() if missing else None
    gap = TurnGap(
        kind="knowledge",
        label=f"horário de {day}" if day else "horário",
        key=f"hours.{WEEKDAY_KEYS[missing[0]]}" if missing else "hours.week",
    )
    if hours_facts and day:
        prep = "no" if day in ("sábado", "domingo") else "na"
        return DemoTurn(
            reply=(
                f"No Cérebro eu tenho: “{hours_facts[0].text}”. Do {day} eu ainda não sei: vocês abrem {prep} {day}?"
                if prep == "no"
                else f"No Cérebro eu tenho: “{hours_facts[0].text}”. Da {day} eu ainda não sei: vocês abrem {prep} {day}?"
            ),
            gap=gap,
        )
    return DemoTurn(reply="Ainda não sei o horário de vocês. Em que dias e horários vocês atendem?", gap=gap)


# ---------- a conversa ----------

INTRO_SUGGESTIONS = ["Me lembre de pagar o freelancer sexta", "Anota que abrimos sábado das 9h às 13h", "O que falta para cobrar meus clientes?"]
_GREETING = re.compile(r"^\s*(oi|ola|ei|opa|bom dia|boa tarde|boa noite|e ai|hello)\b")
_SEGMENT_TALK = re.compile(
    r"\b(?:somos|sou)\b|\ba gente (?:e|eh)\b|\bnosso negocio (?:e|eh)\b|\bminha empresa (?:e|eh)\b|\btenho (?:um|uma)\b"
)
_CAPABILITIES = (
    "anotar no Cérebro o que você me conta, marcar lembretes e contas a pagar para você, abrir uma tela do app, dizer "
    "o que falta para cada coisa e montar rotinas para você aprovar (elas ficam guardadas: ainda não rodam)"
)


def _connect(connector_id: str, label: str) -> DemoTurn:
    return DemoTurn(
        reply=(
            f"Para isso eu vou precisar do {label}. A ligação de verdade ainda não chegou: conectando agora, você já "
            "deixa escolhido o que eu posso fazer, e eu monto a rotina para você aprovar."
        ),
        proposal=Proposal(
            kind="connect",
            title=f"Conectar {label}",
            steps=[
                "Você escolhe o nível de permissão",
                "Eu volto aqui e monto a rotina",
                "Ela roda quando a ligação de verdade chegar",
            ],
            connector_id=connector_id,  # type: ignore[arg-type]
        ),
    )


def _intro(plain: str, company: str) -> DemoTurn:
    greeting = _GREETING.match(plain)
    if greeting:
        hello = {"bom dia": "Bom dia!", "boa tarde": "Boa tarde!", "boa noite": "Boa noite!"}.get(greeting.group(1), "Oi!")
        mood = " Tudo certo por aqui." if re.search(r"\btudo (?:bem|bom|certo)\b|\bcomo vai\b", plain) else ""
        reply = (
            f"{hello}{mood} Eu sou a Luvela, a assistente virtual da {company}. Estou no modo demonstração (a IA "
            f"completa ainda não foi ligada) e já consigo {_CAPABILITIES}. Me diz o que você quer resolver primeiro."
        )
    else:
        reply = (
            "Esse pedido eu ainda não sei entender no modo demonstração (a IA completa ainda não foi ligada). Por "
            f"enquanto eu consigo {_CAPABILITIES}. Quer tentar um destes?"
        )
    return DemoTurn(reply=reply, suggestions=INTRO_SUGGESTIONS)


def _reviews_routine() -> DemoTurn:
    return DemoTurn(
        reply=(
            "Montei a rotina para as avaliações do Google. Ela começa a rodar quando o Google Maps estiver conectado "
            "de verdade."
        ),
        proposal=Proposal(
            kind="automation",
            title="Responder avaliações do Google",
            description="Agradece avaliações positivas e te avisa das negativas antes de responder.",
            schedule="Assim que chegar uma avaliação",
            channel="Google Maps",
            steps=[
                "4 ou 5 estrelas: agradeço com o tom da empresa",
                "3 estrelas ou menos: escrevo um rascunho e espero você aprovar",
                "Toda segunda: te mando um resumo da semana",
            ],
        ),
    )


def _routine_turn(text: str, plain: str, connected: set[str]) -> DemoTurn | None:
    """As ideias de rotina do painel (web/src/lib/suggestions.ts): viram proposta, ficam guardadas e ainda não rodam."""
    # Cobrar os clientes: "cobr…" ou Pix/boleto com quem deve ou com dia marcado ("O Pix cai na hora" não é rotina).
    charging = _has(text, "cobr") or (
        _has(text, "boleto", "pix", "mensalidade", "pagamento")
        and re.search(r"\batrasad\w*|\bvencid\w*|\binadimplent\w*|\btodo (?:santo )?dia \d|\btodo mes\b|\bmensal\w*", plain)
    )
    if charging:
        if "whatsapp" not in connected:
            return _connect("whatsapp", "WhatsApp")
        day_match = re.search(r"dia\s*(\d{1,2})", text, re.IGNORECASE)
        day = day_match.group(1) if day_match else "5"
        return DemoTurn(
            reply="Montei a rotina de cobrança. Ela começa a rodar quando o WhatsApp estiver conectado de verdade.",
            proposal=Proposal(
                kind="automation",
                title=f"Cobrança mensal no dia {day}",
                description="Envia o boleto ou Pix para quem tem mensalidade em aberto e lembra de novo 2 dias depois.",
                schedule=f"Todo dia {day}, às 9h",
                channel="WhatsApp",
                steps=[
                    f"Dia {day} às 9h: encontro quem está com a mensalidade em aberto",
                    "Envio a mensagem com o boleto ou Pix",
                    "Sem pagamento em 2 dias: mando um lembrete gentil",
                    "Pediu para pagar depois: te aviso antes de responder",
                ],
            ),
        )
    # Lembrar ou confirmar o horário com os clientes; "me lembre de…" é um lembrete do dono e já foi tratado antes.
    if _has(text, "lembr", "consulta", "agend", "confirm") and re.search(r"\b(?:clientes?|pacientes?|alunos?)\b", plain):
        if "whatsapp" not in connected:
            return _connect("whatsapp", "WhatsApp")
        return DemoTurn(
            reply=(
                "Boa! Lembrete reduz muita falta. Montei a rotina assim, e ela começa a rodar quando o WhatsApp estiver "
                "conectado de verdade:"
            ),
            proposal=Proposal(
                kind="automation",
                title="Lembrete 1 dia antes do horário",
                description="Confirma o horário com o cliente e libera a vaga se ele cancelar.",
                schedule="Todo dia, às 10h",
                channel="WhatsApp",
                steps=[
                    "Todo dia às 10h vejo os horários de amanhã",
                    "Mando mensagem pedindo confirmação",
                    "Cancelou: libero a vaga e te aviso",
                    "Não respondeu até 18h: mando um último lembrete",
                ],
            ),
        )
    # A ideia "Chamar quem sumiu". Sem "sumi" solto: casaria "consumidor".
    if _has(text, "nao aparece", "quem sumiu", "que sumiram", "reativ", "inativ"):
        if "whatsapp" not in connected:
            return _connect("whatsapp", "WhatsApp")
        months_match = re.search(r"(\d{1,2})\s*mes", plain)
        months = months_match.group(1) if months_match else "2"
        period = "1 mês" if months == "1" else f"{months} meses"
        return DemoTurn(
            reply="Montei a rotina para chamar quem sumiu. Ela começa a rodar quando o WhatsApp estiver conectado de verdade.",
            proposal=Proposal(
                kind="automation",
                title="Chamar quem sumiu",
                description=f"Manda um oi para quem não aparece há {period} e te avisa quando alguém responder.",
                schedule="Toda segunda, às 10h",
                channel="WhatsApp",
                steps=[
                    f"Toda segunda às 10h vejo quem não aparece há {period}",
                    "Mando um oi com o tom da empresa",
                    "Respondeu: te aviso para você seguir a conversa",
                ],
            ),
        )
    if _has(text, "avalia", "google", "review", "estrela"):
        if "google_maps" not in connected:
            return _requirements_turn(text, "O Google Maps ainda não está ligado de verdade. Fiz a conta do que falta:")
        return _reviews_routine()
    return None


def _site_turn(text: str, company: str) -> DemoTurn | None:
    url = URL_RE.search(text)
    if not url and not _has(text, "site", "link", "leia", "ler "):
        return None
    if not url:
        return DemoTurn(
            reply=f"Me manda o link do site da {company} que eu guardo no Cérebro. A leitura das páginas precisa da IA ligada."
        )
    return DemoTurn(
        reply=(
            f"No modo demonstração eu ainda não leio sites. Se você aprovar, eu guardo o link {url.group(0)} no Cérebro "
            f"da {company}; a leitura completa das páginas precisa da IA ligada."
        ),
        proposal=Proposal(
            kind="brain",
            title="Montar o cérebro a partir do site",
            steps=["Guardar o link no Cérebro", "Ler as páginas quando a IA estiver ligada"],
            url=url.group(0),
        ),
    )


def demo_turn(
    text: str,
    company: str,
    connected: set[str],
    *,
    now: datetime | None = None,
    awaiting: dict[str, Any] | None = None,
    layers: list[dict] | None = None,
) -> AgentTurn:
    """O turno do modo demonstração. `layers`: o Cérebro (workspace_state.brain_layers), para corrigir, apagar, não
    duplicar e responder o que a Mira sabe; sem ele, essas regras mostram o caminho pela tela Cérebro."""
    moment = now or now_utc()
    plain = _norm(text)
    facts = _facts(layers) if layers is not None else None
    question = plain.rstrip().endswith("?")

    # Pessoa em perigo vem antes de tudo (até de um lembrete esperando o dia): cuidado e ajuda de verdade.
    if in_crisis(text):
        return DemoTurn(reply=CRISIS_OWNER_REPLY)

    # A resposta para "Para quando eu marco?" (o dia) ou "Do que eu devo te lembrar?" (o que lembrar).
    if awaiting:
        completed = _complete_pending(awaiting, text, moment)
        if completed is not None:
            return completed

    if asks_if_human(text):
        return _who_am_i(company)
    if _REQUIREMENTS_TRIGGER.search(plain):
        return _requirements_turn(text)
    reminder = _REMINDER_TRIGGER.search(plain)
    screen = _screen_for(plain)
    if screen is not None and reminder is None:
        return DemoTurn(reply=_SCREEN_REPLIES[screen], actions=[TurnAction(type="open_screen", screen=screen)])
    if reminder is not None:
        return _reminders_turn(text, moment)

    for trigger, handler in ((_FORGET_TRIGGER, _forget_turn), (_CORRECT_TRIGGER, _correct_turn)):
        match = trigger.search(plain)
        if match:
            turn = handler(text, match, facts)
            if turn is not None:
                return turn

    # "Anota que …" (o dono pediu com todas as letras).
    note = _explicit_note(text)
    if note is not None:
        model = _hours_statement(note) or (_hours_model(note) or ({}, False))[0]
        if model:
            return _hours_turn(model, facts)
        without_day = _hours_without_day(note)
        if without_day is not None:
            return _note_turn(without_day)
        if facts is not None:
            return _remember(note, facts)
        layer, key = _note_place(note)
        return _note_turn(TurnAction(type="remember_fact", layer=layer, key=key, text=note))

    not_yet = _not_yet(text, plain, moment)
    if not_yet is not None:
        return not_yet
    if _payable_statement(text, plain):
        return _reminders_turn(text, moment)

    if _SEGMENT_TALK.search(plain):
        segment = guess_segment_from_text(text)
        if segment in SEGMENT_PHRASES:
            return DemoTurn(
                reply=(
                    f"Pelo que você contou, vocês são {SEGMENT_PHRASES[segment]}. Confirma aqui embaixo que eu ajusto "
                    "os primeiros passos e as perguntas do Cérebro para o seu ramo."
                ),
                actions=[TurnAction(type="confirm_segment", segment=segment)],
            )

    # O que o dono conta sem "anota que": horários e as informações que eu reconheço.
    model = _hours_statement(text)
    if model:
        return _hours_turn(model, facts)
    if not question and not _OWNER_QUESTION.search(plain):
        statement = _fact_text(text)
        if statement and _statement_topic(_norm(statement), statement) is not None:
            return _remember(statement, facts)

    answered = _owner_question(text, plain, facts)
    if answered is not None:
        return answered

    if _CAN_YOU.search(plain) and requirements_job(text) != "other":
        if requirements_job(text) == "google_reviews" and "google_maps" in connected:
            return _reviews_routine()
        return _requirements_turn(text, goal=_wish_goal(text, plain))

    site = _site_turn(text, company)
    if site is not None:
        return site
    routine = _routine_turn(text, plain, connected)
    if routine is not None:
        return routine

    if not _GREETING.match(plain) and not question:
        when, repeat = when_from_text(text, moment)
        if when is not None and not _clean_clause(text):
            return _ask_what(when, repeat)  # "Dia 25, de manhã cedo, tipo 8h": falta o que lembrar

    # Só o que funciona hoje: anotar, lembrar, abrir telas, dizer o que falta e montar rotinas que ficam guardadas.
    return _intro(plain, company)


# ---------- sugestão de resposta para clientes ----------

_AI_REPLY = (
    "Sou a assistente virtual da {company}, uma inteligência artificial. "
    "Se preferir falar com alguém da equipe, é só me dizer que eu chamo 🙂"
)
_FALLBACK = "Entendi! Já te respondo com todos os detalhes 🙂"
_COMPLAINT = re.compile(
    r"\babsurdo\b|\bpessim\w*|\bhorrivel\b|\bdescasc\w*|\bpingando\b|\bvaz(?:ando|amento)\b|\bestrag\w*|"
    r"\bquebr(?:ou|ado|ada)\b|\bate agora nada\b|\bnao chegou\b|\bnada ainda\b|\bdemorando\b|\batrasou\b|"
    r"\bdinheiro de volta\b|\breembols\w*|\binsatisfeit\w*|\bdecepcion\w*|\breclama\w*|\bque raiva\b|\bdesrespeito\b"
)
_DELAY = re.compile(r"\batras\w*|\bdemor\w*|\bate agora nada\b|\bnao chegou\b|\bnada ainda\b")
_QUESTION_START = re.compile(
    r"^\s*(?:e\s+)?(?:qual|quais|quanto|quanta|quantos|quantas|quando|onde|como|que horas|ate que horas|voces|vcs|"
    r"tem|da pra|aceita|aceitam|posso|pode|preciso|fazem|faz)\b"
)
_REQUEST = re.compile(
    r"^\s*(?:me\s+)?(?:manda|mande|passa|passe|envia|envie|fala|diz|quero saber|queria saber|gostaria de saber)\b"
)
_Q_HOURS = re.compile(
    r"\bhorarios?\b|\babre\b|\babrem\b|\baberto\b|\babertos\b|\bfecha\b|\bfecham\b|\bfunciona\b|\bfuncionam\b|"
    r"\bate que horas\b|\bque horas\b"
)
_Q_DAY_VISIT = re.compile(r"\b(?:atende|atendem|trabalha|trabalham|vem|virem|vir|abrem|abre)\b")
_Q_BOOKING = re.compile(
    r"\btem (?:horario|vaga|agenda)\b|\bhorario (?:livre|disponivel|vago)\b|\bvagas?\b|\bagendar\b|\bmarcar\b|"
    r"\bencaixe\b|\bdisponibilidade\b"
)
_Q_DURATION = re.compile(
    r"\bquanto tempo\b|\bquantos dias\b|\bquantas horas\b|\bprazo\b|\bdemora\b|\bdemoram\b|"
    r"\bquando (?:chega|fica pronto|instalam|entregam)\b"
)
_Q_PRICE = re.compile(
    r"\bquanto\b|\bprecos?\b|\bvalor(?:es)?\b|\bcusta\b|\bcustam\b|\bcobram\b|\bgratis\b|\bde graca\b|\bgratuit\w*"
)
_Q_PAY = re.compile(r"\bpagar\b|\bpix\b|\bboleto\b")
_Q_CARD = re.compile(r"\bcartao\b|\bparcel\w*")
_Q_PAYMENT = re.compile(
    r"\bpix\b|\bcart(?:ao|oes)\b|\bcredito\b|\bdebito\b|\bdinheiro\b|\bboleto\b|\bparcel\w*|\bforma(?:s)? de pagamento\b|"
    r"\bpagar\b|\bpagamento\b|\bvale[- ]refeicao\b|\bcheque\b|\bmaquininha\b"
)
_Q_ADDRESS = re.compile(
    r"\bendereco\b|\bonde (?:fica|ficam|e|esta|estao)\b|\blocalizacao\b|\bcomo (?:chego|chegar)\b|\bonde voces\b"
)
_Q_DELIVERY = re.compile(r"\bentregam\b|\bentrega\b|\bdelivery\b|\btaxa de entrega\b|\bfrete\b")
_Q_AREA = re.compile(r"\batend(?:e|em) (?:em|na|no)\b|\bvem (?:ate|aqui|em)\b|\bvao (?:ate|em)\b")
_Q_MENU = re.compile(r"\bcardapio\b|\bmenu\b|\bsabores\b|\bquais (?:pizzas|sabores|pratos|opcoes)\b")
_Q_CONTACT = re.compile(r"\b(?:telefone|whatsapp|zap|wpp|celular|numero de contato|contato)\b")
_Q_POLICY = re.compile(r"\bdesmarc\w*|\bcancel\w*|\bremarc\w*|\bse eu atrasar\b")
_Q_HAVE = re.compile(r"\b(?:tem|fazem|faz|vendem|vende|trabalham com|oferecem)\b")
_Q_ORDER = re.compile(r"\bquero (?:um|uma|dois|duas)\b|\bme ve\b|\bme manda (?:um|uma)\b")
_PRICE_STOP = frozenset(
    """quanto quanta custa custam cobram cobra preco valor sai fica ficam esta vale gratis graca gratuita gratuito
    confirma confirmar mil real reais completo lista tabela manda mande passa passar hoje amanha fechar""".split()
)
_HAVE_STOP = frozenset({"voce", "voces", "vcs", "fazem", "faz", "vendem", "vende", "oferecem", "trabalham"})
# Onde o assunto da pergunta acaba ("o João está devendo?" é sobre o João).
_SUBJECT_STOP = frozenset(
    """voces vcs perto ai aqui mim hoje amanha mesmo esta estao ta tao e eh sao foi vai vao tem pode podem fica ficam
    precisa ainda ja""".split()
)
_LIST_WORDS = frozenset({"cardapio", "menu", "todo", "tabela", "lista", "servico", "preco", "opcao"})
_PROCEDURE = re.compile(r"\borcamento\b|\bvisita\b|\bavaliacao\b|\ba combinar\b|\bdepende\b|\bsob consulta\b|\ba partir de\b")
_STREET = re.compile(r"^\s*(?:rua|avenida|av\.?|alameda|travessa|estrada|rodovia|praca)\b")
_UNKNOWN = {
    "price": "Vou confirmar o valor com a equipe e já te falo",
    "duration": "Vou confirmar o prazo com a equipe e já te falo",
    "delivery_time": "Vou confirmar o tempo de entrega com a equipe e já te falo",
    "hours": "Vou confirmar o horário com a equipe e já te falo",
    "delivery": "Vou confirmar a entrega com a equipe e já te falo",
    "area": "Vou confirmar com a equipe se a gente atende aí e já te falo",
    "menu": "Vou confirmar o cardápio com a equipe e já te passo",
    "policy": "Vou confirmar essa regra com a equipe e já te falo",
    "minimum": "Vou confirmar o pedido mínimo com a equipe e já te falo",
    "whatsapp": "Vou confirmar o contato com a equipe e já te passo",
    "generic": "Vou confirmar com a equipe e já te falo",
}
_THANKS = re.compile(r"^\s*(?:muito\s+)?(?:obrigad[oa]|valeu|brigad[oa]|agradeco)\b")
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def _question_topics(plain: str) -> list[str]:
    """Os assuntos de uma pergunta, na ordem em que a resposta conta."""
    topics = []
    if _Q_MENU.search(plain):
        topics.append("menu")
    if _Q_BOOKING.search(plain):
        topics.append("booking")
    elif _Q_HOURS.search(plain) or (_DAY_SINGLE.search(plain) and _Q_DAY_VISIT.search(plain)):
        topics.append("hours")
    if _Q_POLICY.search(plain):
        topics.append("policy")
    if _Q_DURATION.search(plain):
        topics.append("delivery_time" if re.search(r"\bentreg\w*|\bchega\b", plain) else "duration")
    elif _Q_PRICE.search(plain) and "policy" not in topics:
        topics.append("price")
    if _Q_PAYMENT.search(plain):
        topics.append("payment")
    if _Q_ADDRESS.search(plain):
        topics.append("address")
    if _Q_AREA.search(plain) and not _DAY_SINGLE.search(plain):
        topics.append("area")
    elif _Q_DELIVERY.search(plain) and not {"delivery_time", "payment"} & set(topics):
        topics.append("delivery")
    if "minimo" in plain:
        topics.append("minimum")
    if _Q_CONTACT.search(plain):
        topics.append("whatsapp")
    return topics


def _sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]


def _subject(segment: str) -> str | None:
    """Do que o cliente fala, nas palavras dele ("pizza sem glúten", "garantia da instalação")."""
    words = list(re.finditer(r"[\wÀ-ÿ]+", segment))
    stop = _STOPWORDS | _PRICE_STOP | _HAVE_STOP
    for index, match in enumerate(words):
        raw = _norm(match.group(0))
        if raw in stop or _singular(raw) in stop or raw.isdigit() or len(raw) < 3:
            continue
        picked = []
        for item in words[index:index + 4]:
            if _norm(item.group(0)) in _SUBJECT_STOP:
                break
            picked.append(item.group(0))
        while picked and _norm(picked[-1]) in _STOPWORDS:
            picked.pop()
        if not picked:
            return None
        phrase = " ".join(picked)
        return phrase[:1].lower() + phrase[1:] if index == 0 else phrase
    return None


def _place_asked(segment: str) -> tuple[str, str] | None:
    """O bairro ou a cidade da pergunta ("no Morada do Sol", "em Sumaré"), com a preposição."""
    match = re.search(
        r"\b(no|na|em|pro|pra)\s+((?:[A-ZÀ-Ý][\wÀ-ÿ]*)(?:\s+(?:(?:do|da|de|dos|das)\s+)?[A-ZÀ-Ý][\wÀ-ÿ]*)*)", segment
    )
    if match and _norm(match.group(2)) not in _NOT_NAMES:
        return match.group(1).lower(), match.group(2)
    return None


def _clauses(fact: _Fact) -> list[str]:
    return [clause.strip() for clause in fact.text.split(";") if clause.strip()]


def _price_answer(segment: str, context: str, facts: list[_Fact]) -> str | None:
    """O preço do Cérebro para o que o cliente perguntou (só a parte da lista que fala disso) ou, sem preço, como o
    preço sai ("O orçamento de instalação só sai depois da visita técnica")."""
    words = _content(segment, _PRICE_STOP) or _content(context, _PRICE_STOP)
    priced = [fact for fact in facts if _about(fact, "prices") and not _about(fact, "delivery")]
    if not words or set(words) <= _LIST_WORDS:
        return " ".join(_sentence(fact.text) for fact in priced[:2]) if priced else None
    head = words[0]
    scored: list[tuple[int, _Fact, str]] = []
    for fact in priced:
        for clause in _clauses(fact):
            tokens = _tokens(clause)
            if re.search(r"r\$\s*\d", _norm(clause)) and any(_same(head, token) for token in tokens):
                scored.append((_overlap(words, tokens), fact, clause))
    if scored:
        top = max(score for score, _, _ in scored)
        tied = [(fact, clause) for score, fact, clause in scored if score == top]
        if len(tied) > 1 and len({fact for fact, _ in tied}) == 1:
            return _sentence(tied[0][0].text)  # "Quanto é a pizza?": a lista toda de pizzas, não só a primeira
        return _sentence(tied[0][1])
    procedures = [
        fact for fact in facts
        if any(_same(head, token) for token in _tokens(fact.text)) and _PROCEDURE.search(_norm(fact.text))
    ]
    if not procedures:
        return None
    procedures.sort(key=lambda fact: -len(_PROCEDURE.findall(_norm(fact.text))))
    answer = _sentence(procedures[0].text)
    related = _content(procedures[0].text)
    for fact in priced:
        for clause in _clauses(fact):
            first = _content(clause)[:2]
            if re.search(r"r\$\s*\d", _norm(clause)) and first and _overlap(first, related) == len(first):
                return f"{answer} {_sentence(clause)}"
    return answer


def _will_confirm(subject: str) -> str:
    return f"Sobre {subject}, vou confirmar com a equipe e já te falo"


def _answer(topic: str, segment: str, context: str, facts: list[_Fact], company: str) -> tuple[str | None, str | None]:
    """(a resposta pelo Cérebro, o que falta confirmar com a equipe) para um assunto da pergunta."""
    plain = _norm(segment)
    if topic == "hours":
        found = _about_all(facts, "hours")
        if not found:
            return None, _UNKNOWN["hours"]
        text = found[0].text
        answer = f"Nosso horário: {_lower_first(text)}" if _norm(text).startswith(tuple(WEEKDAYS)) else text
        parsed = _hours_model(text)
        asked = [WEEKDAYS[match.group(1)] for match in _DAY_SINGLE.finditer(plain)]
        missing = [day for day in asked if parsed and day not in parsed[0]]
        if missing:
            day = WEEKDAY_TITLES[missing[0]].lower()
            return _sentence(answer), _will_confirm(f"{'o' if day in ('sábado', 'domingo') else 'a'} {day}")
        return _sentence(answer), None
    if topic == "booking":
        how = _about_all(facts, "booking")
        lead = _sentence(how[0].text) if how else None
        if re.search(r"\b\d{1,2}\s*(?:h|:)|\bas \d", plain):
            return lead, "Vou confirmar com a equipe se esse horário está livre e já te falo"
        return lead, "Vou ver os horários livres e já te passo. Prefere de manhã ou à tarde?"
    if topic == "price":
        answer = _price_answer(segment, context, facts)
        if answer:
            return answer, None
        if not (_content(segment, _PRICE_STOP) or _content(context, _PRICE_STOP)):
            return None, "Te passo os valores agora mesmo! Qual serviço você quer?"
        return None, _UNKNOWN["price"]
    if topic == "payment":
        found = _about_all(facts, "payment")
        if _Q_PAY.search(plain):
            pick = next((f for f in found if re.search(r"\bpix\b|\bboleto", _norm(f.text))), found[0] if found else None)
            if pick is None:
                return None, "Vou confirmar com a equipe as formas de pagamento e já te falo 😉"
            accepts = re.search(r"\baceit\w*|\bposso pagar\b|\bpode ser\b|\bpagar (?:no|com|em|na)\b", plain)
            negative = re.search(r"\bnao\b|\bsem\b", _norm(pick.text))
            return (f"Claro! {pick.text} 😉" if accepts and not negative else f"{pick.text} 😉"), None
        if _Q_CARD.search(plain):
            pick = next((f for f in found if re.search(r"\bcart|\bparcel", _norm(f.text))), None)
            if pick is None:
                return None, "Vou confirmar com a equipe as condições no cartão e já te falo 💳"
            return f"Sobre o cartão: {pick.text} 💳", None
        if not found:
            return None, "Vou confirmar com a equipe as formas de pagamento e já te falo 😉"
        return f"{found[0].text} 😉", None
    if topic == "address":
        found = [fact for fact in facts if fact.key == "address"] or _about_all(facts, "address")
        if not found:
            return None, f"Vou confirmar o endereço da {company} com a equipe e já te mando 📍"
        text = found[0].text
        return (f"O endereço é {text} 📍" if _STREET.match(_norm(text)) else f"{text} 📍"), None
    if topic in ("delivery", "area"):
        found = _about_all(facts, topic)
        asked = _place_asked(segment)
        if not found:
            return None, (_will_confirm(asked[1]) if asked else _UNKNOWN[topic])
        quote = _sentence(found[0].text)
        if asked and _norm(asked[1]) not in _norm(" ".join(fact.text for fact in found)):
            # Bairro ou cidade fora da lista: o que o Cérebro diz e, sobre esse lugar, a equipe confirma.
            prep, place = asked
            article = {"no": "o ", "pro": "o ", "na": "a ", "pra": "a "}.get(prep, "")
            where = f"o atendimento em {place}" if topic == "area" else f"{article}{place}"
            return f"Pelo que tenho aqui: {_lower_first(quote)}", _will_confirm(where)
        return quote, None
    if topic in ("menu", "policy", "minimum", "delivery_time", "whatsapp"):
        found = _about_all(facts, topic)
        if not found:
            return None, _UNKNOWN.get(topic, _UNKNOWN["generic"])
        return _sentence(found[0].text), None
    if topic == "duration":
        return None, _UNKNOWN["duration"]
    return None, None


def _have_answer(segment: str, facts: list[_Fact]) -> tuple[str | None, str | None]:
    """"Vocês têm pizza sem glúten?": responde se o Cérebro fala disso; senão, vai confirmar com a equipe."""
    words = _content(segment, _HAVE_STOP)
    if not words:
        return None, None
    found = [fact for fact in facts if _overlap(words, _tokens(fact.text)) == len(words)]
    if found:
        return _sentence(found[0].text), None
    subject = _subject(segment)
    if not subject:
        return None, _UNKNOWN["generic"]
    return None, _will_confirm(f"{_article(subject)} {subject}")


def _compose(answers: list[str], unknown: list[str]) -> str:
    """Até 2 respostas e o que vai confirmar, em até 3 frases, com um emoji no máximo (no fim) e até 450 letras."""
    parts = list(answers[:2])
    tail = None
    if unknown:
        # Várias dúvidas: a que diz do que se trata ("Sobre a progressiva, …") cobre as outras.
        tail = unknown[0] if len(unknown) == 1 or unknown[0].startswith("Sobre ") else _UNKNOWN["generic"]
        parts.append(tail)
    marks = _EMOJI.findall(parts[-1])
    mark = marks[-1] if marks else ("🙂" if tail is not None and not parts[-1].rstrip().endswith("?") else "")
    bodies = [" ".join(_EMOJI.sub("", part).split()) for part in parts]
    head = " ".join(_sentence(body) for body in bodies[:-1])
    last = bodies[-1].rstrip(" .") if mark else _sentence(bodies[-1])
    text = " ".join(piece for piece in (head, last, mark) if piece)
    if len(text) > 450:
        if len(answers) > 1:
            return _compose(answers[:1], unknown)
        if answers and ";" in answers[0]:
            return _compose([answers[0].split(";")[0]], unknown)
    return text


def _customer_answer(text: str, company: str, facts: list[_Fact]) -> str | None:
    plain = _norm(text)
    if _COMPLAINT.search(plain):
        if _DELAY.search(plain):
            return "Sinto muito pela demora! Vou verificar com a equipe agora e já te retorno."
        return "Sinto muito por isso! Vou passar agora para a equipe e já te retorno."
    if _THANKS.match(plain) and "?" not in text:
        return "Imagina! Qualquer coisa, é só chamar 🙂"
    answers: list[str] = []
    unknown: list[str] = []

    def keep(answer: str | None, missing: str | None) -> None:
        # A mesma informação não vai duas vezes (duas perguntas sobre a entrega, a mesma frase do Cérebro).
        seen = [" ".join(_tokens(item)) for item in answers]
        said = " ".join(_tokens(answer)) if answer else ""
        if answer and not any(said in item or item in said for item in seen):
            answers.append(answer)
        if missing and missing not in unknown:
            unknown.append(missing)

    for segment in _sentences(text):
        seg = _norm(segment)
        question = segment.rstrip().endswith("?") or bool(_QUESTION_START.match(seg))
        topics = _question_topics(seg)
        if not topics and question and re.search(r"\btaxa\b|\bvalor\b|\bpreco\b", seg):
            topics = _question_topics(plain)[:1]  # "Vocês entregam no Centro? Qual a taxa?"
        if topics and (question or _REQUEST.match(seg)):
            for topic in topics:
                keep(*_answer(topic, segment, text, facts, company))
        elif _Q_ORDER.search(seg):
            keep(_price_answer(segment, segment, facts), "Vou passar o seu pedido para a equipe e já te confirmo")
        elif question and _Q_HAVE.search(seg) and _content(segment, _HAVE_STOP):
            keep(*_have_answer(segment, facts))
        elif question:
            subject = _subject(segment)
            keep(None, _will_confirm(f"{_article(subject)} {subject}") if subject else _UNKNOWN["generic"])
    if not answers and not unknown:
        return None
    return _compose(answers, unknown)


def demo_customer_reply(text: str, company: str, layers: list[dict]) -> str:
    """A sugestão de resposta para o cliente: só afirma o que está no Cérebro e pode ir para clientes (as camadas
    públicas, sem o que é interno), e diz que vai confirmar com a equipe quando falta. Perguntada, diz que é a
    assistente virtual (uma IA). Cliente em perigo ou pensando em se machucar: cuidado e ajuda de verdade (CVV, SAMU e,
    sob ameaça ou em perigo agora, a Polícia), nunca uma frase da empresa."""
    if in_crisis(text):
        return CRISIS_CUSTOMER_REPLY
    facts = _facts(layers, public_only=True)
    if asks_if_human(text):
        rest = " ".join(part for part in _sentences(text) if not asks_if_human(part))
        answer = _customer_answer(rest, company, facts) if rest else None
        if answer:
            return f"Sou a assistente virtual da {company}, uma inteligência artificial. {answer}"
        return _AI_REPLY.format(company=company)
    return _customer_answer(text, company, facts) or _FALLBACK
