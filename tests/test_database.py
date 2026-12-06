import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models.user import User


@pytest.mark.asyncio
async def test_get_session_yields_and_closes_an_async_session():
    session_generator = get_session()
    session = await anext(session_generator)

    assert isinstance(session, AsyncSession)
    assert session.is_active

    with pytest.raises(StopAsyncIteration):
        await anext(session_generator)


@pytest.mark.asyncio
async def test_database_rejects_uppercase_email(session):
    session.add(User(username='upper', email='Upper@Test.com', password='x'))

    with pytest.raises(IntegrityError, match='ck_users_email_lowercase'):
        await session.commit()


@pytest.mark.asyncio
async def test_database_rejects_uppercase_username(session):
    session.add(User(username='Upper', email='upper@test.com', password='x'))

    with pytest.raises(IntegrityError, match='ck_users_username_lowercase'):
        await session.commit()
