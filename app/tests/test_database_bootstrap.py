import importlib.util
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.core.database import Base, init_db


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_migration_module(filename: str):
    migration_path = PROJECT_ROOT / "alembic/versions" / filename
    spec = importlib.util.spec_from_file_location(filename.removesuffix(".py"), migration_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def test_alembic_config_preserves_percent_encoded_database_url():
    database_url = (
        "postgresql+psycopg://user:pass@localhost/test?"
        "options=-csearch_path%3Dschema%20name%2Fsegment%25value"
    )
    config = Config()

    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

    assert config.get_main_option("sqlalchemy.url") == database_url
    assert "%%" not in config.get_main_option("sqlalchemy.url")
    env_source = (PROJECT_ROOT / "alembic/env.py").read_text(encoding="utf-8")
    assert 'database_url.replace("%", "%%")' in env_source


def test_alembic_postgresql_version_table_supports_existing_revision_ids():
    revision_ids = []
    for migration_path in (PROJECT_ROOT / "alembic/versions").glob("*.py"):
        for line in migration_path.read_text(encoding="utf-8").splitlines():
            if line.startswith('revision = "'):
                revision_ids.append(line.removeprefix('revision = "').removesuffix('"'))
                break

    assert max(map(len, revision_ids)) > 32
    env_source = (PROJECT_ROOT / "alembic/env.py").read_text(encoding="utf-8")
    assert "version_num VARCHAR(255)" in env_source
    assert "ALTER COLUMN version_num TYPE VARCHAR(255)" in env_source


def test_pending_reminder_backfill_uses_portable_dialect_expressions():
    migration = _load_migration_module("0004_pending_reminders_multiturn.py")

    postgresql_sql = migration._pending_reminder_backfill_sql("postgresql")
    sqlite_sql = migration._pending_reminder_backfill_sql("sqlite")

    assert "CAST(remind_at AS DATE)" in postgresql_sql
    assert "TO_CHAR(remind_at, 'HH24:MI')" in postgresql_sql
    assert "date(remind_at)" in sqlite_sql
    assert "strftime('%H:%M', remind_at)" in sqlite_sql
