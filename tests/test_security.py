from http import HTTPStatus

import pytest
from freezegun import freeze_time
from jwt import decode, encode

from app.enums import TokenType
from app.security import (
    DUMMY_PASSWORD_HASH,
    create_token,
    get_password_hash_async,
    pwd_context,
    verify_password_async,
)
from app.settings import settings


def forge(**claims):
    """Sign an arbitrary payload with the real key, to test rejections."""
    return encode(claims, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def bearer(token):
    return {'Authorization': f'Bearer {token}'}


def test_create_token_sets_fixed_claims():
    user_id = 7
    token_version = 3
    token = create_token(user_id, token_version, TokenType.ACCESS)

    decoded = decode(token, settings.SECRET_KEY, algorithms=['HS256'])

    assert decoded['sub'] == str(user_id)
    assert decoded['type'] == 'access'
    assert decoded['ver'] == token_version
    assert {'iat', 'exp'} <= decoded.keys()


def test_refresh_token_lives_longer_than_access_token():
    access = decode(
        create_token(1, 0, TokenType.ACCESS),
        settings.SECRET_KEY,
        algorithms=['HS256'],
    )
    refresh = decode(
        create_token(1, 0, TokenType.REFRESH),
        settings.SECRET_KEY,
        algorithms=['HS256'],
    )

    assert refresh['exp'] - refresh['iat'] > access['exp'] - access['iat']


def test_jwt_invalid_token(client):
    response = client.delete(
        '/v1/users/1', headers={'Authorization': 'Bearer token-invalido'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_jwt_token_without_subject(client):
    token = forge(type='access', ver=0)

    response = client.delete(
        '/v1/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_jwt_token_with_unknown_subject(client):
    token = create_token(999999, 0, TokenType.ACCESS)

    response = client.delete(
        '/v1/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_token_expired_after_time(client, user, faker):
    with freeze_time('2023-07-14 12:00:00'):
        response = client.post(
            '/v1/auth/token',
            data={'username': user.email, 'password': user.clean_password},
        )
        assert response.status_code == HTTPStatus.OK
        token = response.json()['access_token']

    with freeze_time('2023-07-14 12:31:00'):
        response = client.put(
            f'/v1/users/{user.id}',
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
    token = forge(sub=faker.email(), type='access', ver=0)

    response = client.delete(
        '/v1/users/1', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_invalid_credentials_sends_www_authenticate_header(client):
    response = client.delete(
        '/v1/users/1', headers={'Authorization': 'Bearer token-invalido'}
    )

    assert response.headers['WWW-Authenticate'] == 'Bearer'


def test_token_subject_is_user_id(client, user):
    response = client.post(
        '/v1/auth/token',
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


@pytest.mark.parametrize('missing', ['type', 'ver'])
def test_token_missing_claim_is_rejected(client, user, missing):
    claims = {'sub': str(user.id), 'type': 'access', 'ver': 0}
    del claims[missing]

    response = client.delete(
        f'/v1/users/{user.id}', headers=bearer(forge(**claims))
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_refresh_token_cannot_be_used_as_access_token(client, user):
    token = create_token(user.id, user.token_version, TokenType.REFRESH)

    response = client.delete(f'/v1/users/{user.id}', headers=bearer(token))

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_token_with_stale_version_is_rejected(client, user):
    token = create_token(user.id, user.token_version + 1, TokenType.ACCESS)

    response = client.delete(f'/v1/users/{user.id}', headers=bearer(token))

    assert response.status_code == HTTPStatus.UNAUTHORIZED
