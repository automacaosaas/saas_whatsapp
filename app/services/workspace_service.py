from sqlalchemy.orm import Session

from app.models.contact import Contact
from app.models.user import User
from app.models.workspace import Workspace
from app.models.workspace_member import WorkspaceMember


class WorkspaceService:
    def __init__(self, db: Session):
        self.db = db

    def create_personal_workspace(self, user: User, commit: bool = True) -> Workspace:
        workspace = Workspace(name=self.build_personal_workspace_name(user), type="personal")
        self.db.add(workspace)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(workspace)
        return workspace

    def get_personal_workspace_for_user(self, user: User) -> Workspace | None:
        return (
            self.db.query(Workspace)
            .join(WorkspaceMember)
            .filter(
                Workspace.type == "personal",
                WorkspaceMember.user_id == user.id,
            )
            .order_by(Workspace.id.asc())
            .first()
        )

    def ensure_personal_workspace_for_user(self, user: User, commit: bool = True) -> tuple[Workspace, bool]:
        workspace = self.get_personal_workspace_for_user(user)
        if workspace is not None:
            return workspace, False

        workspace = self._get_personal_workspace_by_self_contact(user)
        if workspace is not None:
            return workspace, False

        workspace = self._get_personal_workspace_by_standard_name(user)
        if workspace is not None:
            return workspace, False

        workspace = self.create_personal_workspace(user, commit=False)
        if commit:
            self.db.commit()
            self.db.refresh(workspace)
        return workspace, True

    def ensure_workspace_member(
        self,
        workspace: Workspace,
        user: User,
        role: str = "owner",
        commit: bool = True,
    ) -> tuple[WorkspaceMember, bool]:
        member = (
            self.db.query(WorkspaceMember)
            .filter(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.user_id == user.id,
            )
            .first()
        )
        if member is not None:
            return member, False

        member = WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role=role)
        self.db.add(member)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(member)
        return member, True

    def list_workspaces_for_user(self, user: User) -> list[Workspace]:
        return (
            self.db.query(Workspace)
            .join(WorkspaceMember)
            .filter(WorkspaceMember.user_id == user.id)
            .order_by(Workspace.id.asc())
            .all()
        )

    def build_personal_workspace_name(self, user: User) -> str:
        return f"Workspace pessoal de {self.build_contact_name(user)}"

    def build_contact_name(self, user: User) -> str:
        return user.name or user.phone_number or user.whatsapp_id

    def _get_personal_workspace_by_self_contact(self, user: User) -> Workspace | None:
        return (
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

    def _get_personal_workspace_by_standard_name(self, user: User) -> Workspace | None:
        return (
            self.db.query(Workspace)
            .filter(
                Workspace.type == "personal",
                Workspace.name == self.build_personal_workspace_name(user),
            )
            .order_by(Workspace.id.asc())
            .first()
        )

