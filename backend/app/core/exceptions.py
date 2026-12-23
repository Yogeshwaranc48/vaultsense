from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class VaultSenseError(Exception):
    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "BAD_REQUEST"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class AuthenticationError(VaultSenseError):
    def __init__(self, message: str = "Invalid authentication credentials"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, "AUTHENTICATION_ERROR")


class AuthorizationError(VaultSenseError):
    def __init__(self, message: str = "You do not have permission to access this resource"):
        super().__init__(message, status.HTTP_403_FORBIDDEN, "AUTHORIZATION_ERROR")


class NotFoundError(VaultSenseError):
    def __init__(self, message: str = "Requested resource was not found"):
        super().__init__(message, status.HTTP_404_NOT_FOUND, "NOT_FOUND")


class ConflictError(VaultSenseError):
    def __init__(self, message: str = "Resource already exists"):
        super().__init__(message, status.HTTP_409_CONFLICT, "CONFLICT")


class RateLimitError(VaultSenseError):
    def __init__(self, message: str = "Too many attempts. Please try again later."):
        super().__init__(message, status.HTTP_429_TOO_MANY_REQUESTS, "RATE_LIMIT_EXCEEDED")


class ValidationError(VaultSenseError):
    def __init__(self, message: str = "Validation failed"):
        super().__init__(message, status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR")


async def vaultsense_exception_handler(_: Request, exc: VaultSenseError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


async def generic_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    # Never expose internal stack traces or database details in HTTP responses
    if isinstance(exc, HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": "HTTP_ERROR", "message": str(exc.detail)}},
        )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected internal error occurred."}},
    )
