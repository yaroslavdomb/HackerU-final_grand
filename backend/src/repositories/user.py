from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.user import User as UserModel


class UserRepository:
    """Data access to the `users` table.

    On a failed commit the session is rolled back and the original
    SQLAlchemy error is raised again; the services turn it into their own errors.

    Args:
        session: PostgreSQL session.
    """
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_username(self, username: str) -> UserModel | None:
        return self.session.scalar(select(UserModel).where(UserModel.username == username))

    def get_all(self) -> list[UserModel]:
        """All users ordered by username."""
        return list(self.session.scalars(select(UserModel).order_by(UserModel.username)))

    def create(self, user: UserModel) -> UserModel:
        self.session.add(user)
        try:
            self.session.commit()
        except IntegrityError:
            self.session.rollback()
            raise
        self.session.refresh(user, attribute_names=["id", "created_at"])
        return user

    def save(self) -> None:
        """Commits the changes made to the loaded users."""
        try:
            self.session.commit()
        except SQLAlchemyError:
            self.session.rollback()
            raise
