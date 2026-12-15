import secrets
from http import HTTPStatus

import pytest
from freezegun import freeze_time

from app.models.user import User
from app.security import DUMMY_PASSWORD_HASH, pwd_context
from app.services import auth
from app.settings import settings


def test_get_token(client, user):
    response = client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )
    token = response.json()

    assert response.status_code == HTTPStatus.OK
    assert 'access_token' in token
    assert 'token_type' in token


def test_get_token_with_unknown_email(client, user, faker):
    response = client.post(
        '/v1/auth/token',
        data={'username': faker.email(), 'password': user.clean_password},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Incorrect email or password'}


def test_get_token_with_wrong_password(client, user, faker):
    response = client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': faker.password()},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Incorrect email or password'}


def login(client, user):
    response = client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )
    return response.json()


def test_login_returns_access_and_refresh_tokens(client, user):
    tokens = login(client, user)

    assert tokens['access_token'] != tokens['refresh_token']
    assert tokens['token_type'] == 'bearer'


def test_refresh_with_refresh_token(client, user):
    tokens = login(client, user)

    response = client.post(
        '/v1/auth/refresh',
        headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
    )

    assert response.status_code == HTTPStatus.OK
    assert {'access_token', 'refresh_token'} <= response.json().keys()
    assert response.json()['token_type'] == 'bearer'


def test_refresh_rejects_access_token(client, token):
    response = client.post(
        '/v1/auth/refresh', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Could not validate credentials'}


def test_refresh_token_without_credentials(client):
    response = client.post('/v1/auth/refresh')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_refresh_works_after_access_token_expired(client, user):
    with freeze_time('2023-07-14 12:00:00'):
        tokens = login(client, user)

    with freeze_time('2023-07-14 13:00:00'):
        response = client.post(
            '/v1/auth/refresh',
            headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
        )

    assert response.status_code == HTTPStatus.OK


def test_refresh_token_expires(client, user):
    with freeze_time('2023-07-14 12:00:00'):
        tokens = login(client, user)

    with freeze_time('2023-07-22 12:00:00'):
        response = client.post(
            '/v1/auth/refresh',
            headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
        )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_password_change_invalidates_old_tokens(client, user, faker):
    tokens = login(client, user)
    headers = {'Authorization': f'Bearer {tokens["access_token"]}'}

    client.patch(
        f'/v1/users/{user.id}',
        headers=headers,
        json={
            'password': faker.password(),
            'current_password': user.clean_password,
        },
    )

    assert (
        client.delete(f'/v1/users/{user.id}', headers=headers).status_code
        == HTTPStatus.UNAUTHORIZED
    )
    assert (
        client.post(
            '/v1/auth/refresh',
            headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
        ).status_code
        == HTTPStatus.UNAUTHORIZED
    )


def test_patch_without_password_keeps_tokens_valid(client, user, token, faker):
    headers = {'Authorization': f'Bearer {token}'}

    client.patch(
        f'/v1/users/{user.id}',
        headers=headers,
        json={'username': faker.user_name()},
    )

    response = client.patch(
        f'/v1/users/{user.id}',
        headers=headers,
        json={'username': faker.user_name()},
    )

    assert response.status_code == HTTPStatus.OK


def test_get_token_with_email_in_different_case(client, user):
    response = client.post(
        '/v1/auth/token',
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
        '/v1/auth/token',
        data={'username': faker.email(), 'password': faker.password()},
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert verified == [DUMMY_PASSWORD_HASH]


def attempt_login(client, identifier, password=None):
    password = password or secrets.token_urlsafe(12)

    return client.post(
        '/v1/auth/token', data={'username': identifier, 'password': password}
    )


def allowed_attempts():
    return int(settings.LOGIN_RATE_LIMIT.split('/')[0])


def test_login_is_blocked_after_too_many_attempts(client, user):
    for _ in range(allowed_attempts()):
        attempt_login(client, user.email)

    response = attempt_login(client, user.email, user.clean_password)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json() == {'detail': 'Too many requests, try again later'}
    assert int(response.headers['Retry-After']) >= 1


def test_attempts_below_the_limit_are_allowed(client, user):
    for _ in range(allowed_attempts() - 1):
        attempt_login(client, user.email)

    response = attempt_login(client, user.email, user.clean_password)

    assert response.status_code == HTTPStatus.OK


def test_get_token_with_username(client, user):
    response = attempt_login(client, user.username, user.clean_password)

    assert response.status_code == HTTPStatus.OK
    assert 'access_token' in response.json()


def test_get_token_with_username_in_different_case(client, user):
    response = attempt_login(
        client, user.username.upper(), user.clean_password
    )

    assert response.status_code == HTTPStatus.OK


def test_get_token_with_unknown_username(client, user):
    response = attempt_login(client, 'nobody-here', user.clean_password)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {'detail': 'Incorrect email or password'}


@pytest.mark.asyncio
async def test_username_that_looks_like_an_email_cannot_shadow_it(
    client, user, session, faker
):
    # An `@` always selects the email column, so a username equal to
    # someone else's email never captures that person's login.
    session.add(
        User(
            username=user.email,
            email=faker.email(),
            password=pwd_context.hash('attacker-password'),
        )
    )
    await session.commit()

    response = attempt_login(client, user.email, user.clean_password)

    assert response.status_code == HTTPStatus.OK


def test_rate_limit_counts_per_client_not_per_email(client, user):
    for index in range(allowed_attempts()):
        attempt_login(client, f'nobody{index}@x.com')

    response = attempt_login(client, user.email, user.clean_password)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_logout_revokes_every_session_of_the_user(client, user):
    first = login(client, user)
    second = login(client, user)

    response = client.post(
        '/v1/auth/logout',
        headers={'Authorization': f'Bearer {first["access_token"]}'},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'message': 'Logged out'}
    for tokens in (first, second):
        assert (
            client.get(
                f'/v1/users/{user.id}',
                headers={'Authorization': f'Bearer {tokens["access_token"]}'},
            ).status_code
            == HTTPStatus.UNAUTHORIZED
        )
        assert (
            client.post(
                '/v1/auth/refresh',
                headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
            ).status_code
            == HTTPStatus.UNAUTHORIZED
        )


def test_logout_needs_an_access_token(client, user):
    tokens = login(client, user)

    assert (
        client.post('/v1/auth/logout').status_code == HTTPStatus.UNAUTHORIZED
    )
    assert (
        client.post(
            '/v1/auth/logout',
            headers={'Authorization': f'Bearer {tokens["refresh_token"]}'},
        ).status_code
        == HTTPStatus.UNAUTHORIZED
    )


def test_user_can_log_in_again_after_logout(client, user):
    tokens = login(client, user)
    client.post(
        '/v1/auth/logout',
        headers={'Authorization': f'Bearer {tokens["access_token"]}'},
    )

    assert login(client, user)['access_token']
