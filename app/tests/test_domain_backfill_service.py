from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.reminder import Reminder
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember
from app.services.domain_backfill_service import DomainBackfillService
from app.utils.datetime_utils import now_utc


def setup_db():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local()


def _create_user(db, whatsapp_id: str = "5511999999999", name: str | None = "Maria") -> User:
    user = User(whatsapp_id=whatsapp_id, phone_number=whatsapp_id, name=name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_backfill_creates_personal_workspace_member_and_self_contact():
    engine, db = setup_db()

    try:
        user = _create_user(db)

        result = DomainBackfillService(db).backfill_personal_workspaces_and_self_contacts()

        workspace = db.query(Workspace).one()
        member = db.query(WorkspaceMember).one()
        contact = db.query(Contact).one()
        assert result.users_processed == 1
        assert result.workspaces_created == 1
        assert result.memberships_created == 1
        assert result.contacts_created == 1
        assert workspace.name == "Workspace pessoal de Maria"
        assert workspace.type == "personal"
        assert member.workspace_id == workspace.id
        assert member.user_id == user.id
        assert member.role == "owner"
        assert contact.workspace_id == workspace.id
        assert contact.name == "Maria"
        assert contact.phone == user.phone_number
        assert contact.kind == "self"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_backfill_is_idempotent_when_run_twice():
    engine, db = setup_db()

    try:
        _create_user(db)
        service = DomainBackfillService(db)

        first = service.backfill_personal_workspaces_and_self_contacts()
        second = service.backfill_personal_workspaces_and_self_contacts()

        assert first.workspaces_created == 1
        assert first.memberships_created == 1
        assert first.contacts_created == 1
        assert second.users_processed == 1
        assert second.workspaces_created == 0
        assert second.memberships_created == 0
        assert second.contacts_created == 0
        assert db.query(Workspace).count() == 1
        assert db.query(WorkspaceMember).count() == 1
        assert db.query(Contact).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_backfill_completes_existing_personal_workspace_without_duplicates():
    engine, db = setup_db()

    try:
        user = _create_user(db, whatsapp_id="5511888888888", name=None)
        workspace = Workspace(name="Workspace pessoal de 5511888888888", type="personal")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)

        result = DomainBackfillService(db).backfill_personal_workspaces_and_self_contacts()

        member = db.query(WorkspaceMember).one()
        contact = db.query(Contact).one()
        assert result.workspaces_created == 0
        assert result.memberships_created == 1
        assert result.contacts_created == 1
        assert db.query(Workspace).count() == 1
        assert member.workspace_id == workspace.id
        assert member.role == "owner"
        assert contact.workspace_id == workspace.id
        assert contact.name == user.phone_number
        assert contact.kind == "self"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_backfill_completes_existing_self_contact_without_duplicate_workspace():
    engine, db = setup_db()

    try:
        user = _create_user(db, whatsapp_id="5511777777777", name="Joao")
        workspace = Workspace(name="Workspace manual", type="personal")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        db.add(Contact(workspace_id=workspace.id, name="Joao", phone=user.phone_number, kind="self"))
        db.commit()

        result = DomainBackfillService(db).backfill_personal_workspaces_and_self_contacts()

        member = db.query(WorkspaceMember).one()
        assert result.workspaces_created == 0
        assert result.memberships_created == 1
        assert result.contacts_created == 0
        assert db.query(Workspace).count() == 1
        assert db.query(Contact).count() == 1
        assert member.workspace_id == workspace.id
        assert member.user_id == user.id
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_personal_reminder_stays_independent_from_workspace_after_backfill():
    engine, db = setup_db()

    try:
        user = _create_user(db)
        reminder = Reminder(
            user_id=user.id,
            description="tomar remedio",
            remind_at=now_utc() + timedelta(hours=1),
            status="scheduled",
        )
        db.add(reminder)
        db.commit()

        DomainBackfillService(db).backfill_personal_workspaces_and_self_contacts()

        saved_reminder = db.query(Reminder).one()
        assert saved_reminder.user_id == user.id
        assert saved_reminder.description == "tomar remedio"
        assert saved_reminder.status == "scheduled"
        assert db.query(Workspace).count() == 1
        assert db.query(Contact).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

