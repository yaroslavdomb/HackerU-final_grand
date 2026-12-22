import json
import logging
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from bson import ObjectId
from fastapi import HTTPException, status
from pymongo.errors import PyMongoError
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

from src.core.enums import Permissions, UserLevel
from src.core.security import ensure_user_permissions
from src.db.mongo import MongoDb
from src.db.postgresql import PgSession
from src.models.user import User as UserModel
from src.schemas.diagnostic import (
    CaseStatus,
    DiagnosticCategory,
    DiagnosticFullOut,
    DiagnosticIn,
    DiagnosticShortOut,
    ResponseType,
)
from src.schemas.user import UserLevelUpdateIn, UserLevelUpdateOut

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = PROJECT_ROOT / "tests"
CHECKUP_COLLECTION_NAME = "tests_actions_log"
CHECKUP_TIMEOUT_SEC = 300

# name of the test files (tests/**/test_<name>.py) and of the src files (<name>.py) of a category
CATEGORY_MODULES: dict[DiagnosticCategory, str | None] = {
    DiagnosticCategory.TASKS: "task",
    DiagnosticCategory.USERS: "user",
    DiagnosticCategory.ADMIN: "admin",
    DiagnosticCategory.ALL: None,
}

# own coverage config, so fail_under and skip_covered of pyproject.toml do not affect the checkup
COVERAGE_CONFIG = """\
[run]
source = src
branch = True

[report]
include_namespace_packages = True
"""


class HealthCheckError(Exception):
    """A database health check failed; the router answers 503."""


class UserNotFoundError(Exception):
    """The user whose role is being changed does not exist; the router answers 404."""


class UserLevelUpdateError(Exception):
    """Saving the new role failed in the database; the router answers 500."""


class DiagnosticError(Exception):
    """pytest could not be executed or produced no results; the router answers 500."""


class DiagnosticStorageError(Exception):
    """Reading or writing tests_actions_log failed; the router answers 503."""


class DiagnosticNotFoundError(Exception):
    """No checkup with the given id; the router answers 404."""


def select_test_files(category: DiagnosticCategory) -> list[str]:
    module = CATEGORY_MODULES[category]
    if module is None:
        return [TESTS_DIR.relative_to(PROJECT_ROOT).as_posix()]

    files = sorted(TESTS_DIR.rglob(f"test_{module}.py"))
    if not files:
        raise DiagnosticError(f"No tests found for category {category}")
    return [file.relative_to(PROJECT_ROOT).as_posix() for file in files]


def format_missing(lines: list[int]) -> str:
    """Joins line numbers into ranges: [1, 2, 3, 7] -> "1-3, 7"."""
    ranges: list[str] = []
    start: int | None = None
    prev: int = 0
    for line in sorted(lines):
        if start is None:
            start = line
            prev = line
        elif line == prev + 1:
            prev = line
        else:
            ranges.append(str(start) if start == prev else f"{start}-{prev}")
            start = line
            prev = line
    if start is not None:
        ranges.append(str(start) if start == prev else f"{start}-{prev}")
    return ", ".join(ranges)


def parse_junit(path: Path) -> list[dict[str, str]]:
    cases: list[dict[str, str]] = []
    for case in ET.parse(path).getroot().iter("testcase"):
        file = case.get("classname", "").replace(".", "/") + ".py"
        if case.find("failure") is not None:
            status = CaseStatus.FAILED
        elif case.find("error") is not None:
            status = CaseStatus.ERROR
        elif case.find("skipped") is not None:
            status = CaseStatus.SKIPPED
        else:
            status = CaseStatus.PASSED
        cases.append({"name": f"{file}::{case.get('name', '')}", "status": status.value})
    return cases


