from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
)

from app.api.dependencies import (
    AuthenticationServiceDep,
    CurrentAdmin,
    require_trusted_origin,
)
from app.auth.exceptions import InvalidCredentialsError
from app.config import settings
from app.schemas.auth import (
    AdminResponse,
    LoginRequest,
    LoginResponse,
    LogoutResponse,
)


auth_router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    dependencies=[
        Depends(require_trusted_origin),
    ],
)


@auth_router.post(
    "/login",
    response_model=LoginResponse,
)
async def login(
    data: LoginRequest,
    response: Response,
    service: AuthenticationServiceDep,
) -> LoginResponse:

    try:

        admin, access_token = await service.login(data)

    except InvalidCredentialsError as exc:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        ) from exc

    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        max_age=settings.auth_cookie_max_age,
        path="/api",
    )

    response.headers["Cache-Control"] = "no-store"

    return LoginResponse(
        admin=AdminResponse.model_validate(admin),
    )


@auth_router.post(
    "/logout",
    response_model=LogoutResponse,
)
async def logout(
    response: Response,
) -> LogoutResponse:

    response.delete_cookie(
        key=settings.auth_cookie_name,
        path="/api",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )

    response.headers["Cache-Control"] = "no-store"

    return LogoutResponse()


@auth_router.get(
    "/me",
    response_model=AdminResponse,
)
async def get_me(
    response: Response,
    current_admin: CurrentAdmin,
) -> AdminResponse:

    response.headers["Cache-Control"] = "no-store"

    return AdminResponse.model_validate(
        current_admin
    )