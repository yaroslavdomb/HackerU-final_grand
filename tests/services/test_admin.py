import json
import subprocess
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest
from bson import ObjectId
from fastapi import HTTPException
from pydantic import ValidationError
from pymongo.errors import PyMongoError
from sqlalchemy.exc import SQLAlchemyError

from src.core.enums import UserLevel
from src.models.user import User
from src.repositories.checkup import CHECKUP_COLLECTION_NAME
from src.schemas.diagnostic import (
    DiagnosticCategory,
    DiagnosticFullOut,
    DiagnosticIn,
    DiagnosticShortOut,
    ResponseType,
)
from src.schemas.user import UserLevelUpdateIn
from src.services.admin import (
    AdminService,
    DiagnosticError,
    DiagnosticNotFoundError,
    DiagnosticStorageError,
    HealthCheckError,
    UserLevelUpdateError,
    UserNotFoundError,
    format_missing,
    parse_coverage,
    parse_junit,
)

MakeUser = Callable[..., User]

TARGET = "test_user"
NOT_ADMINS = [UserLevel.JUNIOR, UserLevel.MIDDLE, UserLevel.SENIOR, UserLevel.TLEAD]
NO_HEALTH_CHECK = [UserLevel.JUNIOR, UserLevel.MIDDLE, UserLevel.SENIOR]


@pytest.fixture
def service(db: Mock, mongo_db: MagicMock) -> AdminService:
    return AdminService(pg_db=db, mongo_db=mongo_db)


@pytest.fixture
def admin(make_user: MakeUser) -> User:
    user = make_user(UserLevel.ADMIN)
    user.username = "admin_user"
    return user


@pytest.fixture
def inspector(monkeypatch: pytest.MonkeyPatch) -> Mock:
    inspector = Mock()
    inspector.get_table_names.return_value = ["users", "tasks"]
    monkeypatch.setattr("src.repositories.health.inspect", lambda bind: inspector)
    return inspector


# ---------- check_mongo_health ----------


@pytest.mark.parametrize("lvl", [UserLevel.ADMIN, UserLevel.TLEAD])
def test_check_mongo_health(service: AdminService, mongo_db: MagicMock, make_user: MakeUser, lvl: UserLevel) -> None:
    mongo_db.name = "test_db"
    mongo_db.list_collection_names.return_value = ["user_actions_logs"]

    result = service.check_mongo_health(make_user(lvl))

    assert result == {"status": "ok", "database": "test_db", "collections": ["user_actions_logs"]}
    mongo_db.command.assert_called_once_with("ping")


@pytest.mark.parametrize("lvl", NO_HEALTH_CHECK)
def test_check_mongo_health_forbidden(
    service: AdminService, mongo_db: MagicMock, make_user: MakeUser, lvl: UserLevel
) -> None:
    with pytest.raises(HTTPException) as exc:
        service.check_mongo_health(make_user(lvl))

    assert exc.value.status_code == 403
    mongo_db.command.assert_not_called()


def test_check_mongo_health_db_error(service: AdminService, mongo_db: MagicMock, admin: User) -> None:
    mongo_db.command.side_effect = PyMongoError("no connection")

    with pytest.raises(HealthCheckError):
        service.check_mongo_health(admin)


# ---------- check_postgres_health ----------


@pytest.mark.parametrize("lvl", [UserLevel.ADMIN, UserLevel.TLEAD])
def test_check_postgres_health(
    service: AdminService, db: Mock, inspector: Mock, make_user: MakeUser, lvl: UserLevel
) -> None:
    db.bind.engine.url.database = "test_db"

    result = service.check_postgres_health(make_user(lvl))

    assert result == {"status": "ok", "database": "test_db", "tables": ["users", "tasks"]}
    assert str(db.execute.call_args.args[0]) == "SELECT 1"


@pytest.mark.parametrize("lvl", NO_HEALTH_CHECK)
def test_check_postgres_health_forbidden(service: AdminService, db: Mock, make_user: MakeUser, lvl: UserLevel) -> None:
    with pytest.raises(HTTPException) as exc:
        service.check_postgres_health(make_user(lvl))

    assert exc.value.status_code == 403
    db.execute.assert_not_called()


