import logging
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse, StreamingResponse
from starlette.routing import Route

from app.main import add_cors
from app.observability import (
    VALID_REQUEST_ID,
    RequestContextMiddleware,
    RequestIdFilter,
    SecurityHeadersMiddleware,
    audit,
    configure_logging,
    printable,
    request_id_var,
)
from app.settings import Settings


def hello(request):
    return PlainTextResponse('hello')


def tiny_app(production: bool) -> Starlette:
    app = Starlette(routes=[Route('/', hello)])
    app.add_middleware(SecurityHeadersMiddleware, production=production)

    return app


@pytest.fixture
def logs(caplog):
    caplog.set_level(logging.INFO, logger='app')

    return caplog


def test_every_response_carries_a_request_id(client):
    response = client.get('/health')

    assert VALID_REQUEST_ID.match(response.headers['X-Request-ID'])


def test_a_valid_incoming_request_id_is_kept(client):
    response = client.get('/health', headers={'X-Request-ID': 'trace-1234.ab'})

    assert response.headers['X-Request-ID'] == 'trace-1234.ab'


@pytest.mark.parametrize(
    'forged', ['short', 'has spaces in it', 'x' * 65, 'semi;colon-12345']
)
def test_an_unsafe_incoming_request_id_is_replaced(client, forged):
    response = client.get('/health', headers={'X-Request-ID': forged})

    assert response.headers['X-Request-ID'] != forged


def test_access_log_has_method_path_and_status_only(client, logs, faker):
    query_value = faker.password(special_chars=False)
    header_value = faker.password(special_chars=False)

    client.get(
        f'/health?secret={query_value}',
        headers={'Authorization': header_value},
    )

    line = next(r for r in logs.records if r.name == 'app.access')
    message = line.getMessage()
    assert 'GET /health 200' in message
    assert query_value not in message
    assert header_value not in message


def test_request_id_is_attached_to_log_records(client, logs):
    response = client.get('/health', headers={'X-Request-ID': 'trace-1234.ab'})

    line = next(r for r in logs.records if r.name == 'app.access')
    assert response.headers['X-Request-ID'] == 'trace-1234.ab'
    assert line.getMessage().startswith('GET /health')


def test_request_id_is_cleared_after_the_request(client):
    client.get('/health', headers={'X-Request-ID': 'trace-1234.ab'})

    assert request_id_var.get() == '-'


def test_audit_writes_one_structured_line(logs):
    audit('thing.happened', user_id=7, actor_id=1)

    record = next(r for r in logs.records if r.name == 'app.audit')
    assert record.getMessage() == 'thing.happened user_id=7 actor_id=1'


def test_login_attempts_are_audited_without_the_identifier(
    client, user, logs, faker
):
    client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': faker.password()},
    )
    client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )

    messages = [r.getMessage() for r in logs.records if r.name == 'app.audit']
    assert messages[0] == 'login.failed'
    assert messages[1] == f'login.succeeded user_id={user.id}'
    assert user.email not in ' '.join(messages)


def test_account_changes_are_audited_without_secrets(
    client, user, token, logs, faker
):
    new_password = faker.password()

    client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'password': new_password,
            'email': 'moved@test.com',
            'current_password': user.clean_password,
        },
    )

    text = ' '.join(r.getMessage() for r in logs.records)
    assert f'password.changed user_id={user.id} actor_id={user.id}' in text
    assert f'email.changed user_id={user.id} actor_id={user.id}' in text
    assert new_password not in text
    assert 'moved@test.com' not in text


def test_deleting_and_role_changes_are_audited(
    client, user, sysadmin, sysadmin_token, logs
):
    headers = {'Authorization': f'Bearer {sysadmin_token}'}

    client.put(
        f'/v1/users/{user.id}/role', headers=headers, json={'role': 'SYSADMIN'}
    )
    client.put(
        f'/v1/users/{user.id}/role', headers=headers, json={'role': 'USER'}
    )
    client.delete(f'/v1/users/{user.id}', headers=headers)

    text = ' '.join(r.getMessage() for r in logs.records)
    assert f'role.changed user_id={user.id} actor_id={sysadmin.id}' in text
    assert f'user.deleted user_id={user.id} actor_id={sysadmin.id}' in text


def test_refresh_and_signup_are_audited(client, user, logs, faker):
    client.post(
        '/v1/users',
        json={
            'username': faker.user_name(),
            'email': faker.email(),
            'password': faker.password(),
        },
    )

    text = ' '.join(r.getMessage() for r in logs.records)
    assert 'user.created user_id=' in text


def test_configure_logging_is_idempotent():
    handlers = list(logging.getLogger('app').handlers)

    configure_logging('INFO')
    configure_logging('INFO')

    assert logging.getLogger('app').handlers == handlers


def test_security_headers_outside_production():
    response = TestClient(tiny_app(production=False)).get('/')

    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['X-Frame-Options'] == 'DENY'
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    assert response.headers['Cache-Control'] == 'no-store'
    assert 'Strict-Transport-Security' not in response.headers
    assert 'Content-Security-Policy' not in response.headers


def test_security_headers_in_production():
    response = TestClient(tiny_app(production=True)).get('/')

    assert 'max-age=' in response.headers['Strict-Transport-Security']
    assert "default-src 'none'" in response.headers['Content-Security-Policy']


def test_security_headers_do_not_override_existing_ones():
    def cached(request):
        return PlainTextResponse('x', headers={'Cache-Control': 'max-age=60'})

    app = Starlette(routes=[Route('/', cached)])
    app.add_middleware(SecurityHeadersMiddleware, production=False)

    response = TestClient(app).get('/')

    assert response.headers['Cache-Control'] == 'max-age=60'


