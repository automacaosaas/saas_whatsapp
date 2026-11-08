"""Catálogo fixo das camadas do cérebro e dos conectores."""

from dataclasses import dataclass

LAYERS: list[dict[str, str]] = [
    {"id": "identity", "title": "Identidade", "description": "O que a empresa faz, serviços, preços, horários e jeito de falar."},
    {"id": "channels", "title": "Canais", "description": "Por onde os clientes chegam: WhatsApp, e-mail, site."},
    {"id": "customers", "title": "Clientes", "description": "Quem são, o que já pediram e o que está pendente."},
    {"id": "finance", "title": "Financeiro", "description": "Cobranças, assinaturas, vencimentos e quem está em dia."},
    {"id": "routines", "title": "Rotinas", "description": "O que o agente faz sozinho, todo dia, sem você pedir."},
]


@dataclass(frozen=True)
class ConnectorInfo:
    id: str
    name: str
    description: str
    feeds: str
    default_permission: str
    pro_only: bool
    coming_soon: bool = False


CONNECTORS: list[ConnectorInfo] = [
    ConnectorInfo("site", "Site e links", "O agente lê seu site, cardápio, catálogo ou qualquer link público.", "Identidade", "read", False),
    ConnectorInfo("google_maps", "Google Maps", "Endereço, horários, fotos e avaliações do seu Perfil da Empresa.", "Identidade", "read", False),
    ConnectorInfo("whatsapp", "WhatsApp Business", "O agente atende, confirma horários e envia cobranças pelo número oficial.", "Canais e Clientes", "approve", True),
    ConnectorInfo("payments", "Pagamentos", "Asaas, Mercado Pago ou Stripe: boletos, Pix e assinaturas renovadas.", "Financeiro", "suggest", True),
    ConnectorInfo("gmail", "Gmail", "Contatos que chegam por e-mail entram no mesmo fluxo de atendimento.", "Canais", "suggest", True, coming_soon=True),
    ConnectorInfo("instagram", "Instagram", "Mensagens diretas e comentários respondidos pelo agente.", "Canais", "suggest", True, coming_soon=True),
]

CONNECTORS_BY_ID = {c.id: c for c in CONNECTORS}

# Fato registrado no cérebro quando um conector é ligado: só o que é verdade, nunca dados inventados.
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
