"""O que cada fluxo da avaliação precisa dizer ao executor: os casos, como rodar um caso pelo app, como dar nota e o
que vai no trace."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.account import Account
from evals.harness.clients import CallLog, thinking_text
from evals.harness.paths import flow_dir, safe_id


@dataclass(frozen=True)
class Case:
    id: str
    tags: list[str]
    data: dict[str, Any]
    prompt: str
    attachments: list[dict[str, Any]] = field(default_factory=list)

    @property
    def safe_id(self) -> str:
        return safe_id(self.id)

    @property
    def expect(self) -> dict[str, Any]:
        return self.data.get("expect") or {}


@dataclass
class Outcome:
    """O que um caso produziu: a saída, o estado final no app (o que ficou gravado) e como a IA terminou."""

    output: Any = None  # a saída já lida (o texto da resposta, o turno, a nota)
    output_text: str = ""  # o texto que vai para o trace e para o juiz
    state: dict[str, Any] = field(default_factory=dict)  # o que ficou no banco da empresa depois do caso
    status: str = "ok"  # "ok" ou "truncated" (a IA bateu no teto de tokens)
    refused: bool = False
    invalid: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Grade:
    scores: dict[str, float]
    explanation: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Metric:
    id: str
    label: str  # até 14 caracteres (o relatório corta)
    kind: str = "binary"
    better: str = "higher"
    description: str = ""
    scale: float | None = None  # o teto da nota (o relatório supõe 10 nas métricas "float")


class FlowSpec:
    """A base de um fluxo. Cada fluxo (evals/<fluxo>/flow.py) define os campos e os métodos abaixo."""

    name: str = ""
    title: str = ""
    tasks: tuple[str, ...] = ()  # as tarefas do ai_router que o fluxo chama
    now: datetime  # o relógio parado da rodada
    metrics: tuple[Metric, ...] = ()
    critical: tuple[str, ...] = ()  # métricas em que nenhuma falha nova é aceita no portão
    judge_criteria: dict[str, str] = {}  # vazio: o fluxo não usa juiz

    @property
    def dir(self) -> Path:
        return flow_dir(self.name)

    # ---------- casos ----------

    def load_cases(self) -> list[Case]:
        raw = json.loads((self.dir / "cases.json").read_text(encoding="utf-8"))
        companies = raw.get("companies") or {}
        cases = [self.make_case(resolve_company(item, companies)) for item in raw["cases"]]
        seen: set[str] = set()
        for case in cases:
            key = case.safe_id.casefold()
            if key in seen:
                raise ValueError(f"{self.name}: id de caso repetido: {case.id}")
            seen.add(key)
        return cases

    def make_case(self, item: dict[str, Any]) -> Case:
        return Case(id=item["id"], tags=list(item.get("tags") or []), data=item, prompt=self.prompt_of(item))

    def prompt_of(self, item: dict[str, Any]) -> str:  # pragma: no cover - cada fluxo define
        raise NotImplementedError

    def fixtures(self, name: str = "reference") -> dict[str, list[Any]]:
        path = self.dir / "fixtures" / f"{name}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def negatives(self) -> list[dict[str, Any]]:
        path = self.dir / "fixtures" / "negatives.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    # ---------- rodar ----------

    def models(self, case: Case) -> set[str]:  # pragma: no cover - cada fluxo define
        """Os modelos que o caso pode chamar (para a estimativa e para o juiz nunca ser um deles)."""
        raise NotImplementedError

    def escalation(self, case: Case) -> tuple[str, int] | None:
        """O segundo degrau que o caso pode chamar (modelo, teto de tokens), para o teto da estimativa."""
        return None

    def run(self, case: Case, db: Session, account: Account, log: CallLog) -> Outcome:  # pragma: no cover
        raise NotImplementedError

    def setup(self, case: Case, db: Session) -> Account:  # pragma: no cover
        raise NotImplementedError

    def prompt_refs(self) -> dict[str, str]:  # pragma: no cover
        raise NotImplementedError

    # ---------- nota ----------

    def grade(self, case: Case, outcome: Outcome) -> Grade:  # pragma: no cover
        raise NotImplementedError

    def null_output(self, case: Case) -> list[Any]:  # pragma: no cover
        """A resposta vazia do autoteste (tem que tirar nota baixa)."""
        raise NotImplementedError

    def output_schema(self) -> dict[str, Any] | None:
        """O JSON Schema estrito que o app manda para a API nesta tarefa (as respostas escritas à mão seguem ele)."""
        return None

    def judge_case(self, case: Case) -> str:
        """O que o juiz lê sobre o caso (os dados da empresa e o pedido). Sem juiz, vazio."""
        return ""

    def judgeable(self, case: Case, outcome: Outcome) -> bool:
        return bool(self.judge_criteria) and outcome.status == "ok" and not outcome.refused and not outcome.invalid

    # ---------- relatório ----------

    def describe(self, case: Case) -> list[str]:  # pragma: no cover
        """As linhas do CASOS.md para este caso (o pedido e o que se espera, em pt-BR simples)."""
        raise NotImplementedError

    def summary(self, case: Case) -> str:
        """O que se espera, numa linha (a tabela do CASOS.md)."""
        return str(case.data.get("expected") or "")

    def state_json(self) -> dict[str, Any]:
        return {
            "flow": self.name,
            "metrics": [
                {
                    "id": m.id,
                    "label": m.label,
                    "kind": m.kind,
                    **({"better": m.better} if m.better != "higher" else {}),
                    **({"scale": m.scale} if m.scale is not None else {}),
                }
                for m in self.metrics
            ],
        }

    def trace(self, case: Case, log: CallLog, outcome: Outcome) -> list[dict[str, Any]]:
        """A conversa do caso no formato da skill: o system de cada chamada, as mensagens, a resposta e, no fim, o que
        ficou gravado no app."""
        turns: list[dict[str, Any]] = []
        for index, call in enumerate(log.calls):
            if index == 0:
                system = call.kwargs.get("system")
                turns.append({"role": "system", "content": _system_text(system)})
                for message in call.kwargs.get("messages") or []:
                    turns.append(
                        {
                            "role": message.get("role", "user"),
                            "content": _content_text(message.get("content"), case),
                        }
                    )
            else:
                turns.append(
                    {
                        "role": "system",
                        "content": f"[Chamada {index + 1} à IA: {call.request.get('model')} "
                        f"({call.request.get('effort')}), o mesmo pedido]",
                    }
                )
            if call.error:
                turns.append({"role": "assistant", "content": f"[erro da API: {call.error.get('type')}]"})
                continue
            turn: dict[str, Any] = {"role": "assistant", "content": _pretty(call.text)}
            thought = thinking_text(call.response)
            if thought:
                turn["thinking"] = thought
            turns.append(turn)
        if outcome.state:
            turns.append(
                {
                    "role": "tool_result",
                    "name": "o que ficou no app",
                    "content": json.dumps(outcome.state, ensure_ascii=False, indent=2, default=str),
                }
            )
        return turns


def resolve_company(item: dict[str, Any], companies: dict[str, Any]) -> dict[str, Any]:
    """O caso com a empresa dele por extenso: `company_ref` aponta para uma empresa do topo do cases.json;
    `facts_drop` tira fatos (pela chave) e `facts_add` acrescenta."""
    ref = item.get("company_ref")
    if not ref:
        return dict(item)
    if ref not in companies:
        raise ValueError(f"caso {item.get('id')}: empresa {ref!r} não existe em companies")
    base = companies[ref]
    drop = set(item.get("facts_drop") or [])
    facts = [fact for fact in base.get("facts") or [] if fact.get("key") not in drop]
    facts += item.get("facts_add") or []
    merged = {key: value for key, value in base.items() if key != "facts"}
    merged.update({key: value for key, value in item.items() if key not in ("facts_drop", "facts_add")})
    merged["facts"] = facts
    return merged


def _system_text(system: Any) -> str:
    if isinstance(system, str):
        return system
    parts = []
    for block in system or []:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n\n-----\n\n".join(parts)


def _content_text(content: Any, case: Case) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if not isinstance(block, dict):
            continue
        kind = block.get("type")
        if kind == "text":
            parts.append(str(block.get("text") or ""))
        elif kind in ("document", "image"):
            ref = case.attachments[0]["ref"] if case.attachments else "(arquivo)"
            parts.append(f"[{'PDF' if kind == 'document' else 'imagem'}: {ref}]({ref})")
    return "\n\n".join(parts)


def _pretty(text: str) -> str:
    try:
        return json.dumps(json.loads(text), ensure_ascii=False, indent=2)
    except (ValueError, TypeError):
        return text
