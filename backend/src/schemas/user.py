from datetime import datetime
from typing import Annotated, Any

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from src.core.enums import UserLevel
from src.schemas.task import TaskReadOut


def check_email(email: str) -> str:
    try:
        return validate_email(email, check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValueError(str(exc)) from exc


NameStr = Annotated[str, Field(min_length=2, max_length=50)]
EmailStr1 = Annotated[str, Field(max_length=30), AfterValidator(check_email)]
PhoneStr = Annotated[str, Field(max_length=16, pattern=r'^\+?[1-9]\d{7,14}$')]
PassStr = Annotated[str, Field(min_length=8, max_length=255, pattern=r'^(?=.*[A-Za-z])(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@_]).+$')]

class UserBaseConf(BaseModel):
    """Base of user schemas.

    Uses Python regular regex as it allow to execute lookahead groupping
    """
    model_config = ConfigDict(regex_engine="python-re", from_attributes=True)

class UserBase(UserBaseConf):
    """Common user fields with validation.

    Attributes:
        username:   Login name, 2 to 50 characters
        name:       First name, 2 to 50 characters
        surname:    Last name, 2 to 50 characters
        phone:      optional "+", then 8 to 15 digits, not starting with 0.
        email:      Email address, up to 30 characters, stored normalized.
    """
    username: NameStr
    name: NameStr
    surname: NameStr
    phone: PhoneStr
    email: EmailStr1

class UserRegistrationIn(UserBase):
    """Registration request body: user fields and password.

    Attributes:
        password: pass
        Needed:
          - at least 8 characters,
          - at lesat 1 Capital letter
          - at lesat 1 small letter 
          - at lesat 1 digit 
          - at lesat 1 from set of "!", "@", "_".
    """
    password: PassStr

class UserLoginIn(UserBaseConf):
    """Login request body: username and password, same rules as registration."""
    username: NameStr
    password: PassStr

class UserLoginOut(BaseModel):
    """Login response.

    Attributes:
        token:        Signed JWT access token.
        token_type:   Token type for the Authorization header, "Bearer".
    """
    token: str
    token_type: str = Field(default="Bearer")


class ActionLogOut(UserBaseConf):
    """One audit log record read from MongoDB.

    The records are written by ActionsLogMiddleware.

    Attributes:
        method:         HTTP method.
        path:           Request path.
        query_params:   Query parameters.
        input:          JSON body of the request, password masked.
        err_details:    Error detail of the response, if it failed.
        status_code:    Response status code.
        executed_at:    Time of the request, UTC.
        user_name:      Name of the user who sent the request.
        user_level:     Role of the user at the time of the request.
        clients_metadata: Client IP, raw User-Agent, OS and browser parsed from it;
                          login and registration only.
    """
    method: str
    path: str
    query_params: dict[str, Any] | None
    input: dict[str, Any] | None
    err_details: str | list[dict[str, Any]] | None = None 
    status_code: int
    executed_at: datetime
    user_name: str
    user_level: UserLevel
    clients_metadata: dict[str, str | None] | None = None

class UserProfileOut (UserBase):
    """Combined user profile from PostgreSQL and MongoDB.

    Attributes:
        id:               User id.
        created_at:       Registration time.
        lvl:              Role of the user.
        owner_of:         Tasks the user is responsible for.
        creator_of:       Tasks the user created.
        activity_since:   Start time of the returned activity.
        user_activities:  Records from predefined storage of users activity since activity_since.
        admin_activities: Records from predefined storage of admin activity since activity_since.
    """
    id: int
    created_at: datetime
    lvl: UserLevel
    owner_of: list[TaskReadOut]
    creator_of: list[TaskReadOut]
    activity_since: datetime
    user_activities: list[ActionLogOut]
    admin_activities: list[ActionLogOut]

class UserShortInfoOut(UserBaseConf):
    """User in the list of users: id, user name and current role."""
    id: int
    username: str
    lvl: UserLevel

class UserLevelUpdateIn(BaseModel):
    """Request body for changing a user's role.

    Attributes:
        lvl:      New role.
        reason:   Optional reason of the role change.
    """
    lvl: UserLevel
    reason: str | None = None

class UserLevelUpdateOut(BaseModel):
    """Result of a role change: user name, previous role and new role."""
    username: NameStr
    old_lvl: UserLevel
    new_lvl: UserLevel