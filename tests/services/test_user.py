import pytest
from sqlalchemy.exc import IntegrityError

from app.exceptions import (
    CannotDeleteLastSysadmin,
    NotEnoughPermissions,
    UserAlreadyExists,
    UserNotFound,
)
from app.models.user import User
from app.policies.user import can_manage
from app.schemas.filters import FilterPage
from app.schemas.user import UserSchema, UserUpdate
from app.services import user as user_service


@pytest.fixture
def unknown_user(faker):
    """Unpersisted user, to simulate an id that does not exist."""
    stranger = User(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )
    stranger.id = 999999

    return stranger


@pytest.mark.asyncio
async def test_create_user_with_taken_username(session, user, faker):
    data = UserSchema(
        username=user.username, email=faker.email(), password=faker.password()
    )

    with pytest.raises(UserAlreadyExists):
        await user_service.create_user(session, data)


@pytest.mark.asyncio
async def test_create_user_with_taken_email(session, user, faker):
    data = UserSchema(
        username=faker.user_name(), email=user.email, password=faker.password()
    )

    with pytest.raises(UserAlreadyExists):
        await user_service.create_user(session, data)


@pytest.mark.asyncio
async def test_update_user_from_another_user(session, user, other_user, faker):
    data = UserSchema(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    with pytest.raises(NotEnoughPermissions):
        await user_service.update_user(session, user.id, data, other_user)


@pytest.mark.asyncio
async def test_update_user_that_does_not_exist(session, unknown_user, faker):
    data = UserSchema(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    with pytest.raises(UserNotFound):
        await user_service.update_user(
            session, unknown_user.id, data, unknown_user
        )


@pytest.mark.asyncio
async def test_delete_user_from_another_user(session, user, other_user):
    with pytest.raises(NotEnoughPermissions):
        await user_service.delete_user(session, user.id, other_user)


@pytest.mark.asyncio
async def test_delete_user_that_does_not_exist(session, unknown_user):
    with pytest.raises(UserNotFound):
        await user_service.delete_user(session, unknown_user.id, unknown_user)


@pytest.mark.asyncio
async def test_create_user_translates_integrity_error_from_race(
    session, faker, monkeypatch
):
    async def boom():
        raise IntegrityError('stmt', {}, Exception('dup'))

    monkeypatch.setattr(session, 'commit', boom)
    data = UserSchema(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    with pytest.raises(UserAlreadyExists):
        await user_service.create_user(session, data)


@pytest.mark.asyncio
async def test_list_users_is_ordered_by_id(session, users, sysadmin):
    result = await user_service.list_users(session, FilterPage(), sysadmin)

    ids = [item.id for item in result]
    assert ids == sorted(ids)


@pytest.mark.asyncio
async def test_sysadmin_can_manage_any_user(session, sysadmin, user, faker):
    data = UserSchema(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    updated = await user_service.update_user(session, user.id, data, sysadmin)

    assert updated.username == data.username


def test_can_manage_rules(user, other_user, sysadmin):
    assert can_manage(user, user.id)
    assert not can_manage(user, other_user.id)
    assert can_manage(sysadmin, other_user.id)


@pytest.mark.asyncio
async def test_delete_last_sysadmin_is_blocked(session, sysadmin):
    with pytest.raises(CannotDeleteLastSysadmin):
        await user_service.delete_user(session, sysadmin.id, sysadmin)


@pytest.mark.asyncio
async def test_delete_sysadmin_when_another_exists(
    session, sysadmin, other_sysadmin
):
    await user_service.delete_user(session, other_sysadmin.id, sysadmin)

    assert await session.get(User, other_sysadmin.id) is None


@pytest.mark.asyncio
async def test_list_users_as_regular_user_is_forbidden(session, user):
    with pytest.raises(NotEnoughPermissions):
        await user_service.list_users(session, FilterPage(), user)


@pytest.mark.asyncio
async def test_password_change_bumps_token_version_once(session, user, faker):
    before = user.token_version
    data = UserUpdate(password=faker.password())

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.token_version == before + 1


@pytest.mark.asyncio
async def test_same_password_does_not_bump_token_version(session, user):
    before = user.token_version
    data = UserUpdate(password=user.clean_password)

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.token_version == before
