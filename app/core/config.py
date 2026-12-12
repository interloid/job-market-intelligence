from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: SecretStr

    APP_ENV: Literal["development", "test", "production"] = "development"
    DB_ECHO: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    PROJECT_NAME: str = "job-market-intelligence-api"
    PROJECT_DESCRIPTION: str = "Automated data intelligence platform for job aggregation, normalization, and analysis."
    VERSION: str = "1.0.0"
    DOCS_URL: str = "/docs"
    REDOC_URL: str = "/redoc"
    DEBUG: bool = False

    API_PREFIX: str = "/api"
    API_VERSION: str = "v1"

    @property
    def API_V1_PREFIX(self) -> str:
        return f"{self.API_PREFIX}/{self.API_VERSION}"

    DB_POOL_SIZE: int = Field(default=5, ge=1)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=0)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=-1)

    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: SecretStr | None = None
    AWS_REGION: str
    S3_BUCKET_NAME: str

    PREFECT_UI_API_URL: str

    KEYCLOAK_BASE_URL: str = "https://auth.fieldops.shop"
    KEYCLOAK_REALM: str = "adi"
    KEYCLOAK_AUDIENCE: str = "adi-api"
    KEYCLOAK_ALGORITHM: Literal["RS256"] = "RS256"

    KEYCLOAK_CLIENT_ID: str
    KEYCLOAK_CLIENT_SECRET: SecretStr
    keycloak_token_url: str
    KEYCLOAK_LOGOUT_URL: str

    ACCESS_TOKEN_MAX_AGE: int = 300
    REFRESH_COOKIE_NAME: str = "adi_refresh_token"
    ACCESS_COOKIE_NAME: str = "adi_access_token"

    OAUTH_STATE_COOKIE: str = "adi_oauth_state"
    PKCE_VERIFIER_COOKIE: str = "adi_pkce_verifier"

    ACCESS_COOKIE_PATH: str = "/api/v1"
    # Frontend and API run on different sites in production, so auth cookies
    # must be SameSite=None (which browsers only accept together with Secure).
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "none"
    COOKIE_SECURE: bool = True
    COOKIE_DOMAIN: str | None = None
    REFRESH_COOKIE_PATH: str = "/api/v1/auth"

    FRONTEND_URL: str
    KEYCLOAK_REDIRECT_URI: str
    
    FE_URL: str

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.FRONTEND_URL.split(",")
            if origin.strip()
        ]

    @property
    def keycloak_issuer(self) -> str:
        return f"{self.KEYCLOAK_BASE_URL.rstrip('/')}/realms/{self.KEYCLOAK_REALM}"

    @property
    def keycloak_auth_url(self) -> str:
        return f"{self.keycloak_issuer}/protocol/openid-connect/auth"

    @property
    def keycloak_jwks_url(self) -> str:
        return f"{self.keycloak_issuer}/protocol/openid-connect/certs"

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
