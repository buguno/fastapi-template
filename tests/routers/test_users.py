from http import HTTPStatus

import pytest

from app.schemas.user import UserPublic
from app.settings import settings


def test_create_user(client, faker):
    username = faker.user_name()
    password = faker.password()
    email = faker.email()

    response = client.post(
        '/v1/users',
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
        'role': 'USER',
    }


def test_read_users_without_credentials(client):
    response = client.get('/v1/users')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_read_users_as_regular_user_is_forbidden(client, token):
    response = client.get(
        '/v1/users', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json() == {'detail': 'Not enough permissions'}


def test_read_users_as_sysadmin(client, sysadmin, sysadmin_token, user):
    response = client.get(
        '/v1/users', headers={'Authorization': f'Bearer {sysadmin_token}'}
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'users': [
            UserPublic.model_validate(item).model_dump()
            for item in (sysadmin, user)
        ],
        'total': 2,
        'offset': 0,
        'limit': 100,
    }


def test_read_users_with_pagination(client, sysadmin_token, users):
    offset, limit = 1, 2

    response = client.get(
        f'/v1/users?offset={offset}&limit={limit}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.OK
    ids = [item['id'] for item in response.json()['users']]
    assert ids == sorted(ids)
    assert len(ids) == limit


@pytest.mark.parametrize(
    'query', ['offset=-1', 'limit=0', 'limit=101', 'limit=abc']
)
def test_read_users_with_invalid_pagination(client, sysadmin_token, query):
    response = client.get(
        f'/v1/users?{query}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_update_user(client, user, token, faker):
    username = faker.user_name()
    email = faker.email()
    password = faker.password()

    response = client.put(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'username': username,
            'email': email,
            'password': password,
            'current_password': user.clean_password,
        },
    )
    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'username': username,
        'email': email,
        'id': user.id,
        'role': 'USER',
    }


def test_update_integrity_error(client, user, token, faker):
    username = faker.user_name()
    email = faker.email()
    password = faker.password()

    client.post(
        '/v1/users',
        json={
            'username': username,
            'email': email,
            'password': password,
        },
    )

    response_update = client.put(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'username': username,
            'email': user.email,
            'password': password,
            'current_password': user.clean_password,
        },
    )

    assert response_update.status_code == HTTPStatus.CONFLICT
    assert response_update.json() == {
        'detail': 'Username or email already exists'
    }


def delete_with_password(client, user_id, token, current_password):
    return client.delete(
        f'/v1/users/{user_id}',
        headers={
            'Authorization': f'Bearer {token}',
            'X-Current-Password': current_password,
        },
    )


def test_delete_user(client, user, token):
    response = delete_with_password(
        client, user.id, token, user.clean_password
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'message': 'User deleted'}


def test_create_user_duplicated_returns_conflict(client, user, faker):
    response = client.post(
        '/v1/users',
        json={
            'username': user.username,
            'email': user.email,
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


def test_patch_user_changes_only_sent_fields(client, user, token, faker):
    username = faker.user_name()

    response = client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'username': username},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        'username': username,
        'email': user.email,
        'id': user.id,
        'role': 'USER',
    }


def test_patch_user_password_keeps_login_working(client, user, token, faker):
    new_password = faker.password()

    client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'password': new_password,
            'current_password': user.clean_password,
        },
    )
    response = client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': new_password},
    )

    assert response.status_code == HTTPStatus.OK


def test_patch_user_from_another_user_is_forbidden(
    client, user, other_user, token
):
    response = client.patch(
        f'/v1/users/{other_user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'username': 'hacked'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_sysadmin_can_update_another_user(client, sysadmin_token, user, faker):
    username = faker.user_name()

    response = client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'username': username},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()['username'] == username


