import json
import logging
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId
from pymongo.errors import PyMongoError

from src.core.enums import Permissions
from src.core.security import ensure_user_permissions
from src.db.mongo import MongoDb
from src.models.user import User as UserModel
from src.schemas.diagnostic import (
    CaseStatus,
    DiagnosticCategory,
    DiagnosticFullOut,
    DiagnosticIn,
    DiagnosticShortOut,
    ResponseType,
)

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = PROJECT_ROOT / "tests"
COLLECTION_NAME = "tests_actions_log"
TIMEOUT_SEC = 300

# name of the test files (tests/**/test_<name>.py) and of the src files (<name>.py) of a category
CATEGORY_MODULES: dict[DiagnosticCategory, str | None] = {
    DiagnosticCategory.TASKS: "task",
    DiagnosticCategory.USERS: "user",
    DiagnosticCategory.ADMIN: "admin",
    DiagnosticCategory.ALL: None,
}

# own coverage config, so fail_under and skip_covered of pyproject.toml do not affect the diagnostic
COVERAGE_CONFIG = """\
[run]
source = src
branch = True

[report]
include_namespace_packages = True
"""


class DiagnosticError(Exception):
    """pytest could not be executed or produced no results; the router answers 500."""
    pass


class DiagnosticStorageError(Exception):
    """Reading or writing tests_actions_log failed; the router answers 503."""
    pass


class DiagnosticNotFoundError(Exception):
    """No diagnostic with the given id; the router answers 404."""
    pass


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
    start = prev = None
    for line in sorted(lines):
        if start is None:
            start = prev = line
        elif line == prev + 1:
            prev = line
        else:
            ranges.append(str(start) if start == prev else f"{start}-{prev}")
            start = prev = line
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
    covered = total = 0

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
    executed_at = datetime.now(timezone.utc)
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
                command, cwd=PROJECT_ROOT, capture_output=True, text=True,
                encoding="utf-8", timeout=TIMEOUT_SEC,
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


class DiagnosticService:
    """Executes the project tests with coverage and keeps the results.

    Every diagnostic is stored in the tests_actions_log collection of MongoDB.
    Both operations require TESTS_EXECUTE.

    Args:
        mongo_db: MongoDB database.
    """
    def __init__(self, mongo_db: MongoDb) -> None:
        self.collection = mongo_db[COLLECTION_NAME]

    def execute(self, data: DiagnosticIn, current_user: UserModel) -> DiagnosticShortOut | DiagnosticFullOut:
        logger.debug("Start execute diagnostic service")
        ensure_user_permissions(current_user, {Permissions.TESTS_EXECUTE})

        record = execute_tests(data.category)
        try:
            inserted = self.collection.insert_one(dict(record))
        except PyMongoError as exc:
            logger.error(f"Failed to save test results: {exc}")
            raise DiagnosticStorageError("Failed to save test results") from exc

        full = to_full_out({"_id": inserted.inserted_id, **record})
        if data.response_type == ResponseType.FULL:
            return full
        return DiagnosticShortOut(**full.model_dump(include=set(DiagnosticShortOut.model_fields)))

    def get_results(
        self, current_user: UserModel, date_from: date | None, date_to: date | None, test_id: str | None
    ) -> list[DiagnosticFullOut]:
        logger.debug("Start get_results diagnostic service")
        ensure_user_permissions(current_user, {Permissions.TESTS_EXECUTE})

        try:
            if test_id is not None:
                document = self.collection.find_one({"_id": ObjectId(test_id)}) if ObjectId.is_valid(test_id) else None
                if document is None:
                    logger.error(f"Diagnostic id={test_id} not found")
                    raise DiagnosticNotFoundError("Diagnostic not found")
                return [to_full_out(document)]

            period: dict[str, datetime] = {}
            if date_from is not None:
                period["$gte"] = datetime.combine(date_from, datetime.min.time(), tzinfo=timezone.utc)
            if date_to is not None:
                period["$lt"] = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
            query = {"executed_at": period} if period else {}

            return [to_full_out(document) for document in self.collection.find(query).sort("executed_at", 1)]
        except PyMongoError as exc:
            logger.error(f"Failed to read test results: {exc}")
            raise DiagnosticStorageError("Failed to read test results") from exc
