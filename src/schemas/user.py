from pydantic import BaseModel, ConfigDict, Field, AfterValidator
from typing import Annotated
from email_validator import EmailNotValidError, validate_email
from datetime import datetime

from src.core.enums import UserLevel

def check_email(email: str) -> str:
    try:
        return validate_email(email, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc


NameStr = Annotated[str, Field(min_length=2, max_length=50)]
EmailStr1 = Annotated[str, Field(max_length=30), AfterValidator(check_email)]
PhoneStr = Annotated[str, Field(max_length=16, pattern=r'^\+?[1-9]\d{7,14}$')]
PassStr = Annotated[str, Field(min_length=8, max_length=255, pattern=r'^(?=.*[A-Za-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@_]).+$')]

class UserBaseConf(BaseModel):
    model_config = ConfigDict(regex_engine="python-re", from_attributes=True)

class UserBase(UserBaseConf):
    username: NameStr
    name: NameStr
    surname: NameStr
    phone: PhoneStr
    email: EmailStr1

class UserRegistrationIn(UserBase):    
    password: PassStr

class UserLoginIn(UserBaseConf):
    username: NameStr
    password: PassStr

class UserLoginOut(BaseModel):
    token: str
    token_type: str = Field(default="Bearer")

class UserProfileOut (UserBase):
    id: int
    created_at: datetime
    lvl: UserLevel

class UserLevelUpdateIn(BaseModel):
    lvl: UserLevel
    reason: str | None = None

class UserLevelUpdateOut(BaseModel):
    username: NameStr
    old_lvl: UserLevel
    new_lvl: UserLevel