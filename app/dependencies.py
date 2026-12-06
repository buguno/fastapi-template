from typing import Annotated

from fastapi import Depends
from jwt import InvalidTokenError, decode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import DbSession
from app.enums import TokenType
from app.exceptions import InvalidCredentials
from app.models.user import User
from app.security import oauth2_scheme
from app.settings import settings


async def _user_from_token(
    session: AsyncSession, token: str, expected_type: TokenType
) -> User:
    try:
        payload = decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id = int(payload['sub'])
        token_type = payload['type']
        token_version = int(payload['ver'])

    except InvalidTokenError, KeyError, TypeError, ValueError:
        raise InvalidCredentials('Could not validate credentials')

    if token_type != expected_type:
        raise InvalidCredentials('Could not validate credentials')

    user = await session.scalar(select(User).where(User.id == user_id))

    if not user or user.token_version != token_version:
        raise InvalidCredentials('Could not validate credentials')

    return user


async def get_current_user(
    session: DbSession,
    token: Annotated[str, Depends(oauth2_scheme)],
):
    return await _user_from_token(session, token, TokenType.ACCESS)


async def get_user_from_refresh_token(
    session: DbSession,
    token: Annotated[str, Depends(oauth2_scheme)],
):
    return await _user_from_token(session, token, TokenType.REFRESH)


CurrentUser = Annotated[User, Depends(get_current_user)]
RefreshUser = Annotated[User, Depends(get_user_from_refresh_token)]
