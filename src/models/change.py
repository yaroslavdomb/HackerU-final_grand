from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, Text, func 
from sqlalchemy.orm import Mapped, mapped_column
from src.db.postgresql import Base

class Change (Base):
    """Record of a change made to a task, table `changes`.

    Records are deleted together with their task.

    Attributes:
        id: Primary key.
        related_to: Id of the changed task.
        description: Description of the change.
        created_at: Time of the change, set by the database.
        created_by: Id of the user who made the change.
    """
    __tablename__ = "changes"
    

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    related_to: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
