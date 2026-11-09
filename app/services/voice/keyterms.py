"""As palavras da empresa que ajudam o transcritor a acertar nomes: a empresa, serviços, produtos, marcas e lugares.

Saem só do que vale no Cérebro e pode ir a clientes: fatos confirmados e públicos de Identidade, Financeiro e Canais.
Nunca a camada Clientes (é onde moram os nomes de clientes), nem Rotinas, nem fato interno ou ainda proposto. Também
ficam de fora links, e-mails, @perfis, telefones, valores e números: não ajudam a transcrever e seriam dado a mais
indo para fora. A empresa vem sempre de quem chama (a sessão).
"""

import re
import unicodedata

from sqlalchemy.orm import Session

from app.services.business import brain

KEYTERM_LAYERS = ("identity", "finance", "channels")  # na ordem em que mais ajudam o transcritor
MAX_TERMS = 50  # o Deepgram sugere focar em 20 a 50 termos
MAX_WORDS = 4
MAX_TERM_LENGTH = 40
MAX_TOTAL_LENGTH = 1000  # folga dentro do teto de palavras por pedido do Deepgram (500 tokens)

_EMAIL = re.compile(r"\S+@\S+\.\S+")
_URL = re.compile(
    r"(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|app|io|br|shop|site|store)\b(?:/\S*)?",
    re.IGNORECASE,
)
_HANDLE = re.compile(r"(?<![\w@])@[\w.]+")
# Onde uma lista de serviços ou produtos se separa: vírgulas, barras, parênteses, travessões e "e"/"ou".
_PARTS = re.compile(r"[,;/|•·()\[\]{}!?\n\t]+|\s[-–—]\s|\s+(?:e|ou)\s+", re.IGNORECASE)
_EDGE = "\"'“”‘’.,:;!?()[]{}*_~`´^+=<>…–—-"
# Palavras que não fazem um termo sozinhas: artigos, preposições, dias, meses e rótulos comuns. Sem acento. "São" fica
# de fora de propósito: é o começo de muito nome de lugar (São Paulo, São José).
_STOP = frozenset(
    """
    a o as os um uma uns umas de da do das dos em na no nas nos num numa por pelo pela pelos pelas para pra pro
    com sem sob sobre entre ate e ou que se ao aos eh foi ser ter tem temos ha mais menos muito muita todo toda
    todos todas cada ja nao sim tambem so apenas seu sua seus suas nosso nossa nossos nossas meu minha este esta
    esse essa isso isto aqui ali la hoje amanha agora dia dias semana semanas mes meses ano anos hora horas h min
    manha tarde noite segunda terca quarta quinta sexta sabado domingo seg ter qua qui sex sab dom feira feriado
    feriados janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro jan fev mar abr
    mai jun jul ago set out nov dez aberto aberta abertos fechado fechada fechados horario horarios atendimento
    atendemos partir desde cerca reais real valor valores preco precos gratis
    """.split()
)
_JOINERS = frozenset({"de", "da", "do", "das", "dos"})  # "Vila da Saúde", "Pão de Queijo"


def _norm(word: str) -> str:
    """Minúsculas e sem acento, para comparar ("Pão" e "pao" são a mesma palavra)."""
    return unicodedata.normalize("NFKD", word.casefold()).encode("ascii", "ignore").decode("ascii")


def _words(text: str) -> list[str]:
    return [word for word in (raw.strip(_EDGE) for raw in text.split()) if word]


def _breaks(word: str) -> bool:
    """Número, valor ou porcentagem ("9h", "R$", "25%"): não entra num termo e separa o que vem antes e depois."""
    return any(char.isdigit() for char in word) or "$" in word or "%" in word


def _has_letter(word: str) -> bool:
    return any(char.isalpha() for char in word)


def _chunks(part: str) -> list[list[str]]:
    chunks: list[list[str]] = [[]]
    for word in _words(part):
        if _breaks(word) or not _has_letter(word):
            chunks.append([])
        else:
            chunks[-1].append(word)
    return [chunk for chunk in chunks if chunk]


