import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response, status
from fastapi.responses import RedirectResponse

from app.api.dependencies import require_roles
from app.core.config import get_settings
from app.core.cookies import clear_auth_cookies, set_auth_cookies
from app.services.auth_service import auth_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])

settings = get_settings()



@router.get("/login")
async def login():

    state = secrets.token_urlsafe(32)
    code_verifier, code_challenge = auth_service.generate_pkce_pair()

    login_url = auth_service.generate_login_url(
        redirect_uri=settings.KEYCLOAK_REDIRECT_URI,
        state=state,
        code_challenge=code_challenge,
    )

    response = RedirectResponse(url=login_url, status_code=302)

    response.set_cookie(
        key=settings.OAUTH_STATE_COOKIE,
        value=state,
        max_age=3600,
        httponly=True,
        secure=False,
        samesite="lax",
        path=settings.API_V1_PREFIX,
    )

    response.set_cookie(
        key=settings.PKCE_VERIFIER_COOKIE,
        value=code_verifier,
        max_age=300,
        httponly=True,
        secure=False,
        samesite="lax",
        path=settings.API_V1_PREFIX,
    )

    return response


@router.get("/callback")
async def callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    adi_oauth_state: Annotated[str | None, Cookie(alias=settings.OAUTH_STATE_COOKIE)] = None,
    adi_pkce_verifier: Annotated[str | None, Cookie(alias=settings.PKCE_VERIFIER_COOKIE)] = None,
):

    logger.info("OAuth callback started")

    logger.info("Authorization code received: %s",bool(code))

    logger.info("OAuth state received: %s",bool(state))

    if error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Keycloak authentication was unsuccessful",
        )

    if not code or not state or not adi_oauth_state or not adi_pkce_verifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid authentication callback",
        )

    if not secrets.compare_digest(state, adi_oauth_state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state",
        )

    tokens = await auth_service.exchange_code(
        code=code,
        code_verifier=adi_pkce_verifier,
        redirect_uri=settings.KEYCLOAK_REDIRECT_URI,
    )

    response = RedirectResponse(
        url=settings.FRONTEND_URL,
        status_code=302,
    )

    set_auth_cookies(
        response=response,
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        access_max_age=tokens["expires_in"],
        refresh_max_age=tokens["refresh_expires_in"],
    )

    response.delete_cookie(
        key=settings.OAUTH_STATE_COOKIE,
        path=settings.API_V1_PREFIX,
    )
    response.delete_cookie(
        key=settings.PKCE_VERIFIER_COOKIE,
        path=settings.API_V1_PREFIX,
    )

    return response


@router.post("/logout")
async def logout(
    response: Response,
    adi_refresh_token: Annotated[
        str | None,
        Cookie(alias=settings.REFRESH_COOKIE_NAME),
    ] = None,
):
    keycloak_logout_success = None

    if adi_refresh_token:
        try:
            await auth_service.logout(adi_refresh_token)
            keycloak_logout_success = True

        except HTTPException:
            keycloak_logout_success = False

    clear_auth_cookies(response)

    return {
        "message": "Application logout successful",
        "keycloak_logout_success": keycloak_logout_success,
    }


@router.get("/me")
async def get_me(
    response: Response,
    adi_access_token: Annotated[
        str | None,
        Cookie(alias="adi_access_token"),
    ] = None,
    adi_refresh_token: Annotated[
        str | None,
        Cookie(alias="adi_refresh_token"),
    ] = None,
):
    result = await auth_service.get_current_user(
        access_token=adi_access_token,
        refresh_token=adi_refresh_token,
    )

    user_claims = result["user"]
    renewed_tokens = result["renewed_tokens"]

    if renewed_tokens:
        set_auth_cookies(
            response=response,
            access_token=renewed_tokens["access_token"],
            refresh_token=renewed_tokens["refresh_token"],
            access_max_age=renewed_tokens["expires_in"],
            refresh_max_age=renewed_tokens["refresh_expires_in"],
        )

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
