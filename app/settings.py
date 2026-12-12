from typing import Literal

from limits import parse
from pydantic import Field, field_validator, model_validator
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
    ACCOUNT_CHANGE_RATE_LIMIT: str = '5/minute'
    RATE_LIMIT_STORAGE_URI: str = 'memory://'
    LOG_LEVEL: Literal['DEBUG', 'INFO', 'WARNING', 'ERROR'] = 'INFO'
    CORS_ORIGINS: list[str] = []
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT_SECONDS: int = 10
    DB_CONNECT_TIMEOUT_SECONDS: int = 5
    HEALTH_CHECK_TIMEOUT_SECONDS: float = 3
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
        'RATE_LIMIT_DEFAULT',
        'LOGIN_RATE_LIMIT',
        'SIGNUP_RATE_LIMIT',
        'ACCOUNT_CHANGE_RATE_LIMIT',
    )
    @classmethod
    def validate_rate_limit(cls, value: str) -> str:
        parse(value)

        return value

    @field_validator('CORS_ORIGINS')
    @classmethod
    def validate_cors_origins(cls, value: list[str]) -> list[str]:
        for origin in value:
            if origin != '*' and not origin.startswith((
                'http://',
                'https://',
            )):
                raise ValueError(f'{origin!r} is not an http(s) origin')

        return value

    @model_validator(mode='after')
    def refuse_wildcard_cors_in_production(self):
        if self.is_production and '*' in self.CORS_ORIGINS:
            raise ValueError(
                'CORS_ORIGINS must list explicit origins in production'
            )

        return self

    @model_validator(mode='after')
    def refuse_placeholder_secrets_in_production(self):
        if self.is_production:
            for name in ('SECRET_KEY', 'SYSADMIN_PASSWORD'):
                if getattr(self, name).lower().startswith('change-me'):
                    raise ValueError(
                        f'{name} still has the placeholder from '
                        '.env.example; set a real value'
                    )

        return self

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == 'production'


settings = Settings()
