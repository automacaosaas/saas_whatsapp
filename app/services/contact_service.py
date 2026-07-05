from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.user import User
from app.models.workspace import Workspace


class ContactService:
    def __init__(self, db: Session):
        self.db = db

    def create_contact(
        self,
        *,
        workspace_id: int,
        name: str,
        phone: str,
        kind: str,
        email: str | None = None,
        commit: bool = True,
    ) -> Contact:
        contact = Contact(
            workspace_id=workspace_id,
            name=name,
            phone=phone,
            email=email,
            kind=kind,
        )
        self.db.add(contact)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(contact)
        return contact

    def get_contact_by_phone(self, workspace_id: int, phone: str) -> Contact | None:
        return (
            self.db.query(Contact)
            .filter(
                Contact.workspace_id == workspace_id,
                Contact.phone == phone,
            )
            .first()
        )

    def get_self_contact_for_user(self, workspace: Workspace, user: User) -> Contact | None:
        return (
            self.db.query(Contact)
            .filter(
                Contact.workspace_id == workspace.id,
                Contact.phone == user.phone_number,
                Contact.kind == "self",
            )
            .first()
        )

    def ensure_self_contact_for_user(
        self,
        workspace: Workspace,
        user: User,
        commit: bool = True,
    ) -> tuple[Contact, bool]:
        contact = self.get_contact_by_phone(workspace.id, user.phone_number)
        if contact is not None:
            if contact.kind != "self":
                contact.kind = "self"
                self.db.flush()
                if commit:
                    self.db.commit()
                    self.db.refresh(contact)
            return contact, False

        contact = self.create_contact(
            workspace_id=workspace.id,
            name=self._build_contact_name(user),
            phone=user.phone_number,
            email=None,
            kind="self",
            commit=False,
        )
        if commit:
            self.db.commit()
            self.db.refresh(contact)
        return contact, True

    def list_contacts_for_workspace(self, workspace_id: int) -> list[Contact]:
        return (
            self.db.query(Contact)
            .filter(Contact.workspace_id == workspace_id)
            .order_by(Contact.id.asc())
            .all()
        )

    def _build_contact_name(self, user: User) -> str:
        return user.name or user.phone_number or user.whatsapp_id

