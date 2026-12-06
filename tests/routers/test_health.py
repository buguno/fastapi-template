from http import HTTPStatus

from sqlalchemy.exc import OperationalError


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
