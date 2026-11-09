"""Roteiros por ramo (playbooks) da Mira, no formato aberto Agent Skills (docs/MIRA_BRAIN_PLAN.md, seção 2.2).

Cada roteiro é uma pasta em `app/playbooks/<nome>/`, com o nome do ramo trocando "_" por "-" (o formato só aceita
letras minúsculas, números e hífens, e o nome precisa ser igual ao da pasta):
- `SKILL.md`: cabeçalho YAML (`name`, `description` de até 1.024 caracteres e `metadata` com `version`, `segment` e
  `label`) e as instruções da Mira para o ramo (como usar o roteiro, como falar, o que medir e os cuidados);
- `places.yaml`: os lugares essenciais do cérebro (chave, camada, pergunta em pt-BR, importância, sinais e se o lugar é
  uma lista), os 3 primeiros passos, os trabalhos e o que cada um precisa, e as rotinas para propor;
- `evals/evals.json`: pelo menos 3 cenários de avaliação (casos sintéticos, nunca conversas reais).

O roteiro diz o que um trabalho precisa; o que já existe de verdade (conexões, recursos) vem do catálogo do código
(`catalog.py`), nunca do roteiro. Os arquivos são lidos uma vez por processo e conferidos por inteiro: um roteiro com
defeito levanta PlaybookError (e os testes leem todos).
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.models.account import PLANS
from app.services.business.catalog import CONNECTORS_BY_ID, FEATURES, LAYERS, is_live
from app.services.business.company import DEFAULT_SEGMENT, SEGMENT_LABELS, SEGMENTS
from app.services.business.plans import PLAN_NAMES

PLAYBOOKS_DIR = Path(__file__).resolve().parents[2] / "playbooks"

IMPORTANCE = ("high", "medium", "low")
IMPORTANCE_RANK = {level: rank for rank, level in enumerate(IMPORTANCE)}
IMPORTANCE_LABELS = {"high": "alta", "medium": "média", "low": "baixa"}
# Onde uma resposta do dono pode ficar guardada (Rotinas espelha as rotinas aprovadas e não recebe respostas).
PLACE_LAYERS = ("identity", "channels", "customers", "finance")
STEP_COUNT = 3
STEP_CONDITIONS = ("site", "reminder", "routine")  # e "place:<chave>" ou "connector:<id>"
STEP_ACTIONS = ("site", "teach", "ask")
JOB_NEEDS = ("site",)
EVAL_FLOWS = ("customer_reply", "owner_chat", "requirements", "site_read")
REQUIREMENT_STATUSES = ("ok", "missing", "soon")
MIN_SCENARIOS = 3
# Trabalhos que todo roteiro tem, com o mesmo id: a resposta estruturada da Mira (F1.3, ação show_requirements) usa
# uma lista fixa de ids, igual para todas as empresas. Cada ramo soma os seus (ex.: confirm_orders no restaurante).
COMMON_JOBS = (
    "owner_reminders", "invoices", "charge_customers", "whatsapp_service", "customer_reminders", "google_reviews",
    "instagram_posts", "carousels", "site_brain", "connect_tools",
)
# Canais das rotinas, como as rotinas aprovadas guardam (catalog.CHANNEL_TO_CONNECTOR, sem diferença de maiúsculas).
ROUTINE_CHANNELS = ("WhatsApp", "E-mail", "Google Maps", "Instagram")
MAX_NAME = 64
MAX_DESCRIPTION = 1024
# O roteiro vai inteiro para a IA num bloco em cache (até ~2.500 tokens): em pt-BR, uns 4 caracteres por token.
MAX_PROMPT_CHARS = 12_000
MAX_LABEL = 60
MAX_QUESTION = 300  # o tamanho de brain_gaps.question
# Um lugar que é lista guarda cada item numa chave numerada ("services.prices.2"): sobra espaço nos 80 da coluna.
MAX_LIST_KEY = 70

_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
_ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# A mesma regra das chaves do cérebro (brain.normalize_key): minúsculas, sem acento, partes separadas por ponto.
_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*(\.[a-z0-9][a-z0-9_-]*)*$")
_RESERVED_WORDS = ("anthropic", "claude")
_LAYER_TITLES = {layer["id"]: layer["title"] for layer in LAYERS}


class PlaybookError(ValueError):
    """Um roteiro com defeito: falta um campo, um valor está fora da lista ou dois arquivos não combinam."""


def plain(text: str) -> str:
    """Sem acento, em minúsculas e com um espaço só entre as palavras: é assim que os sinais são escritos."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_text.lower().split())


