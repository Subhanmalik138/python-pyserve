"""Built-in middleware: request logging, CORS, and a request-id stamp."""

from __future__ import annotations

import time
import uuid
from typing import Callable

from .request import Request, Response

__all__ = ["logger", "cors", "request_id"]


def logger(log: Callable[[str], None] = print) -> Callable:
    """Log ``METHOD path -> status (ms)`` for every request."""

    def middleware(request: Request, next_: Callable[[Request], Response]) -> Response:
        started = time.monotonic()
        response = next_(request)
        elapsed = (time.monotonic() - started) * 1000
        log(f"{request.method} {request.path} -> {response.status} ({elapsed:.1f}ms)")
        return response

    return middleware


def cors(
    allow_origin: str = "*",
    allow_methods: str = "GET, POST, PUT, PATCH, DELETE, OPTIONS",
    allow_headers: str = "Content-Type, Authorization",
    max_age: int = 86400,
) -> Callable:
    """Add CORS headers; answer preflight OPTIONS requests directly."""

    def middleware(request: Request, next_: Callable[[Request], Response]) -> Response:
        if request.method == "OPTIONS" and request.headers.get("access-control-request-method"):
            return Response(
                b"",
                status=204,
                headers={
                    "Access-Control-Allow-Origin": allow_origin,
                    "Access-Control-Allow-Methods": allow_methods,
                    "Access-Control-Allow-Headers": allow_headers,
                    "Access-Control-Max-Age": str(max_age),
                },
            )
        response = next_(request)
        response.set_header("Access-Control-Allow-Origin", allow_origin)
        return response

    return middleware


def request_id(header: str = "X-Request-Id") -> Callable:
    """Stamp each request with an id (reusing the client's, if given)."""

    def middleware(request: Request, next_: Callable[[Request], Response]) -> Response:
        rid = request.headers.get(header) or str(uuid.uuid4())
        request.state["request_id"] = rid
        response = next_(request)
        response.set_header(header, rid)
        return response

    return middleware
