class AuthenticationError(Exception):
    """Base exception for authentication-related errors."""


class InvalidCredentialsError(AuthenticationError):
    """Raised when login credentials are invalid."""


class InvalidAccessTokenError(AuthenticationError):
    """Raised when an access token is invalid or expired."""


class AuthenticationRequiredError(AuthenticationError):
    """Raised when authentication credentials are missing."""


class AdminInactiveError(AuthenticationError):
    """Raised when an admin account is disabled."""


class AdminAlreadyExistsError(AuthenticationError):
    """Raised when an admin account already exists."""


class InvalidAdminDataError(AuthenticationError):
    """Raised when admin account data is invalid."""