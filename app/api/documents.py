"""Rotas das notas fiscais e comprovantes (F1.7): enviar, listar por mês, conferir, apagar, baixar o pacote do
contador e decidir as parcelas que viram contas a pagar.

A empresa vem sempre da sessão (get_current_account); nota de outra empresa responde 404. O envio é o corpo bruto do
arquivo (até DOCUMENT_MAX_BYTES), com o nome opcional em `X-File-Name` (codificado como URL); o tipo é conferido pelos
bytes. As mensagens de erro vêm em pt-BR no `detail`.
"""

from collections.abc import Iterator
from typing import IO
from urllib.parse import quote, unquote

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api import limits
from app.api.deps import get_current_account
from app.core.config import settings
from app.core.database import get_db
from app.models.account import Account
from app.services.business import spend
from app.services.fiscal import documents
from app.services.fiscal.schemas import DocumentPatch, PayablesDecisionIn

router = APIRouter(prefix="/api", tags=["documentos"])

UPLOADS = limits.DOCUMENTS  # chave do limite por hora (contra abuso; a franquia do mês fica no banco)
UPLOADS_PER_HOUR = 60
TOO_MANY_UPLOADS = "Você mandou muitas notas seguidas. Me dá uns minutos e manda o resto?"
_CHUNK = 64 * 1024


async def _file_body(request: Request, account: Account = Depends(get_current_account)) -> bytes:
    """O arquivo, lido com teto: passou do limite, 413 na hora, sem esperar o resto. Só depois de conferir o login."""
    limit = settings.document_max_bytes
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, documents.too_big_message())
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, documents.too_big_message())
        chunks.append(chunk)
    return b"".join(chunks)


def _fail(exc: documents.DocumentError) -> HTTPException:
    if isinstance(exc, documents.MonthPaused):  # a lua do mês encheu: o app mostra a pausa, não um erro
        return HTTPException(exc.status_code, exc.message, headers={spend.USAGE_STATE_HEADER: "paused"})
    return HTTPException(exc.status_code, exc.message)


def _out(document) -> dict:
    return documents.document_out(document, today=documents.today_in_brazil())


def _month(raw: str | None) -> tuple[int, int]:
    try:
        return documents.parse_month(raw)
    except documents.DocumentError as exc:
        raise _fail(exc) from exc


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def upload_document(
    response: Response,
    account: Account = Depends(get_current_account),
    data: bytes = Depends(_file_body),
    db: Session = Depends(get_db),
    x_file_name: str | None = Header(default=None, max_length=1024),
) -> dict:
    """201 com a nota lida (para o dono conferir); 200 quando ela já estava aqui (`duplicate`) ou quando o XML entrou
    no lugar da foto ou do PDF dela (`replaced`)."""
    limits.enforce(limits.account_key(UPLOADS, account.id), UPLOADS_PER_HOUR, 3600, TOO_MANY_UPLOADS)
    name = unquote(x_file_name) if x_file_name else None
    try:
        result = documents.upload(db, account, data, file_name=name)
    except documents.DocumentError as exc:
        raise _fail(exc) from exc
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return {**_out(result.document), "duplicate": not result.created and not result.replaced, "replaced": result.replaced}


@router.get("/documents")
def list_documents(
    month: str | None = Query(default=None),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """As notas do mês ("AAAA-MM"; sem ele, o mês de agora em São Paulo), as guardadas e as que esperam conferência."""
    year, number = _month(month)
    return documents.month_out(documents.list_month(db, account.workspace_id, year, number), year, number)


def _chunks(handle: IO[bytes]) -> Iterator[bytes]:
    try:
        while chunk := handle.read(_CHUNK):
            yield chunk
    finally:
        handle.close()


# Antes de /documents/{document_id}, senão "export" viraria um id.
@router.get("/documents/export")
def export_documents(
    month: str | None = Query(default=None),
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """O pacote do contador: ZIP com os arquivos das notas guardadas no mês, a planilha (CSV) e um LEIA-ME."""
    year, number = _month(month)
    try:
        package = documents.build_package(db, account, year, number)
    except documents.DocumentError as exc:
        raise _fail(exc) from exc
    return StreamingResponse(
        _chunks(package.file),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{package.filename}"', "Cache-Control": "no-store"},
    )


@router.get("/documents/{document_id}")
def get_document(document_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> dict:
    try:
        return _out(documents.get(db, account.workspace_id, document_id))
    except documents.DocumentError as exc:
        raise _fail(exc) from exc


def _disposition(kind: str, file_name: str | None) -> str:
    name = file_name or "nota"
    fallback = "".join(c for c in name if c.isascii() and c.isprintable() and c not in '"\\') or "nota"
    return f"{kind}; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"


@router.get("/documents/{document_id}/file")
def document_file(document_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> Response:
    """O arquivo original. Foto abre na página; PDF e XML sempre baixam (nunca rodam no endereço do app)."""
    try:
        document = documents.get(db, account.workspace_id, document_id)
        content = documents.read_file(document)
    except documents.DocumentError as exc:
        raise _fail(exc) from exc
    content_type = document.content_type or "application/octet-stream"
    inline = content_type.startswith("image/")
    return Response(
        content,
        media_type=content_type,
        headers={
            "Content-Disposition": _disposition("inline" if inline else "attachment", document.file_name),
            "Cache-Control": "private, no-store",
            "Content-Security-Policy": "default-src 'none'; sandbox",
        },
    )


@router.patch("/documents/{document_id}")
def patch_document(
    document_id: str,
    body: DocumentPatch,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """Corrigir campos, dizer que um campo marcado está certo (`checked`) e guardar para o contador (`confirm`)."""
    try:
        return _out(documents.update(db, account.workspace_id, document_id, body))
    except documents.DocumentError as exc:
        raise _fail(exc) from exc


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: str, account: Account = Depends(get_current_account), db: Session = Depends(get_db)) -> None:
    try:
        documents.delete(db, account.workspace_id, document_id)
    except documents.DocumentError as exc:
        raise _fail(exc) from exc


@router.post("/documents/{document_id}/payables")
def decide_payables(
    document_id: str,
    body: PayablesDecisionIn,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict:
    """"Quer que eu te lembre das parcelas?": `accept` marca uma conta a pagar por parcela a vencer; `dismiss` tira a
    proposta. Repetir a mesma decisão não muda nada."""
    try:
        document = documents.decide_payables(
            db, account.workspace_id, document_id, decision=body.decision, reason=body.reason
        )
    except documents.DocumentError as exc:
        raise _fail(exc) from exc
    return _out(document)
