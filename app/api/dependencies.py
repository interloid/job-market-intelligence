from typing import Annotated, Any

from fastapi import Cookie, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import JWKSClient
from app.db.database import get_db
from app.repositories import JobRepository
from app.services.job_services import JobServices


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
    adi_access_token: str | None = Cookie(default=None),
) -> dict[str, Any]:

    refreshed_user = getattr(
        request.state,
        "authenticated_user",
        None,
    )

    if refreshed_user is not None:
        return refreshed_user

    if not adi_access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    user_claims = await JWKSClient.verify_token(adi_access_token)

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
