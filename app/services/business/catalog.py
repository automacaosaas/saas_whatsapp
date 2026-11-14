"""Catálogo fixo das camadas do cérebro, dos conectores e do que já existe de verdade no app.

Regra da casa: a tela e a Luvela só afirmam o que o código faz. Por isso cada conector diz se a ligação de verdade
já existe (`live`) e cada recurso também (FEATURES). O que ainda não existe aparece como "em breve", nunca como pronto.
"""

from dataclasses import dataclass

from app.core.config import settings

LAYERS: list[dict[str, str]] = [
    {"id": "identity", "title": "Identidade", "description": "O que a empresa faz, serviços, horários, endereço e jeito de falar."},
    {"id": "channels", "title": "Canais", "description": "Por onde os clientes chegam: WhatsApp, e-mail, site."},
    {"id": "customers", "title": "Clientes", "description": "Quem são, o que já pediram e o que está pendente."},
    # A cobrança de cada cliente (quem deve, quanto, quando) nunca mora aqui: esta camada pode aparecer para clientes.
    {"id": "finance", "title": "Financeiro", "description": "Preços, planos e formas de pagamento."},
    {"id": "routines", "title": "Rotinas", "description": "O que a Luvela vai fazer sozinha, quando você aprovar."},
]


@dataclass(frozen=True)
class ConnectorInfo:
    id: str
    name: str
    description: str
    # O que conectar alimenta no Cérebro. Enquanto a ligação de verdade não existe, a frase diz quando vai alimentar.
    feeds: str
    default_permission: str
    pro_only: bool
    coming_soon: bool = False
    # A ligação de verdade existe? Hoje nenhuma existe: conectar só guarda a permissão para quando ela chegar.
    live: bool = False


SOON = "quando a ligação de verdade chegar"

CONNECTORS: list[ConnectorInfo] = [
    # O site é lido pelo link que o dono passa no Cérebro (com a IA ligada); conectar o cartão não lê nada sozinho.
    ConnectorInfo(
        "site", "Site e links", "A Luvela lê seu site, cardápio, catálogo ou qualquer link público.",
        "Identidade, Canais e Financeiro (pelo link no Cérebro)", "read", False,
    ),
    ConnectorInfo(
        "google_maps", "Google Maps",
        "Em breve, a Luvela vai ler endereço, horários e avaliações do seu Perfil da Empresa.",
        f"Identidade, {SOON}", "read", False,
    ),
    # Sem a ligação de verdade ainda (conectar só guarda a permissão), o texto fala do que vem, nunca de algo que já roda.
    ConnectorInfo(
        "whatsapp", "WhatsApp Business",
        "Em breve, a Luvela vai atender, confirmar horários e enviar cobranças pelo número oficial.",
        f"Canais e Clientes, {SOON}", "approve", True,
    ),
    ConnectorInfo(
        "payments", "Pagamentos",
        "Em breve, a Luvela vai cobrar seus clientes por Pix e boleto, com a sua conta Asaas, Mercado Pago ou Efí.",
        f"Financeiro, {SOON}", "suggest", True,
    ),
    ConnectorInfo(
        "gmail", "Gmail", "Contatos que chegam por e-mail entram no mesmo fluxo de atendimento.",
        f"Canais, {SOON}", "suggest", True, coming_soon=True,
    ),
    ConnectorInfo(
        "instagram", "Instagram", "Mensagens diretas e comentários respondidos pela Luvela.",
        f"Canais, {SOON}", "suggest", True, coming_soon=True,
    ),
]

CONNECTORS_BY_ID = {c.id: c for c in CONNECTORS}

# Mesmos rótulos da tela Conexões (web/src/lib/permissions.ts), usados no histórico.
PERMISSION_LABELS = {
    "read": "Só ler",
    "suggest": "Sugerir",
    "approve": "Agir com aprovação",
    "auto": "Agir sozinha",
}

# Frases que versões antigas gravavam no Cérebro ao conectar, sem nada conectado de verdade. Hoje conectar não grava
# nada; estas frases só servem para tirar do Cérebro as que ficaram (ao mexer na conexão ou ao desconectar).
CONNECT_FACTS: dict[str, tuple[str, str]] = {
    "site": ("channels", "Site oficial conectado"),
    "google_maps": ("channels", "Perfil do Google Maps conectado"),
    "whatsapp": ("channels", "WhatsApp Business conectado"),
    "payments": ("finance", "Gateway de pagamento conectado"),
}

# Canal citado numa automação -> conector que precisa estar ligado para ela rodar.
CHANNEL_TO_CONNECTOR = {
    "whatsapp": "whatsapp",
    "google maps": "google_maps",
    "e-mail": "gmail",
    "email": "gmail",
    "gmail": "gmail",
    "instagram": "instagram",
}


@dataclass(frozen=True)
class Feature:
    """Um recurso do app que um trabalho pode exigir (fora as conexões). `live`: já funciona de verdade hoje;
    `needs_ai`: só funciona com a IA ligada (sem a chave, é "em breve" para quem está no modo demonstração)."""

    id: str
    label: str
    live: bool
    plan: str = "free"  # plano mínimo para usar
    needs_ai: bool = False


def is_live(feature: Feature) -> bool:
    return feature.live and (not feature.needs_ai or settings.agent_ai_enabled)


# O que existe de verdade no código (Fase 1). Quem liga um recurso de verdade muda o `live` junto, com teste.
FEATURES: dict[str, Feature] = {
    feature.id: feature
    for feature in (
        Feature("site_read", "Leitura do site", live=True, needs_ai=True),  # sem a IA, só guardo o link
        Feature("owner_reminders", "Lembretes para você", live=True),  # a primeira rotina que roda de verdade (F1.4)
        Feature("documents", "Leitura de notas fiscais", live=True, plan="pro"),  # F1.7; o Grátis não tem franquia
        Feature("carousels", "Carrosséis no Criar", live=True, plan="studio"),
        Feature("routines_run", "Rotinas que rodam sozinhas", live=False),  # guardadas, ainda não rodam
        Feature("orders", "Registro de pedidos", live=False),
        Feature("scheduling", "Agenda de horários", live=False),
        Feature("invoice_issue", "Emissão de nota fiscal", live=False),
    )
}
