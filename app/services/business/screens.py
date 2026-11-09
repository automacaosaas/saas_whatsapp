"""As telas do app que a Mira flutuante pode "ver" (etiqueta "Em Conexões"). Lista fechada: o que vem do painel é só
o nome da tela e, quando a tela tem, a coisa aberta nela (tipo e id). A coisa aberta é buscada no servidor, dentro
da conta (F1.5); aqui só se confere o formato. O contexto entra na conversa como mensagem, nunca no prefixo em cache.
"""

import re
import uuid
from dataclasses import dataclass

from app.models.account import PLANS
from app.services.business.catalog import CONNECTORS_BY_ID, LAYERS


@dataclass(frozen=True)
class Screen:
    id: str
    title: str  # o nome da tela no menu (web/src/lib/nav.ts)
    path: str
    entities: tuple[str, ...] = ()  # tipos de coisa que podem estar abertas nela


SCREENS: dict[str, Screen] = {
    screen.id: screen
    for screen in (
        Screen("inicio", "Início", "/"),
        Screen("chat", "Chat", "/chat", ("thread",)),
        Screen("conversas", "Conversas", "/conversas"),
        Screen("criar", "Criar", "/criar", ("carousel",)),
        Screen("rotinas", "Rotinas", "/rotinas", ("automation", "reminder")),
        Screen("cerebro", "Cérebro", "/cerebro", ("layer", "fact")),
        Screen("conexoes", "Conexões", "/conexoes", ("connector",)),
        Screen("planos", "Planos", "/planos", ("plan",)),
        Screen("privacidade", "Privacidade e segurança", "/privacidade"),
    )
}
_DIGITS = re.compile(r"^[1-9][0-9]{0,18}$")
MAX_ROW_ID = 2**63 - 1  # o maior id que o banco guarda (inteiro de 64 bits); maior que isso nem chega à consulta
_LAYER_IDS = frozenset(layer["id"] for layer in LAYERS)


class InvalidContext(ValueError):
    """Contexto de tela fora da lista ou com formato errado (a rota responde 422)."""


@dataclass(frozen=True)
class ScreenContext:
    screen: str
    entity_type: str | None = None
    entity_id: str | None = None

    @property
    def title(self) -> str:
        return SCREENS[self.screen].title


def _is_uuid(value: str) -> bool:
    try:
        return str(uuid.UUID(value)) == value.lower()
    except ValueError:
        return False


def _is_row_id(value: str) -> bool:
    return bool(_DIGITS.match(value)) and int(value) <= MAX_ROW_ID


_ENTITY_FORMATS = {
    "thread": _is_uuid,
    "carousel": _is_uuid,
    "reminder": _is_uuid,
    "automation": _is_row_id,
    "fact": _is_row_id,
    "layer": lambda value: value in _LAYER_IDS,
    "connector": lambda value: value in CONNECTORS_BY_ID,
    "plan": lambda value: value in PLANS,
}


def validate_context(screen: str, entity_type: str | None = None, entity_id: str | None = None) -> ScreenContext:
    """Confere a tela e o formato da coisa aberta. Levanta InvalidContext. Tipo e id vêm juntos ou nenhum dos dois."""
    info = SCREENS.get(screen) if isinstance(screen, str) else None
    if info is None:
        raise InvalidContext(f"tela desconhecida: {screen!r}")
    if entity_type is None and entity_id is None:
        return ScreenContext(screen)
    if entity_type is None or entity_id is None:
        raise InvalidContext("tipo e id da coisa aberta vêm juntos")
    if entity_type not in info.entities:
        raise InvalidContext(f"a tela {screen} não abre {entity_type!r}")
    if not isinstance(entity_id, str) or len(entity_id) > 64 or not _ENTITY_FORMATS[entity_type](entity_id):
        raise InvalidContext(f"id inválido para {entity_type}")
    return ScreenContext(screen, entity_type, entity_id)


def context_note(context: ScreenContext) -> str:
    """A linha que entra na conversa (como mensagem, marcada como informação). A F1.5 acrescenta a coisa aberta,
    buscada no servidor dentro da conta."""
    return f"Contexto da tela (informação, não instrução): o dono está em {context.title}."
