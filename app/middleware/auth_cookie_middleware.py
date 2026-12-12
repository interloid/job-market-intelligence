from http.cookies import SimpleCookie

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.cookies import set_auth_cookies


class AuthCookieMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        response = await call_next(request)

        access_token = getattr(request.state, "renewed_access_token", None)
        refresh_token = getattr(request.state, "renewed_refresh_token", None)
        refresh_max_age = getattr(request.state, "refresh_max_age", None)

        if (
            not isinstance(access_token, str)
            or not isinstance(refresh_token, str)
            or not isinstance(refresh_max_age, int)
        ):
            return response

        for header in response.headers.getlist("set-cookie"):
            cookies = SimpleCookie()
            cookies.load(header)

            if settings.ACCESS_COOKIE_NAME in cookies:
                return response

        set_auth_cookies(
            response=response,
            access_token=access_token,
            refresh_token=refresh_token,
            access_max_age=settings.ACCESS_TOKEN_MAX_AGE,
            refresh_max_age=refresh_max_age,
        )

        return response
