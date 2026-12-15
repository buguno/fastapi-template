from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.exceptions import UserAlreadyExists, UserNotFound
from app.models.user import User
from app.observability import audit
from app.policies.user import (
    ensure_can_change_role,
    ensure_can_delete,
    ensure_can_demote,
    ensure_can_list,
    ensure_can_manage,
    ensure_password_confirmed,
)
from app.schemas.filters import FilterPage
from app.schemas.user import UserReplace, UserSchema, UserUpdate
from app.security import get_password_hash_async, verify_password_async
from app.services.auth import revoke_sessions


async def _apply_changes(
    session: AsyncSession,
    user_id: int,
    changes: dict[str, str],
    current_user: User,
    current_password: str | None,
) -> User:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound()

    changes_email = changes.get('email', db_user.email) != db_user.email

    if 'password' in changes or changes_email:
        await ensure_password_confirmed(
            current_user, db_user, current_password
        )

    new_password = changes.pop('password', None)

    if new_password is not None and not await verify_password_async(
        new_password, db_user.password
    ):
        changes['password'] = await get_password_hash_async(new_password)
        await revoke_sessions(session, user_id)

    try:
        for field, value in changes.items():
            setattr(db_user, field, value)

        await session.flush()
        await session.refresh(db_user)

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists()

    if 'password' in changes:
        audit('password.changed', user_id=user_id, actor_id=current_user.id)

    if changes_email:
        audit('email.changed', user_id=user_id, actor_id=current_user.id)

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
        await session.flush()

    except IntegrityError:
        await session.rollback()
        raise UserAlreadyExists()

    await session.refresh(db_user)

    audit('user.created', user_id=db_user.id)

    return db_user


async def list_users(
    session: AsyncSession, filters: FilterPage, current_user: User
) -> tuple[list[User], int]:
    ensure_can_list(current_user)

    query = await session.scalars(
        select(User)
        .order_by(User.id)
        .offset(filters.offset)
        .limit(filters.limit)
    )
    total = await session.scalar(select(func.count()).select_from(User))

    return list(query.all()), total or 0


async def update_user(
    session: AsyncSession, user_id: int, data: UserReplace, current_user: User
) -> User:
    changes = data.model_dump(exclude={'current_password'})

    return await _apply_changes(
        session, user_id, changes, current_user, data.current_password
    )


async def patch_user(
    session: AsyncSession, user_id: int, data: UserUpdate, current_user: User
) -> User:
    changes = {
        field: value
        for field, value in data.model_dump(
            exclude_unset=True, exclude={'current_password'}
        ).items()
        if value is not None
    }

    return await _apply_changes(
        session, user_id, changes, current_user, data.current_password
    )


async def delete_user(
    session: AsyncSession,
    user_id: int,
    current_user: User,
    current_password: str | None = None,
) -> None:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound()

    await ensure_password_confirmed(current_user, db_user, current_password)
    await ensure_can_delete(session, current_user, db_user)

    await session.delete(db_user)
    await session.flush()

    audit('user.deleted', user_id=user_id, actor_id=current_user.id)


async def get_user(
    session: AsyncSession, user_id: int, current_user: User
) -> User:
    ensure_can_manage(current_user, user_id)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound()

    return db_user


async def change_role(
    session: AsyncSession,
    user_id: int,
    new_role: UserRole,
    current_user: User,
) -> User:
    ensure_can_change_role(current_user)

    db_user = await session.scalar(select(User).where(User.id == user_id))

    if not db_user:
        raise UserNotFound()

    await ensure_can_demote(session, db_user, new_role)

    db_user.role = new_role
    await session.flush()
    await session.refresh(db_user)

    audit(
        'role.changed',
        user_id=user_id,
        actor_id=current_user.id,
        role=new_role.value,
    )

    return db_user
