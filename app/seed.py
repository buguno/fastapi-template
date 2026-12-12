from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.models.user import User
from app.security import get_password_hash_async
from app.settings import settings

SEED_LOCK_KEY = 7_207_001


async def seed_sysadmin(session: AsyncSession) -> None:
    await session.execute(
        text('SELECT pg_advisory_xact_lock(:key)'), {'key': SEED_LOCK_KEY}
    )

    sysadmin_exists = await session.scalar(
        select(User).where(User.role == UserRole.SYSADMIN)
    )

    if sysadmin_exists:
        return

    sysadmin = User(
        username=settings.SYSADMIN_USERNAME.lower(),
        password=await get_password_hash_async(settings.SYSADMIN_PASSWORD),
        email=settings.SYSADMIN_EMAIL.lower(),
        role=UserRole.SYSADMIN,
    )

    session.add(sysadmin)
    await session.commit()
