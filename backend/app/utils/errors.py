"""Centralized API error types + consistent envelope helpers."""
from typing import Any, Optional


class APIError(Exception):
    def __init__(self, status_code: int, message: str, detail: Optional[Any] = None):
        self.status_code = status_code
        self.message = message
        self.detail = detail
        super().__init__(message)


class NotFoundError(APIError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(404, message)


class PermissionDeniedError(APIError):
    def __init__(self, message: str = "You do not have permission to perform this action"):
        super().__init__(403, message)


def ok(data: Any = None) -> dict:
    return {"success": True, "data": data}


def fail(message: str, detail: Optional[Any] = None) -> dict:
    return {"success": False, "message": message, "detail": detail}
