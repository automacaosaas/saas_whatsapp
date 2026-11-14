"""Rotas das notas fiscais (F1.7): enviar (XML por código; foto e PDF pela IA falsa), conferir, guardar, apagar, o
pacote do contador e as parcelas que viram contas a pagar. Cada rota: 401 sem login, 404 de outra empresa, 422."""

import csv
import io
import zipfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import documents as documents_api
from app.core.config import settings
from app.models.account import Account
from app.models.agent_activity import AgentActivity
from app.models.ai_usage import AIUsage, UsageCounter
from app.models.document import Document
from app.models.mira_action import MiraAction
from app.models.mira_signal import MiraSignal
from app.models.owner_reminder import OwnerReminder
from app.services.business import quota, reminders
from app.services.fiscal import ai_reader, checks, documents, xml_reader
from app.tests.business_support import ai_response, connection_error, fake_ai
from app.tests.fiscal_support import (
    HEIC,
    JPEG,
    PNG,
    SAO_PAULO,
    SUPPLIER_NAME,
    ai_document,
    broken_key,
    due,
    issued,
    nfe_key,
    nfe_xml,
    nfse_xml,
    pdf_bytes,
    signup_with_plan,
    today,
    upload,
)

EMAIL = "luiz@example.com"


@pytest.fixture()
def files_root(tmp_path, monkeypatch):
    root = tmp_path / "files"
    monkeypatch.setattr(settings, "files_dir", str(root))
    return root


@pytest.fixture()
def pro(client: TestClient, files_root) -> TestClient:
    signup_with_plan(client, "pro")
    return client


@pytest.fixture()
def ai_on(client: TestClient, monkeypatch) -> None:
    # Depois do `client` (que desliga a IA): a chave é de mentira e o cliente da IA é falso em cada teste.
    monkeypatch.setattr(settings, "anthropic_api_key", "chave-de-teste")
    monkeypatch.setattr(settings, "ai_model_fast", "claude-haiku-5-5")
    monkeypatch.setattr(settings, "ai_model_reply", "claude-sonnet-5-5")


@pytest.fixture()
def no_ai_calls(monkeypatch):
    def refuse(_tier):
        raise AssertionError("a IA não devia ser chamada")

    monkeypatch.setattr("app.services.business.ai_router.make_client", refuse)


def workspace_id(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == email))


def used_documents(session_factory, email: str = EMAIL) -> int:
    with session_factory() as db:
        wid = workspace_id(session_factory, email)
        return db.scalar(
            select(func.coalesce(func.sum(UsageCounter.used), 0)).where(
                UsageCounter.workspace_id == wid, UsageCounter.metric == "documents"
            )
        )


def rows(session_factory, model, **where) -> list:
    with session_factory() as db:
        query = select(model)
        for name, value in where.items():
            query = query.where(getattr(model, name) == value)
        return list(db.scalars(query))


def history(session_factory) -> list[str]:
    return [row.summary for row in rows(session_factory, AgentActivity)]


def month_of(day) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def stored_files(files_root) -> list[str]:
    return sorted(str(p.relative_to(files_root)).replace("\\", "/") for p in files_root.rglob("*") if p.is_file())


# ---------- login, plano e arquivo ----------


def test_every_route_needs_login(client: TestClient) -> None:
    calls = [
        ("POST", "/api/documents"),
        ("GET", "/api/documents"),
        ("GET", "/api/documents/export"),
        ("GET", "/api/documents/x"),
        ("GET", "/api/documents/x/file"),
        ("PATCH", "/api/documents/x"),
        ("DELETE", "/api/documents/x"),
        ("POST", "/api/documents/x/payables"),
    ]
    for method, path in calls:
        response = client.request(method, path, json={} if method in ("PATCH",) else None)
        assert response.status_code == 401, (method, path)


def test_free_plan_does_not_include_notes(client: TestClient, files_root, session_factory) -> None:
    signup_with_plan(client, "free")
    response = upload(client, nfe_xml())
    assert response.status_code == 402
    assert response.json()["detail"] == "Ler notas fiscais faz parte do plano Pro."
    assert rows(session_factory, Document) == [] and stored_files(files_root) == []


