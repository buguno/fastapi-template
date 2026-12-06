import asyncio
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.security import OAuth2PasswordBearer
from jwt import encode
from pwdlib import PasswordHash

from app.settings import settings

pwd_context = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='auth/token')


def _get_password_hash(password: str):
    return pwd_context.hash(password)


def _verify_password(plain_password: str, hashed_password: str):
    return pwd_context.verify(plain_password, hashed_password)


async def get_password_hash_async(password: str) -> str:
    """Hash off the event loop: Argon2 is CPU-bound and takes tens of ms."""
    return await asyncio.to_thread(_get_password_hash, password)


async def verify_password_async(
    plain_password: str, hashed_password: str
) -> bool:
    return await asyncio.to_thread(
        _verify_password, plain_password, hashed_password
    )


def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(tz=ZoneInfo('UTC')) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({'exp': expire})
    encoded_jwt = encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return encoded_jwt


# Verified against when the account does not exist, so a login attempt takes
# as long for an unknown email as for a wrong password.
DUMMY_PASSWORD_HASH = _get_password_hash('dummy-password')
