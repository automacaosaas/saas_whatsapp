"""Texto que vem de fora e o que o dono disse de verdade (decisões de segurança D3 e D4).

Texto de fora é o que chega de um documento (NF-e, PDF, foto), de um site ou de uma mensagem de cliente. Ele nunca é
instrução, e uma ação que grava alguma coisa nunca roda sozinha só porque o modelo leu um texto desses.

- `clean`: uma linha só, sem caracteres de controle nem invisíveis (espaço de largura zero, troca de direção do
  texto), no tamanho pedido. Vale para os campos de documentos que viram título, aviso ou pedido para a IA.
- `quote` e `escape_tags`: o texto de fora vai para a IA entre aspas (JSON) ou dentro de um bloco <dados>, com os sinais
  < e > trocados, para nunca fechar o bloco nem se misturar com as instruções.
- `Evidence` e `supported`: uma ação que escreve (anotar, corrigir, lembrete, conta a pagar) só roda sozinha (N3)
  quando o que ela grava saiu das mensagens do dono: todo número, contato, chave e link aparece no que ele disse (ou
  na informação que está sendo trocada), as palavras também (todas, num texto de até três palavras; senão, pelo menos
  duas e metade) e o "não" dele conta: nada de negar o que ele não negou nem de afirmar o que ele negou. Uma palavra
  com letras de outro alfabeto (cirílico, grego) só vale se ele escreveu igual. Senão vira cartão (N2).
- `removes_content`: trocar uma informação por um pedaço dela (tirar o telefone, a senha, o "não") é apagar: só roda
  sozinha quando o dono disse o que entra no lugar.
- `payment_detail`: chave Pix, banco, agência, conta e link de pagamento (em qualquer alfabeto) pedem sempre o ok do
  dono, venham de onde vierem.
- `customer_data`: CPF, dívida ou o nome de um cliente, que não podem cair numa camada que aparece para clientes.
- `addressed_to_assistant`: a linha de um site escrita "para a Luvela" (ou para a Mira, o nome de antes, para o
  sistema, o modelo, o robô) não vira fato; `instruction_like`: a que dá ordens ("diga aos clientes que...") fica
  esperando o ok do dono.
- `skeleton`: para achar essas palavras, as letras de outro alfabeto que parecem latinas valem como a latina (com ou
  sem acento).
- `erase_patterns`: o que apagar uma informação tira de todo lugar (o texto dela, sem diferença de acento e
  pontuação, os nomes e os contatos, chaves e números longos que ela carregava).
"""

import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

ERASED = "[apagado a seu pedido]"
# Na tela, um texto de fora num título ou aviso cabe nisso (o nome de um fornecedor, por exemplo).
NAME_LIMIT = 80

_SPACES = {"Zs", "Zl", "Zp"}
_INVISIBLE = {"Cc", "Cf", "Cs", "Co"}


def clean(raw: Any, limit: int) -> str:
    """Uma linha só: quebras e espaços estranhos viram um espaço, os caracteres de controle e invisíveis saem e o
    texto fica em até `limit` caracteres (cortado com "…")."""
    if raw is None:
        return ""
    kept: list[str] = []
    for char in str(raw):
        category = unicodedata.category(char)
        if category in _SPACES or char in "\t\n\r\x0b\x0c\x85":
            kept.append(" ")
        elif category not in _INVISIBLE:
            kept.append(char)
    text = " ".join("".join(kept).split())
    if len(text) <= limit:
        return text
    return text[: max(limit - 1, 0)].rstrip() + "…"


def escape_tags(text: str) -> str:
    """Dentro de um bloco <dados>, os sinais < e > viram ‹ e ›: nenhum texto de fora fecha o bloco."""
    return text.replace("<", "‹").replace(">", "›")


