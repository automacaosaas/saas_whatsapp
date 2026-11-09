"""Uma empresa de mentira para cada caso, num banco SQLite temporário (nunca o app.db), com o relógio parado.

O relógio parado vale para o app inteiro durante a rodada (todo módulo `app.*` que usa `now_utc`): "sexta" é sempre a
mesma sexta, em qualquer dia em que a avaliação rodar. Por isso a rodada usa um só instante por fluxo.
"""

import atexit
import importlib
import shutil
import sys
import tempfile
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  (registra todas as tabelas)
from app.core.config import settings
from app.core.database import Base, build_engine
from app.models.account import Account
from app.models.workspace import Workspace
from app.services.business import brain
from app.utils import datetime_utils

UTC = ZoneInfo("UTC")
SAO_PAULO = ZoneInfo("America/Sao_Paulo")
_ORIGINAL_NOW = datetime_utils.now_utc
# Carregados antes de parar o relógio (um import tardio pegaria a hora de verdade).
_APP_MODULES = (
    "app.services.business.actions",
    "app.services.business.agent_service",
    "app.services.business.assist",
    "app.services.business.brain",
    "app.services.business.claude_agent",
    "app.services.business.company",
    "app.services.business.conversation",
    "app.services.business.demo_agent",
    "app.services.business.first_steps",
    "app.services.business.plans",
    "app.services.business.playbooks",
    "app.services.business.quota",
    "app.services.business.reminders",
    "app.services.business.requirements",
    "app.services.business.watch",
    "app.services.business.workspace_state",
    "app.services.fiscal.ai_reader",
    "app.services.fiscal.documents",
)


def load_app_modules() -> None:
    for name in _APP_MODULES:
        importlib.import_module(name)


@contextmanager
def frozen_clock(moment: datetime) -> Iterator[datetime]:
    """Para o relógio do app em `moment` (com fuso) enquanto o bloco roda."""
    if moment.tzinfo is None:
        raise ValueError("o instante da avaliação precisa ter fuso")
    load_app_modules()
    frozen = moment.astimezone(UTC)

    def fake_now() -> datetime:
        return frozen

    patched = []
    for name, module in list(sys.modules.items()):
        if module is None or not (name == "app" or name.startswith("app.")):
            continue
        if getattr(module, "now_utc", None) is _ORIGINAL_NOW:
            module.now_utc = fake_now  # type: ignore[attr-defined]
            patched.append(module)
    try:
        yield frozen
    finally:
        for module in patched:
            module.now_utc = _ORIGINAL_NOW  # type: ignore[attr-defined]


@contextmanager
def app_settings(**values: Any) -> Iterator[None]:
    """Troca configurações do app durante a rodada (a chave da IA, a pasta dos arquivos) e devolve depois."""
    previous = {name: getattr(settings, name) for name in values}
    for name, value in values.items():
        setattr(settings, name, value)
    try:
        yield
    finally:
        for name, value in previous.items():
            setattr(settings, name, value)


_template_lock = threading.Lock()
_template: dict[str, Path] = {}


def _template_db() -> Path:
    """Um banco vazio com todas as tabelas, criado uma vez por processo e copiado para cada caso (criar as tabelas a
    cada caso é o que mais demora)."""
    with _template_lock:
        path = _template.get("db")
        if path is None or not path.exists():
            folder = Path(tempfile.mkdtemp(prefix="mira-eval-modelo-"))
            atexit.register(shutil.rmtree, folder, True)  # some no fim do processo
            path = folder / "modelo.db"
            engine = build_engine(f"sqlite:///{path.as_posix()}")
            Base.metadata.create_all(bind=engine)
            engine.dispose()
            _template["db"] = path
        return path


class World:
    """Um banco SQLite só deste caso, com as tabelas do app (as mesmas que os testes criam)."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="mira-eval-", dir=root))
        database = self.root / "empresa.db"
        shutil.copyfile(_template_db(), database)
        self.engine = build_engine(f"sqlite:///{database.as_posix()}")
        self.sessions = sessionmaker(bind=self.engine, autoflush=False, autocommit=False, future=True)

    def session(self) -> Session:
        return self.sessions()

    def close(self) -> None:
        self.engine.dispose()
        shutil.rmtree(self.root, ignore_errors=True)

    def __enter__(self) -> "World":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def create_company(
    db: Session,
    *,
    name: str,
    plan: str = "pro",
    segment: str | None = None,
    site_url: str | None = None,
    facts: list[dict[str, Any]] | None = None,
) -> Account:
    """A empresa do caso, com o que o dono já contou (fatos confirmados, como se ele tivesse ensinado no Cérebro)."""
    workspace = Workspace(name=name, type="business", segment=segment)
    db.add(workspace)
    db.flush()
    account = Account(
        workspace_id=workspace.id,
        name="Dono",
        email=f"dono-{uuid.uuid4().hex[:12]}@avaliacao.invalid",
        password_hash="!",
        plan=plan,
        site_url=site_url,
    )
    db.add(account)
    db.flush()
    for fact in facts or []:
        brain.learn(
            db,
            workspace.id,
            layer=fact["layer"],
            text=fact["text"],
            key=fact.get("key"),
            source_type="owner",
            actor="owner",
            log=False,
        )
    db.commit()
    db.refresh(account)
    return account
