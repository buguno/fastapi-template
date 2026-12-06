from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env', env_file_encoding='utf-8'
    )

    ENVIRONMENT: str = 'development'
    DATABASE_URL: str = Field(init=False)
    SECRET_KEY: str = Field(init=False, min_length=32)
    ALGORITHM: str = Field(init=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(init=False)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SYSADMIN_USERNAME: str = Field(init=False)
    SYSADMIN_EMAIL: str = Field(init=False)
    SYSADMIN_PASSWORD: str = Field(init=False)
    SMTP_HOST: str = Field(init=False)
    SMTP_PORT: int = 587
    SMTP_USER: str = Field(init=False)
    SMTP_PASSWORD: str = Field(init=False)
    SMTP_FROM: str = Field(init=False)
    SMTP_USE_TLS: bool = True

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == 'production'


settings = Settings()