def test_xml_is_read_by_code_without_ai(pro: TestClient, files_root, session_factory, no_ai_calls) -> None:
    response = upload(pro, nfe_xml(), name="NF 123 · Distribuidora.xml", content_type="text/xml")

    assert response.status_code == 201, response.text
    doc = response.json()
    assert doc["kind"] == "nfe" and doc["kindLabel"] == "NF-e"
    assert doc["status"] == "review"  # o dono ainda confere e guarda
    assert doc["uncertain"] == []
    assert (doc["issuerName"], doc["issuerTaxId"]) == (SUPPLIER_NAME, "11222333000181")
    assert (doc["number"], doc["series"], doc["accessKey"]) == ("123", "1", nfe_key())
    assert doc["totalCents"] == 125_000 and doc["issuedOn"] == issued().isoformat()
    assert doc["category"] == "compras"
    assert doc["readFrom"] == "xml" and doc["fileName"] == "NF 123 · Distribuidora.xml"
    assert doc["installments"] == [
        {"number": "001", "dueOn": due(30).isoformat(), "amountCents": 62_500},
        {"number": "002", "dueOn": due(60).isoformat(), "amountCents": 62_500},
    ]
    assert doc["payables"]["status"] == "proposed" and len(doc["payables"]["items"]) == 2
    assert doc["duplicate"] is False and doc["replaced"] is False
    wid = workspace_id(session_factory)
    assert stored_files(files_root) == [f"{wid}/documents/{doc['id']}.xml"]
    assert (files_root / f"{wid}/documents/{doc['id']}.xml").read_bytes() == nfe_xml()
    assert "Li uma nota fiscal (XML)." in history(session_factory)
    # Modo demonstração: nada é descontado da franquia (como no resto do app).
    assert used_documents(session_factory) == 0


def test_xml_counts_in_the_monthly_quota_with_ai_on(pro: TestClient, session_factory, ai_on, no_ai_calls) -> None:
    assert upload(pro, nfe_xml()).status_code == 201
    assert used_documents(session_factory) == 1
    again = upload(pro, nfe_xml())  # o mesmo arquivo: devolve a mesma nota, sem gastar
    assert again.status_code == 200 and again.json()["duplicate"] is True
    assert used_documents(session_factory) == 1
    without_declaration = nfe_xml().replace(b'<?xml version="1.0" encoding="UTF-8"?>', b"")
    same_note = upload(pro, without_declaration)  # outro arquivo, mesma chave: a mesma nota, de graça
    assert same_note.status_code == 200 and same_note.json()["duplicate"] is True
    assert used_documents(session_factory) == 1
    assert len(rows(session_factory, Document)) == 1


def test_quota_full_answers_429(pro: TestClient, session_factory, ai_on, no_ai_calls, monkeypatch) -> None:
    monkeypatch.setitem(quota.PLAN_LIMITS["pro"], "documents", 1)
    assert upload(pro, nfe_xml()).status_code == 201
    response = upload(pro, nfe_xml(number=124))
    assert response.status_code == 429
    assert response.json()["detail"].startswith("Chegamos ao limite de uso justo deste mês.")  # trilho, não a lua
    assert "X-Usage-State" not in response.headers
    assert len(rows(session_factory, Document)) == 1


@pytest.mark.parametrize(
    ("data", "status", "message"),
    [
        (b"", 422, documents.EMPTY),
        (b"GIF89a" + b"\x00" * 20, 415, documents.UNSUPPORTED),
        (HEIC, 415, documents.HEIC),
        (pdf_bytes(1, encrypted=True), 422, documents.PDF_LOCKED),
        (pdf_bytes(12), 413, "Esse PDF tem 12 páginas, e eu leio notas de até 10. Mande só as páginas da nota?"),
    ],
    ids=["vazio", "gif", "heic", "pdf-com-senha", "pdf-longo"],
)
def test_files_refused_before_reading(pro: TestClient, files_root, session_factory, data, status, message, ai_on, no_ai_calls) -> None:
    response = upload(pro, data)
    assert response.status_code == status
    assert response.json()["detail"] == message
    assert stored_files(files_root) == [] and used_documents(session_factory) == 0


