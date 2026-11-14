"""As notas do dono: enviar, listar por mês, conferir, apagar, o pacote do contador e as parcelas que viram contas a
pagar (docs/MIRA_BRAIN_PLAN.md, F1.7).

Uma nota chega (o XML lido por código; foto e PDF pela IA) e fica "review", com o que não conferiu marcado
("Confira"). O dono confirma ou corrige cada campo marcado e guarda: aí ela fica "saved", pronta para o contador. Nada
incerto vira "saved" sem o ok dele. A franquia de notas do plano conta cada leitura nova: o mesmo arquivo de novo não
conta, nem a leitura que falhou sem custo (XML recusado, IA fora do ar).

A empresa vem sempre da conta da sessão; nota de outra empresa é DocumentNotFound (404). Cada função termina a própria
transação (commit aqui dentro): a leitura da IA não pode segurar o banco, e o arquivo no disco só sai depois do commit.
"""

import csv
import hashlib
import io
import logging
import re
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import IO, Any
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.document import Document
from app.services.business import actions, plans, quota, spend, untrusted
from app.services.business import workspace_state as ws
from app.services.business.activity import log_activity
from app.services.business.ai_router import AIError, AIUsagePaused
from app.services.fiscal import ai_reader, categories, checks, files, pdf, xml_reader
from app.services.fiscal.reading import KIND_LABELS, UNCERTAIN_FIELDS, Installment, Reading
from app.services.fiscal.schemas import DocumentPatch
from app.services.fiscal.validation import (
    clean_number,
    clean_text,
    format_tax_id,
    is_nfse_key_shape,
    is_valid_nfe_key,
    only_alnum,
    parse_date,
    tax_id_kind,
)
from app.services.storage import Storage, get_storage
from app.utils.datetime_utils import now_utc

logger = logging.getLogger(__name__)

TIMEZONE = ZoneInfo("America/Sao_Paulo")
UTC = ZoneInfo("UTC")
IMAGE_MAX_BYTES = 7_000_000  # a IA aceita imagem de até 10 MB em base64 (cerca de 7,5 MB do arquivo)
PAYABLE_HOUR = 9  # a conta a pagar avisa às 9h do vencimento
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
          "novembro", "dezembro")

EMPTY = "O arquivo chegou vazio. Tenta mandar de novo?"
UNSUPPORTED = "Esse tipo de arquivo eu não leio. Mande foto (JPG, PNG ou WebP), PDF ou o XML da nota."
HEIC = "Essa foto está em HEIC, um formato que eu ainda não leio. Mande em JPG ou tire um print dela?"
IMAGE_TOO_BIG = "Essa foto é grande demais para eu ler. Tire outra ou mande o PDF da nota?"
XML_TOO_BIG = "Esse XML é grande demais para ser de uma nota. Confira se é o arquivo certo?"
TOO_MANY_PAGES = "Esse PDF tem {pages} páginas, e eu leio notas de até {limit}. Mande só as páginas da nota?"
PDF_LOCKED = "Esse PDF tem senha. Mande sem a senha ou o XML da nota?"
PDF_PAGES_UNKNOWN = "Não consegui contar as páginas desse PDF. Mande o XML da nota ou uma foto dela?"
NEEDS_AI = "Para ler foto ou PDF eu preciso da IA ligada; o XML eu leio na hora."
NOT_A_DOCUMENT_PHOTO = "Não achei uma nota nessa foto. Tire outra, de perto e com a nota inteira aparecendo?"
NOT_A_DOCUMENT_PDF = "Não achei uma nota nesse PDF. Confira se é o arquivo certo?"
STORAGE_FAILED = "Não consegui guardar o arquivo agora. Tenta de novo daqui a pouco?"
NOT_FOUND = "Não achei essa nota."
CONFIRM_FIRST = "Confira os campos marcados antes de eu guardar a nota."
KEY_TAKEN = "Essa chave de acesso já está em outra nota sua."
SAVE_FIRST = "Guarde a nota primeiro, para eu usar as parcelas conferidas."
NO_INSTALLMENTS = "Essa nota não tem parcelas para eu lembrar."
NOTHING_TO_EXPORT = "Ainda não tenho nenhuma nota guardada de {label}."
BAD_MONTH = "Mês inválido. Use AAAA-MM, como 2026-11."
BAD_CNPJ_INPUT = "Esse CNPJ não confere. Pode conferir os números?"
BAD_CPF_INPUT = "Esse CPF não confere. Pode conferir os números?"
BAD_TAX_ID_INPUT = "Use o CNPJ (14 caracteres) ou o CPF (11 números) de quem emitiu."
BAD_KEY_INPUT = "Essa chave de acesso não confere. Pode conferir os números?"
KEY_LENGTH_INPUT = "A chave de acesso tem 44 números na NF-e e na NFC-e e 50 na NFS-e."
FUTURE_DATE_INPUT = "Essa data está no futuro."
OLD_DATE_INPUT = "Essa data está longe demais. Confira o ano?"

