from http import HTTPStatus

import pytest

from app.schemas.user import UserPublic


def test_create_user(client, faker):
    username = faker.user_name()
    password = faker.password()
    email = faker.email()

    response = client.post(
        '/users',
        json={
            'username': username,
            'email': email,
            'password': password,
        },
    )
    assert response.status_code == HTTPStatus.CREATED
    assert response.json() == {
        'username': username,
        'email': email,
        'id': 1,
    }


def test_read_users_without_credentials(client):
    response = client.get('/users/')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_read_users_as_regular_user_is_forbidden(client, token):
    response = client.get(
        '/users/', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json() == {'detail': 'Not enough permissions'}


def test_read_users_as_sysadmin(client, sysadmin, sysadmin_token, user):
    response = client.get(
        '/users/', headers={'Authorization': f'Bearer {sysadmin_token}'}
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'users': [
            UserPublic.model_validate(item).model_dump()
            for item in (sysadmin, user)
        ]
    }


def test_read_users_with_pagination(client, sysadmin_token, users):
    response = client.get(
        '/users/?offset=1&limit=2',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.OK
    ids = [item['id'] for item in response.json()['users']]
    assert ids == sorted(ids)
    assert len(ids) == 2  # noqa: PLR2004


@pytest.mark.parametrize(
    'query', ['offset=-1', 'limit=0', 'limit=101', 'limit=abc']
)
def test_read_users_with_invalid_pagination(client, sysadmin_token, query):
    response = client.get(
        f'/users/?{query}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_update_user(client, user, token, faker):
    username = faker.user_name()
    email = faker.email()
    password = faker.password()

    response = client.put(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'username': username,
            'email': email,
            'password': password,
        },
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'username': username,
        'email': email,
        'id': user.id,
    }


def test_update_integrity_error(client, user, token, faker):
    username = faker.user_name()
    email = faker.email()
    password = faker.password()

    client.post(
        '/users',
        json={
            'username': username,
            'email': email,
            'password': password,
        },
    )

    response_update = client.put(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'username': username,
            'email': user.email,
            'password': password,
        },
    )

    assert response_update.status_code == HTTPStatus.CONFLICT
    assert response_update.json() == {
        'detail': 'Username or email already exists'
    }


def test_delete_user(client, user, token):
    response = client.delete(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'message': 'User deleted'}


def test_create_user_duplicated_returns_conflict(client, user):
    response = client.post(
        '/users',
        json={
            'username': user.username,
            'email': user.email,
            'password': 'whatever',
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


def test_patch_user_changes_only_sent_fields(client, user, token, faker):
    username = faker.user_name()

    response = client.patch(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'username': username},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'username': username,
        'email': user.email,
        'id': user.id,
    }


def test_patch_user_password_keeps_login_working(client, user, token, faker):
    new_password = faker.password()

    client.patch(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'password': new_password},
    )
    response = client.post(
        '/auth/token',
        data={'username': user.email, 'password': new_password},
    )

    assert response.status_code == HTTPStatus.OK


def test_patch_user_from_another_user_is_forbidden(
    client, user, other_user, token
):
    response = client.patch(
        f'/users/{other_user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'username': 'hacked'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_sysadmin_can_update_another_user(client, sysadmin_token, user, faker):
    username = faker.user_name()

    response = client.patch(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'username': username},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()['username'] == username


def test_sysadmin_can_delete_another_user(client, sysadmin_token, user):
    response = client.delete(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.OK


def test_delete_last_sysadmin_returns_conflict(
    client, sysadmin, sysadmin_token
):
    response = client.delete(
        f'/users/{sysadmin.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Cannot delete the last sysadmin'}


def test_create_user_lowercases_email(client, faker):
    response = client.post(
        '/users',
        json={
            'username': faker.user_name(),
            'email': 'MiXeD@Test.COM',
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CREATED
    assert response.json()['email'] == 'mixed@test.com'


def test_create_user_with_email_differing_only_by_case_conflicts(
    client, user, faker
):
    response = client.post(
        '/users',
        json={
            'username': faker.user_name(),
            'email': user.email.upper(),
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


def test_patch_user_lowercases_email(client, user, token):
    response = client.patch(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'email': 'NEW@Test.com'},
    )

    assert response.json()['email'] == 'new@test.com'


@pytest.mark.parametrize(
    ('field', 'value'),
    [
        ('password', ''),
        ('password', 'short'),
        ('password', 'x' * 129),
        ('username', 'ab'),
        ('username', 'x' * 51),
        ('username', '   '),
    ],
)
def test_create_user_rejects_invalid_input(client, faker, field, value):
    payload = {
        'username': faker.user_name(),
        'email': faker.email(),
        'password': faker.password(),
    }
    payload[field] = value

    response = client.post('/users', json=payload)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_patch_user_rejects_short_password(client, user, token):
    response = client.patch(
        f'/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'password': 'short'},
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_create_user_lowercases_and_strips_username(client, faker):
    response = client.post(
        '/users',
        json={
            'username': '  MiXeD_Name ',
            'email': faker.email(),
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CREATED
    assert response.json()['username'] == 'mixed_name'


def test_create_user_with_username_differing_only_by_case_conflicts(
    client, user, faker
):
    response = client.post(
        '/users',
        json={
            'username': user.username.upper(),
            'email': faker.email(),
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


@pytest.mark.parametrize('field', ['username', 'email'])
def test_duplicate_message_does_not_reveal_which_field_collided(
    client, user, faker, field
):
    payload = {
        'username': faker.user_name(),
        'email': faker.email(),
        'password': faker.password(),
    }
    payload[field] = getattr(user, field)

    response = client.post('/users', json=payload)

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Username or email already exists'}
