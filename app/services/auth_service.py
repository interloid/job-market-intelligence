import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.security import JWKSClient


class AuthService:
    async def login(self, access_token: str) -> dict:
        user_claims = await JWKSClient.verify_token(access_token)
        return user_claims

    async def refresh(self, refresh_token: str) -> dict:
        settings = get_settings()

        token_data = {
            "grant_type": "refresh_token",
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "refresh_token": refresh_token,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.keycloak_token_url,
                    data=token_data,
                )

            if response.status_code == 400:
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
                "refresh_expires_in": tokens["refresh_expires_in"],
                "user": user_claims,
            }

        except httpx.HTTPStatusError:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Keycloak token refresh failed",
            )

        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to connect to Keycloak",
            )

    async def logout(self, refresh_token: str) -> None:
        settings = get_settings()

        logout_data = {
            "client_id": settings.KEYCLOAK_CLIENT_ID,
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

        except httpx.HTTPStatusError:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Keycloak logout failed",
            )

        except httpx.RequestError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to connect to Keycloak",
            )

    async def get_current_user(self, access_token: str) -> dict:
        user_claims = await JWKSClient.verify_token(access_token)

        return user_claims


auth_service = AuthService()
