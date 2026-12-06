from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine
from app.exceptions import (
    DomainError,
    InvalidCredentials,
    NotEnoughPermissions,
    UserAlreadyExists,
    UserNotFound,
)
from app.routers import auth, users
from app.schemas.message import Message
from app.seed import seed_sysadmin
from app.settings import settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        await seed_sysadmin(session)
    yield
    await engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    docs_url=None if settings.is_production else '/docs',
    redoc_url=None if settings.is_production else '/redoc',
)

STATUS_BY_ERROR = {
    UserAlreadyExists: HTTPStatus.CONFLICT,
    UserNotFound: HTTPStatus.NOT_FOUND,
    NotEnoughPermissions: HTTPStatus.FORBIDDEN,
    InvalidCredentials: HTTPStatus.UNAUTHORIZED,
}


def status_for(exc: DomainError) -> HTTPStatus:
    """Resolve the status of the closest mapped class in the MRO."""
    for error_class in type(exc).__mro__:
        if error_class in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[error_class]

    return HTTPStatus.BAD_REQUEST


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    status = status_for(exc)
    headers = None

    if status == HTTPStatus.UNAUTHORIZED:
        headers = {'WWW-Authenticate': 'Bearer'}

    return JSONResponse(
        status_code=status, content={'detail': str(exc)}, headers=headers
    )


app.include_router(users.router)
app.include_router(auth.router)


@app.get('/', status_code=HTTPStatus.OK, response_model=Message)
async def read_root():
    return {'message': 'Hello World!'}
