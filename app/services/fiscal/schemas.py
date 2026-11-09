"""Corpos de pedido das rotas de notas (camelCase no JSON, como o resto da API)."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# As mesmas listas de categories.CATEGORIES e reading.UNCERTAIN_FIELDS (um teste confere).
CategoryId = Literal["compras", "servicos", "contas", "aluguel", "transporte", "equipamentos", "impostos", "outros"]
UncertainField = Literal[
    "accessKey", "number", "issuedOn", "issuerName", "issuerTaxId", "totalCents", "installments", "status"
]
MAX_CENTS = 10**13


class InstallmentIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", str_strip_whitespace=True)

    number: str | None = Field(default=None, max_length=20)
    due_on: date = Field(alias="dueOn")
    amount_cents: int = Field(alias="amountCents", ge=0, le=MAX_CENTS)


class DocumentPatch(BaseModel):
    """O dono confere a nota: corrige um campo, diz que um campo marcado está certo (`checked`) ou guarda
    (`confirm`). Campo que não vem fica como está; campo que vem com null fica vazio."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid", str_strip_whitespace=True)

    issuer_name: str | None = Field(default=None, alias="issuerName", max_length=200)
    issuer_tax_id: str | None = Field(default=None, alias="issuerTaxId", max_length=30)
    number: str | None = Field(default=None, max_length=20)
    series: str | None = Field(default=None, max_length=10)
    issued_on: date | None = Field(default=None, alias="issuedOn")
    total_cents: int | None = Field(default=None, alias="totalCents", ge=0, le=MAX_CENTS)
    access_key: str | None = Field(default=None, alias="accessKey", max_length=80)
    category: CategoryId | None = None
    installments: list[InstallmentIn] | None = Field(default=None, max_length=60)
    checked: list[UncertainField] = Field(default_factory=list, max_length=20)
    confirm: bool = False


class PayablesDecisionIn(BaseModel):
    """"Quer que eu te lembre das parcelas?": sim (`accept`) ou "Agora não" (`dismiss`, com o motivo de um toque)."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["accept", "dismiss"]
    reason: Literal["not_now", "wrong", "already_doing", "not_needed"] | None = None
