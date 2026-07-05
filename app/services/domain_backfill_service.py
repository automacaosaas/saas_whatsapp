from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.user import User
from app.services.contact_service import ContactService
from app.services.workspace_service import WorkspaceService


@dataclass
class PersonalWorkspaceBackfillResult:
    users_processed: int = 0
    workspaces_created: int = 0
    memberships_created: int = 0
    contacts_created: int = 0


class DomainBackfillService:
    def __init__(self, db: Session):
        self.db = db
        self.workspace_service = WorkspaceService(db)
        self.contact_service = ContactService(db)

    def backfill_personal_workspaces_and_self_contacts(
        self,
        *,
        commit: bool = True,
    ) -> PersonalWorkspaceBackfillResult:
        result = PersonalWorkspaceBackfillResult()
        users = self.db.query(User).order_by(User.id.asc()).all()

        for user in users:
            result.users_processed += 1
            workspace, workspace_created = self.workspace_service.ensure_personal_workspace_for_user(user, commit=False)
            if workspace_created:
                result.workspaces_created += 1

            _, member_created = self.workspace_service.ensure_workspace_member(workspace, user, role="owner", commit=False)
            if member_created:
                result.memberships_created += 1

            _, contact_created = self.contact_service.ensure_self_contact_for_user(workspace, user, commit=False)
            if contact_created:
                result.contacts_created += 1

        self.db.flush()
        if commit:
            self.db.commit()
        return result
