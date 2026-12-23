from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from src.core.enums import TaskStatus
from src.db.postgresql import Base


class Task (Base):
    """Task, table `tasks`.

    Database constraints: owner and created_by >= 1, severity from 0 to 9,
    started_at not before created_at, finished_at only after the task was
    started and not before started_at. Deleting the owner user deletes
    their tasks.

    Attributes:
        id:           Primary key.
        title:        Title of task, "Default title" by default.
        owner:        Id of the user who is owner for the task.
        content:      Task description.
        created_at:   Creation time, set by the database.
        created_by:   Id of the user who created the task.
        started_at:   Time the work started.
        finished_at:  Time the work finished.
        severity:     Importance from 0 to 9, 0 by default.
        deadline:     Due time, one day after creation by default.
        status:       Task status, "pending" by default.
    """
    __tablename__ = "tasks"
    __table_args__ = (
          CheckConstraint("owner >= 1", name="chk_tasks_owner_min"),
          CheckConstraint("created_by >= 1", name="chk_tasks_created_by_min"),
          CheckConstraint("severity >= 0 AND severity < 10", name="chk_tasks_severity_range"),
          CheckConstraint(
            "(started_at IS NULL OR started_at >= created_at) "
            "AND (finished_at IS NULL OR (started_at IS NOT NULL AND started_at <= finished_at))",
            name="chk_start_task_time",
        ),
        CheckConstraint(
            "finished_at IS NULL OR started_at IS NOT NULL",
            name="chk_finished_required_started",
        ),
      )


    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(40), server_default=text("'Default title'"))
    owner: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    content: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at:Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    severity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("now() + interval '1 day'"))
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus, name="taskstatus", values_callable=lambda obj: [e.value for e in obj]), nullable=False, server_default=text("'pending'::taskstatus"))