from sqlalchemy import Integer, String, text, func, DateTime, Enum
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from src.db.postgresql import Base
from src.core.enums import UserLevel

class User (Base):
  __tablename__ = "users"

  id: Mapped[int] = mapped_column(Integer, primary_key=True)
  username: Mapped[str] = mapped_column (String(50), nullable=False, unique=True)
  name: Mapped[str] = mapped_column (String(50), nullable=False)
  surname: Mapped[str] = mapped_column (String(50), nullable=False)
  phone: Mapped[str] = mapped_column (String(16))
  email: Mapped[str] = mapped_column (String(30))
  hashed_pass: Mapped[str] = mapped_column (String(255), nullable=False)
  created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
  lvl: Mapped[UserLevel] = mapped_column(Enum( UserLevel, name="userlevel", values_callable=lambda obj: [e.value for e in obj]), nullable=False, server_default=text("'Junior'::userlevel"))