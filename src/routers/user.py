#import logging
from fastapi import APIRouter, HTTPException, status
from sqlalchemy.exc import IntegrityError

from src.schemas.user import UserRegistrationIn, UserLoginIn, UserLoginOut
from src.db.postgresql import DbSession
from src.schemas.user import UserBase
from src.models.user import User as UserModel 
from src.core.security import hash_password, get_token

# logger = logging.getLogger(__name__)
user_router = APIRouter(prefix="/users", tags=["users"])

@user_router.post("/register", status_code=status.HTTP_201_CREATED)
def new_user_registration (data:UserRegistrationIn, db: DbSession) -> dict[str, str]:

    # logger.info("Start new_user_registration")
    # alter code: 
    # user = UserModel(**data.model_dump(exclude={"password"}), hashed_pass = hash_password(data.password)) 
    user = UserModel(name=data.name, surname=data.surname, 
                     email=data.email, phone=data.phone, hashed_pass=hash_password(data.password))
    db.add(user)
    try: 
        db.commit()
    except IntegrityError as exc:
        # logger.error("new_user_registration, IntegrityError: %s ", exc)
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists") from exc

    db.refresh(user, attribute_names=["id", "created_at"])
    return {"msg":f"User with id = {user.id} created at {user.created_at}"}


@user_router.post("/login", response_model=UserLoginOut, status_code=status.HTTP_200_OK)
def user_login (data:UserLoginIn, db: DbSession) -> UserLoginOut:
    # logger.info("start user_login")
    return get_token(data.email, data.password, db)