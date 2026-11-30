from sqlalchemy import Integer, String, text, func, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from src.db.postgresql import Base
from datetime import datetime

class User (Base):
  __tablename__ = "users"

  id: Mapped[int] = mapped_column(Integer, primary_key=True)
  name: Mapped[str] = mapped_column (String(50), nullable=False)
  surname: Mapped[str] = mapped_column (String(50), nullable=False)
  lvl: Mapped[str] = mapped_column (String(10), nullable=False, default="Junior", server_default=text("'Junior'"))
  phone: Mapped[str] = mapped_column (String(16), nullable=False, unique=True)
  email: Mapped[str] = mapped_column (String(30), nullable=False, unique=True)
  hashed_pass: Mapped[str] = mapped_column (String(255), nullable=False)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())