def test_big_file_413_by_header_and_by_stream(pro: TestClient, files_root, monkeypatch) -> None:
    monkeypatch.setattr(settings, "document_max_bytes", 2_000_000)
    big = b"<" + b"x" * 2_000_001
    response = upload(pro, big)
    assert response.status_code == 413
    assert response.json()["detail"] == "Esse arquivo passa de 2 MB. Mande uma foto menor, o PDF ou o XML da nota?"

    def chunks():  # sem Content-Length: o corpo é cortado enquanto chega
        for _ in range(40):
            yield b"x" * 100_000

    streamed = pro.post("/api/documents", content=chunks(), headers={"Content-Type": "application/xml"})
    assert streamed.status_code == 413
    assert stored_files(files_root) == []


def test_image_too_big_for_the_ai(pro: TestClient, ai_on, no_ai_calls) -> None:
    response = upload(pro, PNG + b"\x00" * documents.IMAGE_MAX_BYTES)
    assert response.status_code == 413 and response.json()["detail"] == documents.IMAGE_TOO_BIG


@pytest.mark.parametrize(
    "data",
    [
        b'<?xml version="1.0"?><!DOCTYPE n [<!ENTITY e SYSTEM "file:///etc/passwd">]><nfeProc>&e;</nfeProc>',
        b'<?xml version="1.0"?><!DOCTYPE n [<!ENTITY a "aa"><!ENTITY b "&a;&a;&a;">]><nfeProc>&b;</nfeProc>',
    ],
    ids=["entidade-externa", "billion-laughs"],
)
def test_malicious_xml_is_refused_and_not_charged(pro: TestClient, files_root, session_factory, data, ai_on, no_ai_calls) -> None:
    response = upload(pro, data)
    assert response.status_code == 422
    assert response.json()["detail"] == xml_reader.UNSAFE
    assert rows(session_factory, Document) == [] and stored_files(files_root) == []
    assert used_documents(session_factory) == 0  # recusado de graça: a franquia volta


def test_xml_that_is_not_a_note(pro: TestClient, session_factory) -> None:
    response = upload(pro, b"<planilha/>")
    assert response.status_code == 422 and response.json()["detail"] == xml_reader.UNKNOWN
    assert rows(session_factory, Document) == []


# ---------- foto e PDF ----------


def test_photo_without_ai_says_the_xml_works(pro: TestClient, files_root, session_factory, no_ai_calls) -> None:
    for data in (PNG, JPEG, pdf_bytes()):
        response = upload(pro, data)
        assert response.status_code == 503
        assert response.json()["detail"] == "Para ler foto ou PDF eu preciso da IA ligada; o XML eu leio na hora."
    assert rows(session_factory, Document) == [] and stored_files(files_root) == []


def test_photo_is_read_by_the_ai_and_billed(pro: TestClient, files_root, session_factory, ai_on, monkeypatch) -> None:
    messages = fake_ai(monkeypatch, ai_response(ai_document()))

    response = upload(pro, PNG, name="nota.png", content_type="image/png")

    assert response.status_code == 201, response.text
    doc = response.json()
    assert doc["readFrom"] == "photo" and doc["uncertain"] == []
    assert doc["accessKey"] == nfe_key() and doc["totalCents"] == 125_000
    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5"]
    assert used_documents(session_factory) == 1
    usage = rows(session_factory, AIUsage)
    assert [(u.task, u.model_requested, u.workspace_id) for u in usage] == [
        ("doc_extract", "claude-haiku-5-5", workspace_id(session_factory))
    ]
    assert usage[0].prompt_version == ai_reader.PROMPT.ref
    assert "Li uma nota fiscal (foto)." in history(session_factory)
    signal = rows(session_factory, MiraSignal, kind="document_read")[0]
    assert (signal.value, signal.reason) == ("ai_fast", "nfe")


def test_failed_check_goes_to_sonnet_and_stays_marked(pro: TestClient, session_factory, ai_on, monkeypatch) -> None:
    wrong = ai_document(total="1300.00")  # o total não bate com os valores da nota
    messages = fake_ai(monkeypatch, ai_response(wrong), ai_response(wrong))

    doc = upload(pro, JPEG).json()

    assert [call["model"] for call in messages.calls] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert doc["uncertain"] == [{"field": "totalCents", "reason": checks.TOTAL_MISMATCH}]
    assert doc["status"] == "review"
    assert [u.model_requested for u in rows(session_factory, AIUsage)] == ["claude-haiku-5-5", "claude-sonnet-5-5"]