def parse_coverage(path: Path, module: str | None) -> tuple[list[dict[str, Any]], float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    files: list[dict[str, Any]] = []
    covered = 0
    total = 0

    for file_name, info in sorted(data["files"].items()):
        file = file_name.replace("\\", "/")
        if module is not None and Path(file).stem != module:
            continue

        summary = info["summary"]
        files.append({
            "file": file,
            "stmts": summary["num_statements"],
            "miss": summary["missing_lines"],
            "cover": round(summary["percent_covered"], 2),
            "missing": format_missing(info["missing_lines"]),
        })
        covered += summary["covered_lines"] + summary.get("covered_branches", 0)
        total += summary["num_statements"] + summary.get("num_branches", 0)

    percent = round(100 * covered / total, 2) if total else 100.0
    return files, percent


def execute_tests(category: DiagnosticCategory) -> dict[str, Any]:
    """Executes pytest with coverage for the category and returns the full result."""
    test_files = select_test_files(category)
    executed_at = datetime.now(UTC)
    started = time.monotonic()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        junit_file = tmp_dir / "junit.xml"
        coverage_file = tmp_dir / "coverage.json"
        config_file = tmp_dir / ".coveragerc"
        config_file.write_text(COVERAGE_CONFIG, encoding="utf-8")

        command = [
            sys.executable, "-m", "pytest", *test_files,
            "-q", "-p", "no:cacheprovider",
            f"--junitxml={junit_file}",
            "--cov=src",
            f"--cov-config={config_file}",
            f"--cov-report=json:{coverage_file}",
        ]
        logger.info(f"Execute tests, category={category}: {' '.join(test_files)}")
        try:
            result = subprocess.run(
                command, check=False, cwd=PROJECT_ROOT, capture_output=True, text=True,
                encoding="utf-8", timeout=CHECKUP_TIMEOUT_SEC,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error(f"pytest was not executed: {exc}")
            raise DiagnosticError(f"Tests were not executed: {exc}") from exc

        if not junit_file.exists() or not coverage_file.exists():
            logger.error(f"pytest exit code {result.returncode}: {result.stdout[-2000:]}{result.stderr[-2000:]}")
            raise DiagnosticError(f"Tests produced no results, pytest exit code {result.returncode}")

        tests = parse_junit(junit_file)
        coverage, coverage_percent = parse_coverage(coverage_file, CATEGORY_MODULES[category])

    statuses = [case["status"] for case in tests]
    return {
        "category": category.value,
        "executed_at": executed_at,
        "duration_sec": round(time.monotonic() - started, 2),
        "passed": statuses.count(CaseStatus.PASSED),
        "failed": statuses.count(CaseStatus.FAILED),
        "errors": statuses.count(CaseStatus.ERROR),
        "skipped": statuses.count(CaseStatus.SKIPPED),
        "coverage_percent": coverage_percent,
        "tests": tests,
        "coverage": coverage,
    }


def to_full_out(document: dict[str, Any]) -> DiagnosticFullOut:
    fields = {key: value for key, value in document.items() if key != "_id"}
    return DiagnosticFullOut(id=str(document["_id"]), **fields)


class AdminService:
    """Administrative operations.

    Checks the connection to MongoDB and PostgreSQL (requires HEALTH_CHECK),
    changes the role of a user (requires ROLE_CHANGE),
    executes the project tests with coverage and keeps the results in the
    tests_actions_log collection of MongoDB (requires TESTS_EXECUTE).

    Args:
        pg_db: PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, pg_db: PgSession, mongo_db: MongoDb) -> None:
        self.pg_db = pg_db
        self.mongo_db = mongo_db


    def check_mongo_health(self, current_user: UserModel) -> dict[str, Any]:

        logger.debug("Start check_mongo_health service")

        need_perm = {Permissions.HEALTH_CHECK}
        ensure_user_permissions(current_user, need_perm)

        try:
            self.mongo_db.command("ping")
            collections = self.mongo_db.list_collection_names()
        except PyMongoError as exc:
            logger.error(f"PyMongoError: {exc}")
            raise HealthCheckError(f"MongoDB connection failed: {exc}") from exc

        return {"status": "ok", "database": self.mongo_db.name, "collections": collections}


    def check_postgres_health(self, current_user: UserModel) -> dict[str, Any]:

        logger.debug("Start check_postgres_health service")

        need_perm = {Permissions.HEALTH_CHECK}
        ensure_user_permissions(current_user, need_perm)

        try:
            self.pg_db.execute(text("SELECT 1"))
            inspector = inspect(self.pg_db.bind)
            tables = inspector.get_table_names() if inspector else []
            database = self.pg_db.bind.engine.url.database if self.pg_db.bind else None

        except SQLAlchemyError as exc:
            logger.error(f"SQLAlchemyError: {exc}")
            raise HealthCheckError(f"PostgreSQL connection failed: {exc}") from exc

        return {"status": "ok", "database": database, "tables": tables}


    def update_user_level(self, user_name: str, data: UserLevelUpdateIn, current_user: UserModel) -> UserLevelUpdateOut:

        logger.debug("Start update_user_level service")

        need_perm = {Permissions.ROLE_CHANGE}
        ensure_user_permissions(current_user, need_perm)

        if data.lvl == UserLevel.ADMIN:
            logger.error("Role Admin cannot be assigned")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden(role Admin cannot be assigned)")

        if user_name == current_user.username:
            logger.error("Admin cannot change own role")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden(cannot change own role)")

        user = self.pg_db.scalar(select(UserModel).where(UserModel.username == user_name))
        if user is None:
            logger.error("User not found")
            raise UserNotFoundError("User not found")

        if user.lvl == data.lvl:
            logger.debug("User already has this role")
            return UserLevelUpdateOut(username=user_name, new_lvl=data.lvl, old_lvl=user.lvl)

        previous_lvl = user.lvl
        user.lvl = data.lvl
        try:
            self.pg_db.commit()
        except SQLAlchemyError as exc:
            logger.error(f"Failed to update user level: {exc}")
            self.pg_db.rollback()
            raise UserLevelUpdateError("Failed to update user level") from exc

        return UserLevelUpdateOut(username=user_name, new_lvl=data.lvl, old_lvl=previous_lvl)


    def execute_checkup(self, data: DiagnosticIn, current_user: UserModel) -> DiagnosticShortOut | DiagnosticFullOut:

        logger.debug("Start execute_checkup service")

        need_perm = {Permissions.TESTS_EXECUTE}
        ensure_user_permissions(current_user, need_perm)

        record = execute_tests(data.category)
        try:
            inserted = self.mongo_db[CHECKUP_COLLECTION_NAME].insert_one(dict(record))
        except PyMongoError as exc:
            logger.error(f"Failed to save test results: {exc}")
            raise DiagnosticStorageError("Failed to save test results") from exc

        full = to_full_out({"_id": inserted.inserted_id, **record})
        if data.response_type == ResponseType.FULL:
            return full
        return DiagnosticShortOut(**full.model_dump(include=set(DiagnosticShortOut.model_fields)))


    def get_checkup_results(
        self, current_user: UserModel, date_from: date | None, date_to: date | None, test_id: str | None
    ) -> list[DiagnosticFullOut]:

        logger.debug("Start get_checkup_results service")

        need_perm = {Permissions.TESTS_EXECUTE}
        ensure_user_permissions(current_user, need_perm)

        collection = self.mongo_db[CHECKUP_COLLECTION_NAME]
        try:
            if test_id is not None:
                document = collection.find_one({"_id": ObjectId(test_id)}) if ObjectId.is_valid(test_id) else None
                if document is None:
                    logger.error(f"Checkup id={test_id} not found")
                    raise DiagnosticNotFoundError("Checkup not found")
                return [to_full_out(document)]

            period: dict[str, datetime] = {}
            if date_from is not None:
                period["$gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=UTC)
            if date_to is not None:
                period["$lt"] = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
            query = {"executed_at": period} if period else {}

            return [to_full_out(document) for document in collection.find(query).sort("executed_at", 1)]
        except PyMongoError as exc:
            logger.error(f"Failed to read test results: {exc}")
            raise DiagnosticStorageError("Failed to read test results") from exc
