import random
import re
import string
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy import Select
from sqlalchemy.dialects import postgresql

from src.core.enums import TaskStatus
from src.core.helper import escaping
from src.models.task import Task
from src.repositories.task import TaskRepository
from src.schemas.task import TaskFilterParams, TaskQueryParams

# fixed seed: the values are random, but a failed run can be repeated
RNG = random.Random(20261223)

FILTER_FIELDS = ["id", "owner", "created_at", "created_by", "started_at", "finished_at", "severity", "deadline", "status"]
SORT_FIELDS = ["id", "title", "owner", "created_at", "created_by", "started_at", "finished_at", "severity", "deadline", "status"]

SQL_INJECTIONS = [
    "'; DROP TABLE tasks; --",
    "' OR '1'='1",
    "' OR 1=1 --",
    "\" OR \"\"=\"",
    "admin'--",
    "1; DELETE FROM users",
    "' UNION SELECT username, hashed_pass FROM users --",
    "'; UPDATE users SET lvl='Admin' WHERE username='x'; --",
    "1' AND SLEEP(5) --",
    "'; SELECT pg_sleep(5); --",
    "%' OR title LIKE '%",
]
DANGEROUS_SQL_WORDS = ["DROP", "DELETE", "UNION", "UPDATE", "SLEEP", "pg_sleep", "OR '1'='1", "--"]


# ---------- random values ----------


def random_id() -> int:
    return RNG.randint(1, 1_000_000)


def random_severity() -> int:
    return RNG.randint(0, 9)


def random_datetime() -> datetime:
    return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=RNG.randint(0, 525_600))


def random_status() -> TaskStatus:
    return RNG.choice(list(TaskStatus))


def random_text(min_len: int = 1, max_len: int = 30) -> str:
    return "".join(RNG.choices(string.ascii_letters + string.digits, k=RNG.randint(min_len, max_len)))


def random_letters(min_len: int = 1, max_len: int = 10) -> str:
    return "".join(RNG.choices(string.ascii_letters, k=RNG.randint(min_len, max_len)))


def random_digits(min_len: int = 1, max_len: int = 10) -> str:
    return "".join(RNG.choices(string.digits, k=RNG.randint(min_len, max_len)))


FIELD_GENERATORS: dict[str, Callable[[], Any]] = {
    "id": random_id,
    "owner": random_id,
    "created_at": random_datetime,
    "created_by": random_id,
    "started_at": random_datetime,
    "finished_at": random_datetime,
    "severity": random_severity,
    "deadline": random_datetime,
    "status": random_status,
}


def random_filters() -> dict[str, Any]:
    return {field: generate() for field, generate in FIELD_GENERATORS.items()}


# ---------- helpers ----------


@pytest.fixture
def session() -> Mock:
    session = Mock()
    session.scalar.return_value = 0
    session.scalars.return_value.all.return_value = []
    return session


@pytest.fixture
def repo(session: Mock) -> TaskRepository:
    return TaskRepository(session)


def compile_sql(stmt: Select[Any]) -> tuple[str, dict[str, Any]]:
    """SQL text with placeholders and the bound values, as PostgreSQL gets them.

    The text is put in one line and the type casts of psycopg (::INTEGER etc.)
    are removed, so the checks do not depend on the formatting of SQLAlchemy.
    """
    compiled = stmt.compile(dialect=postgresql.dialect())
    sql = " ".join(str(compiled).split())
    sql = re.sub(r"::(?:TIMESTAMP WITH(?:OUT)? TIME ZONE|[A-Z]+)", "", sql)
    return sql, dict(compiled.params)


def page_query(repo: TaskRepository, session: Mock, **params: Any) -> tuple[str, dict[str, Any]]:
    """Runs get_page and returns the compiled query of the page."""
    repo.get_page(TaskQueryParams(**params))
    return compile_sql(session.scalars.call_args.args[0])


def where_part(sql: str) -> str:
    if " WHERE " not in sql:
        return ""
    return sql.split(" WHERE ", 1)[1].split(" ORDER BY ", 1)[0]


# ---------- no filters ----------


def test_no_filters_no_where(repo: TaskRepository, session: Mock) -> None:
    sql, _ = page_query(repo, session)

    assert where_part(sql) == ""
    assert "ORDER BY tasks.id ASC, tasks.created_at" in sql


# ---------- filters ----------


@pytest.mark.parametrize("field", FILTER_FIELDS)
@pytest.mark.parametrize("attempt", range(3))
def test_single_filter(repo: TaskRepository, session: Mock, field: str, attempt: int) -> None:
    value = FIELD_GENERATORS[field]()
    sql, bound = page_query(repo, session, **{field: value})

    where = where_part(sql)
    assert f"tasks.{field} = %({field}_1)s" in where
    assert where.count(" AND ") == 0
    assert bound[f"{field}_1"] == value


