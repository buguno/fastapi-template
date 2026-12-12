import asyncio
from http import HTTPStatus

from sqlalchemy.exc import OperationalError

from app.settings import settings


def test_health_ok(client):
    response = client.get('/health')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'status': 'ok'}


def test_health_returns_503_when_database_is_down(
    client, session, monkeypatch
):
    async def boom(*args, **kwargs):
        raise OperationalError('SELECT 1', {}, Exception('down'))

    monkeypatch.setattr(session, 'execute', boom)

    response = client.get('/health')

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.json() == {'status': 'unavailable'}


def test_health_returns_503_when_the_database_is_too_slow(
    client, session, monkeypatch
):
    async def hang(*args, **kwargs):
        await asyncio.sleep(5)

    monkeypatch.setattr(session, 'execute', hang)
    monkeypatch.setattr(settings, 'HEALTH_CHECK_TIMEOUT_SECONDS', 0.05)

    response = client.get('/health')

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.json() == {'status': 'unavailable'}
