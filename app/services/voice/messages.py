"""A marca "por voz" nas mensagens do dono: o texto veio de um áudio transcrito (o áudio nunca é guardado).

Como funciona, sem a conversa (agent_service) precisar saber da voz:
- a rota recebe `via` junto do texto (`OwnerMessageIn`) e avisa a sessão do banco (`expect_owner_message`);
- a próxima mensagem do dono gravada nessa sessão sai com `via = "voice"` (o evento `before_insert` abaixo), e a
  marca se apaga ali: a resposta da Mira e as mensagens seguintes saem como sempre;
- a saída da conversa ganha `via` em cada mensagem (`with_via`).

Quando o agent_service passar a receber `via` por parâmetro, o evento pode sair.
"""

from typing import Literal

from sqlalchemy import event, select
from sqlalchemy.orm import Session, object_session

from app.models.business_brain import AgentMessage
from app.schemas.business import TextIn

MessageVia = Literal["text", "voice"]
_PENDING_VIA = "mira.owner_message_via"


class OwnerMessageIn(TextIn):
    """A mensagem do dono para a Mira: o texto e como ele mandou ("text" digitando, "voice" por áudio transcrito)."""

    via: MessageVia = "text"


def expect_owner_message(db: Session, via: str) -> None:
    """A próxima mensagem do dono gravada nesta sessão do banco sai com `via`."""
    if via == "voice":
        db.info[_PENDING_VIA] = via
    else:
        db.info.pop(_PENDING_VIA, None)


@event.listens_for(AgentMessage, "before_insert")
def _mark_owner_message(_mapper, _connection, target: AgentMessage) -> None:
    if target.role != "user":
        return
    session = object_session(target)
    via = session.info.pop(_PENDING_VIA, None) if session is not None else None
    if via is not None:
        target.via = via


def with_via(db: Session, out: dict) -> dict:
    """Põe em cada mensagem da conversa (a saída de agent_service.thread_out) como o dono mandou."""
    messages = [message for message in out.get("messages") or [] if "via" not in message]
    if messages:
        ids = [message["id"] for message in messages]
        vias = dict(db.execute(select(AgentMessage.id, AgentMessage.via).where(AgentMessage.id.in_(ids))).all())
        for message in messages:
            message["via"] = vias.get(message["id"]) or "text"
    return out