_UNSURE_DEFAULT = "Confira esse campo."
_EXTENSIONS = {media.content_type: media.extension for media in files.MEDIA.values()}
_READ_FROM = {"application/xml": "xml", "application/pdf": "pdf"}
_CSV_HEADER = [
    "Data de emissão",
    "Tipo",
    "Número",
    "Série",
    "Emitente",
    "CNPJ/CPF do emitente",
    "Valor (R$)",
    "Categoria",
    "Descrição",
    "Chave de acesso",
    "Parcelas",
    "Arquivo",
    "Conferida em",
]
# PATCH -> o campo da tela que a correção resolve (número e série resolvem juntos o "number").
_EDITABLE: dict[str, str | None] = {
    "issuer_name": "issuerName",
    "issuer_tax_id": "issuerTaxId",
    "number": "number",
    "series": "number",
    "issued_on": "issuedOn",
    "total_cents": "totalCents",
    "access_key": "accessKey",
    "installments": "installments",
    "category": None,
}


class DocumentError(Exception):
    """Pedido que não deu certo, com a mensagem em pt-BR para o dono e o status HTTP que a rota devolve.
    `charged`: a leitura pode ter custado (a IA chegou a ler)."""

    status_code = 422
    charged = True

    def __init__(self, message: str, *, charged: bool | None = None) -> None:
        super().__init__(message)
        self.message = message
        if charged is not None:
            self.charged = charged


class UnsupportedFile(DocumentError):
    status_code = 415


class FileTooBig(DocumentError):
    status_code = 413


class Unreadable(DocumentError):
    status_code = 422


class NotInPlan(DocumentError):
    status_code = 402


class ReadingOff(DocumentError):
    status_code = 503


class QuotaExceeded(DocumentError):
    status_code = 429


class MonthPaused(QuotaExceeded):
    """A lua do mês da empresa encheu: foto e PDF esperam o dia 1º (o XML não usa IA e segue). A rota põe
    X-Usage-State: paused."""

    charged = False


class ReadFailed(DocumentError):
    status_code = 502


class StorageFailed(DocumentError):
    status_code = 503


class DocumentNotFound(DocumentError):
    status_code = 404


class DocumentConflict(DocumentError):
    status_code = 409


class InvalidCorrection(DocumentError):
    status_code = 422


@dataclass
class Upload:
    document: Document
    created: bool  # False: a mesma nota já estava aqui (o mesmo arquivo, ou a mesma chave de acesso)
    replaced: bool = False  # o XML entrou no lugar da foto ou do PDF da mesma nota


@dataclass
class Package:
    """O pacote do contador, num arquivo temporário já no começo. Quem entrega fecha."""

    file: IO[bytes]
    filename: str
    count: int


# ---------- datas e meses ----------


def today_in_brazil(moment: datetime | None = None) -> date:
    return (moment or now_utc()).astimezone(TIMEZONE).date()


def parse_month(raw: str | None, *, now: datetime | None = None) -> tuple[int, int]:
    """"2026-11" vira (2026, 11); sem mês, o de agora em São Paulo."""
    if raw is None or raw == "":
        today = today_in_brazil(now)
        return today.year, today.month
    match = re.fullmatch(r"([0-9]{4})-([0-9]{2})", raw)
    if not match or not 1 <= int(match[2]) <= 12 or not 2000 <= int(match[1]) <= 2100:
        raise Unreadable(BAD_MONTH)
    return int(match[1]), int(match[2])


def month_label(year: int, month: int, *, today: date, with_year: bool = False) -> str:
    """"novembro" no ano corrente; "novembro de 2025" nos outros (ou sempre, com `with_year`)."""
    name = MONTHS[month - 1]
    return f"{name} de {year}" if with_year or year != today.year else name


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def _local_midnight(day: date) -> datetime:
    return datetime.combine(day, time(), TIMEZONE).astimezone(UTC)


# ---------- enviar ----------


def inspect_file(data: bytes) -> files.Media:
    """Confere o arquivo antes de gastar qualquer coisa: o tipo pelos bytes, o tamanho por tipo, a senha e as
    páginas do PDF (um PDF cujas páginas não dá para contar é recusado)."""
    if not data:
        raise Unreadable(EMPTY)
    if len(data) > settings.document_max_bytes:
        raise FileTooBig(too_big_message())
    media = files.sniff(data)
    if media is None:
        raise UnsupportedFile(HEIC if files.is_heif(data) else UNSUPPORTED)
    if media.is_image and len(data) > IMAGE_MAX_BYTES:
        raise FileTooBig(IMAGE_TOO_BIG)
    if media.name == "xml" and len(data) > xml_reader.XML_MAX_BYTES:
        raise FileTooBig(XML_TOO_BIG)
    if media.name == "pdf":
        info = pdf.inspect_pdf(data)
        if info.encrypted:
            raise Unreadable(PDF_LOCKED)
        if info.pages is None:
            # Sem contar as páginas, o teto de páginas (que segura o custo da leitura pela IA) não valeria: o PDF iria
            # inteiro para a IA. Um PDF de verdade sempre diz quantas páginas tem.
            raise Unreadable(PDF_PAGES_UNKNOWN)
        if info.pages > settings.document_max_pages:
            raise FileTooBig(TOO_MANY_PAGES.format(pages=info.pages, limit=settings.document_max_pages))
    return media


