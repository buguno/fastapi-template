from http import HTTPStatus

from app.exceptions import DomainError, UserNotFound
from app.main import status_for


def test_status_for_uses_closest_mapped_parent():
    class SpecialNotFound(UserNotFound):
        pass

    assert status_for(SpecialNotFound('x')) == HTTPStatus.NOT_FOUND


def test_status_for_unmapped_error_is_bad_request():
    assert status_for(DomainError('x')) == HTTPStatus.BAD_REQUEST
