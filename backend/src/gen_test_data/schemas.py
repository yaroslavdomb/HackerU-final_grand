from pydantic import BaseModel, Field


class AdminTestDataIn(BaseModel):
    """Request body for test data creation.

    Attributes:
        users_count:      Number of users, from 4 to 12; at least one of each non-admin level.
        tasks_per_user:   Number of tasks owned by each user, from 5 to 12.
        actions_per_user: Number of audit log records of each user, from 5 to 18.
        should_clean_db_before: Delete all tasks, all non-admin users and all audit logs before generation.
    """
    users_count: int = Field(ge=4, le=12)
    tasks_per_user: int = Field(ge=5, le=12)
    actions_per_user: int = Field(ge=5, le=18)
    should_clean_db_before: bool = False


class AdminTestDataOut(BaseModel):
    """Usernames of the created test users; the password of each user is equal to the username."""
    users: list[str]
