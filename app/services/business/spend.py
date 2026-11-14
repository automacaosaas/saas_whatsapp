"""A lua do mês: o uso de IA de cada empresa, por gasto, contra o que o plano inclui (spec "A lua do mês", §2, §3, §6).

O que enche a lua é o que a empresa pede: a conversa com o dono (texto ou áudio), as sugestões de resposta da tela
Conversas, as notas fiscais em foto ou PDF, o áudio transcrito pelo Deepgram e as releituras do site. Nunca enche: o
segundo plano e as avaliações, o resumo do vigia, a primeira leitura do site que deu certo (a do cadastro), a gravação
de 1 hora das camadas comuns do cache (cobrada como leitura) e os carrosséis do Studio (contados à parte, 20 por mês).
Tudo isso vai para a coluna `system` (ou `creation`) da empresa e aparece só no relatório de custo.

Chamada que falhou (recusa, saída inválida, cortada no teto de tokens, site que não deu para ler) não é uso da empresa,
mas também não é um custo sem fim: fica por nossa conta só até a cortesia do mês, 5% do que a empresa tem incluído
(COURTESY_PERCENT, por empresa e por mês de São Paulo, na coluna `courtesy`). Passou disso, a falha conta na lua como
qualquer chamada, na parte da tarefa que falhou; a chamada que atravessa a cortesia conta só o que passou dela. Nada
disso aparece para o cliente (a lua só anda); o relatório de custo mostra quanto da cortesia cada empresa usou.

Os valores são micro-dólares internos (plans.PLAN_ALLOWANCE_MICRO_USD) e nunca saem daqui para a tela: o app recebe só
porcentagens, estados e datas (`meter`).

Níveis, pelo gasto assentado do mês (reservas em curso não aparecem):
- ok (< 80%) e warning (80% a 99%): normal;
- economy (100% até o teto, Pro e Studio): a conversa do dono no Haiku 5.5 (a rota do Grátis), sem segundo degrau, e
  ler o site de novo pausa;
- paused (teto de 115% no Pro e no Studio; 100% no Grátis): 429 claro, nenhuma chamada de IA.
USAGE_METER_ENFORCED=false mede e mostra, mas nunca pausa nem troca de modelo (a lua mostra no máximo "warning" e, já
cheia, 99%: a tela nunca diz "mês cheio" enquanto nada está pausado).

A admissão (`admit`) é atômica: um UPDATE condicional numa linha por empresa e mês soma a reserva da chamada só
enquanto o gasto assentado mais as reservas vivas não chegou à linha (o incluído, no normal; o teto, no econômico), numa
sessão própria e com commit na hora (no SQLite a escrita nunca fica segura durante a chamada). Assim o que a admissão
decide é sempre o que a lua mostra: enquanto a lua diz "modo econômico", uma chamada sozinha entra; quando a admissão
recusa com o mês cheio, a lua já diz "pausado". O preço disso é que a última chamada pode passar da linha pelo custo
dela (no econômico, uma chamada no Haiku: menos de 0,3% da lua do Pro). Recusa só por causa de chamadas em curso é
"ocupado" (UsageBusy: "tenta de novo em alguns segundos"), nunca "o mês acabou". A reserva sai no fim (`release`, que
nunca levanta) e vence sozinha em 30 minutos. Este módulo fica embaixo do roteador: nunca importa ai_router.
"""

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from typing import Any, Literal

from sqlalchemy import case, literal, or_, select, text, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.types import UTC, UTCDateTime
from app.models.account import Account
from app.models.ai_usage import AI_ORIGINS, COUNTED_SPEND_CATEGORIES, SPEND_CATEGORIES, WorkspaceSpendCounter
from app.models.workspace import Workspace
from app.services.business import plans, pricing, quota
from app.services.business.insert_once import insert_once
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

Mode = Literal["normal", "economy", "stop"]
MeterState = Literal["ok", "warning", "economy", "paused"]

