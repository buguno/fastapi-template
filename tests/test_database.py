from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.exceptions import UserAlreadyExists
from app.main import app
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


@pytest.fixture
def real_session_client(engine, session, monkeypatch):
    """Client that uses the real `get_session`, so commits really happen."""

    async def no_seed(_session):
        return None

    monkeypatch.setattr('app.main.seed_sysadmin', no_seed)
    monkeypatch.setattr('app.database.engine', engine)

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def signup_payload(faker):
    return {
        'username': faker.user_name(),
        'email': faker.email(),
        'password': faker.password(),
    }


@pytest.mark.asyncio
async def test_request_is_committed_when_it_succeeds(
    real_session_client, session, faker
):
    payload = signup_payload(faker)

    response = real_session_client.post('/v1/users', json=payload)

    assert response.status_code == HTTPStatus.CREATED
    saved = await session.scalar(
        select(User).where(User.email == payload['email'])
    )
    assert saved is not None


@pytest.mark.asyncio
async def test_failed_commit_is_not_reported_as_success(
    real_session_client, session, faker, monkeypatch
):
    async def boom(self):
        raise RuntimeError('commit failed')

    monkeypatch.setattr(AsyncSession, 'commit', boom)
    payload = signup_payload(faker)

    response = real_session_client.post('/v1/users', json=payload)

    # The commit runs before the response is sent, so the client must not
    # be told that the user was created.
    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.json() == {'detail': 'Internal server error'}
    assert 'X-Request-ID' in response.headers
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    saved = await session.scalar(
        select(User).where(User.email == payload['email'])
    )
    assert saved is None


@pytest.mark.asyncio
async def test_domain_error_rolls_back_the_request(
    real_session_client, session, faker, monkeypatch
):
    async def write_then_fail(db_session, data):
        db_session.add(
            User(
                username=data.username,
                email=data.email,
                password='irrelevant',
            )
        )
        await db_session.flush()
        raise UserAlreadyExists()

    monkeypatch.setattr(
        'app.routers.users.user_service.create_user', write_then_fail
    )
    payload = signup_payload(faker)

    response = real_session_client.post('/v1/users', json=payload)

    assert response.status_code == HTTPStatus.CONFLICT
    saved = await session.scalar(
        select(User).where(User.email == payload['email'])
    )
    assert saved is None
