from typing import Literal

from limits import parse
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env', env_file_encoding='utf-8'
    )

    ENVIRONMENT: Literal['development', 'production'] = 'production'
    DATABASE_URL: str = Field(init=False)
    SECRET_KEY: str = Field(init=False, min_length=32)
    ALGORITHM: Literal['HS256', 'HS384', 'HS512'] = Field(init=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(init=False)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    RATE_LIMIT_DEFAULT: str = '100/minute'
    LOGIN_RATE_LIMIT: str = '10/minute'
    SIGNUP_RATE_LIMIT: str = '5/minute'
    RATE_LIMIT_STORAGE_URI: str = 'memory://'
    SYSADMIN_USERNAME: str = Field(init=False)
    SYSADMIN_EMAIL: str = Field(init=False)
    SYSADMIN_PASSWORD: str = Field(init=False)
    SMTP_HOST: str = Field(init=False)
    SMTP_PORT: int = 587
    SMTP_USER: str = Field(init=False)
    SMTP_PASSWORD: str = Field(init=False)
    SMTP_FROM: str = Field(init=False)
    SMTP_USE_TLS: bool = True

    @field_validator(
        'RATE_LIMIT_DEFAULT', 'LOGIN_RATE_LIMIT', 'SIGNUP_RATE_LIMIT'
    )
    @classmethod
    def validate_rate_limit(cls, value: str) -> str:
        parse(value)

        return value

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == 'production'


settings = Settings()