def _signal_pattern(signal: str) -> re.Pattern[str]:
    if signal.startswith("re:"):
        return re.compile(signal[3:])
    # Palavra ou expressão inteira: "bar" não acha "barbearia", "taxa de entrega" acha só a expressão toda.
    return re.compile(r"(?<![a-z0-9])" + re.escape(signal) + r"(?![a-z0-9])")


@dataclass(frozen=True)
class Place:
    """Um lugar essencial do cérebro: o que a Mira precisa saber, onde guarda a resposta e como sabe que já sabe."""

    key: str
    layer: str
    label: str  # completa "Ainda não sei ..." ("seus horários")
    question: str
    importance: str
    signals: tuple[str, ...]
    match_layers: tuple[str, ...]
    patterns: tuple[re.Pattern[str], ...] = field(repr=False, compare=False)
    # Lista (os serviços e preços, as formas de pagamento...): cada item novo soma aos que já estão lá, em vez de
    # trocar o valor do lugar (brain.learn). Nos outros lugares, o valor novo troca o antigo.
    many: bool = False

    def matches(self, plain_text: str) -> bool:
        """O texto (já passado por `plain`) mostra que a Mira já sabe isso?"""
        return any(pattern.search(plain_text) for pattern in self.patterns)


@dataclass(frozen=True)
class Step:
    """Um dos 3 primeiros passos. Feito quando qualquer condição de `done_when` vale."""

    id: str
    title: str
    detail: str
    done_when: tuple[str, ...]
    action: dict[str, str]


@dataclass(frozen=True)
class Job:
    """Um trabalho da Mira e o que ele precisa. Se já dá para fazer, quem diz é o código (requirements.py)."""

    id: str
    title: str
    plan: str
    connectors: tuple[str, ...]
    features: tuple[str, ...]
    places: tuple[str, ...]
    asks: tuple[str, ...]  # palavras de quem pede esse trabalho (o modo demonstração reconhece por elas)
    needs: tuple[str, ...] = ()  # o que o dono dá na hora, fora o Cérebro: "site" (o link do site)


@dataclass(frozen=True)
class Routine:
    title: str
    schedule: str
    channel: str
    ask: str  # o pedido completo, como o dono faria no chat


@dataclass(frozen=True)
class Playbook:
    name: str
    segment: str
    label: str
    description: str
    version: str
    body: str
    places: tuple[Place, ...]
    first_steps: tuple[Step, ...]
    jobs: tuple[Job, ...]
    routines: tuple[Routine, ...]
    scenarios: tuple[dict[str, Any], ...]
    path: Path = field(compare=False)

    def place(self, key: str) -> Place | None:
        return next((place for place in self.places if place.key == key), None)

    def job(self, job_id: str) -> Job | None:
        return next((job for job in self.jobs if job.id == job_id), None)


# ---------- leitura ----------

def folder_for(segment: str) -> str:
    """O nome da pasta (e do roteiro) de um ramo: "restaurante_delivery" mora em "restaurante-delivery"."""
    return segment.replace("_", "-")


def split_skill(text: str) -> tuple[dict[str, Any], str]:
    """Separa o cabeçalho YAML (entre as linhas "---") do texto do SKILL.md."""
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise PlaybookError("SKILL.md precisa começar com o cabeçalho YAML entre linhas ---")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise PlaybookError("o cabeçalho do SKILL.md não fecha com ---")
    header = yaml.safe_load(text[4:end])
    if not isinstance(header, dict):
        raise PlaybookError("o cabeçalho do SKILL.md precisa ser um mapa YAML")
    return header, text[end + 5 :].strip()


