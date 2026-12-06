from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    StringConstraints,
)

NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]
NormalizedUsername = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, min_length=3, max_length=50
    ),
]
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class UserSchema(BaseModel):
    username: NormalizedUsername
    email: NormalizedEmail
    password: Password


class UserUpdate(BaseModel):
    username: NormalizedUsername | None = None
    email: NormalizedEmail | None = None
    password: Password | None = None


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr


class UserList(BaseModel):
    users: list[UserPublic]
