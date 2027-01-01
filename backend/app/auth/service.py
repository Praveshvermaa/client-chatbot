import asyncio
from functools import lru_cache
from uuid import UUID, uuid4

import jwt
from sqlalchemy.exc import IntegrityError

from app.auth.exceptions import (
    AdminAlreadyExistsError,
    AdminInactiveError,
    AuthenticationRequiredError,
    InvalidAccessTokenError,
    InvalidAdminDataError,
    InvalidCredentialsError,
)
from app.auth.password import PasswordService, password_service
from app.auth.token import TokenService, token_service
from app.database.session import AsyncSessionLocal
from app.models.admin import Admin
from app.repositories.admin_repository import (
    AdminRepository,
    admin_repository,
)
from app.schemas.auth import AdminCreate, LoginRequest


class AuthenticationService:

    def __init__(
        self,
        repository: AdminRepository | None = None,
        passwords: PasswordService | None = None,
        tokens: TokenService | None = None,
        session_factory=None,
    ) -> None:

        self.repository = (
            repository
            if repository is not None
            else admin_repository
        )

        self.passwords = (
            passwords
            if passwords is not None
            else password_service
        )

        self.tokens = (
            tokens
            if tokens is not None
            else token_service
        )

        self.session_factory = (
            session_factory
            if session_factory is not None
            else AsyncSessionLocal
        )

        self._dummy_hash = self.passwords.hash_password(
            uuid4().hex
        )

        self._password_semaphore = asyncio.Semaphore(2)

    async def _run_password_operation(
        self,
        operation,
        *args,
    ):

        async with self._password_semaphore:

            return await asyncio.to_thread(
                operation,
                *args,
            )

    async def create_admin(
        self,
        data: AdminCreate,
    ) -> Admin:

        email = str(data.email).strip().lower()
        full_name = data.full_name.strip()

        if not full_name:
            raise InvalidAdminDataError(
                "Full name cannot be empty."
            )

        if not data.password.strip():
            raise InvalidAdminDataError(
                "Password cannot be empty."
            )

        password_hash = await self._run_password_operation(
            self.passwords.hash_password,
            data.password,
        )

        try:

            async with self.session_factory() as session:

                async with session.begin():

                    existing_admin = (
                        await self.repository.get_by_email(
                            session,
                            email,
                        )
                    )

                    if existing_admin is not None:

                        raise AdminAlreadyExistsError(
                            "An admin with this email already exists."
                        )

                    admin = await self.repository.create_admin(
                        session,
                        email=email,
                        full_name=full_name,
                        password_hash=password_hash,
                    )

                return admin

        except IntegrityError as exc:

            async with self.session_factory() as session:

                existing_admin = (
                    await self.repository.get_by_email(
                        session,
                        email,
                    )
                )

                if existing_admin is not None:

                    raise AdminAlreadyExistsError(
                        "An admin with this email already exists."
                    ) from exc

            raise

    async def login(
        self,
        data: LoginRequest,
    ) -> tuple[Admin, str]:

        email = str(data.email).strip().lower()

        if not data.password.strip():

            raise InvalidCredentialsError(
                "Invalid email or password."
            )

        # Read account information using a short-lived session.

        async with self.session_factory() as session:

            admin = await self.repository.get_by_email(
                session,
                email,
            )

        stored_hash = (
            admin.password_hash
            if admin is not None
            else self._dummy_hash
        )

        # Argon2 verification is performed outside the DB session.

        is_valid, updated_hash = (
            await self._run_password_operation(
                self.passwords.verify_and_update,
                data.password,
                stored_hash,
            )
        )

        if (
            admin is None
            or not is_valid
            or not admin.is_active
        ):

            raise InvalidCredentialsError(
                "Invalid email or password."
            )

        # Open a new transaction for account updates.

        async with self.session_factory() as session:

            async with session.begin():

                current_admin = await session.get(
                    Admin,
                    admin.id,
                    with_for_update=True,
                )

                if (
                    current_admin is None
                    or not current_admin.is_active
                    or current_admin.password_hash != stored_hash
                ):

                    raise InvalidCredentialsError(
                        "Invalid email or password."
                    )

                if updated_hash is not None:

                    await self.repository.update_password(
                        session,
                        current_admin,
                        updated_hash,
                    )

                await self.repository.update_last_login(
                    session,
                    current_admin,
                )

                await session.refresh(current_admin)

            access_token = self.tokens.create_access_token(
                current_admin.id
            )

            return current_admin, access_token

    async def authenticate(
        self,
        access_token: str | None,
    ) -> Admin:

        if not access_token:

            raise AuthenticationRequiredError(
                "Authentication required."
            )

        try:

            admin_id: UUID = self.tokens.decode_access_token(
                access_token
            )

        except jwt.InvalidTokenError as exc:

            raise InvalidAccessTokenError(
                "Invalid or expired access token."
            ) from exc

        async with self.session_factory() as session:

            admin = await self.repository.get_by_id(
                session,
                admin_id,
            )

            if admin is None:

                raise InvalidAccessTokenError(
                    "Invalid or expired access token."
                )

            if not admin.is_active:

                raise AdminInactiveError(
                    "Admin account is disabled."
                )

            return admin


@lru_cache
def get_authentication_service() -> AuthenticationService:

    return AuthenticationService()