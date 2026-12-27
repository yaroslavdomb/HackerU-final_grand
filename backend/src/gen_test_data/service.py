import logging
import random
import string
from datetime import UTC, datetime, timedelta
from typing import Any

from pymongo.errors import PyMongoError
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError

from src.core.enums import USER_PERMISSION, Permissions, TaskStatus, UserLevel
from src.core.security import ensure_user_permissions, hash_password
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.gen_test_data.schemas import AdminTestDataIn, AdminTestDataOut
from src.models.task import Task as TaskModel
from src.models.user import User as UserModel
from src.schemas.user import UserRegistrationIn

logger = logging.getLogger(__name__)

TEST_USER_LEVELS = [UserLevel.JUNIOR, UserLevel.MIDDLE, UserLevel.SENIOR, UserLevel.TLEAD]

TASK_ACTIONS = ["Fix", "Update", "Refactor", "Test", "Document", "Review", "Deploy"]
TASK_OBJECTS = ["login page", "task filters", "CSV export", "user profile", "audit log", "database index", "rate limiter"]
TASK_REASONS = ["Requested by the customer", "Found during code review", "Planned for the next release", "Reported by QA"]


class TestDataCreationError(Exception):
    """Saving the test data failed in one of the databases; the router answers 500."""


def random_moment(start: datetime, end: datetime) -> datetime:
    return start + (end - start) * random.random()


def generate_name() -> str:
    """Random 5-7 latin letters, the first one is capital."""
    return "".join(random.choices(string.ascii_lowercase, k=random.randint(5, 7))).capitalize()


def generate_title() -> str:
    return f"{random.choice(TASK_ACTIONS)} {random.choice(TASK_OBJECTS)}"


def generate_content() -> str:
    return f"{random.choice(TASK_REASONS)}: {random.choice(TASK_ACTIONS).lower()} {random.choice(TASK_OBJECTS)}"


def generate_users(count: int, now: datetime) -> list[UserModel]:
    """Build users: one of each non-admin level, random levels for the rest.

    The password of every user is equal to the username.
    """
    levels = TEST_USER_LEVELS + random.choices(TEST_USER_LEVELS, k=count - len(TEST_USER_LEVELS))
    numbers = random.sample(range(100_000, 1_000_000), k=count)

    users = []
    for level, number in zip(levels, numbers):
        username = f"{generate_name()}_{number}"
        # the same validation as for a regular registration
        data = UserRegistrationIn(
            username=username,
            name=generate_name(),
            surname=generate_name(),
            phone=f"+9725{random.randint(0, 99_999_999):08d}",
            email=f"{username.lower()}@example.com",
            password=username,
        )
        users.append(UserModel(
            **data.model_dump(exclude={"password"}),
            hashed_pass=hash_password(data.password),
            lvl=level,
            created_at=random_moment(now - timedelta(days=90), now - timedelta(days=60)),
        ))
    return users


def generate_task(owner: UserModel, creator: UserModel, now: datetime) -> TaskModel:
    """Build a task with created_at <= started_at <= finished_at <= now."""
    status = random.choice(list(TaskStatus))
    created_at = random_moment(now - timedelta(days=59), now - timedelta(days=10))
    started_at = None
    finished_at = None

    was_started = status in {TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW, TaskStatus.CLOSED}
    if was_started or (status == TaskStatus.CANCELLED and random.choice([True, False])):
        started_at = random_moment(created_at, now)
        if status == TaskStatus.CLOSED:
            finished_at = random_moment(started_at, now)

    return TaskModel(
        title=generate_title(),
        owner=owner.id,
        content=generate_content(),
        created_at=created_at,
        created_by=creator.id,
        started_at=started_at,
        finished_at=finished_at,
        severity=random.randint(0, 9),
        deadline=(started_at or created_at) + timedelta(days=random.randint(1, 30)),
        status=status,
    )


def generate_tasks(users: list[UserModel], tasks_per_user: int, now: datetime) -> list[TaskModel]:
    """Build tasks for saved users; only users who may create tasks become creators."""
    creators = [user for user in users if Permissions.TASK_CREATE in USER_PERMISSION[user.lvl]]
    return [generate_task(user, random.choice(creators), now) for user in users for _ in range(tasks_per_user)]


