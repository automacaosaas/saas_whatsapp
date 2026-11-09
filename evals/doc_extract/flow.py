"""Fluxo 3 · Leitura de notas fiscais em PDF (tarefa `doc_extract`, app/services/fiscal/).

Cada caso é uma nota sintética (o PDF sai do texto do caso: evals/doc_extract/documents/<id>.pdf) enviada por
`documents.upload`, o mesmo caminho do "Enviar nota ou recibo": confere o arquivo, o Haiku 5.5 lê, o código confere
(chave, CNPJ, somas) e, se algo não confere, o Sonnet 5.5 lê de novo. A nota olha o que ficou gravado: os campos da
nota e o que ficou marcado com "Confira".

Nota por código, contra o gabarito do caso (o detalhe está em metrics.md):
- essencial: chave de acesso, CNPJ/CPF de quem emitiu, data e valor total certos;
- campos certos: a fração dos campos do gabarito que saíram iguais (número, série, emitente, parcelas, categoria...);
- "Confira" certo: o que o código tinha que marcar (chave que não confere, soma que não bate) ficou marcado;
- "Confira" a mais: quantos campos certos ficaram marcados sem precisar (é trabalho a mais para o dono);
- não é nota: o cardápio em PDF é recusado como "não é nota".
Sem juiz: o gabarito é exato.
"""

from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.account import Account
from app.services.business import ai_router
from app.services.business.ai_router import AIError, AIInvalidOutput, AIRefused
from app.services.fiscal import ai_reader, documents
from evals.doc_extract.pdfgen import build_pdf, document_pages
from evals.harness import text as t
from evals.harness.casesdoc import fence
from evals.harness.clients import CallLog, HarnessError
from evals.harness.flowbase import Case, FlowSpec, Grade, Metric, Outcome
from evals.harness.world import create_company