def test_ai_down_refunds_and_stores_nothing(pro: TestClient, files_root, session_factory, ai_on, monkeypatch) -> None:
    fake_ai(monkeypatch, connection_error())
    response = upload(pro, PNG)
    assert response.status_code == 502
    assert response.json()["detail"] == "Não consegui me conectar agora. Tenta de novo daqui a pouco."
    assert used_documents(session_factory) == 0
    assert rows(session_factory, Document) == [] and stored_files(files_root) == []


def test_not_a_note_keeps_the_read_counted(pro: TestClient, files_root, session_factory, ai_on, monkeypatch) -> None:
    fake_ai(monkeypatch, ai_response(ai_document(is_fiscal_document=False, access_key=None, installments=[])))
    response = upload(pro, PNG)
    assert response.status_code == 422 and response.json()["detail"] == documents.NOT_A_DOCUMENT_PHOTO
    assert used_documents(session_factory) == 1  # a IA leu (e custou)
    assert stored_files(files_root) == []


def test_xml_replaces_the_photo_copy_of_the_same_note(pro: TestClient, files_root, session_factory, ai_on, monkeypatch) -> None:
    fake_ai(monkeypatch, ai_response(ai_document(category="equipamentos")))
    photo = upload(pro, PNG).json()

    response = upload(pro, nfe_xml())

    assert response.status_code == 200
    doc = response.json()
    assert doc["replaced"] is True and doc["duplicate"] is False
    assert doc["id"] == photo["id"] and doc["readFrom"] == "xml"
    assert doc["category"] == "equipamentos"  # o que já estava decidido fica
    wid = workspace_id(session_factory)
    assert stored_files(files_root) == [f"{wid}/documents/{photo['id']}.xml"]  # a cópia em foto saiu
    assert used_documents(session_factory) == 1  # o XML da mesma nota não gasta de novo
    assert "Troquei a cópia de uma nota pelo XML dela." in history(session_factory)


# ---------- conferir e guardar ----------


def test_nothing_uncertain_is_saved_without_the_owners_ok(pro: TestClient, session_factory) -> None:
    doc = upload(pro, nfe_xml(key=broken_key(nfe_key()))).json()
    assert doc["uncertain"] == [{"field": "accessKey", "reason": checks.BAD_KEY}]

    blocked = pro.patch(f"/api/documents/{doc['id']}", json={"confirm": True})
    assert blocked.status_code == 409 and blocked.json()["detail"] == documents.CONFIRM_FIRST
    assert rows(session_factory, Document)[0].status == "review"

    checked = pro.patch(f"/api/documents/{doc['id']}", json={"checked": ["accessKey"]}).json()
    assert checked["uncertain"] == [] and checked["status"] == "review"

    saved = pro.patch(f"/api/documents/{doc['id']}", json={"confirm": True}).json()
    assert saved["status"] == "saved" and saved["confirmedAt"]
    assert "Nota guardada para o contador" in history(session_factory)
    signals = {(s.kind, s.value) for s in rows(session_factory, MiraSignal)}
    assert ("document_field_checked", "accessKey") in signals and ("document_saved", "xml") in signals


def test_checking_and_saving_in_one_request(pro: TestClient) -> None:
    doc = upload(pro, nfe_xml(tp_amb="2")).json()
    assert doc["uncertain"] == [{"field": "status", "reason": xml_reader.TEST_NOTE}]
    saved = pro.patch(f"/api/documents/{doc['id']}", json={"checked": ["status"], "confirm": True}).json()
    assert saved["status"] == "saved"


