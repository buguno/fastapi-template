from http import HTTPStatus

from freezegun import freeze_time

from app.security import DUMMY_PASSWORD_HASH
from app.services import auth


def test_get_token(client, user):
    response = client.post(
        '/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )
    token = response.json()

    assert response.status_code == HTTPStatus.OK
    assert 'access_token' in token
    assert 'token_type' in token


def test_get_token_with_unknown_email(client, user, faker):
    response = client.post(
        '/auth/token',
        data={'username': faker.email(), 'password': user.clean_password},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Incorrect email or password'}


def test_get_token_with_wrong_password(client, user, faker):
    response = client.post(
        '/auth/token',
        data={'username': user.email, 'password': faker.password()},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Incorrect email or password'}


def test_refresh_token(client, token):
    response = client.post(
        '/auth/refresh',
        headers={'Authorization': f'Bearer {token}'},
    )

    assert response.status_code == HTTPStatus.OK
    assert 'access_token' in response.json()
    assert response.json()['token_type'] == 'bearer'


def test_refresh_token_without_credentials(client):
    response = client.post('/auth/refresh')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_refresh_token_expired_does_not_renew(client, user):
    with freeze_time('2023-07-14 12:00:00'):
        response = client.post(
            '/auth/token',
            data={'username': user.email, 'password': user.clean_password},
        )
        token = response.json()['access_token']

    with freeze_time('2023-07-14 12:31:00'):
        response = client.post(
            '/auth/refresh',
            headers={'Authorization': f'Bearer {token}'},
        )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_get_token_with_email_in_different_case(client, user):
    response = client.post(
        '/auth/token',
        data={
            'username': user.email.upper(),
            'password': user.clean_password,
        },
    )

    assert response.status_code == HTTPStatus.OK


def test_login_verifies_a_hash_even_for_unknown_email(
    client, monkeypatch, faker
):
    verified = []
    real_verify = auth.verify_password_async

    async def spy(plain, hashed):
        verified.append(hashed)
        return await real_verify(plain, hashed)

    monkeypatch.setattr(auth, 'verify_password_async', spy)

    response = client.post(
        '/auth/token',
        data={'username': faker.email(), 'password': faker.password()},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert verified == [DUMMY_PASSWORD_HASH]
