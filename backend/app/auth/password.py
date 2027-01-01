from pwdlib import PasswordHash


class PasswordService:

    def __init__(self) -> None:

        self._password_hash = PasswordHash.recommended()

    def hash_password(self, password: str) -> str:

        self._validate_password(password)

        return self._password_hash.hash(password)

    def verify_password(
        self,
        password: str,
        password_hash: str,
    ) -> bool:

        self._validate_password(password)

        return self._password_hash.verify(
            password,
            password_hash,
        )

    def verify_and_update(
        self,
        password: str,
        password_hash: str,
    ) -> tuple[bool, str | None]:

        self._validate_password(password)

        return self._password_hash.verify_and_update(
            password,
            password_hash,
        )

    @staticmethod
    def _validate_password(password: str) -> None:

        if not isinstance(password, str):
            raise TypeError("Password must be a string.")

        if not password or not password.strip():
            raise ValueError("Password cannot be empty.")

        if len(password) > 128:
            raise ValueError("Password cannot exceed 128 characters.")


password_service = PasswordService()