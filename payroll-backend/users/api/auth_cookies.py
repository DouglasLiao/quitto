"""
The JWT cookies, in one place (login, refresh, logout).

The SPA authenticates with httpOnly cookies, so the tokens never travel in a
response body (that would make them readable from JavaScript). Lifetimes come
from `SIMPLE_JWT`, so the cookie never outlives the token it carries.
"""

from django.conf import settings

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"


def _cookie_options() -> dict:
    jwt = settings.SIMPLE_JWT
    return {
        "httponly": True,
        "secure": jwt.get("AUTH_COOKIE_SECURE", False),
        "samesite": jwt.get("AUTH_COOKIE_SAMESITE", "Lax"),
    }


def set_auth_cookies(response, *, access: str, refresh: str | None = None) -> None:
    jwt = settings.SIMPLE_JWT
    options = _cookie_options()
    response.set_cookie(
        ACCESS_COOKIE,
        access,
        max_age=int(jwt["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        **options,
    )
    if refresh:
        response.set_cookie(
            REFRESH_COOKIE,
            refresh,
            max_age=int(jwt["REFRESH_TOKEN_LIFETIME"].total_seconds()),
            **options,
        )


def clear_auth_cookies(response) -> None:
    response.delete_cookie(ACCESS_COOKIE)
    response.delete_cookie(REFRESH_COOKIE)


def refresh_token_from(request) -> str | None:
    """The refresh token: the cookie first, a JSON body (API clients) second."""
    return request.COOKIES.get(REFRESH_COOKIE) or request.data.get("refresh")
