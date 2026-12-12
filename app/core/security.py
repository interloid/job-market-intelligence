import json
from datetime import UTC, datetime

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from fastapi import HTTPException, status

from app.core.config import get_settings


class JWKSClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._jwks: dict | None = None

    @staticmethod
    def is_token_expiring(
        access_token: str,
        threshold_seconds: int = 60,
    ) -> bool:
        try:
            claims = jwt.decode(
                access_token,
                options={
                    "verify_signature": False,
                    "verify_exp": False,
                    "verify_aud": False,
                    "verify_iss": False,
                },
            )

            exp = claims.get("exp")

            if not isinstance(exp, (int, float)):
                return True

            current_time = datetime.now(UTC).timestamp()

            return exp <= current_time + threshold_seconds

        except jwt.InvalidTokenError:
            return True

    async def get_jwks(self) -> dict:
        if self._jwks is not None:
            return self._jwks

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(self.settings.keycloak_jwks_url)
            response.raise_for_status()

            self._jwks = response.json()

        return self._jwks

    @staticmethod
    async def verify_token(token: str) -> dict:
        settings = get_settings()

        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication token",
            )

        if header.get("alg") != settings.KEYCLOAK_ALGORITHM:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token algorithm",
            )

        kid = header.get("kid")

        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token signing key ID is missing",
            )

        jwks = await jwks_client.get_jwks()

        signing_key = next(
            (key for key in jwks.get("keys", []) if key.get("kid") == kid),
            None,
        )

        if signing_key is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Signing key not found",
            )

        try:
            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(signing_key))

            if not isinstance(public_key, RSAPublicKey):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid signing key",
                )

            payload = jwt.decode(
                token,
                public_key,
                algorithms=[settings.KEYCLOAK_ALGORITHM],
                audience=settings.KEYCLOAK_AUDIENCE,
                issuer=settings.keycloak_issuer,
                options={
                    "require": ["exp", "iss", "sub", "aud"],
                },
            )

            return payload

        except jwt.ExpiredSignatureError:
            raise

        except (jwt.PyJWTError, ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token",
            ) from exc


jwks_client = JWKSClient()
