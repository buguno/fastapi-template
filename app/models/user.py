from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Enum, func
from sqlalchemy.orm import Mapped, mapped_as_dataclass, mapped_column

from app.enums import UserRole
from app.models import table_registry


@mapped_as_dataclass(table_registry)
class User:
    __tablename__ = 'users'
    __table_args__ = (
        CheckConstraint(
            'username = lower(username)', name='ck_users_username_lowercase'
        ),
        CheckConstraint(
            'email = lower(email)', name='ck_users_email_lowercase'
        ),
    )

    id: Mapped[int] = mapped_column(init=False, primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=20),
        default=UserRole.USER,
        server_default=UserRole.USER.name,
    )
    token_version: Mapped[int] = mapped_column(default=0, server_default='0')
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), init=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        init=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
