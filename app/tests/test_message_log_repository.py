import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.message_log import MessageLog
from app.repositories.message_log_repository import MessageLogRepository


def setup_db():
    engine = create_engine(
        "sqlite:///:memory:",
        future=True,
        connect_args={"check_same_thread": False},
    )
    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    return testing_session_local()


def test_duplicate_inbound_message_log_fails_with_integrity_error():
    db = setup_db()
    repository = MessageLogRepository(db)

    first_log = MessageLog(
        user_id=None,
        whatsapp_message_id="wamid-dup-db-1",
        direction="inbound",
        message_type="text",
        content="primeira mensagem",
        raw_payload={"id": "wamid-dup-db-1"},
    )
    repository.create(first_log, commit=True)

    duplicate_log = MessageLog(
        user_id=None,
        whatsapp_message_id="wamid-dup-db-1",
        direction="inbound",
        message_type="text",
        content="segunda mensagem",
        raw_payload={"id": "wamid-dup-db-1"},
    )

    with pytest.raises(IntegrityError):
        repository.create(duplicate_log, commit=True)
