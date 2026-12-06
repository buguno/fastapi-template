from typing import Annotated

from fastapi import Depends
from jwt import InvalidTokenError, decode
from sqlalchemy import select

from app.database import DbSession
from app.exceptions import InvalidCredentials
from app.models.user import User
from app.security import oauth2_scheme
from app.settings import settings


async def get_current_user(
    session: DbSession,
    token: Annotated[str, Depends(oauth2_scheme)],
):
    try:
        payload = decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id = int(payload['sub'])

    except InvalidTokenError, KeyError, TypeError, ValueError:
        raise InvalidCredentials('Could not validate credentials')

    user = await session.scalar(select(User).where(User.id == user_id))

    if not user:
        raise InvalidCredentials('Could not validate credentials')

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
