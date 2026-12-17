"""
Centralised error handling: every error response has the same shape and a
request ID, and never contains stack traces, SQL, or the values a client sent.

    {"detail": <message or validation list>,
     "error": {"code": "...", "message": "...", "request_id": "..."}}

`detail` is kept for compatibility with FastAPI clients; `error` is the stable envelope.
"""

import logging
from http import HTTPStatus
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.request_context import bind_request_id, get_request_id, request_id_from_scope, reset_request_id

logger = logging.getLogger("app.errors")

_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
}


def _envelope(status: int, message: str, detail: Any, request_id: Optional[str] = None) -> Dict[str, Any]:
    return {
        "detail": detail,
        "error": {
            "code": _CODES.get(status, "internal_error" if status >= 500 else "error"),
            "message": message,
            "request_id": request_id or get_request_id(),
        },
    }


def sanitize_validation_errors(errors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    SECURITY: drop `input` and `ctx` from validation errors. Pydantic echoes the
    rejected value there, which can be a password or token.
    """
    return [{"type": e.get("type"), "loc": list(e.get("loc", ())), "msg": e.get("msg")} for e in errors]


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    status = exc.status_code
    message = exc.detail if isinstance(exc.detail, str) else HTTPStatus(status).phrase
    if status >= 500:
        message = "Internal server error"
    return JSONResponse(
        _envelope(status, message, message if status >= 500 else exc.detail),
        status_code=status,
        headers=getattr(exc, "headers", None),
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = sanitize_validation_errors(list(exc.errors()))
    first = errors[0]["msg"] if errors else "Invalid request"
    # Log where it failed, never what was sent
    logger.info("Request validation failed: %s", [".".join(map(str, e["loc"])) for e in errors])
    return JSONResponse(_envelope(422, str(first).removeprefix("Value error, "), errors), status_code=422)


def _cors_headers_for(request: Request) -> Dict[str, str]:
    """
    Unhandled errors are answered by Starlette's outermost error middleware,
    outside CORSMiddleware, so they would carry no CORS headers and the browser
    would show a network error. Add them, using the same allow-list (never a wildcard echo).
    """
    origin = request.headers.get("origin")
    if origin and origin in settings.ALLOWED_ORIGINS:
        return {"Access-Control-Allow-Origin": origin, "Vary": "Origin", "Access-Control-Expose-Headers": "X-Request-ID"}
    return {}


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    rid = request_id_from_scope(request.scope)
    token = bind_request_id(rid)
    try:
        # Full traceback goes to the server log (redacted, with the request ID), never to the client
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    finally:
        reset_request_id(token)
    return JSONResponse(
        _envelope(500, "Internal server error", "Internal server error", rid),
        status_code=500,
        headers={"X-Request-ID": rid, **_cors_headers_for(request)},
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