def preflight(client, origin):
    return client.options(
        '/ping',
        headers={
            'Origin': origin,
            'Access-Control-Request-Method': 'GET',
            'Access-Control-Request-Headers': 'Authorization',
        },
    )


def test_cors_is_off_without_origins():
    app = FastAPI()
    add_cors(app, [])

    assert not app.user_middleware


def test_cors_allows_only_the_listed_origins():
    app = FastAPI()
    add_cors(app, ['https://app.example.com'])
    client = TestClient(app)

    allowed = preflight(client, 'https://app.example.com')
    denied = preflight(client, 'https://evil.example.com')

    assert allowed.headers['access-control-allow-origin'] == (
        'https://app.example.com'
    )
    assert 'access-control-allow-origin' not in denied.headers
    assert 'access-control-allow-credentials' not in allowed.headers


def test_cors_preflight_allows_the_delete_password_header():
    app = FastAPI()
    add_cors(app, ['https://app.example.com'])

    response = TestClient(app).options(
        '/ping',
        headers={
            'Origin': 'https://app.example.com',
            'Access-Control-Request-Method': 'DELETE',
            'Access-Control-Request-Headers': 'X-Current-Password',
        },
    )

    assert response.status_code == HTTPStatus.OK
    assert (
        'x-current-password'
        in response.headers['access-control-allow-headers'].lower()
    )


def test_cors_origins_must_be_http_origins(monkeypatch):
    monkeypatch.setenv('CORS_ORIGINS', '["app.example.com"]')

    with pytest.raises(ValidationError, match='CORS_ORIGINS'):
        Settings()


def test_wildcard_cors_is_refused_in_production(monkeypatch, faker):
    monkeypatch.setenv('ENVIRONMENT', 'production')
    monkeypatch.setenv('SECRET_KEY', faker.password(length=40))
    monkeypatch.setenv('SYSADMIN_PASSWORD', faker.password())
    monkeypatch.setenv('CORS_ORIGINS', '["*"]')

    with pytest.raises(ValidationError, match='explicit origins'):
        Settings()


def test_wildcard_cors_is_accepted_in_development(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT', 'development')
    monkeypatch.setenv('CORS_ORIGINS', '["*"]')

    assert Settings().CORS_ORIGINS == ['*']


def test_error_responses_also_carry_the_request_id(client):
    response = client.get('/v1/users/999999')

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert 'X-Request-ID' in response.headers


def test_error_after_the_response_started_is_still_raised(logs):
    async def broken_stream():
        yield b'first chunk'
        raise RuntimeError('stream broke')

    def stream(request):
        return StreamingResponse(broken_stream())

    app = Starlette(routes=[Route('/', stream)])
    app.add_middleware(RequestContextMiddleware)

    with pytest.raises(RuntimeError, match='stream broke'):
        TestClient(app).get('/')

    assert any('unhandled error' in r.getMessage() for r in logs.records)


def level_of(records, name, text):
    return next(
        r.levelname
        for r in records
        if r.name == name and text in r.getMessage()
    )


def test_failed_login_is_a_warning_and_success_is_info(
    client, user, logs, faker
):
    client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': faker.password()},
    )
    client.post(
        '/v1/auth/token',
        data={'username': user.email, 'password': user.clean_password},
    )

    assert level_of(logs.records, 'app.audit', 'login.failed') == 'WARNING'
    assert level_of(logs.records, 'app.audit', 'login.succeeded') == 'INFO'


def test_wrong_current_password_is_audited_as_a_warning(
    client, user, token, logs, faker
):
    client.patch(
        f'/v1/users/{user.id}',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'password': faker.password(),
            'current_password': faker.password(),
        },
    )

    assert (
        level_of(logs.records, 'app.audit', 'password.confirmation_failed')
        == 'WARNING'
    )


@pytest.mark.parametrize(
    ('status', 'expected'),
    [
        (200, 'INFO'),
        (302, 'INFO'),
        (401, 'WARNING'),
        (404, 'WARNING'),
        (500, 'ERROR'),
    ],
)
def test_access_log_level_follows_the_status(logs, status, expected):
    def respond(request):
        return PlainTextResponse('x', status_code=status)

    app = Starlette(routes=[Route('/', respond)])
    app.add_middleware(RequestContextMiddleware)

    TestClient(app).get('/', follow_redirects=False)

    assert level_of(logs.records, 'app.access', f'GET / {status}') == expected


def test_audit_accepts_an_explicit_level(logs):
    audit('thing.happened', level=logging.ERROR, user_id=1)

    assert level_of(logs.records, 'app.audit', 'thing.happened') == 'ERROR'


def test_request_id_filter_stamps_the_current_id_on_the_record():
    record = logging.LogRecord('app', logging.INFO, 'f', 1, 'msg', None, None)
    token = request_id_var.set('trace-1234.ab')

    try:
        assert RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)

    assert record.__dict__['request_id'] == 'trace-1234.ab'


def test_control_characters_in_the_path_cannot_forge_log_lines(client, logs):
    forged = 'x%0A2026-01-01 INFO request_id=abc app.audit login.succeeded'

    client.get(f'/{forged}')

    message = next(
        r.getMessage() for r in logs.records if r.name == 'app.access'
    )
    assert '\n' not in message
    assert '\\n2026-01-01' in message


@pytest.mark.parametrize(
    ('raw', 'expected'),
    [
        ('/health', '/health'),
        ('/a\nb', '/a\\nb'),
        ('/a\r\x1b[2J', '/a\\r\\x1b[2J'),
    ],
)
def test_printable_escapes_control_characters(raw, expected):
    assert printable(raw) == expected
