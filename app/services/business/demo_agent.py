"""Agente de demonstração: regras simples, usado quando não há ANTHROPIC_API_KEY.

Devolve exatamente o mesmo formato do agente com IA (AgentTurn), para a interface não mudar.
"""

import re
import unicodedata

from app.schemas.business import AgentTurn, Proposal

URL_RE = re.compile(r"https?://[^\s]+|[\w-]+(\.[\w-]+)*\.(com|com\.br|net|app|site|io|br)(/[^\s]*)?", re.IGNORECASE)


def _norm(text: str) -> str:
    return unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()


def _has(text: str, *words: str) -> bool:
    t = _norm(text)
    return any(w in t for w in words)


def _connect(connector_id: str, label: str) -> AgentTurn:
    return AgentTurn(
        reply=f"Consigo fazer isso, mas antes preciso que você conecte o {label}. É rápido e você escolhe exatamente o que eu posso fazer nele.",
        proposal=Proposal(
            kind="connect",
            title=f"Conectar {label}",
            steps=["Você autoriza o acesso", "Escolhe o nível de permissão", "Eu volto aqui e monto a automação"],
            connector_id=connector_id,  # type: ignore[arg-type]
        ),
    )


def demo_turn(text: str, company: str, connected: set[str]) -> AgentTurn:
    url = URL_RE.search(text)
    if url or _has(text, "site", "link", "cerebro", "leia", "ler "):
        if not url:
            return AgentTurn(
                reply=f"Me manda o link do site (ou do Google Maps) da {company} que eu leio e organizo tudo no cérebro."
            )
        return AgentTurn(
            reply=f"Vou ler {url.group(0)} e organizar o que eu encontrar no cérebro da {company}.",
            proposal=Proposal(
                kind="brain",
                title="Montar o cérebro a partir do site",
                steps=["Ler as páginas públicas", "Separar serviços, preços e horários", "Guardar na camada Identidade"],
                url=url.group(0),
            ),
        )

    if _has(text, "cobr", "boleto", "pix", "mensalidade", "pagamento", "atrasad", "vencid"):
        if "whatsapp" not in connected:
            return _connect("whatsapp", "WhatsApp")
        day_match = re.search(r"dia\s*(\d{1,2})", text, re.IGNORECASE)
        day = day_match.group(1) if day_match else "5"
        return AgentTurn(
            reply="Montei a rotina de cobrança. Nada sai sem a sua aprovação nesta primeira vez.",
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

    if _has(text, "lembr", "consulta", "agend", "horario", "confirm"):
        if "whatsapp" not in connected:
            return _connect("whatsapp", "WhatsApp")
        return AgentTurn(
            reply="Boa! Lembrete reduz muita falta. Assim que eu faria:",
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

    if _has(text, "avalia", "google", "review", "estrela"):
        if "google_maps" not in connected:
            return _connect("google_maps", "Google Maps")
        return AgentTurn(
            reply="Posso cuidar das avaliações do Google para você:",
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

    return AgentTurn(
        reply=(
            f"Sou o agente da {company}. Posso ler seu site e montar o cérebro da empresa, atender clientes no "
            "WhatsApp, cobrar mensalidades, confirmar horários e responder avaliações do Google. "
            "Me diz o que você quer resolver primeiro."
        )
    )
