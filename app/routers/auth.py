from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm

from app.database import DbSession
from app.dependencies import CurrentUser, RefreshUser
from app.rate_limit import limiter
from app.schemas.message import Message
from app.schemas.token import Token
from app.services import auth as auth_service
from app.settings import settings

router = APIRouter(prefix='/auth', tags=['auth'])

OAuth2Form = Annotated[OAuth2PasswordRequestForm, Depends()]


@router.post('/token', response_model=Token)
@limiter.limit(settings.LOGIN_RATE_LIMIT)
async def login_for_access_token(
    request: Request,
    form_data: OAuth2Form,
    session: DbSession,
):
    tokens = await auth_service.authenticate(
        session, form_data.username, form_data.password
    )

    return Token(**tokens.model_dump())


@router.post('/refresh', response_model=Token)
async def refresh_tokens(user: RefreshUser):
    tokens = auth_service.refresh(user)

    return Token(**tokens.model_dump())


@router.post('/logout', response_model=Message)
async def logout(user: CurrentUser, session: DbSession):
    await auth_service.logout(session, user)

    return {'message': 'Logged out'}
