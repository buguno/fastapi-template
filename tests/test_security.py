from http import HTTPStatus

import pytest
from freezegun import freeze_time
from jwt import decode

from app.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    get_password_hash_async,
    pwd_context,
    verify_password_async,
)
from app.settings import settings


def test_jwt():
    data = {'test': 'test'}
    token = create_access_token(data)

    decoded = decode(token, settings.SECRET_KEY, algorithms=['HS256'])

    assert decoded['test'] == data['test']
    assert 'exp' in decoded


def test_jwt_invalid_token(client):
    response = client.delete(
        '/users/1', headers={'Authorization': 'Bearer token-invalido'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_jwt_token_without_subject(client):
    token = create_access_token({'test': 'test'})

    response = client.delete(
        '/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_jwt_token_with_unknown_subject(client):
    token = create_access_token({'sub': '999999'})

    response = client.delete(
        '/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_token_expired_after_time(client, user, faker):
    with freeze_time('2023-07-14 12:00:00'):
        response = client.post(
            '/auth/token',
            data={'username': user.email, 'password': user.clean_password},
        )
        assert response.status_code == HTTPStatus.OK
        token = response.json()['access_token']

    with freeze_time('2023-07-14 12:31:00'):
        response = client.put(
            f'/users/{user.id}',
            headers={'Authorization': f'Bearer {token}'},
            json={
                'username': faker.user_name(),
                'email': faker.email(),
                'password': faker.password(),
            },
        )

        assert response.status_code == HTTPStatus.UNAUTHORIZED
        assert response.json() == {'detail': 'Could not validate credentials'}


def test_jwt_token_with_non_numeric_subject(client, faker):
    token = create_access_token({'sub': faker.email()})

    response = client.delete(
        '/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_invalid_credentials_sends_www_authenticate_header(client):
    response = client.delete(
        '/users/1', headers={'Authorization': 'Bearer token-invalido'}
    )

    assert response.headers['WWW-Authenticate'] == 'Bearer'


def test_token_subject_is_user_id(client, user):
    response = client.post(
        '/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )
    decoded = decode(
        response.json()['access_token'],
        settings.SECRET_KEY,
        algorithms=['HS256'],
    )

    assert decoded['sub'] == str(user.id)


@pytest.mark.asyncio
async def test_async_hash_round_trip():
    hashed = await get_password_hash_async('secret-123')

    assert pwd_context.verify('secret-123', hashed)
    assert await verify_password_async('secret-123', hashed)
    assert not await verify_password_async('wrong', hashed)


@pytest.mark.asyncio
async def test_dummy_hash_never_matches():
    assert not await verify_password_async(
        'dummy-password!', DUMMY_PASSWORD_HASH
    )