def test_sysadmin_can_delete_another_user(client, sysadmin_token, user):
    response = client.delete(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.OK


def test_delete_last_sysadmin_returns_conflict(
    client, sysadmin, sysadmin_token
):
    response = delete_with_password(
        client, sysadmin.id, sysadmin_token, sysadmin.clean_password
    )

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Cannot delete the last sysadmin'}


def test_create_user_lowercases_email(client, faker):
    response = client.post(
        '/v1/users',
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
        '/v1/users',
        json={
            'username': faker.user_name(),
            'email': user.email.upper(),
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.CONFLICT


def test_patch_user_lowercases_email(client, user, token):
    response = client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'email': 'NEW@Test.com',
            'current_password': user.clean_password,
        },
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

    response = client.post('/v1/users', json=payload)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_patch_user_rejects_short_password(client, user, token):
    response = client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'password': 'short'},
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_create_user_lowercases_and_strips_username(client, faker):
    response = client.post(
        '/v1/users',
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
        '/v1/users',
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

    response = client.post('/v1/users', json=payload)

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Username or email already exists'}


def test_password_change_without_current_password_is_forbidden(
    client, user, token, faker
):
    response = client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'password': faker.password()},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json() == {
        'detail': 'Current password is missing or incorrect'
    }


def test_wrong_current_password_does_not_end_the_session(
    client, user, token, faker
):
    headers = {'Authorization': f'Bearer {token}'}

    response = client.patch(
        f'/v1/users/{user.id}',
        headers=headers,
        json={'password': faker.password(), 'current_password': 'wrong-pass'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert 'WWW-Authenticate' not in response.headers
    assert (
        client.patch(
            f'/v1/users/{user.id}',
            headers=headers,
            json={'username': 'still-in'},
        ).status_code
        == HTTPStatus.OK
    )


def test_put_without_current_password_is_forbidden(client, user, token, faker):
    response = client.put(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'username': user.username,
            'email': user.email,
            'password': faker.password(),
        },
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_account_changes_have_a_strict_rate_limit(client, user, token, faker):
    headers = {'Authorization': f'Bearer {token}'}
    allowed = int(settings.ACCOUNT_CHANGE_RATE_LIMIT.split('/')[0])

    for _ in range(allowed):
        client.patch(
            f'/v1/users/{user.id}',
            headers=headers,
            json={'password': faker.password(), 'current_password': 'guess'},
        )

    response = client.patch(
        f'/v1/users/{user.id}',
        headers=headers,
        json={'password': faker.password(), 'current_password': 'guess'},
    )

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_get_own_user(client, user, token):
    response = client.get(
        f'/v1/users/{user.id}', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()['id'] == user.id


def test_get_another_user_is_forbidden(client, other_user, token):
    response = client.get(
        f'/v1/users/{other_user.id}',
        headers={'Authorization': f'Bearer {token}'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_sysadmin_gets_any_user(client, user, sysadmin_token):
    response = client.get(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.OK


def test_get_unknown_user_as_sysadmin(client, sysadmin_token):
    response = client.get(
        '/v1/users/999999',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.NOT_FOUND


def test_sysadmin_promotes_a_user(client, user, sysadmin_token):
    response = client.put(
        f'/v1/users/{user.id}/role',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'role': 'SYSADMIN'},
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()['role'] == 'SYSADMIN'


def test_regular_user_cannot_change_roles(client, user, token):
    response = client.put(
        f'/v1/users/{user.id}/role',
        headers={'Authorization': f'Bearer {token}'},
        json={'role': 'SYSADMIN'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_change_role_of_unknown_user(client, sysadmin_token):
    response = client.put(
        '/v1/users/999999/role',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'role': 'USER'},
    )

    assert response.status_code == HTTPStatus.NOT_FOUND


def test_change_role_rejects_unknown_role(client, user, sysadmin_token):
    response = client.put(
        f'/v1/users/{user.id}/role',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'role': 'ROOT'},
    )

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_last_sysadmin_cannot_be_demoted(client, sysadmin, sysadmin_token):
    response = client.put(
        f'/v1/users/{sysadmin.id}/role',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
        json={'role': 'USER'},
    )

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {'detail': 'Cannot demote the last sysadmin'}


def test_sysadmin_cannot_delete_another_sysadmin(
    client, other_sysadmin, sysadmin_token
):
    response = client.delete(
        f'/v1/users/{other_sysadmin.id}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_demote_then_delete_another_sysadmin(
    client, other_sysadmin, sysadmin_token
):
    headers = {'Authorization': f'Bearer {sysadmin_token}'}

    client.put(
        f'/v1/users/{other_sysadmin.id}/role',
        headers=headers,
        json={'role': 'USER'},
    )
    response = client.delete(f'/v1/users/{other_sysadmin.id}', headers=headers)

    assert response.status_code == HTTPStatus.OK


def test_total_counts_every_user_not_just_the_page(
    client, sysadmin_token, users
):
    offset, limit = 1, 2

    response = client.get(
        f'/v1/users?offset={offset}&limit={limit}',
        headers={'Authorization': f'Bearer {sysadmin_token}'},
    )

    body = response.json()
    assert len(body['users']) == limit
    assert body['total'] == len(users) + 1
    assert (body['offset'], body['limit']) == (offset, limit)


def test_delete_own_account_without_password_is_forbidden(
    client, user, token, session
):
    response = client.delete(
        f'/v1/users/{user.id}', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json() == {
        'detail': 'Current password is missing or incorrect'
    }


def test_delete_own_account_with_wrong_password_keeps_it(
    client, user, token, faker
):
    response = delete_with_password(client, user.id, token, faker.password())

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert (
        client.get(
            f'/v1/users/{user.id}',
            headers={'Authorization': f'Bearer {token}'},
        ).status_code
        == HTTPStatus.OK
    )


def test_delete_own_account_has_the_strict_rate_limit(
    client, user, token, faker
):
    allowed = int(settings.ACCOUNT_CHANGE_RATE_LIMIT.split('/')[0])

    for _ in range(allowed):
        delete_with_password(client, user.id, token, faker.password())

    response = delete_with_password(client, user.id, token, faker.password())

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS


def test_delete_sends_no_body(client, user, token):
    response = delete_with_password(
        client, user.id, token, user.clean_password
    )

    assert response.status_code == HTTPStatus.OK
    assert response.request.content == b''


def test_delete_ignores_a_password_sent_in_the_body(client, user, token):
    response = client.request(
        'DELETE',
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={'current_password': user.clean_password},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_read_me(client, user, token):
    response = client.get(
        '/v1/users/me', headers={'Authorization': f'Bearer {token}'}
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == UserPublic.model_validate(user).model_dump()


def test_read_me_as_sysadmin_shows_the_role(client, sysadmin_token):
    response = client.get(
        '/v1/users/me', headers={'Authorization': f'Bearer {sysadmin_token}'}
    )

    assert response.json()['role'] == 'SYSADMIN'


def test_read_me_without_credentials(client):
    assert client.get('/v1/users/me').status_code == HTTPStatus.UNAUTHORIZED


def test_collection_routes_answer_without_a_trailing_slash(
    client, sysadmin_token, faker
):
    headers = {'Authorization': f'Bearer {sysadmin_token}'}
    client.follow_redirects = False

    listed = client.get('/v1/users', headers=headers)
    created = client.post(
        '/v1/users',
        json={
            'username': faker.user_name(),
            'email': faker.email(),
            'password': faker.password(),
        },
    )

    assert listed.status_code == HTTPStatus.OK
    assert created.status_code == HTTPStatus.CREATED


def test_the_slash_form_redirects_to_the_canonical_path(client):
    client.follow_redirects = False

    response = client.get('/v1/users/')

    assert response.status_code == HTTPStatus.TEMPORARY_REDIRECT
    assert response.headers['location'].endswith('/v1/users')


def test_schema_lists_the_collection_route_without_a_slash(client):
    paths = client.get('/openapi.json').json()['paths']

    assert '/v1/users' in paths
    assert '/v1/users/me' in paths


@pytest.mark.parametrize('schema', ['UserReplace', 'UserUpdate'])
def test_openapi_explains_when_current_password_is_needed(client, schema):
    properties = client.get('/openapi.json').json()['components']['schemas'][
        schema
    ]['properties']

    assert 'Required to change your own password' in str(
        properties['current_password']
    )


def test_openapi_explains_when_the_delete_header_is_needed(client):
    operation = client.get('/openapi.json').json()['paths'][
        '/v1/users/{user_id}'
    ]['delete']
    password_header = next(
        parameter
        for parameter in operation['parameters']
        if parameter['name'] == 'X-Current-Password'
    )

    assert password_header['in'] == 'header'
    assert (
        'Required to delete your own account' in password_header['description']
    )
    assert password_header.get('required', False) is False