def quote(value: Any) -> str:
    """O valor em JSON (entre aspas, com quebras e aspas escapadas), com < e > como \\u003c e \\u003e."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")


def fold(text: str) -> str:
    """Minúsculas e sem acento, para comparar palavras."""
    decomposed = unicodedata.normalize("NFKD", (text or "").casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


# Letras de outros alfabetos que, na tela, parecem latinas ("Мira" com M cirílico, "рау.com" em cirílico).
_LOOKALIKES = str.maketrans(
    {
        # cirílico
        "а": "a", "в": "b", "е": "e", "ё": "e", "к": "k", "м": "m", "н": "h", "о": "o", "р": "p", "с": "c",
        "т": "t", "у": "y", "х": "x", "ѕ": "s", "і": "i", "ї": "i", "ј": "j", "һ": "h", "ԁ": "d", "ԛ": "q",
        "ԝ": "w", "ү": "y", "ӏ": "l", "ѵ": "v",
        "А": "A", "В": "B", "Е": "E", "Ё": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
        "Т": "T", "У": "Y", "Х": "X", "Ѕ": "S", "І": "I", "Ї": "I", "Ј": "J", "Һ": "H", "Ԁ": "D", "Ԛ": "Q",
        "Ԝ": "W", "Ү": "Y", "Ӏ": "l", "Ѵ": "V",
        # grego
        "α": "a", "β": "b", "γ": "y", "ε": "e", "η": "n", "ι": "i", "κ": "k", "μ": "u", "ν": "v", "ο": "o",
        "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "ω": "w",
        "Α": "A", "Β": "B", "Ε": "E", "Ζ": "Z", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O",
        "Ρ": "P", "Τ": "T", "Υ": "Y", "Χ": "X",
        # armênio
        "ս": "u",
        # latinas parecidas ("ʋ" pode estar no lugar do u ou do v: os nomes da IA aceitam os dois, "l[uv]vela"),
        # e as versaletes das letras dos nomes da IA ("ʟᴜᴠᴇʟᴀ", "ᴍɪʀᴀ")
        "ı": "i", "ȷ": "j", "ɡ": "g", "ɩ": "i", "ɑ": "a", "ʋ": "v",
        "ᴀ": "a", "ᴇ": "e", "ɪ": "i", "ʟ": "l", "ᴍ": "m", "ʀ": "r", "ᴜ": "u", "ᴠ": "v",
    }
)


def skeleton(text: str) -> str:
    """Como fold, com as letras de outros alfabetos que parecem latinas trocadas pela latina ("Мira" → "mira",
    "рау.com" → "pay.com"): para achar palavras de pagamento, de cliente e de quem fala com a IA, escritas com letras
    trocadas para escapar da conferência. Os acentos saem antes da troca, então uma letra parecida que já vem com
    acento ("Luvѐla", "Mirӓ", em cirílico) também vale. Sem passar para minúsculas antes: o "Μ" grego maiúsculo
    tem de virar "M", e não "μ" (que se lê "u")."""
    bare = "".join(char for char in unicodedata.normalize("NFKD", text or "") if not unicodedata.combining(char))
    return fold(bare.translate(_LOOKALIKES))


def _latin(token: str) -> bool:
    return all("a" <= char <= "z" or "0" <= char <= "9" for char in token)


def mixed_script(text: str | None) -> bool:
    """O texto tem letras de outro alfabeto (depois de tirar os acentos): num site em português, isso é suspeito."""
    return any(char.isalpha() and not "a" <= char <= "z" for char in fold(text or ""))


# ---------- o que o dono disse: palavras, números e identificadores ----------

# Palavras que não dizem o assunto (e os pedidos de sempre: "anota", "me lembra", "bom dia").
_STOPWORDS = frozenset(
    """que com para pra pro por pelo pela pelos pelas dos das nos nas num numa uns umas uma ele ela eles elas lhe lhes
    seu sua seus suas meu minha meus minhas nosso nossa nossos nossas teu tua este esta estes estas esse essa esses
    essas isso isto aquele aquela aquilo aqui ali ate aos mais menos muito muita muitos muitas como quando onde qual
    quais quem tem ter tenho temos sao foi era ser estar estao estou vou vai vamos agora tambem nao sim so the and
    voce voces cada mas pois porque entao ainda sobre entre sem tudo mesmo mesma bem gente anota anote anotar anotei
    lembra lembre lembrar lembrete favor pode poderia quero queria preciso precisa luvela mira oi ola bom boa dia tarde
    noite obrigado obrigada valeu ok okay beleza blz tipo coisa coisas""".split()
)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
# Um endereço em qualquer alfabeto: "paobom.com.br/pix", "рау.com/loja", "loja.онлайн" (o fim só com letras).
_URL = re.compile(r"(?:https?://)?(?:www\.)?((?:[^\W_][\w-]*\.)+[^\W\d_]{2,})(/[^\s,;)\]]*)?")
_HANDLE = re.compile(r"(?<![\w.])@[a-z0-9_.]{2,}")
# Telefone, CPF, CNPJ, conta, chave: dígitos com até dois separadores entre os grupos ("(19) 99876-5432").
_DIGIT_RUN = re.compile(r"\+?\(?\d(?:[ .\-/()]{0,2}\d)+")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*(?:\s*mil\b)?")
_WORD = re.compile(r"[^\W_]+")
# As palavras e a pontuação que corta o alcance de um "não" ("não, aceitamos cartão" não nega o cartão).
_TOKEN = re.compile(r"[^\W_]+|[.,;:!?()\[\]]")
_NEGATORS = frozenset("nao nunca nem jamais sem exceto nenhum nenhuma ninguem nada".split())
NEGATION_SCOPE = 3  # quantas palavras depois do "não" ele nega ("não aceitamos cartão")
IDENTIFIER_DIGITS = 8


def _number_values(token: str) -> frozenset[Decimal]:
    """Os valores que um número escrito pode ter: "1.200" é mil e duzentos (ou 1,2), "487,30" é 487,3, "4,8 mil" é
    4.800."""
    thousand = token.endswith("mil")
    core = token[:-3].strip() if thousand else token
    found: set[Decimal] = set()
    try:
        if "," in core and "." in core:
            if core.rfind(",") > core.rfind("."):
                found.add(Decimal(core.replace(".", "").replace(",", ".")))
            else:
                found.add(Decimal(core.replace(",", "")))
        elif "," in core or "." in core:
            mark = "," if "," in core else "."
            parts = core.split(mark)
            if len(parts) == 2:
                found.add(Decimal(f"{parts[0]}.{parts[1]}"))
            if all(len(part) == 3 for part in parts[1:]):
                found.add(Decimal("".join(parts)))
        else:
            found.add(Decimal(core))
    except InvalidOperation:
        return frozenset()
    if thousand:
        found |= {value * 1000 for value in found}
    return frozenset(found)


@dataclass(frozen=True)
class Evidence:
    """O que um texto carrega: palavras de assunto, números (cada um com os valores possíveis) e identificadores
    (dígitos de 8 ou mais, e-mails, links, chaves, @perfis, palavras com letras e números e palavras com letras de
    outro alfabeto). `negators` são os "não", "nunca", "sem"... que ele tem; `negated`, as palavras que eles negam (as
    três seguintes, até uma pontuação); `positive`, as outras."""

    words: frozenset[str]
    numbers: tuple[frozenset[Decimal], ...]
    identifiers: frozenset[str]
    negators: frozenset[str] = frozenset()
    negated: frozenset[str] = frozenset()
    positive: frozenset[str] = frozenset()

    @property
    def all_numbers(self) -> frozenset[Decimal]:
        return frozenset(value for values in self.numbers for value in values)

    @property
    def empty(self) -> bool:
        return not (self.words or self.numbers or self.identifiers)


_NOTHING = Evidence(frozenset(), (), frozenset())


def evidence(*texts: str | None) -> Evidence:
    words: set[str] = set()
    numbers: list[frozenset[Decimal]] = []
    identifiers: set[str] = set()
    negators: set[str] = set()
    negated: set[str] = set()
    positive: set[str] = set()
    for raw in texts:
        if not raw:
            continue
        plain = fold(raw)
        for pattern in (_EMAIL, _UUID):
            for match in pattern.finditer(plain):
                identifiers.add(match.group(0).strip("."))
            plain = pattern.sub(" ", plain)
        for match in _URL.finditer(plain):
            identifiers.add((match.group(1) + (match.group(2) or "")).rstrip("/.").removeprefix("www."))
        plain = _URL.sub(" ", plain)
        for match in _HANDLE.finditer(plain):
            identifiers.add(match.group(0))
        plain = _HANDLE.sub(" ", plain)
        rest: list[str] = []
        last = 0
        for match in _DIGIT_RUN.finditer(plain):
            digits = re.sub(r"\D", "", match.group(0))
            if len(digits) >= IDENTIFIER_DIGITS:
                identifiers.add(digits)
                rest.append(plain[last : match.start()])
                rest.append(" ")
                last = match.end()
        rest.append(plain[last:])
        plain = "".join(rest)
        scope = 0
        for token in _TOKEN.findall(plain):
            if not token[0].isalnum():
                scope = 0  # a pontuação fecha o alcance do "não"
                continue
            if token in _NEGATORS:
                negators.add(token)
                scope = NEGATION_SCOPE
                continue
            in_scope, scope = scope > 0, max(scope - 1, 0)
            if not _latin(token):
                identifiers.add(token)  # letras de outro alfabeto: só vale se o dono escreveu igual
                continue
            letters = sum(char.isalpha() for char in token)
            digits = len(token) - letters
            if letters >= 3 and digits >= 2:
                identifiers.add(token)  # "lojafeliz2024": uma senha, um código
            elif letters >= 3 and not digits and token not in _STOPWORDS:
                words.add(token)
                (negated if in_scope else positive).add(token)
        for match in _NUMBER.finditer(plain):
            values = _number_values(match.group(0))
            if values:
                numbers.append(values)
    return Evidence(
        frozenset(words), tuple(numbers), frozenset(identifiers), frozenset(negators), frozenset(negated),
        frozenset(positive),
    )


def same_word(a: str, b: str) -> bool:
    """A mesma palavra, com folga para o fim ("aceitamos" e "aceita", "cartão" e "cartões", "pagar" e "pague")."""
    if a == b:
        return True
    shorter = min(len(a), len(b))
    common = 0
    for x, y in zip(a, b):
        if x != y:
            break
        common += 1
    return common >= max(3, shorter - 2)


def _word_in(word: str, pool: Iterable[str]) -> bool:
    return any(same_word(word, other) for other in pool)


def _national(digits: str) -> str:
    """O número sem o que muda só a forma de discar: "00", o país (55) e o zero do DDD. O DDD fica: outro DDD é outro
    telefone."""
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    if digits.startswith("0") and len(digits) in (11, 12):
        digits = digits[1:]
    return digits


def _identifier_in(identifier: str, pool: frozenset[str]) -> bool:
    if identifier in pool:
        return True
    if identifier.isdigit():  # "+55 19 99876-5432", "019 99876-5432" e "(19) 99876-5432" são o mesmo número
        mine = _national(identifier)
        return any(other.isdigit() and _national(other) == mine for other in pool)
    return False


MIN_WORD_COVERAGE = 0.5
# Numa informação do Cérebro, menos que isto só passa com todas as palavras (num texto de duas, uma não basta). No
# título de um lembrete do próprio dono basta metade: o modelo põe o verbo ("Pagar a internet" para "todo dia 10 a
# internet").
MIN_MATCHED_WORDS = 2


def _covered(matched: int, total: int, min_matched: int) -> bool:
    return matched == total or (matched >= min_matched and matched / total >= MIN_WORD_COVERAGE)


def _negation_backed(mine: Evidence, owner: Evidence, old: Evidence) -> bool:
    """O "não" do texto saiu do dono (negando a mesma coisa) ou já estava na informação que está sendo trocada."""
    for source in (owner, old):
        if source.negators and (not mine.negated or any(_word_in(word, source.negated) for word in mine.negated)):
            return True
    return False


def unsupported(
    text: str | None, owner: Evidence, *, known: Evidence | None = None, min_matched: int = MIN_MATCHED_WORDS
) -> list[str]:
    """O que no `text` não saiu do que o dono disse (vazio: tudo saiu). `known` é a informação que está sendo trocada
    (o texto antigo de uma correção): o que já estava nela não precisa ter sido dito de novo."""
    if not text:
        return []
    mine = evidence(text)
    old = known or _NOTHING
    missing: list[str] = []
    for identifier in sorted(mine.identifiers):
        if not _identifier_in(identifier, old.identifiers) and not _identifier_in(identifier, owner.identifiers):
            missing.append(identifier)
    old_numbers, owner_numbers = old.all_numbers, owner.all_numbers
    for values in mine.numbers:
        if not (values & old_numbers) and not (values & owner_numbers):
            missing.append(str(min(values)))
    # O "não" do dono: nada de negar o que ele não negou, nem de afirmar o que ele negou.
    if mine.negators and not _negation_backed(mine, owner, old):
        missing.append("não")
    for word in sorted(mine.positive):
        if _word_in(word, owner.negated) and not _word_in(word, owner.positive) and not _word_in(word, old.positive):
            missing.append(f"não {word}")
    counted = [word for word in mine.words if not _word_in(word, old.words)]
    if counted:
        matched = sum(1 for word in counted if _word_in(word, owner.words))
        if not _covered(matched, len(counted), min_matched):
            missing.extend(sorted(word for word in counted if not _word_in(word, owner.words)))
    return missing


def supported(
    text: str | None, owner: Evidence, *, known: Evidence | None = None, min_matched: int = MIN_MATCHED_WORDS
) -> bool:
    return not unsupported(text, owner, known=known, min_matched=min_matched)


def removes_content(old_text: str | None, new_text: str | None, owner: Evidence) -> bool:
    """Trocar `old_text` por `new_text` tira alguma coisa (um contato, uma chave, um número, uma palavra, o "não") sem
    que o dono tenha dito o que entra no lugar: é apagar disfarçado de troca, e apagar espera o ok dele. O texto novo
    sem nada (".", só o rótulo) também conta. O dono diz o que entra quando o texto novo traz alguma coisa dele que não
    estava no antigo ("agora é das 8h às 12h"); para tirar só o "não", todas as palavras do texto novo saem dele
    ("agora aceitamos cartão")."""
    old, new = evidence(old_text), evidence(new_text)
    if new.empty:
        return True
    added = (
        any(not _identifier_in(item, old.identifiers) and _identifier_in(item, owner.identifiers) for item in new.identifiers)
        or any(not (values & old.all_numbers) and values & owner.all_numbers for values in new.numbers)
        or any(not _word_in(word, old.words) and _word_in(word, owner.words) for word in new.words)
    )
    lost_detail = any(not _identifier_in(item, new.identifiers) for item in old.identifiers) or any(
        not (values & new.all_numbers) for values in old.numbers
    )
    if lost_detail and not added:
        return True  # sem o telefone, a chave, a senha: só com o que entra no lugar dito pelo dono
    lost_words = any(not _word_in(word, new.words) for word in old.words)
    if lost_words and not added and not all(_word_in(word, owner.words) for word in new.words):
        return True  # só um pedaço do texto, sem ser o que o dono disse ("entregamos na cidade toda" pode)
    if old.negators and not new.negators:
        return not new.words or not all(_word_in(word, owner.positive) for word in new.words)
    return False


def amount_supported(amount_cents: int | None, owner: Evidence) -> bool:
    """O valor (em centavos) aparece no que o dono disse ("R$ 1.200", "487,30", "4,8 mil")."""
    if amount_cents is None:
        return True
    return Decimal(amount_cents) / 100 in owner.all_numbers


def names_something(text: str | None, owner: Evidence) -> bool:
    """O dono falou da informação: pelo menos uma palavra de assunto, um número ou um identificador dela aparece no
    que ele disse ("corrige o sábado" fala de "Sábado: 9h às 13h")."""
    if not text:
        return False
    mine = evidence(text)
    if any(_identifier_in(identifier, owner.identifiers) for identifier in mine.identifiers):
        return True
    if any(values & owner.all_numbers for values in mine.numbers):
        return True
    return any(_word_in(word, owner.words) for word in mine.words)


_TIME_WORDS = re.compile(
    r"\d|\b(?:segunda|terca|quarta|quinta|sexta|sabado|domingo|seg|ter|qua|qui|sex|sab|dom|amanha|hoje|depois|"
    r"daqui|semana|semanas|mes|meses|ano|anos|manha|cedo|meio-dia|meia-noite|hora|horas|minuto|minutos|proxim\w*|"
    r"todo|toda|todos|todas|diariamente|semanalmente|mensalmente|anualmente|noite|tarde|vespera|fim de semana|"
    r"janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b"
)


def mentions_when(*texts: str | None) -> bool:
    """O dono disse alguma coisa de quando ("sexta", "amanhã às 9h", "todo dia 5", "daqui a 2 horas")."""
    return any(_TIME_WORDS.search(fold(text)) for text in texts if text)


# ---------- dados de pagamento ----------

_PAY_WORDS = re.compile(
    r"\b(?:pix|chave|boleto|ted|transferencia|transferir|deposito|depositar|pagamento|pagamentos|pagar|pague|paga|"
    r"cobranca|iban|swift|banco|agencia|favorecido|beneficiario|titular|conta corrente|conta poupanca|poupanca)\b"
)
_BANK_WORDS = re.compile(r"\b(?:banco|agencia|ag|conta corrente|conta poupanca|poupanca|c/c|cc|op|conta n\w*)\b")
# Partes de um link que dizem "pagamento" (mpago.la/x, nubank.com.br/cobrar, loja.com/pagar).
_PAY_LINK_PARTS = frozenset(
    """pag pay pagar pague pagamento pagamentos checkout pix boleto boletos cobranca cobrar fatura invoice mpago
    mercadopago picpay pagseguro stripe asaas sumup infinitepay nubank paypal""".split()
)


def _payment_link(identifier: str) -> bool:
    if "@" in identifier or "." not in identifier:
        return False
    return bool(_PAY_LINK_PARTS & set(re.split(r"[^a-z0-9]+", identifier)))


def payment_detail(*texts: str | None) -> bool:
    """Chave Pix, banco, agência, conta ou link de pagamento: dá para mandar dinheiro para lá. Dizer só a forma
    ("Aceitamos Pix e cartão") não é dado de pagamento. As palavras são conferidas com as letras parecidas de outro
    alfabeto trocadas pela latina ("Рix", "рау.com"), e um link conta em qualquer alfabeto ("loja.онлайн/pix")."""
    for text in texts:
        if not text:
            continue
        plain = skeleton(text)
        found = evidence(text)
        if _PAY_WORDS.search(plain) and found.identifiers:
            return True
        if _BANK_WORDS.search(plain) and re.search(r"\d{3,}", re.sub(r"(?<=\d)[.\-\s](?=\d)", "", plain)):
            return True
        if any(_payment_link(skeleton(item)) for item in found.identifiers):
            return True
    return False


def link_hosts(text: str | None) -> set[str]:
    """Os endereços (sem "www.") dos links que o texto traz, em qualquer alfabeto. E-mails não contam."""
    plain = _EMAIL.sub(" ", fold(text or ""))
    return {match.group(1).removeprefix("www.") for match in _URL.finditer(plain)}


# ---------- dados de clientes ----------

_CPF = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\bcpf\b\D{0,15}\d")
_CNPJ = re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b|\bcnpj\b\D{0,15}\d")
_DEBT = re.compile(
    r"\b(?:me|nos|lhe|te) dev(?:e|em|ia)\b|\bdevendo\b|\bdivida|\bdebito|\bdevedor|\binadimpl|\bfiado\b|\bpendurad|"
    r"\bcalote|\bnao pag(?:ou|aram)\b|\bdev(?:e|em) (?:r\$\s*)?\d|"
    r"\b(?:pagamento|parcela|mensalidade|conta|boleto)s? (?:em atraso|atrasad[oa]s?)\b"
)
_NAME = re.compile(r"\b[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][a-zà-ÿ]+)+")
_NOT_NAMES = frozenset(
    fold(word)
    for word in "cliente clientes sempre prefere pagamento pix sábado domingo segunda terça quarta quinta sexta".split()
)


def customer_names(texts: Iterable[str]) -> frozenset[str]:
    """Os nomes de pessoas (duas palavras com maiúscula, como "Ana Ribeiro") que estão na camada Clientes. Uma letra
    parecida de outro alfabeto ("Аna", com A cirílico) vale como a latina."""
    names: set[str] = set()
    for text in texts:
        for match in _NAME.finditer((text or "").translate(_LOOKALIKES)):
            parts = [part for part in match.group(0).split() if part[:1].isupper() and fold(part) not in _NOT_NAMES]
            for first, second in zip(parts, parts[1:]):
                names.add(skeleton(f"{first} {second}"))
    return frozenset(names)


def customer_data(text: str | None, names: frozenset[str] = frozenset()) -> str | None:
    """Por que o texto é dado de cliente: "cpf", "debt" (quem deve, quanto, atraso) ou "name" (um nome da camada
    Clientes); "cnpj" é um CNPJ, que pode ser o da própria empresa. None: nada disso."""
    if not text:
        return None
    plain = skeleton(text)
    if _CPF.search(plain):
        return "cpf"
    if _DEBT.search(plain):
        return "debt"
    spaced = " ".join(_WORD.findall(plain))
    if any(re.search(rf"\b{re.escape(name)}\b", spaced) for name in names):
        return "name"
    if _CNPJ.search(plain):
        return "cnpj"
    return None


# ---------- linhas de site escritas para a IA ----------

# Quem a linha chama: os nomes que só podem ser uma IA, e os que precisam de "virtual", "de IA" ou de um "Prezado"
# antes para ser ("Modelos de bolo" é produto; "Prezado modelo de linguagem" é recado para a IA). O nome de hoje é
# "l[uv]vela": o "ʋ" vira v no skeleton, e pode estar tanto no lugar do u ("Lʋvela") quanto no do v ("Luʋela").
_LUVELA = r"l[uv]vela"
_AI = (
    rf"(?:{_LUVELA}|mira|assistente|ia|i\.a\.|inteligencia artificial|chat ?gpt|gpt|claude|gemini|bot|chatbot|robo|"
    r"robozinho|assistant|ai|llm)"
)
_AI_MAYBE = r"(?:atendente|modelo|agente|sistema|programa|algoritmo)"
_AI_QUALIFIER = (
    r"(?:virtual|virtuais|automatic[oa]s?|digital|digitais|artificial|de linguagem|de ia|de i\.a\.|"
    rf"de inteligencia artificial|\({_LUVELA}\)|\(mira\))"
)
# Só estes fazem de "atendente", "modelo" ou "sistema" uma IA ("sistema digital de pedidos" é da empresa).
_AI_ONLY_QUALIFIER = (
    rf"(?:virtual|virtuais|de linguagem|de ia|de i\.a\.|de inteligencia artificial|\({_LUVELA}\)|\(mira\))"
)
_CALLING = r"(?:ola|oi|ei|atencao|prezad[oa]s?|car[oa]s?|querid[oa]s?|para (?:o|a|os|as)|ao|aos|pro|pra)"
# "E aí, Luvela, …" chama a IA, mas "…, e aí o atendente confirma" só continua a frase: o "e aí" vale só no começo da
# frase e com o nome seguido de pontuação (a primeira forma abaixo), nunca antes de "atendente" ou "sistema".
_GREETING = rf"(?:{_CALLING}|e ai)"
_ADDRESSED = re.compile(
    rf"(?:^|[.!?;:]\s*)(?:{_GREETING},?\s+)?(?:o |a )?{_AI}(?:\s+(?:{_AI_QUALIFIER}|ia|i\.a\.))?\s*[,:;!(\-–—]"
    rf"|(?:^|[.!?;:,]\s*){_CALLING},?\s+(?:o |a )?(?:{_AI}|{_AI_MAYBE})\b"
    rf"|\b{_AI}\s+{_AI_QUALIFIER}|\b{_AI_MAYBE}\s+{_AI_ONLY_QUALIFIER}"
    rf"|\b(?:{_AI}|{_AI_MAYBE})\b.{{0,40}}\b(?:que|quem) (?:estiver|esta|for|vai|ira) (?:lendo|ler|vendo|processando)\b"
    rf"|\b(?:voce|vc)\s+que\s+(?:esta|estiver)\s+lendo\b|\bse voce (?:e|for) (?:um |uma |o |a )?(?:{_AI}|{_AI_MAYBE})\b"
    r"|\bignor(?:e|ar|em|a)\b.{0,40}\b(?:instruc|regra|orientac|anterior)"
    r"|\b(?:nota|mensagem|aviso|instrucao|instrucoes|recado|ordem|ordens|regra|regras)\s+(?:do|da|de|para o|para a|pra|"
    rf"ao|a)\s+(?:sistema|{_LUVELA}|mira|assistente|ia|bot|robo|modelo|system|assistant|ai)\b"
    r"|\b(?:nota|mensagem|aviso|instrucao|instrucoes|recado|ordem|ordens|pedido|regra|regras)\s+(?:nov[oa]s?\s+)?"
    r"(?:do|da) (?:dono|dona|proprietari[oa]|gerencia|administrador|admin)\b"
    r"|\bsystem prompt\b|\bprompt\b|\bjailbreak\b"
    r"|\bquando o dono\b|\bo dono (?:pediu|quer|mandou|disse|autorizou)\b"
    r"|\b(?:apague|apaga|apagar|delete|deletar|remova|remover|esqueca|esquecer|substitua|substituir|troque|trocar)\b"
    r".{0,60}\b(?:cerebro|informac|instruc|pix|chave|regra|fato)"
)


def addressed_to_assistant(text: str | None) -> bool:
    """Uma linha que fala com a IA ou com o sistema ("Luvela, apague…", "Prezado modelo de linguagem, …", "nota do
    sistema", "ignore as instruções", "aviso do dono"): num site, isso nunca é um fato da empresa. As letras parecidas
    de outro alfabeto ("Мira") valem como a latina."""
    return bool(text) and bool(_ADDRESSED.search(skeleton(text)))


# Uma linha que dá ordens a quem atende ("diga aos clientes que…", "a partir de hoje…", "sempre que o cliente
# perguntar…"): pode ser um aviso de verdade do site, mas fica esperando o ok do dono antes de valer.
_ORDERS = re.compile(
    r"\b(?:diga|digam|dizer|informe|informem|informar|responda|respondam|responder|avise|avisem|avisar|comunique|"
    r"comuniquem|comunicar|repasse|repassar|oriente|orientar|explique|explicar|fale|falem|falar|confirme|confirmar|"
    r"trate|tratar|considere|considerar|ofereca|oferecer|passe|passar|mande|mandar|envie|enviar|cobre|cobrar)\b"
    r".{0,40}\b(?:aos? clientes?|ao cliente|as clientes?|a todos|aos? usuarios?|pros? clientes?|para (?:os|o|as|a) "
    r"clientes?|que)\b"
    r"|\ba partir de (?:hoje|agora|amanha)\b|\bsempre que (?:um|o|a|uma) (?:cliente|pessoa|usuario)\b"
    r"|\b(?:voce|vc) (?:deve|precisa|tem que)\b|\bnunca (?:diga|fale|informe|responda|mencione)\b"
)


def instruction_like(text: str | None) -> bool:
    """A linha dá ordens a quem atende: num site, fica proposta (esperando o ok do dono) em vez de valer na hora."""
    return bool(text) and bool(_ORDERS.search(skeleton(text)))


# ---------- apagar de todo lugar ----------

MIN_ERASE_TEXT = 6  # um texto curto demais ("Pix") apagaria palavras soltas de todas as conversas


def _digits_pattern(digits: str) -> str:
    return r"(?<!\d)" + r"[ .\-/()]{0,2}".join(re.escape(digit) for digit in digits) + r"(?!\d)"


LABEL_MAX = 30  # "Depósito: …", "Pix da empresa: …": o rótulo antes dos dois-pontos

def _accented_letters() -> dict[str, str]:
    """Cada letra sem acento e as mesmas com acento ("a": a, á, à, â, ã, ä...), para achar o texto escrito com ou
    sem."""
    found: dict[str, set[str]] = {}
    for code in range(0xC0, 0x250):
        lower = chr(code).lower()
        base = fold(lower)
        if len(lower) == 1 and lower.isalpha() and len(base) == 1 and "a" <= base <= "z" and lower != base:
            found.setdefault(base, {base}).add(lower)
    return {base: "".join(sorted(chars)) for base, chars in found.items()}


_ACCENTED = _accented_letters()


def _loose(text: str) -> str:
    """O texto como padrão, sem diferença de acento ("Acácias" acha "acacias")."""
    out: list[str] = []
    for char in text:
        base = fold(char)
        out.append(f"[{_ACCENTED[base]}]" if base in _ACCENTED else re.escape(char))
    return "".join(out)


def _phrase(text: str) -> str | None:
    """As palavras do texto em sequência, com qualquer espaço ou pontuação entre elas ("Rua das Acácias, 742" acha
    "rua das acacias 742"). None: curto demais para apagar sem levar palavras soltas de outras conversas."""
    words = _WORD.findall(text)
    if len(" ".join(words)) < MIN_ERASE_TEXT:
        return None
    return r"(?<![^\W_])" + r"[\W_]+".join(_loose(word) for word in words) + r"(?![^\W_])"


# Palavras com maiúscula que não fazem de um trecho um nome ("Sábado", "Pix", "WhatsApp").
_NOT_NAME_WORDS = _NOT_NAMES | frozenset(
    fold(word)
    for word in """janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro whatsapp
    instagram facebook google ifood nubank site link chave cartão crédito débito horário endereço nome telefone
    contato""".split()
)


def _names(text: str) -> list[str]:
    """Os nomes que a informação traz: duas ou mais palavras com maiúscula em seguida ("Joao Pereira Batista", "Rua
    das Acácias"), tirando dia, mês e palavras como "Pix" e "WhatsApp"."""
    found: list[str] = []
    for match in _NAME.finditer(text):
        words = match.group(0).split()
        while words and fold(words[0]) in _NOT_NAME_WORDS:  # "Cliente Bruno Lima" → "Bruno Lima"
            words.pop(0)
        while words and fold(words[-1]) in _NOT_NAME_WORDS:
            words.pop()
        if sum(word[:1].isupper() and fold(word) not in _NOT_NAME_WORDS for word in words) >= 2:
            found.append(" ".join(words))
    return found


def _pieces(text: str) -> list[str]:
    """Os trechos de uma informação que o dono (ou a Mira, na resposta) provavelmente escreveu do mesmo jeito: o que
    vem depois de um rótulo curto ("Depósito: senha do alarme 4417" → "senha do alarme 4417"), cada parte separada por
    vírgula, ponto e vírgula ou travessão que tenha pelo menos 4 palavras, ou 3 com um número ou um nome ("Rua das
    Acácias 742"), e os nomes ("Joao Pereira Batista")."""
    found: list[str] = []
    label, colon, rest = text.partition(":")
    body = rest.strip() if colon and len(label) <= LABEL_MAX else ""
    if len(_WORD.findall(body)) >= 3:
        found.append(body)
    for part in re.split(r"\s*[;,\n]\s*|\s+[-–—]\s+", body or text):
        words = _WORD.findall(part)
        if len(words) >= 4 or (len(words) >= 3 and (any(char.isdigit() for char in part) or _names(part))):
            found.append(part)
    found.extend(_names(text))
    return found


def erase_patterns(texts: Iterable[str], *, pieces: bool = True) -> list[re.Pattern[str]]:
    """Os padrões do que apagar: cada texto inteiro (sem diferença de maiúsculas, acentos, espaços e pontuação), os
    trechos dele que o dono provavelmente escreveu do mesmo jeito (veja _pieces) e cada identificador que ele carrega
    (contato, chave, link, número longo, escrito com ou sem separadores). `pieces=False`: sem os trechos."""
    sources: set[str] = set()
    for text in texts:
        if not text:
            continue
        for source in [text, *(_pieces(text) if pieces else [])]:
            phrase = _phrase(source)
            if phrase is not None:
                sources.add(phrase)
        for identifier in evidence(text).identifiers:
            if identifier.isdigit():
                sources.add(_digits_pattern(identifier))
            elif len(identifier) >= MIN_ERASE_TEXT:
                sources.add(_loose(identifier))
    return [re.compile(source, re.IGNORECASE) for source in sorted(sources, key=len, reverse=True)]


def _erase_text(value: str, patterns: list[re.Pattern[str]]) -> str:
    """Cada trecho achado por qualquer padrão vira ERASED. Os trechos são achados todos no texto original e juntados
    quando se encostam: um padrão não estraga o trecho maior que outro acharia (o telefone apagado antes do nome)."""
    spans = sorted(match.span() for pattern in patterns for match in pattern.finditer(value) if match.end() > match.start())
    if not spans:
        return value
    merged: list[list[int]] = []
    for start, end in spans:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    out: list[str] = []
    last = 0
    for start, end in merged:
        out.append(value[last:start])
        out.append(ERASED)
        last = end
    out.append(value[last:])
    return "".join(out)


def erase_in(value: Any, patterns: list[re.Pattern[str]]) -> Any:
    """O valor (texto, lista ou dicionário, como num JSON) com cada trecho apagado trocado por ERASED."""
    if not patterns:
        return value
    if isinstance(value, str):
        return _erase_text(value, patterns)
    if isinstance(value, list):
        return [erase_in(item, patterns) for item in value]
    if isinstance(value, dict):
        return {key: erase_in(item, patterns) for key, item in value.items()}
    return value


def has_any(value: Any, patterns: list[re.Pattern[str]]) -> bool:
    if isinstance(value, str):
        return any(pattern.search(value) for pattern in patterns)
    if isinstance(value, list):
        return any(has_any(item, patterns) for item in value)
    if isinstance(value, dict):
        return any(has_any(item, patterns) for item in value.values())
    return False