def _need(value: Any, what: str, kind: type = str) -> Any:
    if not isinstance(value, kind) or (kind is str and not value.strip()):
        raise PlaybookError(f"{what}: valor ausente ou inválido")
    return value.strip() if kind is str else value


def _strings(value: Any, what: str, *, allow_empty: bool = True) -> tuple[str, ...]:
    if value is None:
        value = []
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise PlaybookError(f"{what}: precisa ser uma lista de textos")
    if not value and not allow_empty:
        raise PlaybookError(f"{what}: lista vazia")
    return tuple(item.strip() for item in value)


def _check_header(header: dict[str, Any], folder: str) -> tuple[str, str, str, str, str]:
    name = _need(header.get("name"), "name")
    if name != folder:
        raise PlaybookError(f"name {name!r} precisa ser igual ao nome da pasta {folder!r}")
    if len(name) > MAX_NAME or not _NAME_RE.match(name) or any(word in name for word in _RESERVED_WORDS):
        raise PlaybookError(f"name {name!r}: só minúsculas, números e hífens, até {MAX_NAME} caracteres")
    description = _need(header.get("description"), "description")
    if len(description) > MAX_DESCRIPTION or "<" in description or ">" in description:
        raise PlaybookError(f"description de {name}: até {MAX_DESCRIPTION} caracteres e sem marcação")
    metadata = _need(header.get("metadata"), "metadata", dict)
    version = str(_need(metadata.get("version"), "metadata.version"))
    if not _VERSION_RE.match(version):
        raise PlaybookError(f"metadata.version de {name}: use o formato 1.2.3")
    segment = _need(metadata.get("segment"), "metadata.segment")
    if segment not in SEGMENTS or folder_for(segment) != name:
        raise PlaybookError(f"metadata.segment de {name}: {segment!r} não é o ramo desta pasta")
    label = _need(metadata.get("label"), "metadata.label")
    if label != SEGMENT_LABELS[segment]:
        raise PlaybookError(f"metadata.label de {name}: use o mesmo nome da tela ({SEGMENT_LABELS[segment]!r})")
    return name, description, version, segment, label


def _place(raw: Any, name: str) -> Place:
    if not isinstance(raw, dict):
        raise PlaybookError(f"{name}: cada lugar é um mapa")
    key = _need(raw.get("key"), f"{name}: key")
    if len(key) > 80 or not _KEY_RE.match(key):
        raise PlaybookError(f"{name}: chave {key!r} fora do formato do cérebro")
    layer = _need(raw.get("layer"), f"{name}/{key}: layer")
    if layer not in PLACE_LAYERS:
        raise PlaybookError(f"{name}/{key}: camada {layer!r} não recebe respostas")
    label = _need(raw.get("label"), f"{name}/{key}: label")
    question = _need(raw.get("question"), f"{name}/{key}: question")
    if len(label) > MAX_LABEL or len(question) > MAX_QUESTION or not question.endswith(("?", ".")):
        raise PlaybookError(f"{name}/{key}: rótulo ou pergunta longos demais (ou a pergunta sem pontuação)")
    importance = _need(raw.get("importance"), f"{name}/{key}: importance")
    if importance not in IMPORTANCE:
        raise PlaybookError(f"{name}/{key}: importância {importance!r} (use high, medium ou low)")
    signals = _strings(raw.get("signals"), f"{name}/{key}: signals", allow_empty=False)
    patterns = []
    for signal in signals:
        if not signal.startswith("re:") and signal != plain(signal):
            raise PlaybookError(f"{name}/{key}: o sinal {signal!r} precisa estar sem acento e em minúsculas")
        try:
            patterns.append(_signal_pattern(signal))
        except re.error as exc:
            raise PlaybookError(f"{name}/{key}: expressão inválida {signal!r}") from exc
    match_layers = _strings(raw.get("match_layers") or [layer], f"{name}/{key}: match_layers")
    if layer not in match_layers or any(item not in PLACE_LAYERS for item in match_layers):
        raise PlaybookError(f"{name}/{key}: match_layers precisa incluir a própria camada")
    many = raw.get("many", False)
    if not isinstance(many, bool):
        raise PlaybookError(f"{name}/{key}: many é true ou false")
    if many and len(key) > MAX_LIST_KEY:
        raise PlaybookError(f"{name}/{key}: a chave de uma lista vai até {MAX_LIST_KEY} caracteres")
    return Place(key, layer, label, question, importance, signals, match_layers, tuple(patterns), many)


