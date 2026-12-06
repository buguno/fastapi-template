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
