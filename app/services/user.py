from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.exceptions import (
    NotEnoughPermissions,
    UserAlreadyExists,
    UserNotFound,
)
from app.models.user import User
from app.schemas.filters import FilterPage
from app.schemas.user import UserSchema, UserUpdate
from app.security import get_password_hash


async def _apply_changes(
    session: AsyncSession,
    user_id: int,
    changes: dict[str, str],
    current_user: User,
) -> User:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound('User not found')

    if 'password' in changes:
        changes['password'] = get_password_hash(changes['password'])

    try:
        for field, value in changes.items():
            setattr(db_user, field, value)

        await session.commit()
        await session.refresh(db_user)

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists('Username or Email already exists')

    return db_user


def can_manage(current_user: User, user_id: int) -> bool:
    """A user manages itself; a sysadmin manages everyone."""
    return current_user.role == UserRole.SYSADMIN or current_user.id == user_id


def ensure_can_manage(current_user: User, user_id: int) -> None:
    if not can_manage(current_user, user_id):
        raise NotEnoughPermissions('Not enough permissions')


async def create_user(session: AsyncSession, data: UserSchema) -> User:
    db_user = await session.scalar(
        select(User).where(
            (User.username == data.username) | (User.email == data.email)
        )
    )

    if db_user:
        if db_user.username == data.username:
            raise UserAlreadyExists('Username already exists')
        raise UserAlreadyExists('Email already exists')

    db_user = User(
        username=data.username,
        password=get_password_hash(data.password),
        email=data.email,
    )
    session.add(db_user)

    try:
        await session.commit()

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists('Username or Email already exists')

    await session.refresh(db_user)

    return db_user


async def list_users(session: AsyncSession, filters: FilterPage) -> list[User]:
    query = await session.scalars(
        select(User)
        .order_by(User.id)
        .offset(filters.offset)
        .limit(filters.limit)
    )
    users = query.all()

    return list(users)


async def update_user(
    session: AsyncSession, user_id: int, data: UserSchema, current_user: User
) -> User:
    return await _apply_changes(
        session, user_id, data.model_dump(), current_user
    )


async def patch_user(
    session: AsyncSession, user_id: int, data: UserUpdate, current_user: User
) -> User:
    changes = {
        field: value
        for field, value in data.model_dump(exclude_unset=True).items()
        if value is not None
    }

    return await _apply_changes(session, user_id, changes, current_user)


async def delete_user(
    session: AsyncSession, user_id: int, current_user: User
) -> None:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound('User not found')

    await session.delete(db_user)
    await session.commit()
