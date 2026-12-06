from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr

# Emails are stored and compared in lowercase, so `A@x.com` and `a@x.com`
# are the same account.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class UserSchema(BaseModel):
    username: str
    email: NormalizedEmail
    password: str


class UserUpdate(BaseModel):
    username: str | None = None
    email: NormalizedEmail | None = None
    password: str | None = None


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr


class UserList(BaseModel):
    users: list[UserPublic]