@pytest.mark.parametrize("attempt", range(5))
def test_all_filters_together(repo: TaskRepository, session: Mock, attempt: int) -> None:
    filters = random_filters()
    sql, bound = page_query(repo, session, **filters)

    where = where_part(sql)
    for field in FILTER_FIELDS:
        assert f"tasks.{field} = %({field}_1)s" in where
        assert bound[f"{field}_1"] == filters[field]
    assert where.count(" AND ") == len(FILTER_FIELDS) - 1


@pytest.mark.parametrize("attempt", range(5))
def test_random_subset_of_filters(repo: TaskRepository, session: Mock, attempt: int) -> None:
    fields = RNG.sample(FILTER_FIELDS, k=RNG.randint(1, len(FILTER_FIELDS)))
    filters = {field: FIELD_GENERATORS[field]() for field in fields}
    sql, _ = page_query(repo, session, **filters)

    where = where_part(sql)
    for field in FILTER_FIELDS:
        assert (f"tasks.{field} = %({field}_1)s" in where) == (field in fields)


def test_filter_id_zero_is_applied(repo: TaskRepository, session: Mock) -> None:
    # 0 is a valid id filter and must not be lost as "falsy"
    sql, bound = page_query(repo, session, id=0)

    assert "tasks.id = %(id_1)s" in where_part(sql)
    assert bound["id_1"] == 0


def test_filter_severity_zero_is_applied(repo: TaskRepository, session: Mock) -> None:
    sql, bound = page_query(repo, session, severity=0)

    assert "tasks.severity = %(severity_1)s" in where_part(sql)
    assert bound["severity_1"] == 0


# ---------- search ----------


@pytest.mark.parametrize("attempt", range(5))
def test_search_title_or_content(repo: TaskRepository, session: Mock, attempt: int) -> None:
    text = random_text()
    sql, bound = page_query(repo, session, search=text)

    where = where_part(sql)
    assert "tasks.title ILIKE %(title_1)s OR tasks.content ILIKE %(content_1)s" in where
    assert bound["title_1"] == f"%{text}%"
    assert bound["content_1"] == f"%{text}%"


@pytest.mark.parametrize("attempt", range(3))
def test_search_digits_only_is_text(repo: TaskRepository, session: Mock, attempt: int) -> None:
    digits = random_digits()
    sql, bound = page_query(repo, session, search=digits)

    # digits are searched as text, not compared as a number
    assert "ILIKE" in where_part(sql)
    assert bound["title_1"] == f"%{digits}%"
    assert isinstance(bound["title_1"], str)


def test_search_is_trimmed(repo: TaskRepository, session: Mock) -> None:
    _, bound = page_query(repo, session, search="   some text \t ")

    assert bound["title_1"] == "%some text%"


@pytest.mark.parametrize("search", [" ", "   ", "\t", " \n "])
def test_search_only_spaces_ignored(repo: TaskRepository, session: Mock, search: str) -> None:
    sql, _ = page_query(repo, session, search=search)

    assert where_part(sql) == ""


@pytest.mark.parametrize(
    ("search", "expected"),
    [
        ("100%", "%100\\%%"),
        ("snake_case", "%snake\\_case%"),
        ("back\\slash", "%back\\\\slash%"),
        ("%", "%\\%%"),
        ("_", "%\\_%"),
        ("%_\\", "%\\%\\_\\\\%"),
    ],
)
def test_search_like_wildcards_escaped(repo: TaskRepository, session: Mock, search: str, expected: str) -> None:
    # % and _ from the user must not work as LIKE wildcards
    _, bound = page_query(repo, session, search=search)

    assert bound["title_1"] == expected
    assert bound["content_1"] == expected


@pytest.mark.parametrize("injection", SQL_INJECTIONS)
def test_search_sql_injection_is_bound_value(repo: TaskRepository, session: Mock, injection: str) -> None:
    sql, bound = page_query(repo, session, search=injection)

    # the text goes to the database only as a parameter value, never into the SQL itself
    assert injection not in sql
    for word in DANGEROUS_SQL_WORDS:
        assert word not in sql
    pattern = f"%{escaping(injection)}%"
    assert bound["title_1"] == pattern
    assert bound["content_1"] == pattern


@pytest.mark.parametrize("injection", SQL_INJECTIONS)
def test_search_sql_injection_with_filters(repo: TaskRepository, session: Mock, injection: str) -> None:
    filters = random_filters()
    sql, _ = page_query(repo, session, search=injection, **filters)

    assert injection not in sql
    assert where_part(sql).count(" AND ") == len(FILTER_FIELDS)


# ---------- sorting ----------


