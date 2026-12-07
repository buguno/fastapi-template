from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import UserAlreadyExists, UserNotFound
from app.models.user import User
from app.policies.user import (
    ensure_can_delete,
    ensure_can_list,
    ensure_can_manage,
)
from app.schemas.filters import FilterPage
from app.schemas.user import UserSchema, UserUpdate
from app.security import get_password_hash_async, verify_password_async


async def _apply_changes(
    session: AsyncSession,
    user_id: int,
    changes: dict[str, str],
    current_user: User,
) -> User:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound()

    new_password = changes.pop('password', None)

    if new_password is not None and not await verify_password_async(
        new_password, db_user.password
    ):
        changes['password'] = await get_password_hash_async(new_password)
        await session.execute(
            update(User)
            .where(User.id == user_id)
            .values(token_version=User.token_version + 1)
        )

    try:
        for field, value in changes.items():
            setattr(db_user, field, value)

        await session.commit()
        await session.refresh(db_user)

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists()

    return db_user


async def create_user(session: AsyncSession, data: UserSchema) -> User:
    db_user = await session.scalar(
        select(User).where(
            (User.username == data.username) | (User.email == data.email)
        )
    )

    if db_user:
        raise UserAlreadyExists()

    db_user = User(
        username=data.username,
        password=await get_password_hash_async(data.password),
        email=data.email,
    )
    session.add(db_user)

    try:
        await session.commit()

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists()

    await session.refresh(db_user)

    return db_user


async def list_users(
    session: AsyncSession, filters: FilterPage, current_user: User
) -> list[User]:
    ensure_can_list(current_user)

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
        raise UserNotFound()

    await ensure_can_delete(session, current_user, db_user)
    await session.delete(db_user)
    await session.commit()
