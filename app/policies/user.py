from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import UserRole
from app.exceptions import CannotDeleteLastSysadmin, NotEnoughPermissions
from app.models.user import User


def can_manage(current_user: User, user_id: int) -> bool:
    """A user manages itself; a sysadmin manages everyone."""
    return current_user.role == UserRole.SYSADMIN or current_user.id == user_id


def ensure_can_manage(current_user: User, user_id: int) -> None:
    if not can_manage(current_user, user_id):
        raise NotEnoughPermissions()


def ensure_can_list(current_user: User) -> None:
    """Listing exposes every email, so only a sysadmin may do it."""
    if current_user.role != UserRole.SYSADMIN:
        raise NotEnoughPermissions()


async def ensure_can_delete(
    session: AsyncSession, current_user: User, target: User
) -> None:
    """Apply `can_manage`, then keep at least one sysadmin in the system."""
    ensure_can_manage(current_user, target.id)

    if target.role != UserRole.SYSADMIN:
        return

    # Lock every sysadmin row so two concurrent deletions cannot each see
    # the other sysadmin still alive and leave the system with none.
    sysadmin_ids = await session.scalars(
        select(User.id).where(User.role == UserRole.SYSADMIN).with_for_update()
    )

    if len(sysadmin_ids.all()) <= 1:
        raise CannotDeleteLastSysadmin()
