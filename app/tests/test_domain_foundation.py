import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember


def setup_db():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    Base.metadata.create_all(bind=engine)
    return engine, testing_session_local()


def test_domain_foundation_tables_are_registered_in_metadata():
    engine, db = setup_db()

    try:
        table_names = set(inspect(engine).get_table_names())

        assert {"workspaces", "workspace_members", "contacts"}.issubset(table_names)
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_create_workspace_member_and_contact():
    engine, db = setup_db()

    try:
        user = User(whatsapp_id="5511999999900", phone_number="5511999999900", name="Maria")
        workspace = Workspace(name="Workspace pessoal", type="personal")
        db.add_all([user, workspace])
        db.commit()
        db.refresh(user)
        db.refresh(workspace)

        member = WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner")
        contact = Contact(
            workspace_id=workspace.id,
            name="Maria",
            phone=user.phone_number,
            email="maria@example.com",
            kind="self",
        )
        db.add_all([member, contact])
        db.commit()
        db.refresh(member)
        db.refresh(contact)

        assert member.id is not None
        assert member.workspace_id == workspace.id
        assert member.user_id == user.id
        assert contact.id is not None
        assert contact.kind == "self"
        assert contact.workspace_id == workspace.id
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_workspace_member_is_unique_per_workspace_and_user():
    engine, db = setup_db()

    try:
        user = User(whatsapp_id="5511999999901", phone_number="5511999999901")
        workspace = Workspace(name="Clinica", type="clinic")
        db.add_all([user, workspace])
        db.commit()
        db.refresh(user)
        db.refresh(workspace)

        db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"))
        db.commit()

        db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="admin"))

        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_contact_phone_is_unique_inside_workspace():
    engine, db = setup_db()

    try:
        workspace = Workspace(name="Consultorio", type="clinic")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)

        db.add(Contact(workspace_id=workspace.id, name="Paciente 1", phone="5511888888888", kind="patient"))
        db.commit()

        db.add(Contact(workspace_id=workspace.id, name="Paciente 2", phone="5511888888888", kind="patient"))

        with pytest.raises(IntegrityError):
            db.commit()
    finally:
        db.rollback()
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_domain_foundation_does_not_require_reminder_migration():
    engine, db = setup_db()

    try:
        table_names = set(inspect(engine).get_table_names())

        assert "reminders" in table_names
        assert "pending_reminders" in table_names
        assert "outbound_messages" in table_names
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

