from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.enums import TokenType
from app.exceptions import InvalidCredentials
from app.models.user import User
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
    session: AsyncSession, email: str, password: str
) -> TokenPair:
    user = await session.scalar(
        select(User).where(User.email == email.lower())
    )

    stored_hash = user.password if user else DUMMY_PASSWORD_HASH
    password_ok = await verify_password_async(password, stored_hash)

    if not user or not password_ok:
        raise InvalidCredentials('Incorrect email or password')

    return issue_tokens(user)


def refresh(user: User) -> TokenPair:
    return issue_tokens(user)
