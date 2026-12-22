from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request

from app.database import DbSession
from app.dependencies import CurrentUser
from app.rate_limit import limiter
from app.schemas.filters import FilterPage
from app.schemas.message import Message
from app.schemas.user import (
    UserList,
    UserPublic,
    UserReplace,
    UserRoleUpdate,
    UserSchema,
    UserUpdate,
)
from app.services import user as user_service
from app.settings import settings

router = APIRouter(prefix='/users', tags=['users'])


@router.post('', status_code=HTTPStatus.CREATED, response_model=UserPublic)
@limiter.limit(settings.SIGNUP_RATE_LIMIT)
async def create_user(request: Request, data: UserSchema, session: DbSession):
    new_user = await user_service.create_user(session, data)
    return new_user


@router.get('', response_model=UserList)
async def read_users(
    session: DbSession,
    current_user: CurrentUser,
    filters: Annotated[FilterPage, Query()],
):
    users, total = await user_service.list_users(
        session, filters, current_user
    )

    return {
        'users': users,
        'total': total,
        'offset': filters.offset,
        'limit': filters.limit,
    }


@router.get('/me', response_model=UserPublic)
async def read_me(current_user: CurrentUser):
    return current_user


@router.get('/{user_id}', response_model=UserPublic)
async def read_user(
    user_id: int, session: DbSession, current_user: CurrentUser
):
    return await user_service.get_user(session, user_id, current_user)


@router.put('/{user_id}', response_model=UserPublic)
@limiter.limit(settings.ACCOUNT_CHANGE_RATE_LIMIT)
async def update_user(
    request: Request,
    user_id: int,
    data: UserReplace,
    session: DbSession,
    current_user: CurrentUser,
):
    updated_user = await user_service.update_user(
        session, user_id, data, current_user
    )
    return updated_user


@router.patch('/{user_id}', response_model=UserPublic)
@limiter.limit(settings.ACCOUNT_CHANGE_RATE_LIMIT)
async def patch_user(
    request: Request,
    user_id: int,
    data: UserUpdate,
    session: DbSession,
    current_user: CurrentUser,
):
    patched_user = await user_service.patch_user(
        session, user_id, data, current_user
    )
    return patched_user


@router.delete('/{user_id}', response_model=Message)
@limiter.limit(settings.ACCOUNT_CHANGE_RATE_LIMIT)
async def delete_user(
    request: Request,
    user_id: int,
    session: DbSession,
    current_user: CurrentUser,
    current_password: Annotated[
        str | None,
        Header(
            alias='X-Current-Password',
            description=(
                'Required to delete your own account. Not needed when a '
                'sysadmin deletes another user.'
            ),
        ),
    ] = None,
):
    await user_service.delete_user(
        session, user_id, current_user, current_password
    )
    return {'message': 'User deleted'}


@router.put('/{user_id}/role', response_model=UserPublic)
async def change_user_role(
    user_id: int,
    data: UserRoleUpdate,
    session: DbSession,
    current_user: CurrentUser,
):
    return await user_service.change_role(
        session, user_id, data.role, current_user
    )
