import pytest
from pydantic import ValidationError

from app.settings import Settings


def test_secret_key_must_have_at_least_32_characters(monkeypatch):
    monkeypatch.setenv('SECRET_KEY', 'too-short')

    with pytest.raises(ValidationError, match='SECRET_KEY'):
        Settings()


def test_secret_key_with_32_characters_is_accepted(monkeypatch):
    monkeypatch.setenv('SECRET_KEY', 'x' * 32)

    assert Settings().SECRET_KEY == 'x' * 32


def test_environment_defaults_to_production():
    assert Settings.model_fields['ENVIRONMENT'].default == 'production'


def test_environment_rejects_unknown_value(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT', 'staging')

    with pytest.raises(ValidationError, match='ENVIRONMENT'):
        Settings()


@pytest.mark.parametrize('algorithm', ['none', 'RS256', 'hs256'])
def test_algorithm_rejects_unsupported_value(monkeypatch, algorithm):
    monkeypatch.setenv('ALGORITHM', algorithm)

    with pytest.raises(ValidationError, match='ALGORITHM'):
        Settings()


@pytest.mark.parametrize(
    'variable', ['RATE_LIMIT_DEFAULT', 'LOGIN_RATE_LIMIT', 'SIGNUP_RATE_LIMIT']
)
@pytest.mark.parametrize('value', ['fast', '10', '10/fortnight', ''])
def test_rate_limit_variables_reject_invalid_value(
    monkeypatch, variable, value
):
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError, match=variable):
        Settings()


def test_login_rate_limit_accepts_valid_value(monkeypatch):
    monkeypatch.setenv('LOGIN_RATE_LIMIT', '3/second')

    assert Settings().LOGIN_RATE_LIMIT == '3/second'


@pytest.mark.parametrize('variable', ['SECRET_KEY', 'SYSADMIN_PASSWORD'])
def test_production_refuses_placeholder_secrets(monkeypatch, variable):
    monkeypatch.setenv('ENVIRONMENT', 'production')
    monkeypatch.setenv('SECRET_KEY', 'a-real-secret-key-with-enough-length-1')
    monkeypatch.setenv('SYSADMIN_PASSWORD', 'a-real-sysadmin-password')
    monkeypatch.setenv(variable, 'Change-Me-to-something-long-enough-ok-1')

    with pytest.raises(ValidationError, match=variable):
        Settings()


def test_development_accepts_placeholder_secrets(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT', 'development')
    monkeypatch.setenv('SYSADMIN_PASSWORD', 'change-me')

    assert Settings().SYSADMIN_PASSWORD == 'change-me'


def test_production_accepts_real_secrets(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT', 'production')
    monkeypatch.setenv('SECRET_KEY', 'a-real-secret-key-with-enough-length-1')
    monkeypatch.setenv('SYSADMIN_PASSWORD', 'a-real-sysadmin-password')

    assert Settings().is_production
