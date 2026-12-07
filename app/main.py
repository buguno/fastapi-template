from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine
from app.exceptions import (
    CannotDeleteLastSysadmin,
    DomainError,
    InvalidCredentials,
    NotEnoughPermissions,
    TooManyRequests,
    UserAlreadyExists,
    UserNotFound,
)
from app.rate_limit import enforce_general_limit, limiter, retry_after_from
from app.routers import auth, health, users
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

app.state.limiter = limiter

STATUS_BY_ERROR = {
    UserAlreadyExists: HTTPStatus.CONFLICT,
    CannotDeleteLastSysadmin: HTTPStatus.CONFLICT,
    UserNotFound: HTTPStatus.NOT_FOUND,
    NotEnoughPermissions: HTTPStatus.FORBIDDEN,
    InvalidCredentials: HTTPStatus.UNAUTHORIZED,
    TooManyRequests: HTTPStatus.TOO_MANY_REQUESTS,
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

    if isinstance(exc, TooManyRequests):
        headers = {'Retry-After': str(exc.retry_after)}

    return JSONResponse(
        status_code=status, content={'detail': str(exc)}, headers=headers
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    # Raised by `@limiter.limit` (login, signup). Same body as the general
    # limit and every other error.
    item, keys = request.state.view_rate_limit
    reset_time, _ = limiter.limiter.get_window_stats(item, *keys)

    return await domain_error_handler(
        request, TooManyRequests(retry_after=retry_after_from(reset_time))
    )


general_limit = [Depends(enforce_general_limit)]

app.include_router(users.router, dependencies=general_limit)
app.include_router(auth.router, dependencies=general_limit)
app.include_router(health.router)
