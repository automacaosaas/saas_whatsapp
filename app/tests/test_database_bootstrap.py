from sqlalchemy import create_engine, inspect

from app.core.database import Base, init_db


def test_init_db_respects_auto_create_flag():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})

    created = init_db(target_engine=engine, auto_create_tables=False)

    assert created is False
    assert inspect(engine).get_table_names() == []


def test_init_db_creates_tables_when_enabled():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})

    try:
        created = init_db(target_engine=engine, auto_create_tables=True)

        table_names = set(inspect(engine).get_table_names())
        assert created is True
        assert {"users", "reminders", "message_logs"}.issubset(table_names)
    finally:
        Base.metadata.drop_all(bind=engine)