def test_check_postgres_health_db_error(service: AdminService, db: Mock, inspector: Mock, admin: User) -> None:
    db.execute.side_effect = SQLAlchemyError("no connection")

    with pytest.raises(HealthCheckError):
        service.check_postgres_health(admin)


def test_check_postgres_health_no_inspector_no_bind(
    service: AdminService, db: Mock, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("src.repositories.health.inspect", lambda bind: None)
    db.bind = None

    result = service.check_postgres_health(admin)

    assert result == {"status": "ok", "database": None, "tables": []}


# ---------- update_user_level ----------


def test_update_user_level(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    user = make_user(UserLevel.JUNIOR)
    db.scalar.return_value = user

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    assert result.username == TARGET
    assert result.old_lvl == UserLevel.JUNIOR
    assert result.new_lvl == UserLevel.SENIOR
    assert user.lvl == UserLevel.SENIOR
    db.commit.assert_called_once()


@pytest.mark.parametrize("lvl", NOT_ADMINS)
def test_update_user_level_forbidden(service: AdminService, db: Mock, make_user: MakeUser, lvl: UserLevel) -> None:
    current_user = make_user(lvl)
    current_user.username = "not_admin"

    with pytest.raises(HTTPException) as exc:
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), current_user)

    assert exc.value.status_code == 403
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_update_user_level_user_not_found(service: AdminService, db: Mock, admin: User) -> None:
    db.scalar.return_value = None

    with pytest.raises(UserNotFoundError):
        service.update_user_level("nobody", UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    db.commit.assert_not_called()


def test_update_user_level_unknown_role() -> None:
    with pytest.raises(ValidationError):
        UserLevelUpdateIn(lvl="Boss")


def test_update_user_level_to_admin_forbidden(
    service: AdminService, db: Mock, make_user: MakeUser, admin: User
) -> None:
    user = make_user(UserLevel.SENIOR)
    db.scalar.return_value = user

    with pytest.raises(HTTPException) as exc:
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.ADMIN), admin)

    assert exc.value.status_code == 403
    assert user.lvl == UserLevel.SENIOR
    db.commit.assert_not_called()


def test_update_user_level_same_role(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    db.scalar.return_value = make_user(UserLevel.SENIOR)

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    assert result.username == TARGET
    assert result.old_lvl == UserLevel.SENIOR
    assert result.new_lvl == UserLevel.SENIOR
    db.commit.assert_not_called()


def test_update_user_level_own_role_forbidden(service: AdminService, db: Mock, admin: User) -> None:
    with pytest.raises(HTTPException) as exc:
        service.update_user_level(admin.username, UserLevelUpdateIn(lvl=UserLevel.JUNIOR), admin)

    assert exc.value.status_code == 403
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


def test_update_user_level_commit_error(service: AdminService, db: Mock, make_user: MakeUser, admin: User) -> None:
    db.scalar.return_value = make_user(UserLevel.JUNIOR)
    db.commit.side_effect = SQLAlchemyError("commit failed")

    with pytest.raises(UserLevelUpdateError):
        service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.SENIOR), admin)

    db.rollback.assert_called_once()


@pytest.mark.parametrize("reason", ["", "x" * 10_000, "'; DROP TABLE users; --"])
def test_update_user_level_reason(
    service: AdminService, db: Mock, make_user: MakeUser, admin: User, reason: str
) -> None:
    db.scalar.return_value = make_user(UserLevel.JUNIOR)

    result = service.update_user_level(TARGET, UserLevelUpdateIn(lvl=UserLevel.MIDDLE, reason=reason), admin)

    assert result.new_lvl == UserLevel.MIDDLE
    db.commit.assert_called_once()
    db.execute.assert_not_called()


# ---------- checkup ----------

INSERTED_ID = ObjectId("6761f0c2a1b2c3d4e5f60718")

JUNIT_XML = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="4" failures="1" errors="1" skipped="1">
    <testcase classname="tests.routers.test_task" name="test_create_task" />
    <testcase classname="tests.services.test_task" name="test_delete_task">
      <failure message="assert 1 == 2" />
    </testcase>
    <testcase classname="tests.services.test_task" name="test_import_tasks">
      <error message="fixture failed" />
    </testcase>
    <testcase classname="tests.services.test_task" name="test_export_tasks">
      <skipped message="skip" />
    </testcase>
  </testsuite>
