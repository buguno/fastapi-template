import asyncio

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.models.user import User
from app.seed import seed_sysadmin
from app.settings import settings


@pytest.mark.asyncio
async def test_seed_sysadmin_creates_once(session):
    await seed_sysadmin(session)
    await seed_sysadmin(session)

    admins = (
        await session.scalars(
            select(User).where(User.role == UserRole.SYSADMIN)
        )
    ).all()

    assert len(admins) == 1
    assert admins[0].email == settings.SYSADMIN_EMAIL.lower()


@pytest.mark.asyncio
async def test_new_user_defaults_to_user_role(session, user):
    assert user.role == UserRole.USER


@pytest.mark.asyncio
async def test_concurrent_seeds_create_one_sysadmin(engine, session):
    async def run_seed():
        async with AsyncSession(engine, expire_on_commit=False) as own:
            await seed_sysadmin(own)

    await asyncio.gather(*(run_seed() for _ in range(4)))

    admins = (
        await session.scalars(
            select(User).where(User.role == UserRole.SYSADMIN)
        )
    ).all()
    assert len(admins) == 1
