from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import TypedDict

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import engine
from app.exceptions import (
    CannotDeleteLastSysadmin,
    CannotDemoteLastSysadmin,
    DomainError,
    IncorrectPassword,
    InvalidCredentials,
    NotEnoughPermissions,
    TooManyRequests,
    UserAlreadyExists,
    UserNotFound,
)
from app.observability import (
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
    configure_logging,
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


class DocumentationUrls(TypedDict):
    docs_url: str | None
    redoc_url: str | None
    openapi_url: str | None


def documentation_urls() -> DocumentationUrls:
    if settings.is_production:
        return {'docs_url': None, 'redoc_url': None, 'openapi_url': None}

    return {
        'docs_url': '/docs',
        'redoc_url': '/redoc',
        'openapi_url': '/openapi.json',
    }


def add_cors(app: FastAPI, origins: list[str]) -> None:
    """Enable CORS only for the listed origins; no list means no CORS.

    Credentials stay off: the API authenticates with a Bearer header, never
    with cookies, so a wildcard cannot leak a logged-in session.
    """
    if not origins:
        return

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
        allow_headers=[
            'Authorization',
            'Content-Type',
            'X-Current-Password',
            'X-Request-ID',
        ],
        expose_headers=['X-Request-ID', 'Retry-After'],
    )


configure_logging(settings.LOG_LEVEL)

app = FastAPI(lifespan=lifespan, **documentation_urls())


add_cors(app, settings.CORS_ORIGINS)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    SecurityHeadersMiddleware, production=settings.is_production
)

app.state.limiter = limiter

STATUS_BY_ERROR = {
    UserAlreadyExists: HTTPStatus.CONFLICT,
    CannotDeleteLastSysadmin: HTTPStatus.CONFLICT,
    CannotDemoteLastSysadmin: HTTPStatus.CONFLICT,
    UserNotFound: HTTPStatus.NOT_FOUND,
    NotEnoughPermissions: HTTPStatus.FORBIDDEN,
    IncorrectPassword: HTTPStatus.FORBIDDEN,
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
    item, keys = request.state.view_rate_limit
    reset_time, _ = limiter.limiter.get_window_stats(item, *keys)

    return await domain_error_handler(
        request, TooManyRequests(retry_after=retry_after_from(reset_time))
    )


general_limit = [Depends(enforce_general_limit)]

API_PREFIX = '/v1'

app.include_router(users.router, prefix=API_PREFIX, dependencies=general_limit)
app.include_router(auth.router, prefix=API_PREFIX, dependencies=general_limit)
app.include_router(health.router)