# Para onde vai o gasto de cada tarefa do roteador (um teste confere que cobre ai_router.ROUTES).
TASK_CATEGORY: dict[str, str] = {
    "owner_chat": "chat",
    "deep_think": "chat",
    # Fase 1: o "Sugerir resposta" da tela Conversas, que o dono pede. O WhatsApp da Fase 2 passa category="customer".
    "customer_reply": "chat",
    "doc_extract": "documents",
    # A primeira leitura (a do cadastro) vai como "system": quem decide é app/api/business.py.
    "site_read": "site",
    "carousel": "creation",
    "carousel_premium": "creation",
    "watch": "system",
    "sleep": "system",
    "weekly_review": "system",
    "rede_review": "system",
}
# As partes da lua, nessa ordem: Pedidos, Áudios, Notas fiscais, Leitura do site.
PARTS: tuple[str, ...] = ("chat", "voice", "documents", "site")
# O que cada plano inclui (o Grátis não lê notas nem relê o site).
PLAN_PARTS: dict[str, tuple[str, ...]] = {"free": ("chat", "voice"), "pro": PARTS, "studio": PARTS}
# Tarefas em que a gravação de 1 hora é só das camadas comuns (instruções fixas e roteiro do ramo, iguais para muitas
# empresas): ela é cobrada da empresa como leitura, e a diferença vai para `system`.
SHARED_CACHE_TASKS = frozenset({"owner_chat", "deep_think", "doc_extract"})
# Resultados de uma chamada que deu certo. O resto é falha (recusa, saída inválida ou cortada, site que não deu para
# ler): fica por nossa conta até a cortesia do mês e, depois dela, conta na lua (`add_call_cost`).
COUNTED_OUTCOMES = frozenset({"ok", "paused"})
# A cortesia das chamadas que falharam: esta parte do incluído no mês, por empresa.
COURTESY_PERCENT = 5
# O que pausa no modo econômico (os carrosséis do Studio continuam: contam à parte).
ECONOMY_PAUSED_TASKS = frozenset({"site_read", "deep_think"})
WARNING_PERCENT = quota.WARNING_PERCENT  # 80
# A reserva de uma chamada em curso: maior que a chamada mais lenta (600 s do nível, nova tentativa, conselheiro).
HOLD_TTL = timedelta(minutes=30)
# Modelo sem preço na tabela: a reserva (e o medido) ficam neste valor; um erro de digitação nunca deixa o uso de graça.
UNPRICED_HOLD_MICRO_USD = 250_000
# A entrada mais cara que cada tarefa costuma mandar (contada como gravação de 1 hora) para a reserva; a saída é o teto
# inteiro de tokens da rota (o pensamento conta dentro dele).
HOLD_INPUT_TOKENS: dict[str, int] = {
    "owner_chat": 16_000,
    "customer_reply": 6_000,
    "doc_extract": 32_000,
    "site_read": 70_000,
    "carousel": 8_000,
    "carousel_premium": 8_000,
    "deep_think": 40_000,
    "watch": 2_000,
}
DEFAULT_HOLD_INPUT_TOKENS = 16_000
# Uma releitura do site no Opus (p50 estimado; recalibrar pelo real depois de 10 releituras): Pro 5%, Studio 3%.
SITE_REREAD_ESTIMATE_MICRO_USD = 160_000
# A previsão "enche por volta de …": só a partir de 30% e com 5 dias de dados no mês.
FILLS_AROUND_MIN_PERCENT = 30
FILLS_AROUND_MIN_DAYS = 5
# O quanto a última chamada do mês passa do teto sem ser sinal de problema (a admissão deixa entrar enquanto o gasto
# assentado está abaixo dele): uma resposta no Haiku, uma nota ou um áudio de 1 minuto. Só o relatório de custo usa
# (scripts/cost_report.py: "passou do teto" é mais que isso).
CAP_SLACK_MICRO_USD = 10_000
# Com USAGE_METER_ENFORCED=false a lua nunca passa de "warning": a porcentagem que a tela recebe para aqui.
UNENFORCED_MAX_PERCENT = 99
# O cabeçalho de todo 429 da lua: "paused" (mês cheio) ou "economy" (a tarefa pausa no modo econômico).
USAGE_STATE_HEADER = "X-Usage-State"


def period_for(now: datetime | None = None) -> str:
    """O mês de agora em America/Sao_Paulo, como "AAAA-MM" (o mesmo de usage_counters)."""
    return quota.period_for(now)


def counts(category: str) -> bool:
    """A categoria enche a lua?"""
    return category in COUNTED_SPEND_CATEGORIES


def category_for(task: str, origin: str, *, explicit: str | None = None) -> str:
    """Para onde vai o gasto de uma chamada que deu certo: segundo plano e avaliação → system; tarefa que nunca enche
    (o vigia, o Sono, as revisões) → system; senão a categoria explícita (do `charge` da rota ou de quem chama) ou a da
    tarefa. A chamada que falhou segue `failure_category`. Tarefa, origem ou categoria desconhecida: ValueError."""
    if task not in TASK_CATEGORY:
        raise ValueError(f"tarefa de IA desconhecida: {task!r}")
    if origin not in AI_ORIGINS:
        raise ValueError(f"origem de chamada de IA inválida: {origin!r}")
    if explicit is not None and explicit not in SPEND_CATEGORIES:
        raise ValueError(f"categoria de gasto inválida: {explicit!r}")
    if origin != "request":
        return "system"
    default = TASK_CATEGORY[task]
    if default == "system":
        return "system"  # o vigia nunca enche a lua, nem com uma categoria vinda da sessão
    return explicit or default


def failure_category(task: str, origin: str, *, explicit: str | None = None) -> str | None:
    """A parte da lua em que uma chamada que FALHOU conta, depois da cortesia do mês: a da tarefa que falhou. None
    quando a falha nunca enche a lua (segundo plano, avaliação, o vigia, os carrosséis e o balde da Fase 2): essa vai
    inteira para `system`, como sempre.

    A categoria explícita "system" numa tarefa que enche a lua quer dizer "por nossa conta se der certo" (a primeira
    leitura do site): a tentativa que falhou não é a leitura grátis, e conta como falha de leitura do site."""
    wanted = category_for(task, origin, explicit=explicit)
    if counts(wanted):
        return wanted
    own = TASK_CATEGORY[task]
    if origin == "request" and explicit == "system" and counts(own):
        return own
    return None