</testsuites>
"""


def file_info(stmts: int, missing: list[int], branches: int = 0, covered_branches: int = 0) -> dict[str, Any]:
    covered = stmts - len(missing)
    total = stmts + branches
    return {
        "missing_lines": missing,
        "summary": {
            "num_statements": stmts,
            "covered_lines": covered,
            "missing_lines": len(missing),
            "num_branches": branches,
            "covered_branches": covered_branches,
            "percent_covered": 100 * (covered + covered_branches) / total if total else 100.0,
        },
    }


COVERAGE_JSON: dict[str, Any] = {
    "files": {
        "src\\routers\\task.py": file_info(10, [3, 4, 5, 9], branches=0),
        "src\\services\\task.py": file_info(20, [7], branches=10, covered_branches=8),
        "src\\routers\\user.py": file_info(10, [1, 2, 3, 4, 5]),
    }
}


@pytest.fixture
def collection(mongo_db: MagicMock) -> Mock:
    collection = Mock()
    collection.insert_one.return_value.inserted_id = INSERTED_ID
    mongo_db.__getitem__.side_effect = lambda name: {CHECKUP_COLLECTION_NAME: collection}[name]
    return collection


@pytest.fixture
def pytest_calls(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replaces subprocess.run: writes junit.xml and coverage.json to the paths from the command."""
    calls: list[list[str]] = []

    def fake_run(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append(command)
        for arg in command:
            if arg.startswith("--junitxml="):
                Path(arg.removeprefix("--junitxml=")).write_text(JUNIT_XML, encoding="utf-8")
            if arg.startswith("--cov-report=json:"):
                Path(arg.removeprefix("--cov-report=json:")).write_text(json.dumps(COVERAGE_JSON), encoding="utf-8")
        return subprocess.CompletedProcess(command, returncode=1, stdout="", stderr="")

    monkeypatch.setattr("src.services.admin.subprocess.run", fake_run)
    return calls


def data(category: DiagnosticCategory = DiagnosticCategory.TASKS, response_type: ResponseType = ResponseType.SHORT):
    return DiagnosticIn(category=category, response_type=response_type)


def files_in_command(command: list[str]) -> list[str]:
    # test files go right after "pytest" and before the first option
    files: list[str] = []
    for arg in command[command.index("pytest") + 1:]:
        if arg.startswith("-"):
            break
        files.append(arg)
    return files




# ---------- execute ----------


def test_execute_checkup_short(
    service: AdminService, collection: Mock, admin: User, pytest_calls: list[list[str]]
) -> None:
    result = service.execute_checkup(data(), admin)

    assert isinstance(result, DiagnosticShortOut)
    assert not isinstance(result, DiagnosticFullOut)
    assert result.id == str(INSERTED_ID)
    assert result.category == DiagnosticCategory.TASKS
    assert (result.passed, result.failed, result.errors, result.skipped) == (1, 1, 1, 1)
    # task.py files only: (6 + 0) + (19 + 8) covered of (10 + 0) + (20 + 10)
    assert result.coverage_percent == round(100 * 33 / 40, 2)
    assert len(pytest_calls) == 1


def test_execute_checkup_full(service: AdminService, admin: User, pytest_calls: list[list[str]]) -> None:
    result = service.execute_checkup(data(response_type=ResponseType.FULL), admin)

    assert isinstance(result, DiagnosticFullOut)
    assert [(case.name, case.status) for case in result.tests] == [
        ("tests/routers/test_task.py::test_create_task", "passed"),
        ("tests/services/test_task.py::test_delete_task", "failed"),
        ("tests/services/test_task.py::test_import_tasks", "error"),
        ("tests/services/test_task.py::test_export_tasks", "skipped"),
    ]
    assert [file.file for file in result.coverage] == ["src/routers/task.py", "src/services/task.py"]
    assert result.coverage[0].missing == "3-5, 9"


def test_execute_checkup_saves_full_record(
    service: AdminService, collection: Mock, admin: User, pytest_calls: list[list[str]]
) -> None:
    service.execute_checkup(data(), admin)

    record = collection.insert_one.call_args.args[0]
    assert record["category"] == "Tasks"
    assert isinstance(record["executed_at"], datetime)
    assert len(record["tests"]) == 4
    assert len(record["coverage"]) == 2
    assert "_id" not in record


@pytest.mark.parametrize(
    ("category", "expected_files"),
    [
        (
            DiagnosticCategory.TASKS,
            ["tests/repositories/test_task.py", "tests/routers/test_task.py", "tests/services/test_task.py"],
        ),
        (DiagnosticCategory.USERS, ["tests/routers/test_user.py", "tests/services/test_user.py"]),
        (DiagnosticCategory.ADMIN, ["tests/routers/test_admin.py", "tests/services/test_admin.py"]),
        (DiagnosticCategory.ALL, ["tests"]),
    ],
)
def test_execute_checkup_category_test_files(
    service: AdminService,
    admin: User,
    pytest_calls: list[list[str]],
    category: DiagnosticCategory,
    expected_files: list[str],
) -> None:
    service.execute_checkup(data(category), admin)

    assert files_in_command(pytest_calls[0]) == expected_files


def test_execute_checkup_all_coverage_not_filtered(service: AdminService, admin: User, pytest_calls: list[list[str]]) -> None:
    result = service.execute_checkup(data(DiagnosticCategory.ALL, ResponseType.FULL), admin)

    assert len(result.coverage) == 3


@pytest.mark.parametrize("lvl", NOT_ADMINS)
def test_execute_checkup_forbidden(
    service: AdminService,
    collection: Mock,
    make_user: MakeUser,
    pytest_calls: list[list[str]],
    lvl: UserLevel,
) -> None:
    with pytest.raises(HTTPException) as exc:
        service.execute_checkup(data(), make_user(lvl))

    assert exc.value.status_code == 403
    assert pytest_calls == []
    collection.insert_one.assert_not_called()


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("pytest", 300), OSError("no python")])
def test_execute_checkup_pytest_not_started(
    service: AdminService, collection: Mock, admin: User, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    monkeypatch.setattr("src.services.admin.subprocess.run", Mock(side_effect=error))

    with pytest.raises(DiagnosticError):
        service.execute_checkup(data(), admin)

    collection.insert_one.assert_not_called()


def test_execute_checkup_no_results(
    service: AdminService, collection: Mock, admin: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "src.services.admin.subprocess.run",
        Mock(return_value=subprocess.CompletedProcess([], returncode=4, stdout="", stderr="usage error")),
    )

    with pytest.raises(DiagnosticError):
        service.execute_checkup(data(), admin)

    collection.insert_one.assert_not_called()


def test_execute_checkup_storage_error(
    service: AdminService, collection: Mock, admin: User, pytest_calls: list[list[str]]
) -> None:
    collection.insert_one.side_effect = PyMongoError("Mongo is down")

    with pytest.raises(DiagnosticStorageError):
        service.execute_checkup(data(), admin)


# ---------- get_results ----------


def stored_document(**changes: Any) -> dict[str, Any]:
    return {
        "_id": INSERTED_ID,
        "category": "Tasks",
        "executed_at": datetime(2026, 12, 16, 10, 0),
        "duration_sec": 1.5,
        "passed": 1,
        "failed": 0,
        "errors": 0,
        "skipped": 0,
        "coverage_percent": 80.0,
        "tests": [{"name": "tests/routers/test_task.py::test_create_task", "status": "passed"}],
        "coverage": [{"file": "src/routers/task.py", "stmts": 10, "miss": 2, "cover": 80.0, "missing": "3-4"}],
        **changes,
    }


def test_get_checkup_results_by_id(service: AdminService, collection: Mock, admin: User) -> None:
    collection.find_one.return_value = stored_document()

    result = service.get_checkup_results(admin, date(2020, 1, 1), date(2020, 1, 2), str(INSERTED_ID))

    assert len(result) == 1
    assert isinstance(result[0], DiagnosticFullOut)
    assert result[0].id == str(INSERTED_ID)
    collection.find_one.assert_called_once_with({"_id": INSERTED_ID})
    collection.find.assert_not_called()  # from/to are ignored when id is given


def test_get_checkup_results_id_not_found(service: AdminService, collection: Mock, admin: User) -> None:
    collection.find_one.return_value = None

    with pytest.raises(DiagnosticNotFoundError):
        service.get_checkup_results(admin, None, None, str(INSERTED_ID))


def test_get_checkup_results_invalid_id(service: AdminService, collection: Mock, admin: User) -> None:
    with pytest.raises(DiagnosticNotFoundError):
        service.get_checkup_results(admin, None, None, "not-an-object-id")

    collection.find_one.assert_not_called()


def test_get_checkup_results_without_filters(service: AdminService, collection: Mock, admin: User) -> None:
    collection.find.return_value.sort.return_value = [stored_document(), stored_document(category="Users")]

    result = service.get_checkup_results(admin, None, None, None)

    assert [item.category for item in result] == [DiagnosticCategory.TASKS, DiagnosticCategory.USERS]
    collection.find.assert_called_once_with({})
    collection.find.return_value.sort.assert_called_once_with("executed_at", 1)


@pytest.mark.parametrize(
    ("date_from", "date_to", "expected_period"),
    [
        (
            date(2026, 12, 1),
            date(2026, 12, 16),
            {
                "$gte": datetime(2026, 12, 1, tzinfo=UTC),
                "$lt": datetime(2026, 12, 17, tzinfo=UTC),
            },
        ),
        (date(2026, 12, 1), None, {"$gte": datetime(2026, 12, 1, tzinfo=UTC)}),
        (None, date(2026, 12, 16), {"$lt": datetime(2026, 12, 17, tzinfo=UTC)}),
    ],
)
def test_get_checkup_results_period(
    service: AdminService,
    collection: Mock,
    admin: User,
    date_from: date | None,
    date_to: date | None,
    expected_period: dict[str, datetime],
) -> None:
    collection.find.return_value.sort.return_value = []

    service.get_checkup_results(admin, date_from, date_to, None)

    collection.find.assert_called_once_with({"executed_at": expected_period})


def test_get_checkup_results_storage_error(service: AdminService, collection: Mock, admin: User) -> None:
    collection.find.side_effect = PyMongoError("Mongo is down")

    with pytest.raises(DiagnosticStorageError):
        service.get_checkup_results(admin, None, None, None)


@pytest.mark.parametrize("lvl", NOT_ADMINS)
def test_get_checkup_results_forbidden(service: AdminService, collection: Mock, make_user: MakeUser, lvl: UserLevel) -> None:
    with pytest.raises(HTTPException) as exc:
        service.get_checkup_results(make_user(lvl), None, None, None)

    assert exc.value.status_code == 403
    collection.find.assert_not_called()


# ---------- helpers ----------


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ([], ""),
        ([5], "5"),
        ([1, 2, 3, 7], "1-3, 7"),
        ([9, 1, 2, 5, 6], "1-2, 5-6, 9"),
    ],
)
def test_format_missing(lines: list[int], expected: str) -> None:
    assert format_missing(lines) == expected


