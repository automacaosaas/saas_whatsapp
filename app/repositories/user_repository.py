from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_whatsapp_id(self, whatsapp_id: str) -> User | None:
        return self.db.query(User).filter(User.whatsapp_id == whatsapp_id).first()

    def get_by_phone_number(self, phone_number: str) -> User | None:
        return self.db.query(User).filter(User.phone_number == phone_number).first()

    def create_or_update(
        self,
        whatsapp_id: str,
        phone_number: str,
        name: str | None = None,
        commit: bool = True,
    ) -> User:
        user = self.get_by_whatsapp_id(whatsapp_id)
        if user:
            user.phone_number = phone_number
            if name:
                user.name = name
        else:
            user = User(whatsapp_id=whatsapp_id, phone_number=phone_number, name=name)
            self.db.add(user)
        self.db.flush()
        if commit:
            self.db.commit()
            self.db.refresh(user)
        return user