def _trim(words: list[str], edge: frozenset[str] = _STOP) -> list[str]:
    start, end = 0, len(words)
    while start < end and _norm(words[start]) in edge:
        start += 1
    while end > start and _norm(words[end - 1]) in edge:
        end -= 1
    return words[start:end]


def _phrase(words: list[str]) -> str | None:
    """Um item curto de uma lista ("corte masculino", "Pix"), sem palavras vazias nas pontas."""
    words = _trim(words)
    if not words or len(words) > MAX_WORDS:
        return None
    phrase = " ".join(words)
    if len(phrase) > MAX_TERM_LENGTH or (len(words) == 1 and len(phrase) < 3):
        return None
    return phrase


def _is_name(word: str, sentence_start: bool) -> bool:
    if _breaks(word) or not _has_letter(word):
        return False
    if any(char.isupper() for char in word[1:]):  # iFood, WhatsApp, PIX
        return True
    return word[0].isupper() and not sentence_start and _norm(word) not in _STOP


def _names(text: str) -> list[str]:
    """Os nomes próprios de uma frase solta: palavras com maiúscula fora do começo da frase ("pelo iFood na Zona Sul")."""
    names: list[str] = []
    run: list[str] = []

    def flush() -> None:
        words = _trim(run, _JOINERS)[:MAX_WORDS]
        phrase = " ".join(words)
        if words and len(phrase) <= MAX_TERM_LENGTH and not (len(words) == 1 and len(phrase) < 3):
            names.append(phrase)
        run.clear()

    sentence_start = True
    for raw in text.split():
        word = raw.strip(_EDGE)
        if word and _is_name(word, sentence_start):
            run.append(word)
        elif run and _norm(word) in _JOINERS:
            run.append(word)
        else:
            flush()
        if raw.rstrip("\"'”’)").endswith((".", "!", "?", "…")):
            flush()
            sentence_start = True
        elif word:
            sentence_start = False
    flush()
    return names


def terms_from_text(text: str) -> list[str]:
    """Os termos de um fato. "Serviços: corte, escova e manicure" dá cada item; uma frase solta dá só os nomes."""
    text = _HANDLE.sub(" ", _URL.sub(" ", _EMAIL.sub(" ", text)))
    label, colon, value = text.partition(":")
    if not colon or not 0 < len(_words(label)) <= 3:
        return _names(text)
    terms: list[str] = []
    for part in _PARTS.split(value):
        for chunk in _chunks(part):
            phrase = _phrase(chunk)
            if phrase:
                terms.append(phrase)
            else:  # um pedaço comprido ainda pode trazer um nome ("fundada por Dona Maria")
                terms.extend(_names(" ".join(chunk)))
    return terms


def company_keyterms(db: Session, workspace_id: int, company: str) -> list[str]:
    """Até MAX_TERMS termos, o nome da empresa primeiro e depois o Cérebro, sem repetir (nem por maiúscula ou acento)."""
    terms: list[str] = []
    seen: set[str] = set()
    total = 0

    def add(term: str) -> bool:
        nonlocal total
        key = " ".join(_norm(term).split())
        if not key or key in seen:
            return True
        if len(terms) >= MAX_TERMS or total + len(term) > MAX_TOTAL_LENGTH:
            return False
        seen.add(key)
        terms.append(term)
        total += len(term)
        return True

    words = company.split()
    while len(" ".join(words)) > MAX_TERM_LENGTH and len(words) > 1:  # nome muito comprido: as primeiras palavras
        words.pop()
        while len(words) > 1 and _norm(words[-1]) in _JOINERS | {"e"}:  # sem terminar em "de" ou "e"
            words.pop()
    name = " ".join(words)
    if len(name) <= MAX_TERM_LENGTH:
        add(name)

    facts = sorted(
        (
            fact
            for fact in brain.current_facts(db, workspace_id)  # só os confirmados
            if fact.layer in KEYTERM_LAYERS and fact.visibility == "public"
        ),
        key=lambda fact: (KEYTERM_LAYERS.index(fact.layer), fact.id),
    )
    for fact in facts:
        for term in terms_from_text(fact.text):
            if not add(term):
                return terms
    return terms
