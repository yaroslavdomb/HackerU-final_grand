from datetime import datetime

from sqlalchemy import DateTime, Enum, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from src.core.enums import UserLevel
from src.db.postgresql import Base


class User (Base):
  """Application user, table `users`.

  Attributes:
      id:           Primary key.
      username:     Unique login name.
      name:         First name.
      surname:      Last name.
      phone:        Phone number.
      email:        Email address.
      hashed_pass:  Hash of the password, default hased by Argon2
      created_at:   Registration time, set by the database.
      lvl:          Role of the user, JUNIOR by default.
  """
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