def test_parse_junit(tmp_path: Path) -> None:
    junit_file = tmp_path / "junit.xml"
    junit_file.write_text(JUNIT_XML, encoding="utf-8")

    cases = parse_junit(junit_file)

    assert [case["status"] for case in cases] == ["passed", "failed", "error", "skipped"]
    assert cases[0]["name"] == "tests/routers/test_task.py::test_create_task"


@pytest.mark.parametrize(
    ("module", "expected_files"),
    [
        ("task", ["src/routers/task.py", "src/services/task.py"]),
        ("user", ["src/routers/user.py"]),
        (None, ["src/routers/task.py", "src/routers/user.py", "src/services/task.py"]),
    ],
)
def test_parse_coverage_filter(tmp_path: Path, module: str | None, expected_files: list[str]) -> None:
    coverage_file = tmp_path / "coverage.json"
    coverage_file.write_text(json.dumps(COVERAGE_JSON), encoding="utf-8")

    files, _ = parse_coverage(coverage_file, module)

    assert [file["file"] for file in files] == expected_files


def test_parse_coverage_no_files(tmp_path: Path) -> None:
    coverage_file = tmp_path / "coverage.json"
    coverage_file.write_text(json.dumps(COVERAGE_JSON), encoding="utf-8")

    files, percent = parse_coverage(coverage_file, "nothing")

    assert files == []
    assert percent == 100.0