@pytest.mark.parametrize("sort_by", SORT_FIELDS)
@pytest.mark.parametrize("order", ["asc", "desc"])
def test_sorting(repo: TaskRepository, session: Mock, sort_by: str, order: str) -> None:
    sql, _ = page_query(repo, session, sort_by=sort_by, order=order)

    assert f"ORDER BY tasks.{sort_by} {order.upper()}, tasks.created_at" in sql


# ---------- paging ----------


@pytest.mark.parametrize("attempt", range(5))
def test_get_page_limit_offset_total(repo: TaskRepository, session: Mock, attempt: int) -> None:
    limit = RNG.randint(1, 25)
    offset = RNG.randint(0, 1000)
    total = RNG.randint(0, 5000)
    tasks = [Task(id=random_id()) for _ in range(RNG.randint(0, limit))]
    session.scalar.return_value = total
    session.scalars.return_value.all.return_value = tasks

    items, total_records = repo.get_page(TaskQueryParams(limit=limit, offset=offset))

    assert list(items) == tasks
    assert total_records == total
    sql, bound = compile_sql(session.scalars.call_args.args[0])
    assert "LIMIT %(param_1)s OFFSET %(param_2)s" in sql
    assert bound["param_1"] == limit
    assert bound["param_2"] == offset


def test_get_page_total_none_is_zero(repo: TaskRepository, session: Mock) -> None:
    session.scalar.return_value = None

    _, total_records = repo.get_page(TaskQueryParams())

    assert total_records == 0


def test_get_page_count_uses_same_filters(repo: TaskRepository, session: Mock) -> None:
    filters = random_filters()
    repo.get_page(TaskQueryParams(search=random_text(), **filters))

    count_sql, _ = compile_sql(session.scalar.call_args.args[0])
    assert "count(*)" in count_sql
    assert "ILIKE" in count_sql
    for field in FILTER_FIELDS:
        assert f"tasks.{field} = %({field}_1)s" in count_sql
    assert "LIMIT" not in count_sql


# ---------- export stream ----------


def test_stream_filters_sorting_and_batches(repo: TaskRepository, session: Mock) -> None:
    batches = [[Task(id=1), Task(id=2)], [Task(id=3)]]
    session.scalars.return_value.partitions.return_value = batches
    filters = random_filters()
    batch_size = RNG.randint(1, 500)

    result = list(repo.stream(TaskFilterParams(search=random_text(), order="desc", **filters), batch_size))

    assert result == batches
    assert session.expunge_all.call_count == len(batches)
    stmt = session.scalars.call_args.args[0]
    assert stmt.get_execution_options()["yield_per"] == batch_size
    sql, _ = compile_sql(stmt)
    assert "ILIKE" in sql
    assert where_part(sql).count(" AND ") == len(FILTER_FIELDS)
    assert "ORDER BY tasks.id DESC, tasks.created_at" in sql


# ---------- invalid input is stopped by the schema ----------


@pytest.mark.parametrize("field", ["id", "owner", "created_by", "severity"])
@pytest.mark.parametrize("attempt", range(3))
def test_letters_instead_of_number(field: str, attempt: int) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(**{field: random_letters()})


@pytest.mark.parametrize("field", ["id", "owner", "created_by", "severity"])
@pytest.mark.parametrize("injection", ["1 OR 1=1", "1; DROP TABLE tasks", "1' --"])
def test_sql_injection_in_number_filter(field: str, injection: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(**{field: injection})


@pytest.mark.parametrize("field", ["created_at", "started_at", "finished_at", "deadline"])
@pytest.mark.parametrize("value", ["yesterday", "2026-13-01", "2026-02-30", "'; DROP TABLE tasks; --", "abc"])
def test_invalid_date_filter(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(**{field: value})


@pytest.mark.parametrize("value", ["done", "OPENED", "'; DROP TABLE tasks; --", "1"])
def test_invalid_status_filter(value: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(status=value)


@pytest.mark.parametrize(("field", "value"), [("id", -1), ("owner", 0), ("created_by", 0), ("severity", -1), ("severity", 10)])
def test_number_filter_out_of_range(field: str, value: int) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(**{field: value})


@pytest.mark.parametrize("search", ["", "x" * 256])
def test_search_length_limits(search: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(search=search)


@pytest.mark.parametrize("sort_by", ["name", "hashed_pass", "id; DROP TABLE tasks", "id DESC", "1"])
def test_invalid_sort_by(sort_by: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(sort_by=sort_by)


@pytest.mark.parametrize("order", ["ASC", "up", "asc; DROP TABLE tasks", ""])
def test_invalid_order(order: str) -> None:
    with pytest.raises(ValidationError):
        TaskFilterParams(order=order)


@pytest.mark.parametrize(("limit", "offset"), [(0, 0), (26, 0), (-1, 0), (1, -1)])
def test_invalid_paging(limit: int, offset: int) -> None:
    with pytest.raises(ValidationError):
        TaskQueryParams(limit=limit, offset=offset)
