from fastapi import Response

from app.core.config import get_settings


def get_cookie_options() -> dict:
    settings = get_settings()

    return {
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "domain": settings.COOKIE_DOMAIN,
    }


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    access_max_age: int,
    refresh_max_age: int,
) -> None:
    settings = get_settings()
    cookie_options = get_cookie_options()

    response.set_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=access_max_age,
        path=settings.ACCESS_COOKIE_PATH,
        **cookie_options,
    )

    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=refresh_max_age,
        path=settings.REFRESH_COOKIE_PATH,
        **cookie_options,
    )


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    cookie_options = get_cookie_options()

    response.delete_cookie(
        key=settings.ACCESS_COOKIE_NAME,
        path=settings.ACCESS_COOKIE_PATH,
        **cookie_options,
    )

    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        **cookie_options,
    )