def test_corrections_are_checked_by_code(pro: TestClient, session_factory) -> None:
    bad = "11222333000182"
    doc = upload(pro, nfe_xml(cnpj=bad, key=nfe_key(cnpj=bad))).json()
    assert doc["uncertain"] == [{"field": "issuerTaxId", "reason": checks.BAD_CNPJ}]
    url = f"/api/documents/{doc['id']}"

    wrong = pro.patch(url, json={"issuerTaxId": "11.222.333/0001-83"})
    assert wrong.status_code == 422 and wrong.json()["detail"] == documents.BAD_CNPJ_INPUT
    assert pro.patch(url, json={"issuerTaxId": "529.982.247-24"}).json()["detail"] == documents.BAD_CPF_INPUT
    assert pro.patch(url, json={"accessKey": "123"}).json()["detail"] == documents.KEY_LENGTH_INPUT
    assert pro.patch(url, json={"accessKey": broken_key(nfe_key())}).json()["detail"] == documents.BAD_KEY_INPUT
    later = (today() + timedelta(days=5)).isoformat()
    assert pro.patch(url, json={"issuedOn": later}).json()["detail"] == documents.FUTURE_DATE_INPUT
    assert pro.patch(url, json={"category": "inventada"}).status_code == 422
    assert pro.patch(url, json={"totalCents": -1}).status_code == 422
    assert pro.patch(url, json={"campo": 1}).status_code == 422

    fixed = pro.patch(url, json={"issuerTaxId": "12.ABC.345/01DE-35", "category": "equipamentos"}).json()
    assert fixed["issuerTaxId"] == "12ABC34501DE35" and fixed["category"] == "equipamentos"
    assert fixed["uncertain"] == []
    signal = rows(session_factory, MiraSignal, kind="document_field_corrected")[0]
    assert (signal.value, signal.reason) == ("issuerTaxId", "xml")
    assert pro.patch(url, json={"confirm": True}).json()["status"] == "saved"
    corrected_later = pro.patch(url, json={"totalCents": 125_100}).json()
    assert corrected_later["status"] == "saved" and corrected_later["totalCents"] == 125_100
    assert "Nota corrigida" in history(session_factory)


def test_key_that_belongs_to_another_note_is_a_conflict(pro: TestClient) -> None:
    first = upload(pro, nfe_xml()).json()
    second = upload(pro, nfe_xml(number=124)).json()
    response = pro.patch(f"/api/documents/{second['id']}", json={"accessKey": first["accessKey"]})
    assert response.status_code == 409 and response.json()["detail"] == documents.KEY_TAKEN


def test_nfse_with_alphanumeric_cnpj_goes_through(pro: TestClient) -> None:
    doc = upload(pro, nfse_xml()).json()
    assert (doc["kind"], doc["kindLabel"], doc["category"]) == ("nfse", "NFS-e", "servicos")
    assert doc["uncertain"] == [] and doc["payables"]["status"] == "none"


# ---------- outra empresa ----------


def test_other_company_never_sees_the_note(client: TestClient, files_root, session_factory) -> None:
    signup_with_plan(client, "pro", email="outra@example.com", company="Outra")
    other = upload(client, nfe_xml()).json()
    assert client.patch(f"/api/documents/{other['id']}", json={"confirm": True}).status_code == 200
    client.post("/api/auth/logout")
    signup_with_plan(client, "pro")

    for method, path, body in [
        ("GET", f"/api/documents/{other['id']}", None),
        ("GET", f"/api/documents/{other['id']}/file", None),
        ("PATCH", f"/api/documents/{other['id']}", {"category": "outros"}),
        ("POST", f"/api/documents/{other['id']}/payables", {"decision": "accept"}),
        ("DELETE", f"/api/documents/{other['id']}", None),
    ]:
        response = client.request(method, path, json=body)
        assert response.status_code == 404, (method, path)
        assert response.json()["detail"] == documents.NOT_FOUND
    month = month_of(issued())
    assert client.get(f"/api/documents?month={month}").json()["documents"] == []
    assert client.get(f"/api/documents/export?month={month}").status_code == 404
    # A mesma nota também pode ser guardada por esta empresa: a chave só é única dentro de cada uma.
    mine = upload(client, nfe_xml())
    assert mine.status_code == 201 and mine.json()["id"] != other["id"]
    assert len(rows(session_factory, Document)) == 2


# ---------- listar por mês ----------


