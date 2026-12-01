from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func, text, Enum
from sqlalchemy.orm import Mapped, mapped_column

from src.db.postgresql import Base
from src.core.enums import TaskStatus

class Task (Base):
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
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus, name="taskstatus", values_callable=lambda obj: [e.value for e in obj]), nullable=False, server_default=text("'opened'::taskstatus"))