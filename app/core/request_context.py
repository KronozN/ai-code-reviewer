"""
Per-request ID for tracing: taken from a valid incoming X-Request-ID or generated,
returned on every response, and attached to every log line of that request.
"""

import re
import uuid
from contextvars import ContextVar

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_request_id: ContextVar[str] = ContextVar("request_id", default="-")
# Accept only short, plain IDs from clients (no header/log injection)
_VALID_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def get_request_id() -> str:
    return _request_id.get()


def request_id_from_scope(scope: Scope) -> str:
    """The ID stored on the request; still available after the middleware has exited
    (unhandled errors are answered by Starlette's outermost error middleware)."""
    return (scope.get("state") or {}).get("request_id") or get_request_id()


def bind_request_id(rid: str):
    """Set the request ID for log records; returns a token for reset()."""
    return _request_id.set(rid)


def reset_request_id(token) -> None:
    _request_id.reset(token)


class RequestIDMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope.get("headers") or []).get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if _VALID_ID.match(incoming) else uuid.uuid4().hex
        token = _request_id.set(rid)
        scope.setdefault("state", {})["request_id"] = rid

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["X-Request-ID"] = rid
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            _request_id.reset(token)