def test_month_listing(pro: TestClient) -> None:
    this_month = upload(pro, nfe_xml()).json()
    older_day = issued() - timedelta(days=70)
    older = upload(pro, nfe_xml(number=7, when=older_day, installments=())).json()
    pro.patch(f"/api/documents/{this_month['id']}", json={"confirm": True})

    listing = pro.get(f"/api/documents?month={month_of(issued())}").json()
    assert [d["id"] for d in listing["documents"]] == [this_month["id"]]
    assert listing["savedCount"] == 1 and listing["reviewCount"] == 0
    assert listing["savedTotalCents"] == 125_000
    assert listing["month"] == month_of(issued())
    assert listing["currentMonth"] == month_of(today())
    older_listing = pro.get(f"/api/documents?month={month_of(older_day)}").json()
    assert [d["id"] for d in older_listing["documents"]] == [older["id"]]
    assert older_listing["reviewCount"] == 1 and older_listing["savedCount"] == 0
    assert pro.get("/api/documents").json()["month"] == month_of(today())
    for bad in ("2026-13", "26-11", "novembro", "2026-1"):
        response = pro.get(f"/api/documents?month={bad}")
        assert response.status_code == 422, bad
        assert response.json()["detail"] == documents.BAD_MONTH


def test_month_label() -> None:
    assert documents.month_label(2026, 11, today=date(2026, 6, 1)) == "novembro"
    assert documents.month_label(2025, 3, today=date(2026, 6, 1)) == "março de 2025"
    assert documents.month_label(2026, 11, today=date(2026, 6, 1), with_year=True) == "novembro de 2026"


# ---------- pacote do contador ----------


def read_zip(response) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(response.content))


