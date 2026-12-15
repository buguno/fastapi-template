import logging
import re
import time
import uuid
from contextvars import ContextVar
from http import HTTPStatus
from typing import override

from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = 'X-Request-ID'
VALID_REQUEST_ID = re.compile(r'^[A-Za-z0-9._-]{8,64}$')

request_id_var: ContextVar[str] = ContextVar('request_id', default='-')

access_logger = logging.getLogger('app.access')
audit_logger = logging.getLogger('app.audit')


class RequestIdFilter(logging.Filter):
    @override
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()

        return True


def configure_logging(level: str) -> None:
    app_logger = logging.getLogger('app')
    app_logger.setLevel(level)

    if any(isinstance(h, logging.StreamHandler) for h in app_logger.handlers):
        return

    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(
        logging.Formatter(
            '%(asctime)s %(levelname)s request_id=%(request_id)s '
            '%(name)s %(message)s'
        )
    )
    app_logger.addHandler(handler)


def audit(event: str, *, level: int = logging.INFO, **fields: object) -> None:
    details = ' '.join(f'{key}={value}' for key, value in fields.items())
    audit_logger.log(level, '%s', f'{event} {details}'.rstrip())


def printable(value: str) -> str:
    """Escape what could start a new log line.

    The server percent-decodes the path, so a client can put a newline in it
    and forge an audit entry. `unicode_escape` turns every control character
    into a visible `\\n`-style sequence and leaves ordinary text alone.
    """
    return value.encode('unicode_escape').decode('ascii')


def access_level(status: int) -> int:
    """Pick the log level from the outcome, so a filter on WARNING or ERROR
    finds failed requests instead of seeing every line as INFO."""
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return logging.ERROR

    if status >= HTTPStatus.BAD_REQUEST:
        return logging.WARNING

    return logging.INFO


def resolve_request_id(headers: list[tuple[bytes, bytes]]) -> str:
    for name, value in headers:
        if name.lower() == REQUEST_ID_HEADER.lower().encode():
            candidate = value.decode('latin-1')

            if VALID_REQUEST_ID.match(candidate):
                return candidate

    return uuid.uuid4().hex


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        request_id = resolve_request_id(scope['headers'])
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started

            if message['type'] == 'http.response.start':
                response_started = True
                status = message['status']
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id

            await send(message)

        try:
            await self.app(scope, receive, send_with_id)

        except Exception:
            access_logger.exception('unhandled error')

            if response_started:
                raise

            response = JSONResponse(
                {'detail': 'Internal server error'}, status_code=500
            )
            await response(scope, receive, send_with_id)

        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            access_logger.log(
                access_level(status),
                '%s %s %s %.1fms',
                printable(scope['method']),
                printable(scope['path']),
                status,
                elapsed_ms,
            )
            request_id_var.reset(token)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, production: bool):
        self.app = app
        self.headers = {
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'DENY',
            'Referrer-Policy': 'no-referrer',
            'Cache-Control': 'no-store',
        }

        if production:
            self.headers['Strict-Transport-Security'] = (
                'max-age=63072000; includeSubDomains'
            )
            self.headers['Content-Security-Policy'] = (
                "default-src 'none'; frame-ancestors 'none'"
            )

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message['type'] == 'http.response.start':
                headers = MutableHeaders(scope=message)

                for name, value in self.headers.items():
                    headers.setdefault(name, value)

            await send(message)

        await self.app(scope, receive, send_with_headers)
