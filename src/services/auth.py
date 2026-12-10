import logging

from sqlalchemy.exc import IntegrityError

from src.core.security import get_token, hash_password
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.user import UserLoginIn, UserLoginOut, UserRegistrationIn

logger = logging.getLogger(__name__)


class UserAlreadyExistsError(Exception):
    """Registration violated a database constraint, for example the username
    is already taken; the router answers 409."""
    pass


class AuthService:
    """User registration and login.

    Registration stores a new user with hashed pass(by default - Argon2 used).
    Login checks the credentials and returns a signed JWT token.

    Args:
        db: PostgreSQL session.
    """
    def __init__(self, db: PgSession) -> None:
        self.db = db

    def register_user(self, data: UserRegistrationIn) -> dict[str, str]:
        logger.debug("Start register_user service")
        user = UserModel(
            **data.model_dump(exclude={"password"}),
            hashed_pass=hash_password(data.password),
        )
        self.db.add(user)
        try:
            self.db.commit()
        except IntegrityError as exc:
            logger.error(f"register_user, IntegrityError: {exc.orig}")
            self.db.rollback()
            raise UserAlreadyExistsError("User already exists") from exc

        self.db.refresh(user, attribute_names=["id", "created_at"])
        return {"msg": f"User with id = {user.id} created at {user.created_at}"}


    def login_user(self, data: UserLoginIn) -> UserLoginOut:
        logger.debug("Start login_user service")
        return get_token(data.username, data.password, self.db)