import logging

from sqlalchemy import select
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
