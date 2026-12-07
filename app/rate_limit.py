import math
import time

from fastapi import Request
from limits import parse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.exceptions import TooManyRequests
from app.settings import settings

# Two layers, loosest to strictest:
# - `enforce_general_limit` covers every router it is attached to;
# - `@limiter.limit` on login and signup adds a stricter value for that route.
#
# The general layer is not slowapi's `default_limits`: those are applied by
# SlowAPIMiddleware, which looks routes up by `route.endpoint` and cannot see
# routes inside routers added with `include_router` on recent FastAPI
# versions, so it silently limits nothing. A dependency has no such problem.
#
# Counters live in the memory of one process by default. With several workers
# each one counts on its own; point RATE_LIMIT_STORAGE_URI at Redis
# (`redis://host:6379`) to share them.
limiter = Limiter(
    key_func=get_remote_address,
    headers_enabled=True,
    storage_uri=settings.RATE_LIMIT_STORAGE_URI,
)

general_limit = parse(settings.RATE_LIMIT_DEFAULT)


def retry_after_from(reset_time: float) -> int:
    return max(math.ceil(reset_time - time.time()), 1)


async def enforce_general_limit(request: Request) -> None:
    key = get_remote_address(request)

    if not limiter.limiter.hit(general_limit, 'general', key):
        reset_time, _ = limiter.limiter.get_window_stats(
            general_limit, 'general', key
        )
        raise TooManyRequests(retry_after=retry_after_from(reset_time))
