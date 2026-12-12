from http import HTTPStatus

import pytest

from app.exceptions import (
    DomainError,
    IncorrectLogin,
    InvalidCredentials,
    InvalidToken,
    UserNotFound,
)
from app.main import documentation_urls, status_for
from app.settings import settings


def test_status_for_uses_closest_mapped_parent():
    class SpecialNotFound(UserNotFound):
        pass

    assert status_for(SpecialNotFound('x')) == HTTPStatus.NOT_FOUND


def test_status_for_unmapped_error_is_bad_request():
    assert status_for(DomainError('x')) == HTTPStatus.BAD_REQUEST


@pytest.mark.parametrize('error', [IncorrectLogin, InvalidToken])
def test_authentication_errors_map_to_unauthorized(error):
    assert issubclass(error, InvalidCredentials)
    assert status_for(error()) == HTTPStatus.UNAUTHORIZED


def test_domain_error_uses_its_default_message():
    assert str(UserNotFound()) == UserNotFound.message == 'User not found'


def test_domain_error_message_can_be_overridden():
    assert str(UserNotFound('custom')) == 'custom'


def test_documentation_is_hidden_in_production(monkeypatch):
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'production')

    assert documentation_urls() == {
        'docs_url': None,
        'redoc_url': None,
        'openapi_url': None,
    }


def test_documentation_is_served_in_development(monkeypatch):
    monkeypatch.setattr(settings, 'ENVIRONMENT', 'development')

    assert documentation_urls()['openapi_url'] == '/openapi.json'


def test_api_routes_live_under_v1(client):
    paths = client.get('/openapi.json').json()['paths']

    assert '/health' in paths
    assert all(p == '/health' or p.startswith('/v1/') for p in paths)


def test_swagger_login_url_matches_the_real_login_route(client):
    schema = client.get('/openapi.json').json()
    flows = schema['components']['securitySchemes']['OAuth2PasswordBearer'][
        'flows'
    ]

    assert flows['password']['tokenUrl'] == 'v1/auth/token'
    assert '/v1/auth/token' in schema['paths']