def too_big_message() -> str:
    megabytes = max(1, settings.document_max_bytes // 1_000_000)
    return f"Esse arquivo passa de {megabytes} MB. Mande uma foto menor, o PDF ou o XML da nota?"


def _refund(db: Session, workspace_id: int, moment: datetime) -> None:
    quota.refund(db, workspace_id, "documents", now=moment)


def _by_key(db: Session, workspace_id: int, access_key: str | None) -> Document | None:
    key = only_alnum(access_key)
    if not key or len(key) > 60:
        return None
    return db.scalar(select(Document).where(Document.workspace_id == workspace_id, Document.access_key == key))


def _read(db: Session, workspace_id: int, plan: str, data: bytes, media: files.Media, *, today: date) -> Reading:
    if media.name == "xml":
        try:
            return xml_reader.read_xml(data)
        except xml_reader.XmlRejected as exc:
            raise Unreadable(str(exc), charged=False) from exc
    try:
        return ai_reader.read_document(data, media, today=today, db=db, workspace_id=workspace_id, plan=plan)
    except ai_reader.NotAFiscalDocument as exc:
        raise Unreadable(NOT_A_DOCUMENT_PDF if media.name == "pdf" else NOT_A_DOCUMENT_PHOTO) from exc
    except AIUsagePaused as exc:  # a lua encheu entre a conferência e a leitura: nada foi lido nem cobrado
        raise MonthPaused(str(exc)) from exc
    except AIError as exc:
        raise ReadFailed(str(exc), charged=exc.charged) from exc


@dataclass
class _Spent:
    """O que este envio gastou da franquia (nada no modo demonstração, como no resto do app)."""

    counted: bool
    when: datetime

    def refund(self, db: Session, workspace_id: int) -> None:
        if self.counted:
            _refund(db, workspace_id, self.when)
            self.counted = False


def upload(
    db: Session, account: Account, data: bytes, *, file_name: str | None = None, now: datetime | None = None
) -> Upload:
    """Recebe o arquivo, lê e guarda a nota para o dono conferir. Levanta DocumentError (com o status da rota)."""
    moment = now or now_utc()
    # Lidos antes de qualquer commit: depois da leitura (que pode demorar), a conta pode já ter sido apagada.
    account_id, workspace_id, plan = account.id, account.workspace_id, account.plan
    if quota.limit_for(plan, "documents") == 0:
        raise NotInPlan(plans.not_included_message("documents"))
    media = inspect_file(data)
    if media.name != "xml" and not settings.agent_ai_enabled:
        raise ReadingOff(NEEDS_AI)
    digest = hashlib.sha256(data).hexdigest()
    same = db.scalar(
        select(Document).where(Document.workspace_id == workspace_id, Document.sha256 == digest).limit(1)
    )
    if same is not None:
        return Upload(same, created=False)
    if media.name != "xml" and spend.mode(db, workspace_id, plan, now=moment) == "stop":
        # A lua do mês encheu: foto e PDF esperam o dia 1º, antes de gastar o trilho. O XML é lido por código e segue.
        raise MonthPaused(spend.stop_message(plan, quota.period_for(moment)))
    # Sem a chave da IA (modo demonstração), nada é descontado da franquia: a tela de uso avisa (app/api/usage.py).
    spent = _Spent(counted=settings.agent_ai_enabled, when=moment)
    if spent.counted:
        if not quota.consume(db, workspace_id, "documents", plan=plan, now=moment).allowed:
            db.rollback()
            raise QuotaExceeded(plans.limit_message("documents", plan, period=quota.period_for(moment)))
        db.commit()  # a leitura pode demorar: no SQLite, a escrita seguraria o banco inteiro até o fim
    today = today_in_brazil(moment)
    try:
        reading = _read(db, workspace_id, plan, data, media, today=today)
    except BaseException as exc:
        if not isinstance(exc, DocumentError) or not exc.charged:
            spent.refund(db, workspace_id)
            db.commit()
        raise
    found = {**reading.problems, **checks.validate(reading, today=today)}
    existing = _by_key(db, workspace_id, reading.access_key)
    if existing is not None:
        if media.name != "xml":
            return Upload(existing, created=False)
        spent.refund(db, workspace_id)  # a mesma nota, lida de graça
        if existing.content_type == media.content_type:
            db.commit()
            return Upload(existing, created=False)
        return _replace_with_xml(db, account_id, workspace_id, existing, data, media, reading, found, file_name, digest, spent)
    return _create(db, account_id, workspace_id, data, media, reading, found, file_name, digest, spent)


def _installment_dict(item: Installment) -> dict[str, Any]:
    return {
        "number": item.number,
        "dueOn": item.due_on.isoformat() if item.due_on else None,
        "amountCents": item.amount_cents,
    }


def _apply(document: Document, reading: Reading, found: dict[str, str], *, keep_category: bool) -> None:
    document.kind = reading.kind
    key = only_alnum(reading.access_key)
    document.access_key = key if key and len(key) <= 60 else None
    # O nome é texto do fornecedor (decisão D4): uma linha só, sem caracteres invisíveis nem de controle.
    document.issuer_name = untrusted.clean(reading.issuer_name, 200) or None
    tax_id = only_alnum(reading.issuer_tax_id)
    document.issuer_tax_id = tax_id if tax_id and len(tax_id) <= 20 else None
    document.total_cents = reading.total_cents
    document.issued_on = reading.issued_on
    if not (keep_category and document.category):
        document.category = reading.category if categories.is_category(reading.category) else "outros"
    previous = document.fields or {}
    fields: dict[str, Any] = {
        "version": 1,
        "reader": reading.reader,
        "number": reading.number,
        "series": reading.series,
        "model": reading.model,
        "recipientName": reading.recipient_name,
        "recipientTaxId": reading.recipient_tax_id,
        "description": reading.description,
        "totals": dict(reading.totals),
        "itemsCents": reading.items_cents,
        "invoiceNetCents": reading.invoice_net_cents,
        "installments": [_installment_dict(item) for item in reading.installments],
        "notes": list(reading.notes),
        "reasons": {name: found[name] for name in UNCERTAIN_FIELDS if name in found},
        "checked": [],
        "corrected": [],
    }
    if "payables" in previous:
        fields["payables"] = previous["payables"]
    document.fields = fields
    document.uncertain = [name for name in UNCERTAIN_FIELDS if name in found]


def _read_summary(reading: Reading, media: files.Media) -> str:
    what = "um comprovante" if reading.kind in ("receipt", "other") else "uma nota fiscal"
    source = "XML" if media.name == "xml" else "PDF" if media.name == "pdf" else "foto"
    return f"Li {what} ({source})."


def _remove_quietly(store: Storage, path: str) -> None:
    try:
        store.delete(path)
    except OSError:
        logger.warning("stored document file could not be removed", exc_info=True)


def _create(
    db: Session,
    account_id: int,
    workspace_id: int,
    data: bytes,
    media: files.Media,
    reading: Reading,
    found: dict[str, str],
    file_name: str | None,
    digest: str,
    spent: _Spent,
) -> Upload:
    document_id = str(uuid.uuid4())
    path = f"{workspace_id}/documents/{document_id}.{media.extension}"
    store = get_storage()
    ws.lock_account(db, account_id)  # a conta pode ter sido apagada enquanto a nota era lida
    # O mesmo arquivo pode ter entrado enquanto este era lido (dois toques, outra aba). Com a conta segura, quem chega
    # depois vê o primeiro: fica ele, e este envio não conta na franquia (como o mesmo arquivo mandado depois).
    twin = db.scalar(
        select(Document).where(Document.workspace_id == workspace_id, Document.sha256 == digest).limit(1)
    )
    if twin is not None:
        spent.refund(db, workspace_id)
        db.commit()
        return Upload(twin, created=False)
    try:
        store.save(path, data)
    except OSError as exc:
        db.rollback()
        logger.error("document file could not be stored workspace_id=%s", workspace_id)
        spent.refund(db, workspace_id)
        db.commit()
        raise StorageFailed(STORAGE_FAILED) from exc
    document = Document(
        id=document_id,
        workspace_id=workspace_id,
        file_path=path,
        file_name=files.clean_file_name(file_name, f"nota.{media.extension}"),
        content_type=media.content_type,
        size_bytes=len(data),
        sha256=digest,
        status="review",
        source="upload",
        created_at=spent.when,
        updated_at=spent.when,
    )
    _apply(document, reading, found, keep_category=False)
    db.add(document)
    log_activity(db, workspace_id, "agent", "document_read", _read_summary(reading, media))
    actions.record_signal(
        db, workspace_id, kind="document_read", ref=f"document:{document_id}", reason=reading.kind, value=reading.reader
    )
    try:
        db.commit()
    except IntegrityError:
        # Outra cópia da mesma nota entrou ao mesmo tempo: fica a que chegou primeiro.
        db.rollback()
        _remove_quietly(store, path)
        existing = _by_key(db, workspace_id, reading.access_key)
        if existing is None:
            raise
        if media.name == "xml":
            spent.refund(db, workspace_id)
            db.commit()
        return Upload(existing, created=False)
    except BaseException:
        db.rollback()
        _remove_quietly(store, path)
        raise
    return Upload(document, created=True)


def _replace_with_xml(
    db: Session,
    account_id: int,
    workspace_id: int,
    document: Document,
    data: bytes,
    media: files.Media,
    reading: Reading,
    found: dict[str, str],
    file_name: str | None,
    digest: str,
    spent: _Spent,
) -> Upload:
    """O XML de uma nota que chegou antes em foto ou PDF: o documento fiscal entra no lugar da cópia, com os campos
    exatos dele. A categoria e as parcelas já decididas ficam."""
    old_path = document.file_path
    new_path = f"{workspace_id}/documents/{document.id}.{media.extension}"
    store = get_storage()
    ws.lock_account(db, account_id)
    try:
        store.save(new_path, data)
    except OSError as exc:
        db.rollback()  # desfaz também a devolução: ela vai de novo, sozinha
        spent.counted = settings.agent_ai_enabled
        spent.refund(db, workspace_id)
        db.commit()
        raise StorageFailed(STORAGE_FAILED) from exc
    was_saved = document.status == "saved"
    _apply(document, reading, found, keep_category=True)
    document.file_path = new_path
    document.file_name = files.clean_file_name(file_name, f"nota.{media.extension}")
    document.content_type = media.content_type
    document.size_bytes = len(data)
    document.sha256 = digest
    if was_saved and document.uncertain:
        document.status, document.confirmed_at = "review", None
    log_activity(db, workspace_id, "agent", "document_replaced", "Troquei a cópia de uma nota pelo XML dela.")
    actions.record_signal(db, workspace_id, kind="document_replaced", ref=f"document:{document.id}", value="xml")
    try:
        db.commit()
    except BaseException:
        db.rollback()
        if new_path != old_path:
            _remove_quietly(store, new_path)
        raise
    if old_path and old_path != new_path:
        _remove_quietly(store, old_path)
    return Upload(document, created=False, replaced=True)


# ---------- ler, listar, apagar ----------


def get(db: Session, workspace_id: int, document_id: str) -> Document:
    valid = isinstance(document_id, str) and 0 < len(document_id) <= 36
    document = db.get(Document, document_id) if valid else None
    if document is None or document.workspace_id != workspace_id:
        raise DocumentNotFound(NOT_FOUND)
    return document


def _day_of(document: Document) -> date:
    return document.issued_on or document.created_at.astimezone(TIMEZONE).date()


def list_month(db: Session, workspace_id: int, year: int, month: int) -> list[Document]:
    """As notas do mês: pela data de emissão e, sem ela, pelo dia em que chegaram (em São Paulo). Mais novas
    primeiro."""
    start, end = _month_bounds(year, month)
    rows = db.scalars(
        select(Document).where(
            Document.workspace_id == workspace_id,
            or_(
                and_(Document.issued_on >= start, Document.issued_on < end),
                and_(
                    Document.issued_on.is_(None),
                    Document.created_at >= _local_midnight(start),
                    Document.created_at < _local_midnight(end),
                ),
            ),
        )
    ).all()
    return sorted(rows, key=lambda d: (_day_of(d), d.created_at, d.id), reverse=True)


def delete(db: Session, workspace_id: int, document_id: str) -> None:
    """Apaga a nota e, depois do commit, o arquivo. As contas a pagar que saíram dela continuam (são do dono)."""
    document = get(db, workspace_id, document_id)
    path = document.file_path
    db.delete(document)
    log_activity(db, workspace_id, "owner", "document_deleted", "Nota apagada")
    db.commit()
    if path:
        _remove_quietly(get_storage(), path)


def read_file(document: Document) -> bytes:
    if not document.file_path:
        raise DocumentNotFound(NOT_FOUND)
    try:
        return get_storage().read(document.file_path)
    except OSError as exc:
        raise DocumentNotFound(NOT_FOUND) from exc


# ---------- conferir e corrigir ----------


def _correct(document: Document, fields: dict[str, Any], name: str, value: Any, today: date) -> bool:
    """Aplica uma correção do dono, conferida por código. Devolve se o valor mudou."""
    old: Any
    new: Any
    if name == "issuer_name":
        old, new = document.issuer_name, untrusted.clean(value, 200) or None
        document.issuer_name = new
    elif name == "issuer_tax_id":
        new = only_alnum(value) or None
        if new is not None and tax_id_kind(new) is None:
            raise InvalidCorrection(
                BAD_CNPJ_INPUT if len(new) == 14 else BAD_CPF_INPUT if len(new) == 11 else BAD_TAX_ID_INPUT
            )
        old, document.issuer_tax_id = document.issuer_tax_id, new
    elif name in ("number", "series"):
        old, new = fields.get(name), clean_number(value, 20 if name == "number" else 10)
        fields[name] = new
    elif name == "issued_on":
        if value is not None and value > today + timedelta(days=1):
            raise InvalidCorrection(FUTURE_DATE_INPUT)
        if value is not None and value.year < 2000:
            raise InvalidCorrection(OLD_DATE_INPUT)
        old, new = document.issued_on, value
        document.issued_on = value
    elif name == "total_cents":
        old, new = document.total_cents, value
        document.total_cents = value
    elif name == "access_key":
        new = only_alnum(value) or None
        if new is not None:
            if len(new) not in (44, 50):
                raise InvalidCorrection(KEY_LENGTH_INPUT)
            if (len(new) == 44 and not is_valid_nfe_key(new)) or (len(new) == 50 and not is_nfse_key_shape(new)):
                raise InvalidCorrection(BAD_KEY_INPUT)
        old, document.access_key = document.access_key, new
    elif name == "category":
        if value is None:
            return False  # a categoria nunca fica vazia
        old, new = document.category, value
        document.category = value
    elif name == "installments":
        items = value or []
        if any(not 2000 <= item.due_on.year <= 2100 for item in items):
            raise InvalidCorrection(OLD_DATE_INPUT)
        new = [
            {"number": clean_text(item.number, 20), "dueOn": item.due_on.isoformat(), "amountCents": item.amount_cents}
            for item in items
        ]
        old = fields.get("installments") or []
        fields["installments"] = new
    else:  # pragma: no cover - _EDITABLE e este if andam juntos
        raise ValueError(name)
    return old != new


def update(
    db: Session, workspace_id: int, document_id: str, patch: DocumentPatch, *, now: datetime | None = None
) -> Document:
    """O dono corrige campos, confirma os marcados (`checked`) e guarda (`confirm`). Guardar com algo ainda marcado
    é DocumentConflict, e nada do pedido fica gravado."""
    moment = now or now_utc()
    today = today_in_brazil(moment)
    document = get(db, workspace_id, document_id)
    fields = dict(document.fields or {})
    reasons = dict(fields.get("reasons") or {})
    uncertain = list(document.uncertain or [])
    corrected: list[str] = []
    for name in sorted(patch.model_fields_set & _EDITABLE.keys()):
        changed = _correct(document, fields, name, getattr(patch, name), today)
        field = _EDITABLE[name]
        if field is None:
            continue
        if field in uncertain:
            uncertain.remove(field)
            reasons.pop(field, None)
        if changed and field not in corrected:
            corrected.append(field)
    checked = [name for name in dict.fromkeys(patch.checked) if name in uncertain]
    for name in checked:
        uncertain.remove(name)
        reasons.pop(name, None)
    saving = patch.confirm and document.status != "saved"
    if saving and uncertain:
        db.rollback()
        raise DocumentConflict(CONFIRM_FIRST)
    fields["reasons"] = reasons
    fields["checked"] = sorted(set(fields.get("checked") or []) | set(checked))
    fields["corrected"] = sorted(set(fields.get("corrected") or []) | set(corrected))
    document.fields = fields
    document.uncertain = uncertain
    reader = fields.get("reader")
    for kind, names in (("document_field_corrected", corrected), ("document_field_checked", checked)):
        for name in names:
            actions.record_signal(db, workspace_id, kind=kind, ref=f"document:{document.id}", reason=reader, value=name)
    if saving:
        document.status = "saved"
        document.confirmed_at = moment
        log_activity(db, workspace_id, "owner", "document_saved", "Nota guardada para o contador")
        actions.record_signal(db, workspace_id, kind="document_saved", ref=f"document:{document.id}", value=reader)
    elif document.status == "saved" and corrected:
        log_activity(db, workspace_id, "owner", "document_corrected", "Nota corrigida")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DocumentConflict(KEY_TAKEN) from exc
    return document


# ---------- parcelas que viram contas a pagar ----------


def _upcoming(document: Document, today: date) -> list[tuple[int, int, date, dict[str, Any]]]:
    """As parcelas que ainda vão vencer: (posição, total de parcelas, vencimento, parcela)."""
    items = (document.fields or {}).get("installments") or []
    upcoming = []
    for position, item in enumerate(items, start=1):
        due = parse_date(item.get("dueOn"))
        amount = item.get("amountCents")
        if due is not None and isinstance(amount, int) and due >= today:
            upcoming.append((position, len(items), due, item))
    return upcoming


def payables_view(document: Document, *, today: date) -> dict[str, Any]:
    """"proposed": a nota tem parcelas a vencer e o dono ainda não decidiu; "created" ou "dismissed": decidiu;
    "none": nada a propor."""
    decided = (document.fields or {}).get("payables") or {}
    upcoming = _upcoming(document, today)
    status = decided.get("status") or ("proposed" if upcoming else "none")
    return {
        "status": status,
        "items": [
            {"position": position, "of": total, "dueOn": due.isoformat(), "amountCents": item["amountCents"]}
            for position, total, due, item in upcoming
        ]
        if status == "proposed"
        else [],
        "reminderIds": list(decided.get("reminderIds") or []),
    }


def _issuer_for_title(document: Document) -> str | None:
    """O nome de quem emitiu, do jeito que entra num título, num aviso ou num pedido para a IA (decisão D4): uma linha,
    sem caracteres invisíveis, em até 80 caracteres."""
    return untrusted.clean(document.issuer_name, untrusted.NAME_LIMIT) or None


def _payable_title(document: Document, position: int, total: int) -> str:
    who = _issuer_for_title(document) or "o fornecedor"
    suffix = f" · parcela {position} de {total}" if total > 1 else ""
    return f"Pagar {who}{suffix}"


def _payable_due(due: date, moment: datetime) -> str:
    """O vencimento da conta a pagar no formato das ações ("2026-12-09T09:00", hora de Brasília): às 9h do dia; a
    parcela de hoje, depois das 9h, avisa daqui a pouco."""
    local = datetime.combine(due, time(PAYABLE_HOUR), TIMEZONE)
    if local <= moment:
        local = (moment + timedelta(minutes=2)).astimezone(TIMEZONE)
    return local.strftime("%Y-%m-%dT%H:%M")


def _approve_payable(db: Session, workspace_id: int, action_id: str) -> Any:
    """Aprova a conta a pagar de uma parcela: o executor das ações (F1.3) cria o lembrete, com recibo e "Desfazer".
    Já aprovada (outro toque, outra aba), devolve como ela ficou."""
    action = actions.get_action(db, workspace_id, action_id)
    try:
        if action.status == "pending":
            return actions.decide(db, workspace_id, action.id, decision="accept")
        if action.status == "failed":
            return actions.execute(db, action, actor="owner")
    except actions.ActionStateError:
        db.refresh(action)
    return action


def decide_payables(
    db: Session,
    workspace_id: int,
    document_id: str,
    *,
    decision: str,
    reason: str | None = None,
    now: datetime | None = None,
) -> Document:
    """"Quer que eu te lembre das parcelas?". Sim: cada parcela a vencer vira uma ação `create_payable` (nível N2,
    aprovada pelo dono) com chave de idempotência por nota e parcela, e o executor das ações cria a conta a pagar às
    9h do vencimento: aprovar de novo não duplica, e cada uma tem recibo e "Desfazer". "Agora não": a proposta sai.
    Só depois de a nota ser guardada (as parcelas já foram conferidas)."""
    moment = now or now_utc()
    today = today_in_brazil(moment)
    document = get(db, workspace_id, document_id)
    if document.status != "saved":
        raise DocumentConflict(SAVE_FIRST)
    view = payables_view(document, today=today)
    if view["status"] == "created":
        if decision == "accept":
            return document
        raise DocumentConflict(actions.ALREADY_DECIDED)
    if view["status"] == "dismissed":
        if decision == "dismiss":
            return document
        raise DocumentConflict(actions.ALREADY_DECIDED)
    if view["status"] == "none":
        raise DocumentConflict(NO_INSTALLMENTS)
    fields = dict(document.fields or {})
    ref = f"document:{document.id}"
    if decision == "dismiss":
        fields["payables"] = {"status": "dismissed", "reminderIds": [], "decidedAt": moment.isoformat()}
        document.fields = fields
        log_activity(db, workspace_id, "owner", "action_dismissed", "Proposta descartada")
        actions.record_signal(db, workspace_id, kind="action_dismissed", ref=ref, reason=reason, value="create_payable")
        db.commit()
        return document
    reminder_ids: list[str] = []
    errors: list[str] = []
    for position, total, due, item in _upcoming(document, today):
        # O formato das contas a pagar do chat (F1.3), com a nota e a parcela de onde vieram.
        payload = {
            "title": _payable_title(document, position, total),
            "dueAt": _payable_due(due, moment),
            "repeat": "none",
            "amountCents": item["amountCents"],
            "payee": _issuer_for_title(document),
            "documentId": document.id,
            "installment": position,
        }
        key = actions.make_idempotency_key(
            thread_id=None,
            message_id=None,
            type="create_payable",
            payload={"documentId": document.id, "installment": position},
        )
        registered = actions.register(
            db,
            workspace_id,
            thread_id=None,
            message_id=None,
            type="create_payable",
            payload=payload,
            level="N2",
            idempotency_key=key,
            origin="document",
        )
        action = _approve_payable(db, workspace_id, registered.action.id)
        if action.status == "executed" and (action.result or {}).get("reminderId"):
            reminder_ids.append(action.result["reminderId"])
        elif action.status == "failed":
            errors.append((action.result or {}).get("error") or NO_INSTALLMENTS)
    if not reminder_ids:
        # Nenhuma conta marcada (vencimento longe demais, por exemplo): a proposta continua, com o motivo.
        db.commit()  # a falha fica registrada na ação, para tentar de novo
        raise DocumentConflict(errors[0] if errors else NO_INSTALLMENTS)
    fields = dict(document.fields or {})
    fields["payables"] = {"status": "created", "reminderIds": reminder_ids, "decidedAt": moment.isoformat()}
    document.fields = fields
    db.commit()
    return document


# ---------- pacote do contador ----------


def _csv_safe(value: object) -> str:
    """Texto que vem da nota numa planilha: começando com =, +, -, @ ou tabulação, a planilha leria como fórmula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _br_money(cents: int | None) -> str:
    return "" if cents is None else f"{cents // 100},{cents % 100:02d}"


def _br_date(day: date | None) -> str:
    return day.strftime("%d/%m/%Y") if day else ""


def _grouped_key(key: str | None) -> str:
    """A chave em grupos de 4, como na DANFE (e a planilha não vira o número em notação científica)."""
    return " ".join(key[i : i + 4] for i in range(0, len(key), 4)) if key else ""


def _installments_text(items: list[dict[str, Any]]) -> str:
    parts = []
    for item in items:
        due = parse_date(item.get("dueOn"))
        number = _csv_safe(item.get("number") or "")
        parts.append(" ".join(p for p in (number, _br_date(due), _br_money(item.get("amountCents"))) if p))
    return " | ".join(parts)


def _file_part(text: str | None) -> str:
    cleaned = "".join(c for c in (text or "") if c.isprintable() and c not in '\\/:*?"<>|')
    return " ".join(cleaned.split()).strip(" .")


def _archive_name(document: Document, used: set[str]) -> str:
    number = (document.fields or {}).get("number")
    label = KIND_LABELS.get(document.kind, "Documento")
    who = _file_part(document.issuer_name)[:60] or "Sem emitente"
    base = _file_part(f"{_day_of(document).isoformat()} {who} {label}{f' {number}' if number else ''}")[:100]
    extension = _EXTENSIONS.get(document.content_type or "", "bin")
    name, copy = f"{base}.{extension}", 2
    while name.lower() in used:
        name, copy = f"{base} ({copy}).{extension}", copy + 1
    used.add(name.lower())
    return name


def _csv(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(_CSV_HEADER)
    writer.writerows(rows)
    return ("﻿" + buffer.getvalue()).encode("utf-8")  # o Excel em português lê os acentos com o BOM


def _csv_row(document: Document, archived_as: str) -> list[str]:
    fields = document.fields or {}
    confirmed = document.confirmed_at.astimezone(TIMEZONE).strftime("%d/%m/%Y %H:%M") if document.confirmed_at else ""
    return [
        _br_date(document.issued_on),
        KIND_LABELS.get(document.kind, "Documento"),
        _csv_safe(fields.get("number")),
        _csv_safe(fields.get("series")),
        _csv_safe(document.issuer_name),
        format_tax_id(document.issuer_tax_id) if document.issuer_tax_id else "",
        _br_money(document.total_cents),
        categories.CATEGORIES.get(document.category or "", ""),
        _csv_safe(fields.get("description")),
        _grouped_key(document.access_key),
        _installments_text(fields.get("installments") or []),
        archived_as,
        confirmed,
    ]


def _readme(company: str, label: str, count: int, csv_name: str, moment: datetime) -> bytes:
    local = moment.astimezone(TIMEZONE)
    lines = [
        f"Notas fiscais de {label} · {company}",
        "",
        f"{count} {'nota conferida e guardada' if count == 1 else 'notas conferidas e guardadas'} pelo dono no app da "
        "Luvela.",
        '- A pasta "notas" tem os arquivos. O XML é o documento fiscal; fotos e PDFs são cópias.',
        f"- A planilha {csv_name} lista cada nota (abre no Excel ou no Google Planilhas).",
        "",
        f"Gerado em {local.strftime('%d/%m/%Y')} às {local.strftime('%H:%M')}.",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def build_package(db: Session, account: Account, year: int, month: int, *, now: datetime | None = None) -> Package:
    """O pacote do mês para o contador: um ZIP com os arquivos das notas guardadas, a planilha (CSV) e um LEIA-ME.
    Só entram as notas que o dono conferiu e guardou."""
    moment = now or now_utc()
    today = today_in_brazil(moment)
    workspace_id = account.workspace_id
    saved = [d for d in list_month(db, workspace_id, year, month) if d.status == "saved"]
    if not saved:
        raise DocumentNotFound(NOTHING_TO_EXPORT.format(label=month_label(year, month, today=today)))
    store = get_storage()
    csv_name = f"notas-{year:04d}-{month:02d}.csv"
    handle = tempfile.TemporaryFile()
    try:
        with zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            used: set[str] = set()
            rows = []
            for document in sorted(saved, key=lambda d: (_day_of(d), d.created_at, d.id)):
                name = _archive_name(document, used)
                try:
                    content = store.read(document.file_path) if document.file_path else None
                except OSError:
                    logger.warning("document file missing from the accountant package")
                    content = None
                if content is None:
                    rows.append(_csv_row(document, "arquivo não encontrado"))
                    continue
                archive.writestr(f"notas/{name}", content)
                rows.append(_csv_row(document, f"notas/{name}"))
            archive.writestr(csv_name, _csv(rows))
            label = month_label(year, month, today=today, with_year=True)
            archive.writestr("LEIA-ME.txt", _readme(account.workspace.name, label, len(saved), csv_name, moment))
    except BaseException:
        handle.close()
        raise
    handle.seek(0)
    log_activity(
        db, workspace_id, "owner", "accountant_package",
        f"Pacote do contador baixado: {month_label(year, month, today=today, with_year=True)}",
    )
    actions.record_signal(db, workspace_id, kind="accountant_package", value=str(len(saved)))
    db.commit()
    return Package(handle, f"luvela-notas-{year:04d}-{month:02d}.zip", len(saved))


# ---------- para a tela ----------


def document_out(document: Document, *, today: date) -> dict[str, Any]:
    fields = document.fields or {}
    reasons = fields.get("reasons") or {}
    content_type = document.content_type or ""
    return {
        "id": document.id,
        "kind": document.kind,
        "kindLabel": KIND_LABELS.get(document.kind, "Documento"),
        "status": document.status,
        "accessKey": document.access_key,
        "number": fields.get("number"),
        "series": fields.get("series"),
        "issuerName": document.issuer_name,
        "issuerTaxId": document.issuer_tax_id,
        "totalCents": document.total_cents,
        "issuedOn": document.issued_on.isoformat() if document.issued_on else None,
        "category": document.category,
        "description": fields.get("description"),
        "installments": fields.get("installments") or [],
        "notes": fields.get("notes") or [],
        "uncertain": [
            {"field": name, "reason": reasons.get(name) or _UNSURE_DEFAULT} for name in (document.uncertain or [])
        ],
        "readFrom": _READ_FROM.get(content_type, "photo" if content_type.startswith("image/") else "file"),
        "fileName": document.file_name,
        "sizeBytes": document.size_bytes,
        "payables": payables_view(document, today=today),
        "createdAt": document.created_at.isoformat(),
        "updatedAt": document.updated_at.isoformat(),
        "confirmedAt": document.confirmed_at.isoformat() if document.confirmed_at else None,
    }


def month_out(documents: list[Document], year: int, month: int, *, now: datetime | None = None) -> dict[str, Any]:
    today = today_in_brazil(now)
    saved = [d for d in documents if d.status == "saved"]
    return {
        "month": f"{year:04d}-{month:02d}",
        "label": month_label(year, month, today=today),
        "currentMonth": f"{today.year:04d}-{today.month:02d}",
        "documents": [document_out(d, today=today) for d in documents],
        "savedCount": len(saved),
        "reviewCount": sum(1 for d in documents if d.status == "review"),
        "savedTotalCents": sum(d.total_cents or 0 for d in saved),
    }
