from http import HTTPStatus

import pytest

from app.exceptions import (
    DomainError,
    IncorrectLogin,
    InvalidCredentials,
    InvalidToken,
    UserNotFound,
)
from app.main import status_for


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
