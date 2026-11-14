"""Sugestão de resposta para clientes (tela Conversas). Vale para todos os planos.

Com a IA, cada sugestão enche a lua do mês (o dono pediu: parte "Pedidos") e conta no trilho de uso justo dos pedidos
(sem WhatsApp de verdade ainda não há atendimento para contar); se a IA nem chegou a gerar (serviço fora, muitos
pedidos, sem conexão), o pedido volta. No modo econômico fica o primeiro rascunho (sem o segundo degrau). No modo
demonstração nada é gasto.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api import limits
from app.api.deps import get_current_account
from app.api.usage import charge, refund, usage_paused
from app.core.database import get_db
from app.models.account import Account
from app.schemas.business import AssistReplyIn
from app.services.business.ai_router import AIError, AIUsagePaused
from app.services.business.assist import suggest_reply

router = APIRouter(prefix="/api", tags=["painel"])

REPLIES_PER_HOUR = 60


@router.post("/assist/reply")
def assist_reply(body: AssistReplyIn, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    limits.enforce(limits.account_key(limits.ASSIST_REPLY, account.id), REPLIES_PER_HOUR, 3600)
    spent = charge(db, account, "owner_requests", task="customer_reply", category="chat")
    try:
        reply = suggest_reply(db, account, body.customer_name, body.messages)
    except AIUsagePaused as exc:  # a lua encheu entre a conferência e a chamada: nada foi gerado
        refund(db, spent)
        raise usage_paused(str(exc), exc.usage_state) from exc
    except AIError as exc:
        if not exc.charged:
            refund(db, spent)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return {"reply": reply}
