from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.database import Base
from app.models.contact import Contact
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember
from app.services.contact_service import ContactService
from app.services.workspace_service import WorkspaceService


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


def test_workspace_service_creates_personal_workspace():
    engine, db = setup_db()

    try:
        user = _create_user(db)

        workspace = WorkspaceService(db).create_personal_workspace(user)

        assert workspace.id is not None
        assert workspace.name == "Workspace pessoal de Maria"
        assert workspace.type == "personal"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_workspace_service_ensure_personal_workspace_is_idempotent():
    engine, db = setup_db()

    try:
        user = _create_user(db)
        service = WorkspaceService(db)

        first, first_created = service.ensure_personal_workspace_for_user(user)
        second, second_created = service.ensure_personal_workspace_for_user(user)

        assert first_created is True
        assert second_created is False
        assert first.id == second.id
        assert db.query(Workspace).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_workspace_service_ensure_workspace_member_is_idempotent():
    engine, db = setup_db()

    try:
        user = _create_user(db)
        service = WorkspaceService(db)
        workspace, _ = service.ensure_personal_workspace_for_user(user)

        first, first_created = service.ensure_workspace_member(workspace, user)
        second, second_created = service.ensure_workspace_member(workspace, user)

        assert first_created is True
        assert second_created is False
        assert first.id == second.id
        assert first.role == "owner"
        assert db.query(WorkspaceMember).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_workspace_service_gets_and_lists_user_workspaces():
    engine, db = setup_db()

    try:
        user = _create_user(db)
        service = WorkspaceService(db)
        workspace, _ = service.ensure_personal_workspace_for_user(user)
        service.ensure_workspace_member(workspace, user)

        found = service.get_personal_workspace_for_user(user)
        listed = service.list_workspaces_for_user(user)

        assert found is not None
        assert found.id == workspace.id
        assert [item.id for item in listed] == [workspace.id]
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_contact_service_creates_contact_inside_workspace():
    engine, db = setup_db()

    try:
        workspace = Workspace(name="Clinica", type="clinic")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)

        contact = ContactService(db).create_contact(
            workspace_id=workspace.id,
            name="Paciente",
            phone="5511888888888",
            kind="patient",
            email="paciente@example.com",
        )

        assert contact.id is not None
        assert contact.workspace_id == workspace.id
        assert contact.kind == "patient"
        assert contact.email == "paciente@example.com"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_contact_service_get_by_phone_respects_workspace_id():
    engine, db = setup_db()

    try:
        workspace_a = Workspace(name="Clinica A", type="clinic")
        workspace_b = Workspace(name="Clinica B", type="clinic")
        db.add_all([workspace_a, workspace_b])
        db.commit()
        db.refresh(workspace_a)
        db.refresh(workspace_b)
        service = ContactService(db)

        contact_a = service.create_contact(
            workspace_id=workspace_a.id,
            name="Paciente A",
            phone="5511777777777",
            kind="patient",
        )
        contact_b = service.create_contact(
            workspace_id=workspace_b.id,
            name="Paciente B",
            phone="5511777777777",
            kind="patient",
        )

        assert service.get_contact_by_phone(workspace_a.id, "5511777777777").id == contact_a.id
        assert service.get_contact_by_phone(workspace_b.id, "5511777777777").id == contact_b.id
        assert db.query(Contact).count() == 2
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_contact_service_ensure_self_contact_is_idempotent():
    engine, db = setup_db()

    try:
        user = _create_user(db)
        workspace, _ = WorkspaceService(db).ensure_personal_workspace_for_user(user)
        service = ContactService(db)

        first, first_created = service.ensure_self_contact_for_user(workspace, user)
        second, second_created = service.ensure_self_contact_for_user(workspace, user)

        assert first_created is True
        assert second_created is False
        assert first.id == second.id
        assert first.kind == "self"
        assert db.query(Contact).count() == 1
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


def test_contact_service_lists_contacts_for_workspace():
    engine, db = setup_db()

    try:
        workspace = Workspace(name="Consultorio", type="clinic")
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        service = ContactService(db)
        first = service.create_contact(workspace_id=workspace.id, name="A", phone="1", kind="patient")
        second = service.create_contact(workspace_id=workspace.id, name="B", phone="2", kind="patient")

        contacts = service.list_contacts_for_workspace(workspace.id)

        assert [contact.id for contact in contacts] == [first.id, second.id]
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

