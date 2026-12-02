from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status

from app.api.dependencies import require_roles
from app.core.cookies import (
    clear_auth_cookies,
    set_auth_cookies,
)
from app.schemas.auth_schema import LoginRequest
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login")
async def login(
    payload: LoginRequest,
    response: Response,
):
    user_claims = await auth_service.login(access_token=payload.access_token)

    set_auth_cookies(
        response=response,
        access_token=payload.access_token,
        refresh_token=payload.refresh_token,
        access_max_age=payload.expires_in,
        refresh_max_age=payload.refresh_expires_in,
    )

    return {
        "message": "Login successful",
        "user": user_claims,
    }


@router.post("/refresh")
async def refresh(
    response: Response,
    adi_refresh_token: str | None = Cookie(default=None),
):
    if not adi_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is missing",
        )

    tokens = await auth_service.refresh(adi_refresh_token)

    set_auth_cookies(
        response=response,
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        access_max_age=tokens["expires_in"],
        refresh_max_age=tokens["refresh_expires_in"],
    )

    return {
        "message": "Token refreshed successfully",
        "user": tokens["user"],
    }


@router.post("/logout")
async def logout(
    response: Response,
    adi_refresh_token: str | None = Cookie(default=None),
):
    if adi_refresh_token:
        await auth_service.logout(adi_refresh_token)

    clear_auth_cookies(response)

    return {"message": "Logout successful"}


@router.get("/me")
async def get_current_user(
    adi_access_token: str | None = Cookie(default=None),
):
    if not adi_access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    user_claims = await auth_service.get_current_user(access_token=adi_access_token)

    return {"user": user_claims}


@router.get("/admin-test")
async def admin_test(
    current_user: Annotated[dict, Depends(require_roles("admin"))],
):
    return {
        "message": "Admin access granted",
        "username": current_user.get("preferred_username"),
        "roles": current_user.get("realm_access", {}).get("roles", []),
    }
