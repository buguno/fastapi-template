from http import HTTPStatus

from app.exceptions import DomainError, UserNotFound
from app.main import status_for


def test_read_root_returns_ok_and_hello_world(client):
    response = client.get('/')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'message': 'Hello World!'}


def test_status_for_uses_closest_mapped_parent():
    class SpecialNotFound(UserNotFound):
        pass

    assert status_for(SpecialNotFound('x')) == HTTPStatus.NOT_FOUND


def test_status_for_unmapped_error_is_bad_request():
    assert status_for(DomainError('x')) == HTTPStatus.BAD_REQUEST
