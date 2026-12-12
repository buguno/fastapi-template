import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.exceptions import (
    CannotDeleteLastSysadmin,
    CannotDemoteLastSysadmin,
    IncorrectPassword,
    NotEnoughPermissions,
)
from app.models.user import User
from app.observability import audit
from app.security import verify_password_async


def can_manage(current_user: User, user_id: int) -> bool:
    return current_user.role == UserRole.SYSADMIN or current_user.id == user_id


def ensure_can_manage(current_user: User, user_id: int) -> None:
    if not can_manage(current_user, user_id):
        raise NotEnoughPermissions()


async def ensure_password_confirmed(
    current_user: User, target: User, current_password: str | None
) -> None:
    if current_user.id != target.id:
        return

    if current_password is None or not await verify_password_async(
        current_password, target.password
    ):
        audit(
            'password.confirmation_failed',
            level=logging.WARNING,
            user_id=target.id,
        )
        raise IncorrectPassword()


def ensure_can_list(current_user: User) -> None:
    if current_user.role != UserRole.SYSADMIN:
        raise NotEnoughPermissions()


async def _locked_sysadmin_count(session: AsyncSession) -> int:
    sysadmin_ids = await session.scalars(
        select(User.id).where(User.role == UserRole.SYSADMIN).with_for_update()
    )

    return len(sysadmin_ids.all())


async def ensure_can_delete(
    session: AsyncSession, current_user: User, target: User
) -> None:
    if target.role != UserRole.SYSADMIN:
        return

    if current_user.id != target.id:
        raise NotEnoughPermissions()

    if await _locked_sysadmin_count(session) <= 1:
        raise CannotDeleteLastSysadmin()


def ensure_can_change_role(current_user: User) -> None:
    if current_user.role != UserRole.SYSADMIN:
        raise NotEnoughPermissions()


async def ensure_can_demote(
    session: AsyncSession, target: User, new_role: UserRole
) -> None:
    if target.role != UserRole.SYSADMIN or new_role == UserRole.SYSADMIN:
        return

    if await _locked_sysadmin_count(session) <= 1:
        raise CannotDemoteLastSysadmin()