def test_accountant_package(pro: TestClient, session_factory) -> None:
    hostile = "=HYPERLINK(\"http://exemplo.com\")"
    first = upload(pro, nfe_xml(), name="fornecedor.xml").json()
    second = upload(pro, nfe_xml(number=124, name=hostile, installments=())).json()
    waiting = upload(pro, nfe_xml(number=125)).json()  # fica para conferir: não vai para o contador
    for doc in (first, second):
        assert pro.patch(f"/api/documents/{doc['id']}", json={"confirm": True}).status_code == 200

    response = pro.get(f"/api/documents/export?month={month_of(issued())}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    expected_name = f"luvela-notas-{month_of(issued())}.zip"
    assert response.headers["content-disposition"] == f'attachment; filename="{expected_name}"'
    assert response.headers["cache-control"] == "no-store"
    archive = read_zip(response)
    names = archive.namelist()
    csv_name = f"notas-{month_of(issued())}.csv"
    assert csv_name in names and "LEIA-ME.txt" in names
    notes = sorted(n for n in names if n.startswith("notas/"))
    assert len(notes) == 2 and all(n.endswith(".xml") for n in notes)
    assert any(f"{issued().isoformat()} Distribuidora Boa Ltda NF-e 123.xml" in n for n in notes)
    assert archive.read(next(n for n in notes if "NF-e 123" in n)) == nfe_xml()
    raw = archive.read(csv_name)
    assert raw.startswith("﻿".encode())  # o Excel em português lê os acentos
    table = list(csv.reader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"))
    assert table[0][:7] == ["Data de emissão", "Tipo", "Número", "Série", "Emitente", "CNPJ/CPF do emitente", "Valor (R$)"]
    assert len(table) == 3  # cabeçalho e as 2 guardadas
    by_number = {row[2]: row for row in table[1:]}
    assert by_number["123"][0] == issued().strftime("%d/%m/%Y")
    assert by_number["123"][5] == "11.222.333/0001-81" and by_number["123"][6] == "1250,00"
    assert by_number["123"][7] == "Compras (mercadorias e insumos)"
    assert by_number["123"][9].replace(" ", "") == nfe_key()
    assert by_number["123"][10].startswith("001 ")
    assert by_number["124"][4] == "'" + hostile  # a planilha não roda fórmula vinda da nota
    readme = archive.read("LEIA-ME.txt").decode("utf-8")
    assert "Clínica Sorriso" in readme
    assert "2 notas conferidas e guardadas pelo dono no app da Luvela.\r\n" in readme
    assert "125" not in by_number and waiting["status"] == "review"
    assert any(line.startswith("Pacote do contador baixado:") for line in history(session_factory))


def test_the_package_readme_of_a_single_note_reads_in_the_singular(pro: TestClient) -> None:
    saved = upload(pro, nfe_xml()).json()
    assert pro.patch(f"/api/documents/{saved['id']}", json={"confirm": True}).status_code == 200
    response = pro.get(f"/api/documents/export?month={month_of(issued())}")
    assert response.status_code == 200
    readme = read_zip(response).read("LEIA-ME.txt").decode("utf-8")
    assert "1 nota conferida e guardada pelo dono no app da Luvela.\r\n" in readme
    assert "guardadas" not in readme and "Mira" not in readme


def test_package_needs_a_saved_note(pro: TestClient) -> None:
    upload(pro, nfe_xml())
    response = pro.get(f"/api/documents/export?month={month_of(issued())}")
    assert response.status_code == 404
    label = documents.month_label(issued().year, issued().month, today=today())
    assert response.json()["detail"] == documents.NOTHING_TO_EXPORT.format(label=label)
    assert pro.get("/api/documents/export?month=2026-99").status_code == 422


# ---------- arquivo original ----------


def test_original_file_never_runs_on_the_app_address(pro: TestClient, ai_on, monkeypatch) -> None:
    xml = upload(pro, nfe_xml(), name="nota fiscal ção.xml").json()
    response = pro.get(f"/api/documents/{xml['id']}/file")
    assert response.status_code == 200 and response.content == nfe_xml()
    assert response.headers["content-disposition"].startswith('attachment; filename="nota fiscal o.xml"')
    assert "filename*=UTF-8''nota%20fiscal%20%C3%A7%C3%A3o.xml" in response.headers["content-disposition"]
    assert response.headers["content-security-policy"] == "default-src 'none'; sandbox"
    assert response.headers["x-content-type-options"] == "nosniff"

    fake_ai(monkeypatch, ai_response(ai_document(access_key=None, kind="receipt", installments=[])))
    photo = upload(pro, PNG).json()
    image = pro.get(f"/api/documents/{photo['id']}/file")
    assert image.headers["content-type"] == "image/png"
    assert image.headers["content-disposition"].startswith("inline;")


# ---------- apagar ----------


def test_delete_removes_the_note_and_the_file(pro: TestClient, files_root, session_factory) -> None:
    doc = upload(pro, nfe_xml()).json()
    assert pro.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert rows(session_factory, Document) == [] and stored_files(files_root) == []
    assert "Nota apagada" in history(session_factory)
    assert pro.get(f"/api/documents/{doc['id']}").status_code == 404
    assert pro.delete(f"/api/documents/{doc['id']}").status_code == 404


def test_deleting_the_account_removes_the_files(pro: TestClient, files_root) -> None:
    upload(pro, nfe_xml())
    assert stored_files(files_root)
    assert pro.request("DELETE", "/api/account", json={"password": "senha-segura"}).status_code == 204
    assert stored_files(files_root) == []


# ---------- parcelas que viram contas a pagar ----------


def saved_note(client: TestClient, **xml) -> dict:
    doc = upload(client, nfe_xml(**xml)).json()
    return client.patch(f"/api/documents/{doc['id']}", json={"confirm": True}).json()


def test_installments_become_payables_once(pro: TestClient, session_factory) -> None:
    doc = saved_note(pro)
    assert doc["payables"] == {
        "status": "proposed",
        "items": [
            {"position": 1, "of": 2, "dueOn": due(30).isoformat(), "amountCents": 62_500},
            {"position": 2, "of": 2, "dueOn": due(60).isoformat(), "amountCents": 62_500},
        ],
        "reminderIds": [],
    }
    url = f"/api/documents/{doc['id']}/payables"

    accepted = pro.post(url, json={"decision": "accept"}).json()

    assert accepted["payables"]["status"] == "created" and len(accepted["payables"]["reminderIds"]) == 2
    payables = sorted(rows(session_factory, OwnerReminder), key=lambda r: r.due_at)
    assert [(p.kind, p.amount_cents, p.payee, p.status) for p in payables] == [
        ("payable", 62_500, SUPPLIER_NAME, "open"),
        ("payable", 62_500, SUPPLIER_NAME, "open"),
    ]
    assert payables[0].title == f"Pagar {SUPPLIER_NAME} · parcela 1 de 2"
    local = reminders.to_local(payables[0].due_at)
    assert (local.date(), local.hour, local.minute) == (due(30), 9, 0)
    # Cada parcela é uma ação aprovada pelo dono, criada pelo executor das ações (recibo e "Desfazer" dele).
    actions = rows(session_factory, MiraAction)
    assert {(a.type, a.level, a.status) for a in actions} == {("create_payable", "N2", "executed")}
    assert {a.origin for a in actions} == {"document"}  # nasceram da nota, não da conversa (migração 0025)
    assert all(a.decided_at is not None and a.thread_id is None for a in actions)
    assert sorted(a.payload["installment"] for a in actions) == [1, 2]
    assert all(a.receipt.startswith("Conta a pagar marcada") for a in actions)
    assert {a.result["reminderId"] for a in actions} == {p.id for p in payables}
    assert {p.source_action_id for p in payables} == {a.id for a in actions}
    lines = history(session_factory)
    assert lines.count("Conta a pagar criada") == 2 and lines.count("Proposta aprovada") == 2
    assert len(rows(session_factory, MiraSignal, kind="action_accepted")) == 2

    again = pro.post(url, json={"decision": "accept"})  # aprovar de novo não duplica
    assert again.status_code == 200 and again.json()["payables"]["reminderIds"] == accepted["payables"]["reminderIds"]
    assert len(rows(session_factory, OwnerReminder)) == 2 and len(rows(session_factory, MiraAction)) == 2
    assert pro.post(url, json={"decision": "dismiss"}).status_code == 409


def test_accepting_twice_in_the_service_never_duplicates(pro: TestClient, session_factory) -> None:
    doc = saved_note(pro)
    wid = workspace_id(session_factory)
    with session_factory() as db:
        documents.decide_payables(db, wid, doc["id"], decision="accept")
    with session_factory() as db:
        # Uma segunda aprovação que não viu a primeira (como dois toques ao mesmo tempo): mesmas ações, mesmos lembretes.
        row = db.get(Document, doc["id"])
        row.fields = {**row.fields, "payables": None}
        db.commit()
        documents.decide_payables(db, wid, doc["id"], decision="accept")
    assert len(rows(session_factory, OwnerReminder)) == 2 and len(rows(session_factory, MiraAction)) == 2


def test_dismiss_payables(pro: TestClient, session_factory) -> None:
    doc = saved_note(pro)
    url = f"/api/documents/{doc['id']}/payables"
    dismissed = pro.post(url, json={"decision": "dismiss", "reason": "already_doing"}).json()
    assert dismissed["payables"]["status"] == "dismissed" and dismissed["payables"]["items"] == []
    assert pro.post(url, json={"decision": "dismiss"}).status_code == 200  # repetir não muda nada
    assert pro.post(url, json={"decision": "accept"}).status_code == 409
    assert rows(session_factory, OwnerReminder) == []
    signal = rows(session_factory, MiraSignal, kind="action_dismissed")[0]
    assert (signal.reason, signal.value) == ("already_doing", "create_payable")
    assert pro.post(url, json={"decision": "talvez"}).status_code == 422


def test_payables_wait_for_the_saved_note_and_skip_the_past(pro: TestClient, session_factory) -> None:
    doc = upload(pro, nfe_xml()).json()
    blocked = pro.post(f"/api/documents/{doc['id']}/payables", json={"decision": "accept"})
    assert blocked.status_code == 409 and blocked.json()["detail"] == documents.SAVE_FIRST

    late = saved_note(pro, number=200, installments=(("001", issued(), 62_500), ("002", due(30), 62_500)))
    assert [i["position"] for i in late["payables"]["items"]] == [2]  # a que já venceu fica de fora
    pro.post(f"/api/documents/{late['id']}/payables", json={"decision": "accept"})
    assert [r.title for r in rows(session_factory, OwnerReminder)] == [f"Pagar {SUPPLIER_NAME} · parcela 2 de 2"]

    no_installments = saved_note(pro, number=201, installments=())
    assert no_installments["payables"]["status"] == "none"
    response = pro.post(f"/api/documents/{no_installments['id']}/payables", json={"decision": "accept"})
    assert response.status_code == 409 and response.json()["detail"] == documents.NO_INSTALLMENTS


def test_upload_rate_limit(pro: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(documents_api, "UPLOADS_PER_HOUR", 1)
    assert upload(pro, nfe_xml()).status_code == 201
    response = upload(pro, nfe_xml(number=124))
    assert response.status_code == 429 and response.json()["detail"] == documents_api.TOO_MANY_UPLOADS


def test_today_in_brazil_uses_sao_paulo() -> None:
    assert documents.today_in_brazil().isoformat() == today().isoformat()
    assert SAO_PAULO.key == "America/Sao_Paulo"
