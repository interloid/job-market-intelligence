import base64
import hashlib
import logging
import secrets
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.security import JWKSClient

logger = logging.getLogger(__name__)


class AuthService:
    @staticmethod
    def generate_pkce_pair() -> tuple[str, str]:

        code_verifier = secrets.token_urlsafe(64)

        challenge_digest = hashlib.sha256(code_verifier.encode("ascii")).digest()

        code_challenge = (
            base64.urlsafe_b64encode(challenge_digest).rstrip(b"=").decode("ascii")
        )

        return code_verifier, code_challenge

    def generate_login_url(
        self,
        redirect_uri: str,
        state: str,
        code_challenge: str,
    ) -> str:

        settings = get_settings()

        params = {
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "response_type": "code",
            "scope": "openid profile email",
            "redirect_uri": redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }

        return f"{settings.keycloak_auth_url}?{urlencode(params)}"

    async def exchange_code(
        self,
        code: str,
        code_verifier: str,
        redirect_uri: str,
    ) -> dict:

        settings = get_settings()

        token_data = {
            "grant_type": "authorization_code",
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "client_secret": settings.KEYCLOAK_CLIENT_SECRET.get_secret_value(),
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.keycloak_token_url,
                    data=token_data,
                )

            if response.status_code in (400, 401):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authorization code is invalid or expired",
                )

            response.raise_for_status()

            tokens = response.json()

            user_claims = await JWKSClient.verify_token(tokens["access_token"])

            return {
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
                "expires_in": tokens["expires_in"],
                "refresh_expires_in": tokens.get("refresh_expires_in", 0),
                "user": user_claims,
            }

        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Keycloak authorization code exchange failed",
            ) from exc

        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to connect to Keycloak",
            ) from exc

    async def refresh(self, refresh_token: str) -> dict:

        settings = get_settings()

        token_data = {
            "grant_type": "refresh_token",
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "client_secret": settings.KEYCLOAK_CLIENT_SECRET.get_secret_value(),
            "refresh_token": refresh_token,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.keycloak_token_url,
                    data=token_data,
                )

            if response.status_code in (400, 401):
                logger.error(
                    "Keycloak refresh failed: status=%s, response=%s",
                    response.status_code,
                    response.text,
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Refresh token is invalid or expired",
                )

            response.raise_for_status()

            tokens = response.json()

            user_claims = await JWKSClient.verify_token(tokens["access_token"])

            return {
                "access_token": tokens["access_token"],
                "refresh_token": tokens["refresh_token"],
                "expires_in": tokens["expires_in"],
                "refresh_expires_in": tokens.get("refresh_expires_in", 0),
                "user": user_claims,
            }

        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Keycloak token refresh failed",
            ) from exc

        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to connect to Keycloak",
            ) from exc

    async def logout(self, refresh_token: str) -> None:

        settings = get_settings()

        logout_data = {
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "client_secret": settings.KEYCLOAK_CLIENT_SECRET.get_secret_value(),
            "refresh_token": refresh_token,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.KEYCLOAK_LOGOUT_URL,
                    data=logout_data,
                )

            if response.status_code in (400, 401):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Unable to invalidate the Keycloak session",
                )

            response.raise_for_status()

        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Keycloak logout failed",
            ) from exc

        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to connect to Keycloak",
            ) from exc

    async def get_current_user(
        self,
        access_token: str | None,
        refresh_token: str | None,
    ) -> dict:

        if access_token:
            try:
                user_claims = await JWKSClient.verify_token(access_token)

                return {
                    "user": user_claims,
                    "renewed_tokens": None,
                }

            except jwt.ExpiredSignatureError:
                pass

        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required",
            )

        tokens = await self.refresh(refresh_token)

        return {
            "user": tokens["user"],
            "renewed_tokens": tokens,
        }


auth_service = AuthService()
