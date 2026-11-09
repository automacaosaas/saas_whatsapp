"""Ajudantes dos testes de segurança (F1.8): registros de acesso, cookies, um cliente HTTPS e hashes antigos."""

import base64
import hashlib

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.access_log import AccessLog
from app.models.account import Account

PASSWORD = "senha-segura"  # a de business_support.signup
SIGNUP = {"name": "Luiz", "email": "luiz@example.com", "password": PASSWORD, "company": "Clínica Sorriso"}
SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin", "Origin": "http://testserver"}
CROSS_SITE = {"Sec-Fetch-Site": "cross-site", "Origin": "https://golpe.example"}


def https_client(client: TestClient) -> TestClient:
    """O mesmo app em https://testserver: cookies Secure (como o __Host- de produção) vão e voltam."""
    return TestClient(client.app, base_url="https://testserver")


def set_cookies(response) -> list[str]:
    return response.headers.get_list("set-cookie")


def access_rows(session_factory: sessionmaker) -> list[tuple[int | None, str, str | None]]:
    with session_factory() as db:
        rows = db.scalars(select(AccessLog).order_by(AccessLog.id))
        return [(row.account_id, row.event, row.ip) for row in rows]


def access_events(session_factory: sessionmaker) -> list[str]:
    return [event for _, event, _ in access_rows(session_factory)]


def account_id(session_factory: sessionmaker, email: str = "luiz@example.com") -> int:
    with session_factory() as db:
        return db.scalar(select(Account.id).where(Account.email == email))


def legacy_hash(password: str) -> str:
    """Um hash como os de antes da F1.8 (scrypt com N=2^14), no mesmo formato."""
    salt = b"sal-de-16-bytes!"
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=64)
    salt_b64, digest_b64 = (base64.b64encode(part).decode("ascii") for part in (salt, digest))
    return f"scrypt${2**14}$8$1${salt_b64}${digest_b64}"