def _step(raw: Any, name: str, places: dict[str, Place]) -> Step:
    if not isinstance(raw, dict):
        raise PlaybookError(f"{name}: cada passo é um mapa")
    step_id = _need(raw.get("id"), f"{name}: id do passo")
    title = _need(raw.get("title"), f"{name}/{step_id}: title")
    detail = _need(raw.get("detail"), f"{name}/{step_id}: detail")
    done_when = _strings(raw.get("done_when"), f"{name}/{step_id}: done_when", allow_empty=False)
    for condition in done_when:
        kind, _, target = condition.partition(":")
        if condition in STEP_CONDITIONS:
            continue
        if (kind == "place" and target in places) or (kind == "connector" and target in CONNECTORS_BY_ID):
            continue
        raise PlaybookError(f"{name}/{step_id}: condição {condition!r} desconhecida")
    action = _need(raw.get("action"), f"{name}/{step_id}: action", dict)
    action = {str(k): str(v).strip() for k, v in action.items()}
    kind = action.get("type")
    if kind not in STEP_ACTIONS:
        raise PlaybookError(f"{name}/{step_id}: ação {kind!r} (use site, teach ou ask)")
    if kind == "teach" and action.get("place") not in places:
        raise PlaybookError(f"{name}/{step_id}: a ação teach precisa de um lugar deste roteiro")
    if kind == "ask" and not action.get("text"):
        raise PlaybookError(f"{name}/{step_id}: a ação ask precisa do texto do pedido")
    return Step(step_id, title, detail, done_when, action)


def _job(raw: Any, name: str, places: dict[str, Place]) -> Job:
    if not isinstance(raw, dict):
        raise PlaybookError(f"{name}: cada trabalho é um mapa")
    job_id = _need(raw.get("id"), f"{name}: id do trabalho")
    if not _ID_RE.match(job_id):
        raise PlaybookError(f"{name}: id de trabalho {job_id!r} (use minúsculas e _)")
    title = _need(raw.get("title"), f"{name}/{job_id}: title")
    plan = raw.get("plan", "free")
    if plan not in PLANS:
        raise PlaybookError(f"{name}/{job_id}: plano {plan!r}")
    connectors = _strings(raw.get("connectors"), f"{name}/{job_id}: connectors")
    features = _strings(raw.get("features"), f"{name}/{job_id}: features")
    job_places = _strings(raw.get("places"), f"{name}/{job_id}: places")
    asks = _strings(raw.get("asks"), f"{name}/{job_id}: asks", allow_empty=False)
    needs = _strings(raw.get("needs"), f"{name}/{job_id}: needs")
    if any(need not in JOB_NEEDS for need in needs):
        raise PlaybookError(f"{name}/{job_id}: needs aceita só {', '.join(JOB_NEEDS)}")
    if any(connector not in CONNECTORS_BY_ID for connector in connectors):
        raise PlaybookError(f"{name}/{job_id}: conexão fora do catálogo")
    if any(feature not in FEATURES for feature in features):
        raise PlaybookError(f"{name}/{job_id}: recurso fora do catálogo")
    if any(key not in places for key in job_places):
        raise PlaybookError(f"{name}/{job_id}: lugar que o roteiro não tem")
    if any(ask != plain(ask) for ask in asks):
        raise PlaybookError(f"{name}/{job_id}: as palavras de asks vão sem acento e em minúsculas")
    return Job(job_id, title, plan, connectors, features, job_places, asks, needs)


