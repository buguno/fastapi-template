from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import InvalidCredentials
from app.models.user import User
from app.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    verify_password_async,
)


async def authenticate(
    session: AsyncSession, email: str, password: str
) -> str:
    user = await session.scalar(
        select(User).where(User.email == email.lower())
    )

    stored_hash = user.password if user else DUMMY_PASSWORD_HASH
    password_ok = await verify_password_async(password, stored_hash)

    if not user or not password_ok:
        raise InvalidCredentials('Incorrect email or password')

    return create_access_token(data={'sub': str(user.id)})


def refresh(user: User) -> str:
    return create_access_token(data={'sub': str(user.id)})