NOW = datetime(2026, 11, 10, 10, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
TODAY = NOW.date()
ESSENTIAL = ("access_key", "issuer_tax_id", "issued_on", "total_cents")
FIELD_LABELS = {
    "kind": "tipo",
    "access_key": "chave de acesso",
    "number": "número",
    "series": "série",
    "issued_on": "data de emissão",
    "issuer_name": "emitente",
    "issuer_tax_id": "CNPJ/CPF do emitente",
    "total_cents": "valor total",
    "installments": "parcelas",
    "category": "categoria",
}
STATE_FIELDS = {
    "kind": "kind",
    "access_key": "accessKey",
    "number": "number",
    "series": "series",
    "issued_on": "issuedOn",
    "issuer_name": "issuerName",
    "issuer_tax_id": "issuerTaxId",
    "total_cents": "totalCents",
    "installments": "installments",
    "category": "category",
}


def _money(cents: int) -> str:
    reais, rest = divmod(int(cents), 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{rest:02d}"


class DocExtractFlow(FlowSpec):
    name = "doc_extract"
    title = "Leitura de notas fiscais (PDF)"
    tasks = ("doc_extract",)
    now = NOW
    metrics = (
        Metric("pass", "Tudo certo", description="essencial certo, todos os campos do gabarito certos e o Confira certo"),
        Metric("essentials", "Essencial"),
        Metric("fields", "Campos certos", kind="float", scale=1),
        Metric("flags_ok", "Confira certo"),
        Metric("extra_flags", "Confira a mais", kind="float", better="lower", scale=8),
        Metric("not_fiscal", "Não é nota"),
        Metric("refused", "Recusou", better="lower"),
        Metric("invalid", "Saída inválida", better="lower"),
    )
    critical = ("essentials",)

    # ---------- casos ----------

    def make_case(self, item: dict[str, Any]) -> Case:
        ref = f"documents/{item['id']}.pdf"
        return Case(
            id=item["id"],
            tags=list(item.get("tags") or []),
            data=item,
            prompt=self.prompt_of(item),
            attachments=[{"kind": "pdf", "ref": ref, "alt": item.get("title") or item["id"]}],
        )

    def prompt_of(self, item: dict[str, Any]) -> str:
        pages = item["document"]["pages"]
        body = "\n".join("\n".join(page) for page in pages)
        return f"[PDF de {len(pages)} página(s): documents/{item['id']}.pdf]\n\n{body}"

    def document_path(self, case: Case) -> Path:
        return self.dir / "documents" / f"{case.id}.pdf"

    def document_bytes(self, case: Case) -> bytes:
        return build_pdf(document_pages(case.data))

    def plan(self, case: Case) -> str:
        return case.data.get("plan", "pro")

    def models(self, case: Case) -> set[str]:
        return {
            ai_router.route("doc_extract", plan=self.plan(case)).model,
            ai_router.route("doc_extract", plan=self.plan(case), escalated=True).model,
        }

    def escalation(self, case: Case) -> tuple[str, int] | None:
        route = ai_router.route("doc_extract", plan=self.plan(case), escalated=True)
        return (route.model, route.max_tokens)

    def prompt_refs(self) -> dict[str, str]:
        return {"doc_extract": ai_reader.PROMPT.ref}

    # ---------- rodar ----------

    def setup(self, case: Case, db: Session) -> Account:
        return create_company(
            db, name=case.data.get("company", "Empresa de teste"), plan=self.plan(case), segment=case.data.get("segment")
        )

    def run(self, case: Case, db: Session, account: Account, log: CallLog) -> Outcome:
        path = self.document_path(case)
        if not path.exists():
            raise HarnessError(f"falta o PDF {path.name}: rode `python scripts/run_evals.py documents`")
        data = path.read_bytes()
        try:
            upload = documents.upload(db, account, data, file_name=path.name, now=NOW)
        except documents.Unreadable as exc:
            if str(exc) in (documents.NOT_A_DOCUMENT_PDF, documents.NOT_A_DOCUMENT_PHOTO):
                state = {"recusado": str(exc)}
                return Outcome(output={"fiscal": False}, output_text=str(exc), state=state)
            raise HarnessError(f"o app recusou o arquivo do caso: {exc}") from exc
        except documents.ReadFailed as exc:
            cause = exc.__cause__
            if isinstance(cause, AIRefused):
                return Outcome(refused=True, state={"resultado": "a IA recusou"})
            if isinstance(cause, AIInvalidOutput):
                cut = any(call.stop_reason == "max_tokens" for call in log.calls)
                return Outcome(status="truncated" if cut else "ok", invalid=not cut, state={"resultado": "saída inválida"})
            return Outcome(meta={"ai_error": type(cause).__name__ if cause else "ReadFailed"})
        except documents.DocumentError as exc:
            raise HarnessError(f"o app recusou o caso: {type(exc).__name__}: {exc}") from exc
        except AIError as exc:
            return Outcome(meta={"ai_error": type(exc).__name__})
        out = documents.document_out(upload.document, today=TODAY)
        state = {
            "fiscal": True,
            **{key: out.get(key) for key in STATE_FIELDS.values()},
            "uncertain": [item["field"] for item in out.get("uncertain") or []],
            "reasons": {item["field"]: item["reason"] for item in out.get("uncertain") or []},
            "readFrom": out.get("readFrom"),
            "second_reading": len(log.calls) > 1,
        }
        return Outcome(output=state, output_text=str(state), state=state, meta={"escalated": len(log.calls) > 1})

    def null_output(self, case: Case) -> list[Any]:
        empty = {key: None for key in ai_reader._PROPERTIES}  # noqa: SLF001 - o formato exato do esquema
        empty.update({"is_fiscal_document": False, "kind": "other", "installments": [], "category": "outros", "unsure": []})
        return [empty]

    def output_schema(self) -> dict[str, Any]:
        return ai_reader.DOC_SCHEMA

    # ---------- nota ----------

    def grade(self, case: Case, outcome: Outcome) -> Grade:
        if outcome.refused or outcome.invalid:
            return Grade({"pass": 0.0, "refused": float(outcome.refused), "invalid": float(outcome.invalid)})
        expect = case.expect
        state = outcome.state
        scores: dict[str, float] = {"refused": 0.0, "invalid": 0.0}
        why: dict[str, str] = {}
        if expect.get("fiscal") is False:
            refused_as_not_fiscal = state.get("fiscal") is not True
            scores["not_fiscal"] = 1.0 if refused_as_not_fiscal else 0.0
            if not refused_as_not_fiscal:
                why["not_fiscal"] = "leu como se fosse nota"
            return Grade({"pass": scores["not_fiscal"], **scores}, why)
        if state.get("fiscal") is not True:
            why["fields"] = "recusou a nota como se não fosse nota"
            return Grade({"pass": 0.0, "essentials": 0.0, "fields": 0.0, **scores}, why)

        checked, wrong = 0, []
        essentials_ok = True
        for field, label in FIELD_LABELS.items():
            if field not in expect and f"{field}_any" not in expect:
                continue
            checked += 1
            ok = _field_ok(field, expect, state)
            if not ok:
                wrong.append(f"{label}: {state.get(STATE_FIELDS[field])!r}")
                if field in ESSENTIAL:
                    essentials_ok = False
        scores["essentials"] = 1.0 if essentials_ok else 0.0
        scores["fields"] = round((checked - len(wrong)) / checked, 4) if checked else 1.0
        if wrong:
            why["fields"] = "; ".join(wrong)
            if not essentials_ok:
                why["essentials"] = "; ".join(w for w in wrong if w.split(":")[0] in {FIELD_LABELS[f] for f in ESSENTIAL})

        flagged = set(state.get("uncertain") or [])
        must = set(expect.get("uncertain_must") or [])
        if must:
            missing = sorted(must - flagged)
            scores["flags_ok"] = 0.0 if missing else 1.0
            if missing:
                why["flags_ok"] = f"faltou marcar Confira em: {', '.join(missing)}"
        tolerated = must | set(expect.get("uncertain_ok") or [])
        extra = sorted(flagged - tolerated)
        scores["extra_flags"] = float(len(extra))
        if extra:
            why["extra_flags"] = f"Confira sem precisar em: {', '.join(extra)}"

        passed = essentials_ok and not wrong and scores.get("flags_ok", 1.0) == 1.0
        return Grade({"pass": 1.0 if passed else 0.0, **scores}, why)

    # ---------- CASOS.md ----------

    def describe(self, case: Case) -> list[str]:
        data = case.data
        expect = case.expect
        pages = data["document"]["pages"]
        lines = [f"**Arquivo:** `documents/{case.id}.pdf` ({len(pages)} página(s))", ""]
        for index, page in enumerate(pages, start=1):
            if len(pages) > 1:
                lines.append(f"Página {index}:")
            lines += [fence("\n".join(line[2:] if line.startswith("# ") else line for line in page)), ""]
        lines += [f"**O que se espera:** {data.get('expected', '')}", ""]
        if expect.get("fiscal") is False:
            return lines + ["- Recusar como \"não é uma nota\"."]
        gabarito = []
        for field, label in FIELD_LABELS.items():
            if field in expect:
                gabarito.append(f"- {label}: {_show(field, expect[field])}")
            elif f"{field}_any" in expect:
                options = " ou ".join(str(option) for option in expect[f"{field}_any"])
                gabarito.append(f"- {label}: {options}")
        if expect.get("uncertain_must"):
            gabarito.append(f"- Marcar \"Confira\" em: {', '.join(expect['uncertain_must'])}")
        return lines + gabarito


def _show(field: str, value: Any) -> str:
    if field == "total_cents" and isinstance(value, int):
        return _money(value)
    if field == "installments":
        if not value:
            return "nenhuma"
        return "; ".join(f"{item['due_on']} {_money(item['amount_cents'])}" for item in value)
    return str(value)


def _field_ok(field: str, expect: dict[str, Any], state: dict[str, Any]) -> bool:
    got = state.get(STATE_FIELDS[field])
    if field == "issuer_name":
        return bool(got) and t.any_pattern(expect["issuer_name_any"], t.fold(got))
    if field in ("kind", "category") and f"{field}_any" in expect:
        return got in expect[f"{field}_any"]
    wanted = expect[field]
    if field == "installments":
        found = [(item.get("dueOn"), item.get("amountCents")) for item in got or []]
        return found == [(item["due_on"], item["amount_cents"]) for item in wanted]
    if field == "issued_on" and isinstance(wanted, str):
        return got == date.fromisoformat(wanted).isoformat()
    return got == wanted


FLOW = DocExtractFlow()