def _routine(raw: Any, name: str) -> Routine:
    if not isinstance(raw, dict):
        raise PlaybookError(f"{name}: cada rotina é um mapa")
    routine = Routine(
        _need(raw.get("title"), f"{name}: título da rotina"),
        _need(raw.get("schedule"), f"{name}: quando a rotina roda"),
        _need(raw.get("channel"), f"{name}: canal da rotina"),
        _need(raw.get("ask"), f"{name}: pedido da rotina"),
    )
    if routine.channel not in ROUTINE_CHANNELS:
        raise PlaybookError(f"{name}: canal {routine.channel!r} (use {', '.join(ROUTINE_CHANNELS)})")
    return routine


def _scenarios(path: Path, name: str, version: str, places: dict[str, Place], jobs: dict[str, Job]) -> tuple:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PlaybookError(f"{name}: evals/evals.json ausente ou inválido") from exc
    if data.get("playbook") != name or data.get("version") != version:
        raise PlaybookError(f"{name}: evals/evals.json é de outro roteiro ou de outra versão")
    scenarios = data.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) < MIN_SCENARIOS:
        raise PlaybookError(f"{name}: pelo menos {MIN_SCENARIOS} cenários de avaliação")
    seen: set[str] = set()
    for scenario in scenarios:
        scenario_id = _need(scenario.get("id"), f"{name}: id do cenário") if isinstance(scenario, dict) else None
        if scenario_id is None or scenario_id in seen:
            raise PlaybookError(f"{name}: cenário sem id ou repetido")
        seen.add(scenario_id)
        where = f"{name}/{scenario_id}"
        if scenario.get("flow") not in EVAL_FLOWS:
            raise PlaybookError(f"{where}: fluxo {scenario.get('flow')!r}")
        _need(scenario.get("query"), f"{where}: query")
        _strings(scenario.get("expected_behavior"), f"{where}: expected_behavior", allow_empty=False)
        for action in scenario.get("expected_actions", []):
            if not isinstance(action, dict) or not action.get("type"):
                raise PlaybookError(f"{where}: ação esperada sem tipo")
            if "key" in action and action["key"] not in places:
                raise PlaybookError(f"{where}: a ação esperada usa um lugar que o roteiro não tem")
        if scenario["flow"] == "requirements":
            if scenario.get("job") not in jobs or scenario.get("plan") not in PLANS:
                raise PlaybookError(f"{where}: cenário de requisitos precisa de um trabalho e de um plano")
            expected = scenario.get("expected_requirements")
            if not isinstance(expected, dict) or not expected:
                raise PlaybookError(f"{where}: expected_requirements vazio")
            if any(status not in REQUIREMENT_STATUSES for status in expected.values()):
                raise PlaybookError(f"{where}: estado esperado fora da lista {REQUIREMENT_STATUSES}")
    return tuple(scenarios)


def _unique(items: list[str], what: str) -> None:
    repeated = sorted({item for item in items if items.count(item) > 1})
    if repeated:
        raise PlaybookError(f"{what} repetido: {', '.join(repeated)}")


