from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, Text, func 
from sqlalchemy.orm import Mapped, mapped_column
from src.db.postgresql import Base

class Change (Base):
    __tablename__ = "changes"
    

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    related_to: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
