import asyncio

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.exceptions import (
    CannotDeleteLastSysadmin,
    CannotDemoteLastSysadmin,
    IncorrectPassword,
    NotEnoughPermissions,
    UserAlreadyExists,
    UserNotFound,
)
from app.models.user import User
from app.policies import user as policies
from app.policies.user import can_manage
from app.schemas.filters import FilterPage
from app.schemas.user import UserReplace, UserSchema, UserUpdate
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
    data = UserReplace(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    with pytest.raises(NotEnoughPermissions):
        await user_service.update_user(session, user.id, data, other_user)


@pytest.mark.asyncio
async def test_update_user_that_does_not_exist(session, unknown_user, faker):
    data = UserReplace(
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

    monkeypatch.setattr(session, 'flush', boom)
    data = UserSchema(
        username=faker.user_name(),
        email=faker.email(),
        password=faker.password(),
    )

    with pytest.raises(UserAlreadyExists):
        await user_service.create_user(session, data)


@pytest.mark.asyncio
async def test_list_users_is_ordered_by_id(session, users, sysadmin):
    result, total = await user_service.list_users(
        session, FilterPage(), sysadmin
    )

    ids = [item.id for item in result]
    assert ids == sorted(ids)
    assert total == len(users) + 1


@pytest.mark.asyncio
async def test_sysadmin_can_manage_any_user(session, sysadmin, user, faker):
    data = UserReplace(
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
        await user_service.delete_user(
            session, sysadmin.id, sysadmin, sysadmin.clean_password
        )


@pytest.mark.asyncio
async def test_sysadmin_can_delete_itself_when_another_exists(
    session, sysadmin, other_sysadmin
):
    await user_service.delete_user(
        session, sysadmin.id, sysadmin, sysadmin.clean_password
    )

    assert await session.get(User, sysadmin.id) is None


@pytest.mark.asyncio
async def test_sysadmin_cannot_delete_another_sysadmin(
    session, sysadmin, other_sysadmin
):
    with pytest.raises(NotEnoughPermissions):
        await user_service.delete_user(session, other_sysadmin.id, sysadmin)


@pytest.mark.asyncio
async def test_change_role_by_a_regular_user_is_forbidden(
    session, user, other_user
):
    with pytest.raises(NotEnoughPermissions):
        await user_service.change_role(
            session, other_user.id, UserRole.SYSADMIN, user
        )


@pytest.mark.asyncio
async def test_demoting_a_sysadmin_while_another_exists(
    session, sysadmin, other_sysadmin
):
    demoted = await user_service.change_role(
        session, other_sysadmin.id, UserRole.USER, sysadmin
    )

    assert demoted.role == UserRole.USER


@pytest.mark.asyncio
async def test_demoting_the_last_sysadmin_is_blocked(session, sysadmin):
    with pytest.raises(CannotDemoteLastSysadmin):
        await user_service.change_role(
            session, sysadmin.id, UserRole.USER, sysadmin
        )


@pytest.mark.asyncio
async def test_list_users_as_regular_user_is_forbidden(session, user):
    with pytest.raises(NotEnoughPermissions):
        await user_service.list_users(session, FilterPage(), user)


@pytest.mark.asyncio
async def test_password_change_bumps_token_version_once(session, user, faker):
    before = user.token_version
    data = UserUpdate(
        password=faker.password(), current_password=user.clean_password
    )

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.token_version == before + 1


@pytest.mark.asyncio
async def test_same_password_does_not_bump_token_version(session, user):
    before = user.token_version
    data = UserUpdate(
        password=user.clean_password, current_password=user.clean_password
    )

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.token_version == before


@pytest.mark.asyncio
@pytest.mark.parametrize('current_password', [None, 'wrong-password'])
async def test_password_change_needs_the_current_password(
    session, user, faker, current_password
):
    data = UserUpdate(
        password=faker.password(), current_password=current_password
    )

    with pytest.raises(IncorrectPassword):
        await user_service.patch_user(session, user.id, data, user)


@pytest.mark.asyncio
async def test_email_change_needs_the_current_password(session, user, faker):
    data = UserUpdate(email=faker.email())

    with pytest.raises(IncorrectPassword):
        await user_service.patch_user(session, user.id, data, user)


@pytest.mark.asyncio
async def test_email_change_with_the_current_password(session, user, faker):
    data = UserUpdate(
        email=faker.email(), current_password=user.clean_password
    )

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.email == data.email


@pytest.mark.asyncio
async def test_username_change_needs_no_current_password(session, user, faker):
    data = UserUpdate(username=faker.user_name())

    updated = await user_service.patch_user(session, user.id, data, user)

    assert updated.username == data.username


@pytest.mark.asyncio
async def test_sysadmin_changes_another_password_without_knowing_it(
    session, sysadmin, user, faker
):
    data = UserUpdate(password=faker.password())

    updated = await user_service.patch_user(session, user.id, data, sysadmin)

    assert updated.token_version == user.token_version


@pytest.mark.asyncio
async def test_sysadmin_changing_own_password_needs_the_current_one(
    session, sysadmin, faker
):
    data = UserUpdate(password=faker.password())

    with pytest.raises(IncorrectPassword):
        await user_service.patch_user(session, sysadmin.id, data, sysadmin)


@pytest.mark.asyncio
async def test_concurrent_demotions_keep_one_sysadmin(
    engine, session, sysadmin, other_sysadmin, monkeypatch
):
    real_count = policies._locked_sysadmin_count

    async def slow_count(own_session):
        count = await real_count(own_session)
        # Hold the transaction open after counting. Without the row lock,
        # both requests would count 2 before either one commits.
        await asyncio.sleep(0.3)
        return count

    monkeypatch.setattr(policies, '_locked_sysadmin_count', slow_count)

    async def demote(actor, target):
        async with AsyncSession(engine, expire_on_commit=False) as own:
            try:
                await user_service.change_role(
                    own, target.id, UserRole.USER, actor
                )
                await own.commit()
            except CannotDemoteLastSysadmin:
                await own.rollback()
                return 'blocked'

            return 'demoted'

    results = await asyncio.gather(
        demote(sysadmin, other_sysadmin), demote(other_sysadmin, sysadmin)
    )

    remaining = await session.scalars(
        select(User).where(User.role == UserRole.SYSADMIN)
    )
    assert sorted(results) == ['blocked', 'demoted']
    assert len(remaining.all()) == 1


@pytest.mark.asyncio
async def test_delete_own_account_needs_the_current_password(session, user):
    with pytest.raises(IncorrectPassword):
        await user_service.delete_user(session, user.id, user)


@pytest.mark.asyncio
async def test_sysadmin_deletes_another_user_without_a_password(
    session, sysadmin, user
):
    await user_service.delete_user(session, user.id, sysadmin)

    assert await session.get(User, user.id) is None
