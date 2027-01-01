from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import jwt

from app.config import settings


class TokenService:

    def __init__(self) -> None:

        self._secret_key = (
            settings.jwt_secret_key.get_secret_value()
        )

        self._algorithm = settings.jwt_algorithm
        self._issuer = settings.jwt_issuer
        self._audience = settings.jwt_audience

        self._access_token_expire_minutes = (
            settings.access_token_expire_minutes
        )

    def create_access_token(
        self,
        admin_id: UUID,
    ) -> str:

        if not isinstance(admin_id, UUID):
            raise TypeError("admin_id must be a UUID.")

        now = datetime.now(timezone.utc)

        expires_at = now + timedelta(
            minutes=self._access_token_expire_minutes
        )

        payload = {
            "sub": str(admin_id),
            "iss": self._issuer,
            "aud": self._audience,
            "iat": now,
            "exp": expires_at,
            "jti": str(uuid4()),
            "token_type": "access",
        }

        return jwt.encode(
            payload,
            self._secret_key,
            algorithm=self._algorithm,
        )

    def decode_access_token(
        self,
        token: str,
    ) -> UUID:

        if not isinstance(token, str) or not token.strip():
            raise jwt.InvalidTokenError("Invalid access token.")

        payload = jwt.decode(
            token,
            self._secret_key,
            algorithms=[self._algorithm],
            issuer=self._issuer,
            audience=self._audience,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                    "jti",
                    "token_type",
                ],
            },
        )

        if payload["token_type"] != "access":
            raise jwt.InvalidTokenError("Invalid token type.")

        try:
            admin_id = UUID(payload["sub"])

        except (ValueError, TypeError, AttributeError) as exc:

            raise jwt.InvalidTokenError(
                "Invalid token subject."
            ) from exc

        return admin_id


token_service = TokenService()