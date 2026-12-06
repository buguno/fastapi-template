from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.models.user import User
from app.security import get_password_hash
from app.settings import settings


async def seed_sysadmin(session: AsyncSession) -> None:
    sysadmin_exists = await session.scalar(
        select(User).where(User.role == UserRole.SYSADMIN)
    )

    if sysadmin_exists:
        return

    sysadmin = User(
        username=settings.SYSADMIN_USERNAME,
        password=get_password_hash(settings.SYSADMIN_PASSWORD),
        email=settings.SYSADMIN_EMAIL.lower(),
        role=UserRole.SYSADMIN,
    )

    session.add(sysadmin)
    await session.commit()