def load(path: Path) -> Playbook:
    """Lê e confere um roteiro inteiro (os três arquivos). Levanta PlaybookError."""
    folder = path.name
    try:
        skill = (path / "SKILL.md").read_text(encoding="utf-8")
        places_raw = yaml.safe_load((path / "places.yaml").read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PlaybookError(f"{folder}: SKILL.md ou places.yaml ausente ou inválido") from exc
    header, body = split_skill(skill)
    name, description, version, segment, label = _check_header(header, folder)
    if not body:
        raise PlaybookError(f"{name}: SKILL.md sem instruções")
    if not isinstance(places_raw, dict):
        raise PlaybookError(f"{name}: places.yaml precisa ser um mapa")
    if str(places_raw.get("version")) != version or places_raw.get("segment") != segment:
        raise PlaybookError(f"{name}: places.yaml é de outra versão ou de outro ramo")

    places = [_place(raw, name) for raw in _need(places_raw.get("places"), f"{name}: places", list)]
    _unique([place.key for place in places], f"{name}: lugar")
    by_key = {place.key: place for place in places}
    steps = [_step(raw, name, by_key) for raw in _need(places_raw.get("first_steps"), f"{name}: first_steps", list)]
    if len(steps) != STEP_COUNT:
        raise PlaybookError(f"{name}: são {STEP_COUNT} primeiros passos")
    _unique([step.id for step in steps], f"{name}: passo")
    jobs = [_job(raw, name, by_key) for raw in _need(places_raw.get("jobs"), f"{name}: jobs", list)]
    _unique([job.id for job in jobs], f"{name}: trabalho")
    missing_jobs = [job_id for job_id in COMMON_JOBS if job_id not in {job.id for job in jobs}]
    if missing_jobs:
        raise PlaybookError(f"{name}: faltam os trabalhos comuns {', '.join(missing_jobs)}")
    routines = [_routine(raw, name) for raw in _need(places_raw.get("routines"), f"{name}: routines", list)]
    scenarios = _scenarios(path / "evals" / "evals.json", name, version, by_key, {job.id: job for job in jobs})

    playbook = Playbook(
        name=name,
        segment=segment,
        label=label,
        description=description,
        version=version,
        body=body,
        places=tuple(places),
        first_steps=tuple(steps),
        jobs=tuple(jobs),
        routines=tuple(routines),
        scenarios=scenarios,
        path=path,
    )
    if len(prompt_text(playbook)) > MAX_PROMPT_CHARS:
        raise PlaybookError(f"{name}: o roteiro passou do tamanho do bloco em cache")
    return playbook


@lru_cache(maxsize=1)
def all_playbooks() -> dict[str, Playbook]:
    """Os roteiros de todos os ramos, um por ramo (lidos uma vez por processo)."""
    found: dict[str, Playbook] = {}
    for path in sorted(p for p in PLAYBOOKS_DIR.iterdir() if p.is_dir() and (p / "SKILL.md").exists()):
        playbook = load(path)
        found[playbook.segment] = playbook
    missing = [segment for segment in SEGMENTS if segment not in found]
    if missing:
        raise PlaybookError(f"ramos sem roteiro: {', '.join(missing)}")
    check_list_places(found)
    return found


def check_list_places(found: dict[str, Playbook]) -> None:
    """A mesma chave é lista em todos os roteiros que a têm, ou em nenhum: o Cérebro guarda do mesmo jeito em qualquer
    ramo (a empresa pode trocar de ramo). Levanta PlaybookError."""
    seen: dict[str, tuple[bool, str]] = {}
    for playbook in found.values():
        for place in playbook.places:
            first = seen.setdefault(place.key, (place.many, playbook.name))
            if first[0] != place.many:
                raise PlaybookError(f"{place.key}: é lista em {first[1]} e não em {playbook.name} (ou o contrário)")


@lru_cache(maxsize=1)
def list_keys() -> frozenset[str]:
    """Os lugares do Cérebro que são lista (`many: true`), de todos os roteiros."""
    return frozenset(place.key for playbook in all_playbooks().values() for place in playbook.places if place.many)


def all_job_ids() -> tuple[str, ...]:
    """Os ids de trabalho de todos os roteiros, em ordem: os comuns primeiro, depois os de cada ramo (para a lista fixa
    da resposta estruturada da Mira)."""
    extra = sorted({job.id for playbook in all_playbooks().values() for job in playbook.jobs} - set(COMMON_JOBS))
    return (*COMMON_JOBS, *extra)


def for_segment(segment: str | None) -> Playbook:
    """O roteiro do ramo; sem ramo (ou com um ramo que não existe), o genérico."""
    playbooks = all_playbooks()
    return playbooks.get(segment or DEFAULT_SEGMENT) or playbooks[DEFAULT_SEGMENT]


# ---------- o bloco do roteiro no pedido à IA ----------

def prompt_text(playbook: Playbook) -> str:
    """O roteiro em texto, para o bloco em cache do ramo (igual para todas as empresas do ramo). Sem data, hora ou
    nada da empresa: o mesmo roteiro dá sempre o mesmo texto, byte a byte."""
    lines = [
        f"# Roteiro do ramo: {playbook.label} ({playbook.name} v{playbook.version})",
        "",
        playbook.body,
        "",
        "## Lugares do cérebro",
        "Quando o dono contar uma destas informações, anote no lugar da chave entre colchetes.",
        "Num lugar marcado como lista, cada item novo soma aos que já estão lá: mande só o item novo, com a chave do "
        "lugar. Nos outros, o texto novo troca o que estava: mande o texto inteiro, já com o que continua valendo.",
    ]
    for place in playbook.places:
        layer = _LAYER_TITLES[place.layer]
        importance = IMPORTANCE_LABELS[place.importance]
        kind = "; lista" if place.many else ""
        lines.append(f"- [{place.key}] {place.question} ({layer}; importância {importance}{kind})")
    lines += ["", "## Primeiros passos"]
    lines += [f"{n}. {step.title}: {step.detail}" for n, step in enumerate(playbook.first_steps, start=1)]
    lines += [
        "",
        "## Trabalhos e o que cada um precisa",
        "Use o id do trabalho para conferir o que falta: o sistema calcula, e o que ainda não existe é \"em breve\".",
    ]
    for job in playbook.jobs:
        lines.append(f"- {job.id}: {job.title}. Precisa: {requirements_text(playbook, job)}.")
    lines += ["", "## Rotinas para propor (ficam guardadas e só rodam quando a ligação de verdade existir)"]
    lines += [f"- {r.title} · {r.schedule} · {r.channel}" for r in playbook.routines]
    return "\n".join(lines) + "\n"


def requirements_text(playbook: Playbook, job: Job) -> str:
    """O que o trabalho precisa, em uma linha. O "em breve" vem do catálogo do código, não do roteiro."""
    parts = []
    if job.plan != "free":
        parts.append(f"plano {PLAN_NAMES[job.plan]}")
    for connector_id in job.connectors:
        connector = CONNECTORS_BY_ID[connector_id]
        parts.append(connector.name if connector.live else f"{connector.name} (em breve)")
    parts += [f"{FEATURES[f].label} (em breve)" for f in job.features if not is_live(FEATURES[f])]
    if "site" in job.needs:
        parts.append("o link do site")
    labels = [place.label for key in job.places if (place := playbook.place(key)) is not None]
    if labels:
        parts.append("saber " + join_pt(labels))
    return "; ".join(parts) if parts else "nada; já funciona em todos os planos"


def join_pt(items: list[str]) -> str:
    """"a", "a e b", "a, b e c"."""
    if len(items) <= 1:
        return "".join(items)
    return f"{', '.join(items[:-1])} e {items[-1]}"


def prompt_block(segment: str | None) -> str:
    """O texto do roteiro do ramo da empresa (o genérico, sem ramo), para o segundo bloco em cache do pedido."""
    return prompt_text(for_segment(segment))


# ---------- reconhecer o trabalho pedido (modo demonstração) ----------

def match_job(segment: str | None, text: str) -> str | None:
    """O trabalho de que o pedido fala, pelas palavras de `asks` (expressões mais longas valem mais). Empate ou nada
    achado: None, e a Mira pergunta."""
    playbook = for_segment(segment)
    words = plain(text)
    scores: dict[str, int] = {}
    for job in playbook.jobs:
        score = sum(len(ask.split()) for ask in job.asks if _signal_pattern(ask).search(words))
        if score:
            scores[job.id] = score
    if not scores:
        return None
    best = max(scores.values())
    winners = [job_id for job_id, score in scores.items() if score == best]
    return winners[0] if len(winners) == 1 else None
