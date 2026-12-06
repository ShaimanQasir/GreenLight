"""Unified API response envelope, domain exceptions, and FastAPI error handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    """Standard API envelope required across every JSON endpoint."""

    status: int
    success: bool
    message: str
    data: Any = Field(default_factory=list)


def build_response(
    *,
    status: int = 200,
    success: bool = True,
    message: str = "OK",
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build a JSONResponse conforming to the {status, success, message, data} contract."""
    payload: ApiResponse[Any] = ApiResponse(
        status=status,
        success=success,
        message=message,
        data=[] if data is None else data,
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(mode="json"),
        headers=headers,
    )


def ok(
    data: Any = None,
    message: str = "Success",
    status: int = 200,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Return a standardized 2xx success response."""
    return build_response(status=status, success=True, message=message, data=data, headers=headers)


def created(data: Any = None, message: str = "Created") -> JSONResponse:
    """Return a standardized 201 Created response."""
    return build_response(status=201, success=True, message=message, data=data)


def fail(
    message: str,
    status: int = 400,
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Return a standardized error response with data defaulting to []."""
    return build_response(
        status=status,
        success=False,
        message=message,
        data=[] if data is None else data,
        headers=headers,
    )


class AppError(Exception):
    """Base application error serialized into the unified ApiResponse format."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        data: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.data = [] if data is None else data
        self.headers = headers


class BadRequestError(AppError):
    def __init__(self, message: str = "Bad request", data: Any = None) -> None:
        super().__init__(message=message, status_code=400, data=data)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(message=message, status_code=401)


class ForbiddenError(AppError):
    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(message=message, status_code=403)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(message=message, status_code=404)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource conflict") -> None:
        super().__init__(message=message, status_code=409)


class RateLimitError(AppError):
    def __init__(self, message: str = "Rate limit exceeded", retry_after: int = 60) -> None:
        super().__init__(
            message=message,
            status_code=429,
            data={"retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


class ExternalServiceError(AppError):
    def __init__(
        self,
        message: str = "Upstream service unavailable",
        status_code: int = 502,
    ) -> None:
        super().__init__(message=message, status_code=status_code)


def install_exception_handlers(app: FastAPI) -> None:
    """Attach uniform JSON exception handlers for {status, success, message, data}."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return fail(exc.message, status=exc.status_code, data=exc.data, headers=exc.headers)

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        msg = exc.detail if isinstance(exc.detail, str) else "HTTP error"
        return fail(msg, status=exc.status_code, headers=dict(exc.headers or {}))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        errors = [
            {
                "loc": list(err.get("loc", [])),
                "msg": err.get("msg", "Invalid field"),
                "type": err.get("type", ""),
            }
            for err in exc.errors()
        ]
        return fail("Validation error in request payload", status=422, data=errors)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
        return fail("Internal server error", status=500, data=[])
