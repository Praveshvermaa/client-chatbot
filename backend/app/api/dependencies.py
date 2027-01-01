from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status

from app.auth.exceptions import (
    AdminInactiveError,
    AuthenticationRequiredError,
    InvalidAccessTokenError,
)
from app.auth.service import (
    AuthenticationService,
    get_authentication_service,
)
from app.config import settings
from app.models.admin import Admin


AuthenticationServiceDep = Annotated[
    AuthenticationService,
    Depends(get_authentication_service),
]


def _get_origin(url: str) -> str:

    parsed = urlsplit(url)

    return f"{parsed.scheme}://{parsed.netloc}"


def require_trusted_origin(
    request: Request,
) -> None:

    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return

    allowed_origins = {
        _get_origin(settings.frontend_url),
        _get_origin(settings.backend_url),
    }

    origin = request.headers.get("origin")

    if origin is not None:

        if origin not in allowed_origins:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Untrusted request origin.",
            )

        return

    referer = request.headers.get("referer")

    if (
        referer
        and _get_origin(referer) in allowed_origins
    ):
        return

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Request origin could not be verified.",
    )


async def get_current_admin(
    request: Request,
    service: AuthenticationServiceDep,
) -> Admin:

    access_token = request.cookies.get(
        settings.auth_cookie_name
    )

    try:

        return await service.authenticate(
            access_token
        )

    except (
        AuthenticationRequiredError,
        InvalidAccessTokenError,
    ) as exc:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    except AdminInactiveError as exc:

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


CurrentAdmin = Annotated[
    Admin,
    Depends(get_current_admin),
]