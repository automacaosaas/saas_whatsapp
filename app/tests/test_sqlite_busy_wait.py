"""O SQLite com dois processos no mesmo arquivo (o app de sempre e a porta só do webhook): quem escreve espera a vez
(até 30 segundos) em vez de falhar com "database is locked" depois de 5, e cada evento do WhatsApp é processado por
um processo só, porque o UPDATE pending → processing é a trava."""

import threading

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from app.core.database import Base, build_engine, get_connect_args
from app.models.whatsapp_account import WhatsAppEvent
from app.services.whatsapp import gate
from app.tests.whatsapp_support import DispatchSpy, bind_number, make_company, no_network, text_payload  # noqa: F401
from app.utils.datetime_utils import now_utc

pytestmark = pytest.mark.usefixtures("no_network")

NUMBER = "1000000000000001"
CUSTOMER = "5511987654321"


def test_sqlite_connections_wait_30_seconds_for_the_lock(tmp_path) -> None:
    assert get_connect_args("sqlite:///x.db") == {"check_same_thread": False, "timeout": 30}
    assert get_connect_args("postgresql+psycopg://u@h/db") == {}
    engine = build_engine(f"sqlite:///{tmp_path / 'espera.db'}")
    try:
        with engine.connect() as connection:
            assert connection.execute(text("PRAGMA busy_timeout")).scalar() == 30_000
            assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1  # o que já valia continua
    finally:
        engine.dispose()


def test_two_processes_on_one_file_dispatch_each_event_once(tmp_path, monkeypatch) -> None:
    """Dois motores no mesmo arquivo fazem o papel dos dois processos; os dois correm atrás dos mesmos eventos."""
    url = f"sqlite:///{tmp_path / 'dois.db'}"
    first, second = build_engine(url), build_engine(url)
    try:
        Base.metadata.create_all(bind=first)
        factory = sessionmaker(bind=first, autoflush=False, future=True)
        with factory() as db:
            owner = make_company(db, name="Pizzaria Aurora")
            bind_number(db, owner.workspace_id, NUMBER)
            ids = []
            for n in range(6):
                payload = text_payload(NUMBER, wamid=f"wamid.two.{n}", wa_id=CUSTOMER, text="oi")
                ids += gate.store_payload(db, payload, now=now_utc()).stored_ids
            db.commit()
        spy = DispatchSpy(monkeypatch)
        barrier = threading.Barrier(2)
        errors: list[BaseException] = []

        def worker(engine) -> None:
            try:
                barrier.wait()
                gate.process_events(engine, ids)
            except BaseException as exc:  # noqa: BLE001 - o teste mostra qualquer falha da thread
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(engine,)) for engine in (first, second)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=120)
        assert errors == []
        assert sorted(m["message"]["id"] for m in spy.messages) == sorted(f"wamid.two.{n}" for n in range(6))
        with factory() as db:
            rows = db.execute(select(WhatsAppEvent.state, WhatsAppEvent.attempts)).all()
        assert sorted(rows) == [("done", 1)] * 6
    finally:
        first.dispose()
        second.dispose()