def metered_micro(
    task: str, model: str | None, tokens: pricing.TokenUsage, cost_micro: int, *, batch: bool = False
) -> int:
    """O que a chamada enche da lua: o custo de verdade, menos (nas SHARED_CACHE_TASKS fora de
    AI_CACHE_COMPANY_1H_TASKS) a gravação de 1 hora das camadas comuns cobrada como leitura: `cache_write_1h × (preço
    da gravação de 1 hora − preço da leitura)`, pela metade em lote. Sempre entre 0 e o custo."""
    cost = max(0, int(cost_micro))
    if cost == 0 or task not in SHARED_CACHE_TASKS or task in settings.ai_cache_company_1h_task_set:
        return cost
    if not tokens.cache_write_1h:
        return cost
    priced = pricing.priced_model(model)
    price = pricing.price_for(priced, tokens.prompt_tokens) if priced else None
    if price is None:
        return cost
    discount = Decimal(tokens.cache_write_1h) * (price.cache_write_1h - price.cache_read)
    if batch:
        discount *= pricing.BATCH_DISCOUNT
    discount_micro = int(discount.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return cost - min(max(discount_micro, 0), cost)


def _check_amount(value: int, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{name} precisa ser um inteiro de micro-dólares, zero ou mais")
    return value


def _ensure_row(db: Session, workspace_id: int, period: str, moment: datetime) -> None:
    insert_once(
        db,
        WorkspaceSpendCounter,
        {"workspace_id": workspace_id, "period": period, "created_at": moment, "updated_at": moment},
        ["workspace_id", "period"],
    )


def add_cost(
    db: Session,
    *,
    workspace_id: int,
    period: str,
    category: str,
    micro_usd: int,
    real_micro_usd: int | None = None,
    now: datetime | None = None,
    courtesy_limit: int | None = None,
) -> None:
    """Soma o gasto de uma chamada no contador do mês da empresa: a categoria ganha o medido, `counted` também quando a
    categoria enche a lua e `system` ganha a diferença entre o custo de verdade e o medido. Atômico (insert_once + um
    UPDATE), na sessão de quem chama e sem commit: vai na mesma transação da linha de ai_usage ou do acerto da voz.
    Zero não grava nada.

    `courtesy_limit` (só numa categoria que enche a lua) diz que a chamada FALHOU e qual é a cortesia do mês da
    empresa: o medido fica por nossa conta (`system`, anotado em `courtesy`) enquanto a cortesia já usada não chega ao
    limite, e só o que passa dele enche a lua. A chamada que atravessa o limite conta só a parte que passou. O mesmo
    UPDATE lê a cortesia usada e soma: com falhas ao mesmo tempo, o que fica sem contar nunca passa do limite."""
    if category not in SPEND_CATEGORIES:
        raise ValueError(f"categoria de gasto inválida: {category!r}")
    micro = _check_amount(micro_usd, "o gasto medido")
    real = micro if real_micro_usd is None else _check_amount(real_micro_usd, "o custo de verdade")
    upkeep = max(0, real - micro)
    if courtesy_limit is not None:
        if not counts(category):
            raise ValueError(f"a cortesia das falhas só vale para o que enche a lua, não para {category!r}")
        _check_amount(courtesy_limit, "a cortesia do mês")
    if micro == 0 and upkeep == 0:
        return
    moment = now or now_utc()
    _ensure_row(db, workspace_id, period, moment)
    W = WorkspaceSpendCounter
    values: dict[str, Any] = {"updated_at": moment}
    if courtesy_limit is not None:
        # Todas as contas do SET leem a linha de antes do UPDATE: `forgiven` é o mesmo valor nas quatro colunas.
        used = W.courtesy_micro_usd
        forgiven = case(
            (used + micro <= courtesy_limit, micro), (used >= courtesy_limit, 0), else_=courtesy_limit - used
        )
        values[f"{category}_micro_usd"] = getattr(W, f"{category}_micro_usd") + (micro - forgiven)
        values["counted_micro_usd"] = W.counted_micro_usd + (micro - forgiven)
        values["courtesy_micro_usd"] = used + forgiven
        values["system_micro_usd"] = W.system_micro_usd + forgiven + upkeep
        db.execute(
            update(W)
            .where(W.workspace_id == workspace_id, W.period == period)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return
    if category != "system" and micro:
        values[f"{category}_micro_usd"] = getattr(W, f"{category}_micro_usd") + micro
    if counts(category) and micro:
        values["counted_micro_usd"] = W.counted_micro_usd + micro
    system = (micro if category == "system" else 0) + upkeep
    if system:
        values["system_micro_usd"] = W.system_micro_usd + system
    db.execute(
        update(W)
        .where(W.workspace_id == workspace_id, W.period == period)
        .values(**values)
        .execution_options(synchronize_session=False)
    )


def courtesy_limit(allowance: int) -> int:
    """A cortesia do mês para as chamadas que falharam: COURTESY_PERCENT do que a empresa tem incluído."""
    return max(0, int(allowance)) * COURTESY_PERCENT // 100


def courtesy_limit_for(db: Session, workspace_id: int, plan: str | None, period: str) -> int | None:
    """A cortesia do mês desta empresa, em micro-dólares internos (5% do incluído dela: o valor da empresa ou o do
    plano, mais o bônus do mês). Sem `plan`, vale o da conta da empresa; empresa sem conta: None (nada a medir)."""
    if plan is None:
        plan = db.scalar(select(Account.plan).where(Account.workspace_id == workspace_id))
    if plan not in plans.PLAN_ALLOWANCE_MICRO_USD:
        return None
    W = WorkspaceSpendCounter
    bonus = db.scalar(select(W.bonus_micro_usd).where(W.workspace_id == workspace_id, W.period == period)) or 0
    return courtesy_limit(limits_for(db, workspace_id, plan, bonus=int(bonus))[0])


def add_call_cost(
    db: Session,
    *,
    workspace_id: int,
    period: str,
    task: str,
    origin: str,
    outcome: str,
    micro_usd: int,
    real_micro_usd: int | None = None,
    category: str | None = None,
    plan: str | None = None,
    now: datetime | None = None,
) -> None:
    """O gasto de uma chamada do roteador, pelo resultado dela, na mesma transação da linha de ai_usage (sem commit).

    Deu certo (COUNTED_OUTCOMES): vai para `category_for` (a categoria pedida ou a da tarefa). Falhou: num pedido de
    alguém, em tarefa que enche a lua, fica por nossa conta até a cortesia do mês da empresa e, passando dela, conta
    na parte da tarefa que falhou (`failure_category`); qualquer outra falha vai inteira para `system`."""
    wanted = category_for(task, origin, explicit=category)
    if outcome in COUNTED_OUTCOMES:
        add_cost(
            db, workspace_id=workspace_id, period=period, category=wanted, micro_usd=micro_usd,
            real_micro_usd=real_micro_usd, now=now,
        )
        return
    target = failure_category(task, origin, explicit=category)
    if not micro_usd and not real_micro_usd:
        return  # a falha sem resposta (serviço fora, tempo esgotado) não tem custo medido: nada a somar
    limit = courtesy_limit_for(db, workspace_id, plan, period) if target is not None else None
    if target is None or limit is None:
        add_cost(
            db, workspace_id=workspace_id, period=period, category="system", micro_usd=micro_usd,
            real_micro_usd=real_micro_usd, now=now,
        )
        return
    add_cost(
        db, workspace_id=workspace_id, period=period, category=target, micro_usd=micro_usd,
        real_micro_usd=real_micro_usd, now=now, courtesy_limit=limit,
    )


# ---------- o mês de uma empresa ----------

@dataclass(frozen=True)
class _Month:
    period: str
    counted: int
    allowance: int  # o incluído no mês (o do plano ou o da empresa, mais o bônus do mês)
    hard_cap: int  # o fim do modo econômico (no Grátis, o próprio incluído)
    parts: dict[str, int]

    @property
    def state(self) -> MeterState:
        """O estado pelo gasto assentado, sem o interruptor (veja `shown_state`)."""
        if self.allowance <= 0 or self.counted >= self.hard_cap:
            return "paused"
        if self.counted >= self.allowance:
            return "economy"
        if self.counted * 100 // self.allowance >= WARNING_PERCENT:
            return "warning"
        return "ok"

    @property
    def shown_state(self) -> MeterState:
        """O estado que vale: com USAGE_METER_ENFORCED=false nada pausa nem fica econômico (a lua cheia diz warning)."""
        found = self.state
        if not settings.usage_meter_enforced and found in ("economy", "paused"):
            return "warning"
        return found

    @property
    def percent(self) -> int:
        """Inteiro de 0 a 100, pelo piso: 100 só quando o mês encheu (incluído zero: 100)."""
        if self.allowance <= 0:
            return 100
        if self.counted <= 0:
            return 0
        return min(100, self.counted * 100 // self.allowance)

    @property
    def shown_percent(self) -> int:
        """A porcentagem que a tela recebe. Com USAGE_METER_ENFORCED=false nada pausa: a lua que já encheu mostra no
        máximo 99, para a tela nunca dizer "mês cheio" enquanto tudo continua respondendo. O valor de verdade fica no
        relatório de custo (scripts/cost_report.py)."""
        found = self.percent
        if not settings.usage_meter_enforced and self.state in ("economy", "paused"):
            return min(found, UNENFORCED_MAX_PERCENT)
        return found

    @property
    def tiny(self) -> bool:
        """Usou algo, mas menos de 1%."""
        return self.allowance > 0 and 0 < self.counted and self.counted * 100 < self.allowance


def state_for(counted: int, allowance: int, hard_cap: int) -> MeterState:
    """O estado da lua para um gasto assentado, sem o interruptor (para o relatório de custo)."""
    return _Month("", counted, allowance, hard_cap, {}).state


def limits_for(db: Session, workspace_id: int, plan: str, *, bonus: int = 0) -> tuple[int, int]:
    """O incluído no mês e o fim do modo econômico, em micro-dólares internos: o valor da empresa
    (workspaces.ai_allowance_micro_usd) ou o do plano, mais o bônus do mês; o teto é o incluído ×
    (100 + ECONOMY_BAND_PERCENT) / 100."""
    workspace = db.get(Workspace, workspace_id)
    override = workspace.ai_allowance_micro_usd if workspace is not None else None
    base = max(0, int(override)) if override is not None else plans.allowance_micro(plan)
    allowance = base + max(0, int(bonus or 0))
    return allowance, allowance * (100 + plans.ECONOMY_BAND_PERCENT[plan]) // 100


def _month(db: Session, workspace_id: int, plan: str, moment: datetime) -> _Month:
    period = period_for(moment)
    W = WorkspaceSpendCounter
    row = db.execute(
        select(
            W.counted_micro_usd,
            W.bonus_micro_usd,
            W.chat_micro_usd,
            W.voice_micro_usd,
            W.documents_micro_usd,
            W.site_micro_usd,
        ).where(W.workspace_id == workspace_id, W.period == period)
    ).one_or_none()
    counted = int(row.counted_micro_usd) if row else 0
    allowance, hard_cap = limits_for(db, workspace_id, plan, bonus=int(row.bonus_micro_usd) if row else 0)
    parts = {part: int(getattr(row, f"{part}_micro_usd")) if row else 0 for part in PARTS}
    return _Month(period, counted, allowance, hard_cap, parts)


def mode(db: Session, workspace_id: int, plan: str, *, now: datetime | None = None) -> Mode:
    """"normal", "economy" ou "stop", pelo gasto assentado do mês (o mesmo número da lua). Com
    USAGE_METER_ENFORCED=false, sempre "normal"."""
    if not settings.usage_meter_enforced:
        return "normal"
    found = _month(db, workspace_id, plan, now or now_utc()).state
    return "stop" if found == "paused" else ("economy" if found == "economy" else "normal")


# ---------- o objeto da lua (GET /api/usage/meter): nunca dinheiro ----------

def _largest_remainder(amounts: dict[str, int], base: int, target: int) -> dict[str, int]:
    """As porcentagens das partes (sobre `base`), pelo maior resto, somando exatamente `target`."""
    exact = {part: Fraction(amount * 100, base) for part, amount in amounts.items()}
    shares = {part: math.floor(value) for part, value in exact.items()}
    missing = target - sum(shares.values())
    order = sorted(amounts, key=lambda part: (-(exact[part] - shares[part]), PARTS.index(part)))
    index = 0
    while missing > 0 and order:
        shares[order[index % len(order)]] += 1
        missing -= 1
        index += 1
    while missing < 0 and any(shares.values()):
        # O alvo ficou abaixo do piso das partes (a lua cheia mostrada como 99 com USAGE_METER_ENFORCED=false): sai
        # da maior parte, um ponto por vez.
        shares[max(shares, key=lambda part: (shares[part], -PARTS.index(part)))] -= 1
        missing += 1
    return shares


def _parts(month: _Month, plan: str) -> list[dict[str, Any]]:
    """As quatro partes, sempre nessa ordem. A porcentagem de cada uma soma exatamente a da lua (passado o incluído,
    as partes são escaladas para somar 100); null quando o plano não inclui a parte e ela não teve gasto no mês; tiny
    quando a parte usou algo e ficou com 0."""
    used = sum(month.parts.values())
    target = month.shown_percent if used > 0 else 0
    base = max(month.allowance, used)
    shares = _largest_remainder(month.parts, base, target) if used > 0 and base > 0 else dict.fromkeys(PARTS, 0)
    included = PLAN_PARTS[plan]
    out = []
    for part in PARTS:
        amount = month.parts[part]
        if part not in included and amount == 0:
            out.append({"key": part, "percent": None, "tiny": False})
        else:
            out.append({"key": part, "percent": shares[part], "tiny": amount > 0 and shares[part] == 0})
    return out


def _carousels(db: Session, workspace_id: int, plan: str, moment: datetime) -> dict[str, int] | None:
    """Os carrosséis do mês (regra de produto, à parte da lua): no plano que tem, ou quando houve uso no mês."""
    items = {item["metric"]: item for item in quota.usage(db, workspace_id, plan, now=moment)}
    used, premium = items["carousels"]["used"], items["carousels_premium"]["used"]
    limit = quota.PLAN_LIMITS[plan]["carousels"] or 0
    premium_limit = quota.PLAN_LIMITS[plan]["carousels_premium"] or 0
    if not limit and not used and not premium:
        return None
    return {"used": used, "limit": limit, "premiumUsed": premium, "premiumLimit": premium_limit}


def _month_start(period: str) -> datetime:
    return datetime(int(period[:4]), int(period[5:7]), 1, tzinfo=quota.TIMEZONE)


def _fills_around(db: Session, workspace_id: int, month: _Month, moment: datetime) -> str | None:
    """No ritmo de agora, em que dia (São Paulo) a lua enche, se for antes de renovar. Só com 30% ou mais e com pelo
    menos 5 dias desde o começo do mês ou do cadastro, o que veio depois."""
    if month.percent < FILLS_AROUND_MIN_PERCENT or month.counted <= 0 or month.counted >= month.allowance:
        return None
    workspace = db.get(Workspace, workspace_id)
    created = workspace.created_at if workspace is not None else None
    if created is not None and created.tzinfo is None:
        created = created.replace(tzinfo=UTC)  # o banco guarda em UTC
    begin = max(_month_start(month.period), created) if created is not None else _month_start(month.period)
    elapsed = moment - begin
    if elapsed < timedelta(days=FILLS_AROUND_MIN_DAYS):
        return None
    remaining = month.allowance - month.counted
    fills_at = moment + timedelta(seconds=elapsed.total_seconds() * remaining / month.counted)
    day = fills_at.astimezone(quota.TIMEZONE).date()
    return day.isoformat() if day < plans.resets_on(month.period) else None


def _half_up(numerator: int, denominator: int) -> int:
    return int((Decimal(numerator) / Decimal(denominator)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _site_read(db: Session, workspace_id: int, plan: str, month: _Month) -> dict[str, Any]:
    """A leitura do site: a primeira (a do cadastro) não conta, em plano nenhum; reler é do Pro, e quanto uma
    releitura costuma usar do mês. "Primeira" é a primeira que deu certo: a tentativa que falha devolve a leitura do
    mês (app/api/business.py), então `firstIsFree` continua verdadeiro até uma leitura dar certo."""
    first = quota.lifetime_used(db, workspace_id, "site_reads") == 0
    paid = plans.includes(plan, "pro")
    percent = None
    if paid and month.allowance > 0:
        percent = min(100, _half_up(SITE_REREAD_ESTIMATE_MICRO_USD * 100, month.allowance))
    return {"firstIsFree": first, "inPlan": paid or first, "percent": percent}


def meter_for(db: Session, workspace_id: int, plan: str, *, now: datetime | None = None) -> dict[str, Any]:
    """A lua do mês da empresa (spec §6.2): porcentagens, estado, datas e partes. Nunca o valor incluído, dinheiro,
    modelo ou tokens."""
    moment = now or now_utc()
    month = _month(db, workspace_id, plan, moment)
    state = month.shown_state
    reserve = None
    if state == "economy":
        band = month.hard_cap - month.allowance
        reserve = 100 if band <= 0 else max(0, min(100, (month.counted - month.allowance) * 100 // band))
    if state == "economy":
        paused = ["site"]
    elif state == "paused":
        paused = list(PLAN_PARTS[plan])
    else:
        paused = []
    return {
        "plan": plan,
        "period": month.period,
        "resetsOn": plans.resets_on(month.period).isoformat(),
        "percent": month.shown_percent,
        "tiny": month.tiny,
        "state": state,
        "economyReserve": reserve,
        "parts": _parts(month, plan),
        "paused": paused,
        "carousels": _carousels(db, workspace_id, plan, moment),
        "fillsAround": _fills_around(db, workspace_id, month, moment) if state in ("ok", "warning") else None,
        "siteRead": _site_read(db, workspace_id, plan, month),
        "demo": not settings.agent_ai_enabled,
    }


def meter(db: Session, account: Account, *, now: datetime | None = None) -> dict[str, Any]:
    """A lua da empresa da sessão (GET /api/usage/meter, e junto de /me, /usage e das conversas)."""
    return meter_for(db, account.workspace_id, account.plan, now=now)


def months_out(db: Session, account: Account) -> list[dict[str, Any]]:
    """Os meses da lua da empresa para o "baixar meus dados" (GET /api/account/export): o mês, quanto dele foi usado e
    a parte de cada coisa, os mesmos números que o app mostra, e quando o mês começou a contar e mudou pela última
    vez. Nunca o valor incluído, micro-dólares, o custo da Luvela ou a cortesia das falhas. Os meses passados são
    medidos contra o plano de agora (o plano de cada mês não fica guardado)."""
    W = WorkspaceSpendCounter
    plan = account.plan
    out = []
    for row in db.scalars(select(W).where(W.workspace_id == account.workspace_id).order_by(W.period)):
        allowance, hard_cap = limits_for(db, account.workspace_id, plan, bonus=int(row.bonus_micro_usd))
        parts = {part: int(getattr(row, f"{part}_micro_usd")) for part in PARTS}
        month = _Month(row.period, int(row.counted_micro_usd), allowance, hard_cap, parts)
        out.append(
            {
                "period": month.period,
                "percent": month.shown_percent,
                "tiny": month.tiny,
                "parts": _parts(month, plan),
                "createdAt": row.created_at.isoformat(),
                "updatedAt": row.updated_at.isoformat(),
            }
        )
    return out


# ---------- os avisos do Início e as frases ----------

def stop_message(plan: str, period: str) -> str:
    """O 429 do mês cheio (X-Usage-State: paused), em primeira pessoa, sem dinheiro."""
    month, day = plans.month_name(period), plans.reset_day(period)
    if plan == "free":
        return f"O uso grátis de {month} acabou. Eu volto no dia {day}; no Pro, o mês tem bem mais espaço."
    text_value = f"O uso de {month} acabou, inclusive o modo econômico. Eu volto a responder no dia {day}"
    if plan == "pro":
        return f"{text_value}; no Studio, o mês tem quase o dobro de espaço."
    return f"{text_value}."


def economy_message(task: str, period: str) -> str:
    """O 429 de uma tarefa que pausa no modo econômico (X-Usage-State: economy)."""
    day = plans.reset_day(period)
    if task == "site_read":
        return (
            f"Ler o site de novo fica para {day}: o mês encheu e eu estou no modo econômico. O que eu já sei continua "
            "no Cérebro."
        )
    return f"Isso fica para {day}: o mês encheu e eu estou no modo econômico."


def alerts(db: Session, workspace_id: int, plan: str, *, now: datetime | None = None) -> list[plans.UsageAlert]:
    """Os avisos de uso do mês no Início (spec §5.3), cada estado com a sua chave: em 80% uma dica; cheio, o aviso do
    modo econômico (ou, no Grátis, o de que acabou); no teto, o da pausa. No mês seguinte (ou com outro plano) a
    condição passa e o aviso se resolve sozinho."""
    month = _month(db, workspace_id, plan, now or now_utc())
    state = month.shown_state
    day = plans.reset_day(month.period)
    free = plan == "free"
    label, href = ("Conhecer o Pro", "/planos?plano=pro") if free else ("Ver planos", "/planos")
    if state == "warning":
        then = "eu paro até lá" if free else "eu sigo no modo econômico"
        key, kind, severity = "usage_warning:spend", "usage_warning", "tip"
        title = "Já usamos 80% do mês"
        body = f"Renova em {day}. Se encher antes, {then}. Os detalhes ficam na lua, ao lado da caixa de mensagem."
    elif state == "economy":
        key, kind, severity = "usage_limit:spend", "usage_limit", "warning"
        title = "O mês encheu: modo econômico"
        body = f"Sigo respondendo de um jeito mais simples até {day}, e ler o site de novo fica para lá."
        if plan == "pro":
            body += " Para seguir com tudo agora, veja os planos."
    elif state == "paused" and free:
        key, kind, severity = "usage_limit:spend", "usage_limit", "warning"
        title = "O uso grátis do mês acabou"
        body = f"Eu volto no dia {day}. No Pro, o mês tem bem mais espaço."
    elif state == "paused":
        key, kind, severity = "usage_limit:spend_paused", "usage_limit", "warning"
        title = f"Pausei as respostas até {day}"
        body = "O uso deste mês acabou, inclusive o modo econômico. Seus dados, lembretes e avisos continuam aqui."
        if plan == "pro":
            body += " Para voltar agora, veja os planos."
    else:
        return []
    return [
        plans.UsageAlert(
            key=key,
            kind=kind,
            severity=severity,
            title=title,
            body=body,
            action_label=label,
            action_href=href,
            metric="spend",
            percent=month.shown_percent,
            phrase="dar uma olhada no uso do mês" if kind == "usage_warning" else "ver o que fazer com o uso do mês",
        )
    ]


# ---------- a admissão de cada chamada ----------

@dataclass(frozen=True)
class Ticket:
    """Uma chamada admitida: o mês em que ela conta (mesmo que acabe depois da meia-noite do dia 1º), o modo e a
    reserva que ela segura até o fim."""

    workspace_id: int
    period: str
    mode: Literal["normal", "economy"]
    hold_micro: int
    when: datetime


class UsagePaused(Exception):
    """A lua não deixa esta chamada: o mês encheu ("stop") ou a tarefa pausa no modo econômico ("economy"). A
    mensagem já vem pronta, em pt-BR, sem dinheiro."""

    def __init__(self, message: str, *, reason: Literal["stop", "economy"] = "stop", period: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.reason = reason
        self.period = period

    @property
    def usage_state(self) -> str:
        """O valor do cabeçalho X-Usage-State."""
        return header_state(self.reason)


class UsageBusy(Exception):
    """A chamada não entrou só por causa das reservas de outras chamadas em curso da mesma empresa: o gasto assentado
    ainda não chegou à linha. Passa em segundos; nunca é "o mês acabou" (a lua não mudou)."""

    def __init__(self, *, period: str | None = None) -> None:
        super().__init__("outras chamadas em curso seguram o espaço do mês")
        self.period = period


def header_state(reason: str) -> str:
    """O valor do cabeçalho X-Usage-State para o motivo de uma pausa: "paused" (mês cheio) ou "economy"."""
    return "paused" if reason == "stop" else "economy"


def hold_micro(task: str, model: str | None, max_tokens: int) -> int:
    """A reserva de uma chamada: a entrada mais cara que a tarefa costuma mandar (como gravação de 1 hora) e a saída
    inteira do teto, no preço do modelo. Modelo sem preço: UNPRICED_HOLD_MICRO_USD."""
    priced = pricing.priced_model(model)
    if priced is None:
        return UNPRICED_HOLD_MICRO_USD
    tokens = pricing.TokenUsage(
        cache_write_1h=HOLD_INPUT_TOKENS.get(task, DEFAULT_HOLD_INPUT_TOKENS), output=max(0, int(max_tokens))
    )
    cost = pricing.cost_micro_usd(priced, tokens)
    return cost if cost else UNPRICED_HOLD_MICRO_USD


def _lock_timeout(session: Session) -> None:
    if session.get_bind().dialect.name == "postgresql":
        # Nunca esperar muito pela linha do mês (a empresa pode estar sendo apagada agora).
        session.execute(text("SET LOCAL lock_timeout = '2s'"))


def admit(
    bind: Any,
    *,
    workspace_id: int,
    plan: str,
    task: str,
    escalated: bool = False,
    normal_hold: int,
    economy_hold: int | None = None,
    prefer: Literal["auto", "normal", "economy"] = "auto",
    now: datetime | None = None,
) -> Ticket:
    """Admite a chamada e reserva o que ela pode custar, num UPDATE condicional atômico (sessão própria, commit na
    hora). Levanta UsagePaused ou UsageBusy (sem reservar nada) quando ela não entra.

    - normal: só enquanto `counted + reservas vivas` está abaixo do incluído (`prefer="auto"`); com `prefer="normal"`
      (quem chama já montou o pedido para o modelo normal), também quando a reserva cabe até o teto;
    - acima do incluído, o que pausa no modo econômico (ECONOMY_PAUSED_TASKS) e o segundo degrau (`escalated`) param
      com reason "economy"; o resto segue no modo econômico enquanto `counted + reservas vivas` está abaixo do teto
      (`prefer="economy"` vai direto para ele). A reserva da própria chamada não entra nessa conta: enquanto a lua diz
      "modo econômico", uma chamada sozinha sempre entra, e a última pode passar do teto pelo custo dela;
    - o gasto assentado chegou ao teto (a lua diz "pausado"): reason "stop";
    - só as reservas de outras chamadas em curso não deixam: UsageBusy (passa em segundos; a lua não mudou)."""
    if prefer not in ("auto", "normal", "economy"):
        raise ValueError(f"preferência de admissão inválida: {prefer!r}")
    moment = now or now_utc()
    period = period_for(moment)
    economy_hold = normal_hold if economy_hold is None else economy_hold
    W = WorkspaceSpendCounter
    where = (W.workspace_id == workspace_id, W.period == period)
    until = literal(moment + HOLD_TTL, UTCDateTime())
    alive = W.reserved_until > literal(moment, UTCDateTime())
    live = case((alive, W.reserved_micro_usd), else_=0)
    with Session(bind=bind) as session:
        _lock_timeout(session)
        _ensure_row(session, workspace_id, period, moment)
        bonus = session.scalar(select(W.bonus_micro_usd).where(*where)) or 0
        allowance, hard_cap = limits_for(session, workspace_id, plan, bonus=int(bonus))

        def grant(condition: Any, hold: int) -> bool:
            granted = session.execute(
                update(W)
                .where(*where, condition)
                .values(
                    reserved_micro_usd=case((alive, W.reserved_micro_usd + hold), else_=hold),
                    reserved_until=case((W.reserved_until > until, W.reserved_until), else_=until),
                    updated_at=moment,
                )
                .execution_options(synchronize_session=False)
            ).rowcount == 1
            session.commit()
            return granted

        def refusal(economy_task: bool = False) -> Exception:
            """Por que não entrou, pelo gasto assentado (o mesmo número da lua): no teto, "stop"; acima do incluído,
            numa tarefa que pausa no modo econômico, "economy"; senão, só as reservas em curso seguram: ocupado."""
            settled = int(session.scalar(select(W.counted_micro_usd).where(*where)) or 0)
            session.commit()
            if hard_cap <= 0 or settled >= hard_cap:
                return UsagePaused(stop_message(plan, period), reason="stop", period=period)
            if economy_task and settled >= allowance:
                return UsagePaused(economy_message(task, period), reason="economy", period=period)
            return UsageBusy(period=period)

        if prefer != "economy":
            under = W.counted_micro_usd + live < allowance
            if prefer == "normal":
                under = or_(under, W.counted_micro_usd + live + normal_hold <= hard_cap)
            if grant(under, normal_hold):
                return Ticket(workspace_id, period, "normal", normal_hold, moment)
            if prefer == "normal" or hard_cap <= allowance:
                raise refusal()
            if task in ECONOMY_PAUSED_TASKS or escalated:
                raise refusal(economy_task=True)
        if grant(W.counted_micro_usd + live < hard_cap, economy_hold):
            return Ticket(workspace_id, period, "economy", economy_hold, moment)
        raise refusal()


def release(bind: Any, ticket: Ticket) -> None:
    """Tira a reserva da chamada que acabou (deu certo ou não). Nunca levanta e nunca deixa a reserva abaixo de zero."""
    hold = ticket.hold_micro
    if hold <= 0:
        return
    W = WorkspaceSpendCounter
    try:
        with Session(bind=bind) as session:
            _lock_timeout(session)
            session.execute(
                update(W)
                .where(W.workspace_id == ticket.workspace_id, W.period == ticket.period)
                .values(
                    reserved_micro_usd=case((W.reserved_micro_usd >= hold, W.reserved_micro_usd - hold), else_=0),
                    updated_at=now_utc(),
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
    except Exception:  # noqa: BLE001 - a reserva vence sozinha em HOLD_TTL; a resposta de quem chamou segue
        logger.error("ai spend hold not released workspace_id=%s period=%s", ticket.workspace_id, ticket.period)
