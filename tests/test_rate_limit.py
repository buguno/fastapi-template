from http import HTTPStatus

from app.settings import settings


def allowed(limit: str) -> int:
    return int(limit.split('/', maxsplit=1)[0])


def test_general_limit_applies_to_every_route(client):
    for _ in range(allowed(settings.RATE_LIMIT_DEFAULT)):
        client.post('/v1/auth/refresh')

    response = client.post('/v1/auth/refresh')

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json() == {'detail': 'Too many requests, try again later'}
    assert int(response.headers['Retry-After']) >= 1


def test_health_is_exempt_from_every_limit(client):
    for _ in range(allowed(settings.RATE_LIMIT_DEFAULT) + 1):
        response = client.get('/health')

        assert response.status_code == HTTPStatus.OK


def test_signup_has_its_own_stricter_limit(client, user, faker):
    payload = {
        'username': user.username,
        'email': user.email,
        'password': faker.password(),
    }

    for _ in range(allowed(settings.SIGNUP_RATE_LIMIT)):
        # Duplicates answer 409 before hashing, so the test stays fast.
        response = client.post('/v1/users', json=payload)
        assert response.status_code == HTTPStatus.CONFLICT

    response = client.post('/v1/users', json=payload)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_signup_limit_is_below_the_general_limit():
    assert allowed(settings.SIGNUP_RATE_LIMIT) < allowed(
        settings.RATE_LIMIT_DEFAULT
    )


def test_login_limit_is_below_the_general_limit():
    assert allowed(settings.LOGIN_RATE_LIMIT) < allowed(
        settings.RATE_LIMIT_DEFAULT
    )