def generate_action(user: UserModel, tasks: list[TaskModel], now: datetime) -> dict[str, Any]:
    """Build one audit record, same format as ActionsLogMiddleware writes.

    Only actions allowed to the level of the user are used.
    """
    task = random.choice(tasks)
    task_path = f"/api/v1/tasks/{task.id}"
    profile_query = {"activity_since": user.created_at.isoformat()}

    # needed permission, method, path, query_params, input, earliest possible time
    actions = [
        (Permissions.TASK_READ, "GET", "/api/v1/tasks/", {"limit": "25", "offset": "0"}, None, user.created_at),
        (Permissions.TASK_READ, "GET", task_path, {}, None, task.created_at),
        (Permissions.PROFILE_VIEW, "GET", f"/api/v1/users/{user.username}/profile", profile_query, None, user.created_at),
        (Permissions.TASK_EDIT_CONTENT, "PATCH", task_path, {}, {"title": generate_title()}, task.created_at),
        (Permissions.TASK_EDIT_CONTENT, "PATCH", task_path, {}, {"content": generate_content()}, task.created_at),
        (Permissions.TASK_EDIT_SEVERITY, "PATCH", task_path, {}, {"severity": random.randint(0, 9)}, task.created_at),
    ]
    allowed_actions = [action for action in actions if action[0] in USER_PERMISSION[user.lvl]]
    _, method, path, query_params, body, earliest = random.choice(allowed_actions)

    return {
        "method": method,
        "path": path,
        "query_params": query_params,
        "input": body,
        "err_details": None,
        "status_code": 200,
        "executed_at": random_moment(earliest, now),
        "user_name": user.username,
        "user_level": user.lvl.value,
        "clients_metadata": None,
    }


def generate_actions(users: list[UserModel], tasks: list[TaskModel], actions_per_user: int, now: datetime) -> list[dict[str, Any]]:
    """Build audit records for saved users; each user acts on the tasks they own."""
    actions: list[dict[str, Any]] = []
    for user in users:
        own_tasks = [task for task in tasks if task.owner == user.id]
        actions.extend(generate_action(user, own_tasks, now) for _ in range(actions_per_user))
    return actions


class TestDataService:
    """Fills both databases with random test data (requires TEST_DATA_CREATE).

    Args:
        pg_db: PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, pg_db: PgSession, mongo_db: MongoDb) -> None:
        self.pg_db = pg_db
        self.mongo_db = mongo_db

    def create_test_data(self, data: AdminTestDataIn, current_user: UserModel) -> AdminTestDataOut:

        logger.debug("Start create_test_data service")

        need_perm = {Permissions.TEST_DATA_CREATE}
        ensure_user_permissions(current_user, need_perm)

        now = datetime.now(UTC)
        try:
            if data.should_clean_db_before:
                # tasks first: they refer to users
                self.pg_db.execute(delete(TaskModel))
                self.pg_db.execute(delete(UserModel).where(UserModel.lvl != UserLevel.ADMIN))
                self.pg_db.flush()

            # flush sends the rows to the database, so the ids are known before the commit
            users = generate_users(data.users_count, now)
            self.pg_db.add_all(users)
            self.pg_db.flush()

            tasks = generate_tasks(users, data.tasks_per_user, now)
            self.pg_db.add_all(tasks)
            self.pg_db.flush()

            usernames = [user.username for user in users]
            actions = generate_actions(users, tasks, data.actions_per_user, now)

            # commit is the last step: if MongoDB fails, nothing stays in PostgreSQL
            if data.should_clean_db_before:
                self.mongo_db["user_actions_logs"].delete_many({})
                self.mongo_db["admin_actions_logs"].delete_many({})
            self.mongo_db["user_actions_logs"].insert_many(actions)
            self.pg_db.commit()
        except (SQLAlchemyError, PyMongoError) as exc:
            logger.error(f"Failed to create test data: {exc}")
            self.pg_db.rollback()
            raise TestDataCreationError("Failed to create test data") from exc

        logger.info(f"create_test_data, created {len(users)} users, {len(tasks)} tasks, {len(actions)} actions")
        return AdminTestDataOut(users=usernames)
