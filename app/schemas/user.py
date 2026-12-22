from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)

from app.enums import UserRole

NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]
NormalizedUsername = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, min_length=3, max_length=50
    ),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]
CurrentPassword = Annotated[
    str | None,
    Field(
        description=(
            'Required to change your own password or email. Not needed for '
            'other fields, or when a sysadmin changes another user.'
        )
    ),
]


class UserSchema(BaseModel):
    username: NormalizedUsername
    email: NormalizedEmail
    password: Password


class UserReplace(UserSchema):
    current_password: CurrentPassword = None


class UserUpdate(BaseModel):
    username: NormalizedUsername | None = None
    email: NormalizedEmail | None = None
    password: Password | None = None
    current_password: CurrentPassword = None


class UserRoleUpdate(BaseModel):
    role: UserRole


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    role: UserRole


class UserList(BaseModel):
    users: list[UserPublic]
    total: int
    offset: int
    limit: int
