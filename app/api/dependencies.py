from typing import Annotated, Any

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import JWKSClient
from app.db.database import get_db

from app.exceptions.custom_exception import UnauthorizedException
from app.repositories import JobRepository
from app.services.auth_service import auth_service
from app.services.job_services import JobServices

settings = get_settings()


def get_job_service(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JobServices:

    job_repo = JobRepository(db=db)

    return JobServices(
        db=db,
        job=job_repo,
    )


async def get_current_user(
    request: Request,
    access_token: str | None = Cookie(
        default=None,
        alias=settings.ACCESS_COOKIE_NAME,
    ),
    refresh_token: str | None = Cookie(
        default=None,
        alias=settings.REFRESH_COOKIE_NAME,
    ),
) -> dict[str, Any]:

    if access_token is not None:
        try:
            user_claims = await JWKSClient.verify_token(access_token)

        except HTTPException as exc:
            if exc.status_code != status.HTTP_401_UNAUTHORIZED:
                raise

            if not JWKSClient.is_token_expiring(access_token):
                raise UnauthorizedException(message="Invalid access token") from exc

        else:
            request.state.rate_limit_user_id = user_claims["sub"]
            return user_claims

    if refresh_token is None:
        raise UnauthorizedException(message="Authentication required")

    tokens = await auth_service.refresh(refresh_token)

    user_claims = tokens["user"]

    request.state.renewed_access_token = tokens["access_token"]
    request.state.renewed_refresh_token = tokens["refresh_token"]
    request.state.refresh_max_age = tokens["refresh_expires_in"]

    request.state.rate_limit_user_id = user_claims["sub"]

    return user_claims


def require_roles(*allowed_roles: str):

    async def role_checker(
        current_user: Annotated[
            dict[str, Any],
            Depends(get_current_user),
        ],
    ) -> dict[str, Any]:

        user_roles = current_user.get("realm_access", {}).get("roles", [])

        if not any(role in user_roles for role in allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        return current_user

    return role_checker
