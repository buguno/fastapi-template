import logging

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import TokenType
from app.exceptions import IncorrectLogin
from app.models.user import User
from app.observability import audit
from app.schemas.token import TokenPair
from app.security import (
    DUMMY_PASSWORD_HASH,
    create_token,
    verify_password_async,
)


def issue_tokens(user: User) -> TokenPair:
    token_pair = TokenPair(
        access_token=create_token(
            user.id, user.token_version, TokenType.ACCESS
        ),
        refresh_token=create_token(
            user.id, user.token_version, TokenType.REFRESH
        ),
    )

    return token_pair


async def authenticate(
    session: AsyncSession, identifier: str, password: str
) -> TokenPair:
    identifier = identifier.strip().lower()

    column = User.email if '@' in identifier else User.username
    user = await session.scalar(select(User).where(column == identifier))

    stored_hash = user.password if user else DUMMY_PASSWORD_HASH
    password_ok = await verify_password_async(password, stored_hash)

    if not user or not password_ok:
        audit('login.failed', level=logging.WARNING)
        raise IncorrectLogin()

    audit('login.succeeded', user_id=user.id)

    return issue_tokens(user)


def refresh(user: User) -> TokenPair:
    audit('token.refreshed', user_id=user.id)

    return issue_tokens(user)


async def revoke_sessions(session: AsyncSession, user_id: int) -> None:
    await session.execute(
        update(User)
        .where(User.id == user_id)
        .values(token_version=User.token_version + 1)
    )


async def logout(session: AsyncSession, user: User) -> None:
    await revoke_sessions(session, user.id)
    audit('logout', user_id=user.id)
