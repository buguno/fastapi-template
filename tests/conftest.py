import logging
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from factory.declarations import LazyAttribute, Sequence
from factory.helpers import make_factory
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.postgres import PostgresContainer

from app.database import get_session
from app.enums import UserRole
from app.main import app
from app.models import User, table_registry
from app.rate_limit import limiter
from app.security import pwd_context

UserFactory = make_factory(
    User,
    username=Sequence(lambda n: f'test{n}'),
    email=LazyAttribute(lambda obj: f'{obj.username}@test.com'),
    password=LazyAttribute(lambda obj: f'{obj.username}!secret'),
)


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    limiter.reset()


@pytest.fixture(autouse=True)
def mute_app_stream_handlers():
    handlers = logging.getLogger('app').handlers

    for handler in handlers:
        handler.setLevel(logging.CRITICAL)

    yield

    for handler in handlers:
        handler.setLevel(logging.NOTSET)


@pytest.fixture(scope='session')
def faker_session_locale():
    return ['pt_BR']


@pytest.fixture
def client(session, monkeypatch):
    async def no_seed(_session):
        return None

    monkeypatch.setattr('app.main.seed_sysadmin', no_seed)

    def get_session_override():
        return session

    with TestClient(app) as client:
        app.dependency_overrides[get_session] = get_session_override
        yield client

    app.dependency_overrides.clear()


@pytest.fixture(scope='session')
def engine():
    with PostgresContainer('postgres:19', driver='psycopg') as postgres:
        _engine = create_async_engine(postgres.get_connection_url())
        yield _engine


@pytest_asyncio.fixture
async def session(engine):
    async with engine.begin() as conn:
        await conn.run_sync(table_registry.metadata.create_all)

    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(table_registry.metadata.drop_all)


@contextmanager
def _mock_db_time(*, model, time=datetime(2024, 1, 1, tzinfo=UTC)):

    def fake_time_hook(mapper, connection, target):
        if hasattr(target, 'created_at'):
            target.created_at = time
        if hasattr(target, 'updated_at'):
            target.updated_at = time

    event.listen(model, 'before_insert', fake_time_hook)

    yield time

    event.remove(model, 'before_insert', fake_time_hook)


@pytest.fixture
def mock_db_time():
    return _mock_db_time


@pytest_asyncio.fixture
async def user(session, faker):
    password = faker.password()
    user = UserFactory(password=pwd_context.hash(password))

    session.add(user)
    await session.commit()
    await session.refresh(user)

    user.clean_password = password

    return user


@pytest_asyncio.fixture
async def other_user(session, faker):
    password = faker.password()
    user = UserFactory(password=pwd_context.hash(password))

    session.add(user)
    await session.commit()
    await session.refresh(user)

    user.clean_password = password

    return user


@pytest_asyncio.fixture
async def users(session):
    users = [UserFactory.build() for _ in range(4)]

    for user in users:
        user.password = pwd_context.hash(user.password)

    session.add_all(users)
    await session.commit()

    for user in users:
        await session.refresh(user)

    return users


@pytest.fixture
def token(client, user):
    response = client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )
    return response.json()['access_token']


@pytest_asyncio.fixture
async def sysadmin(session, faker):
    password = faker.password()
    sysadmin = UserFactory(
        password=pwd_context.hash(password), role=UserRole.SYSADMIN
    )

    session.add(sysadmin)
    await session.commit()
    await session.refresh(sysadmin)

    sysadmin.clean_password = password

    return sysadmin


@pytest.fixture
def sysadmin_token(client, sysadmin):
    response = client.post(
        '/v1/auth/token',
        data={'username': sysadmin.email, 'password': sysadmin.clean_password},
    )
    return response.json()['access_token']


@pytest_asyncio.fixture
async def other_sysadmin(session, faker):
    other = UserFactory(
        password=pwd_context.hash(faker.password()), role=UserRole.SYSADMIN
    )

    session.add(other)
    await session.commit()
    await session.refresh(other)

    return other
