from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember


@dataclass
class PersonalWorkspaceBackfillResult:
    users_processed: int = 0
    workspaces_created: int = 0
    memberships_created: int = 0
    contacts_created: int = 0


class DomainBackfillService:
    def __init__(self, db: Session):
        self.db = db

    def backfill_personal_workspaces_and_self_contacts(
        self,
        *,
        commit: bool = True,
    ) -> PersonalWorkspaceBackfillResult:
        result = PersonalWorkspaceBackfillResult()
        users = self.db.query(User).order_by(User.id.asc()).all()

        for user in users:
            result.users_processed += 1
            workspace, workspace_created = self._get_or_create_personal_workspace(user)
            if workspace_created:
                result.workspaces_created += 1

            if self._ensure_workspace_member(user, workspace):
                result.memberships_created += 1

            if self._ensure_self_contact(user, workspace):
                result.contacts_created += 1

        self.db.flush()
        if commit:
            self.db.commit()
        return result

    def _get_or_create_personal_workspace(self, user: User) -> tuple[Workspace, bool]:
        workspace = (
            self.db.query(Workspace)
            .join(WorkspaceMember)
            .filter(
                Workspace.type == "personal",
                WorkspaceMember.user_id == user.id,
            )
            .order_by(Workspace.id.asc())
            .first()
        )
        if workspace is not None:
            return workspace, False

        workspace = (
            self.db.query(Workspace)
            .join(Contact)
            .filter(
                Workspace.type == "personal",
                Contact.kind == "self",
                Contact.phone == user.phone_number,
            )
            .order_by(Workspace.id.asc())
            .first()
        )
        if workspace is not None:
            return workspace, False

        workspace_name = self._build_personal_workspace_name(user)
        workspace = (
            self.db.query(Workspace)
            .filter(
                Workspace.type == "personal",
                Workspace.name == workspace_name,
            )
            .order_by(Workspace.id.asc())
            .first()
        )
        if workspace is not None:
            return workspace, False

        workspace = Workspace(name=workspace_name, type="personal")
        self.db.add(workspace)
        self.db.flush()
        return workspace, True

    def _ensure_workspace_member(self, user: User, workspace: Workspace) -> bool:
        member = (
            self.db.query(WorkspaceMember)
            .filter(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.user_id == user.id,
            )
            .first()
        )
        if member is not None:
            return False

        self.db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="owner"))
        self.db.flush()
        return True

    def _ensure_self_contact(self, user: User, workspace: Workspace) -> bool:
        contact = (
            self.db.query(Contact)
            .filter(
                Contact.workspace_id == workspace.id,
                Contact.phone == user.phone_number,
            )
            .first()
        )
        if contact is not None:
            if contact.kind != "self":
                contact.kind = "self"
                self.db.flush()
            return False

        self.db.add(
            Contact(
                workspace_id=workspace.id,
                name=self._build_contact_name(user),
                phone=user.phone_number,
                email=None,
                kind="self",
            )
        )
        self.db.flush()
        return True

    def _build_personal_workspace_name(self, user: User) -> str:
        return f"Workspace pessoal de {self._build_contact_name(user)}"

    def _build_contact_name(self, user: User) -> str:
        return user.name or user.phone_number or user.whatsapp_id

