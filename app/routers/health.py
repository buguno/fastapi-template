import asyncio
from http import HTTPStatus

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import DbSession
from app.schemas.message import Health
from app.settings import settings

router = APIRouter(tags=['health'])


@router.get(
    '/health',
    response_model=Health,
    responses={HTTPStatus.SERVICE_UNAVAILABLE: {'model': Health}},
)
async def health(session: DbSession):
    try:
        async with asyncio.timeout(settings.HEALTH_CHECK_TIMEOUT_SECONDS):
            await session.execute(text('SELECT 1'))

    except SQLAlchemyError, TimeoutError:
        return JSONResponse(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            content={'status': 'unavailable'},
        )

    return {'status': 'ok'}
