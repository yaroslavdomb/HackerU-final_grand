from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class DiagnosticCategory(StrEnum):
    """Group of tests to execute.

    TASKS, USERS and ADMIN execute the test files tests/**/test_<name>.py and
    report coverage of the src files named <name>.py; ALL executes every test
    and reports coverage of the whole src.
    """
    TASKS = "Tasks"
    USERS = "Users"
    ADMIN = "Admin"
    ALL = "All"


class ResponseType(StrEnum):
    """Form of the diagnostic result: summary only, or summary with lists."""
    SHORT = "Short"
    FULL = "Full"


class CaseStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"


class DiagnosticIn(BaseModel):
    """Request body for executing tests.

    Attributes:
        category:       Group of tests to execute.
        response_type:  Form of the result returned to the caller.
    """
    category: DiagnosticCategory
    response_type: ResponseType


class CaseResultOut(BaseModel):
    """Result of one test: "<file>::<test name>" and its status."""
    name: str
    status: CaseStatus


class FileCoverageOut(BaseModel):
    """Coverage of one src file.

    Attributes:
        file:    Path of the file.
        stmts:   Number of statements.
        miss:    Number of statements that were not executed.
        cover:   Coverage percent (statements and branches).
        missing: Lines that were not executed, e.g. "38, 53, 62-69".
    """
    file: str
    stmts: int
    miss: int
    cover: float
    missing: str


class DiagnosticShortOut(BaseModel):
    """Summary of a diagnostic.

    Attributes:
        id:               Id of the record in the tests_actions_log collection.
        category:         Group of tests that was executed.
        executed_at:      Start time of the diagnostic, UTC.
        duration_sec:     Duration of the diagnostic, seconds.
        passed:           Number of passed tests.
        failed:           Number of failed tests.
        errors:           Number of tests with errors.
        skipped:          Number of skipped tests.
        coverage_percent: Coverage of the src files of the category.
    """
    id: str
    category: DiagnosticCategory
    executed_at: datetime
    duration_sec: float
    passed: int
    failed: int
    errors: int
    skipped: int
    coverage_percent: float


class DiagnosticFullOut(DiagnosticShortOut):
    """Summary of a diagnostic with the result of every test and coverage per file."""
    tests: list[CaseResultOut]
    coverage: list[FileCoverageOut]
