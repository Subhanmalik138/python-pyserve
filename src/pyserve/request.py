"""HTTP request and response objects.

These are plain data holders: the framework builds a :class:`Request`
from the raw socket bytes and a handler returns a :class:`Response`.
Keeping them free of any socket logic makes handlers trivially testable
without a running server.
"""

from __future__ import annotations

import json
from typing import Any, Mapping
from urllib.parse import parse_qs, urlsplit


class Headers(dict):
    """Case-insensitive header mapping (keys stored lower-cased)."""

    def __init__(self, raw: Mapping[str, str] | None = None) -> None:
        super().__init__()
        for key, value in (raw or {}).items():
            self[key.lower()] = value

    def __getitem__(self, key: str) -> str:  # type: ignore[override]
        return super().__getitem__(key.lower())

    def __setitem__(self, key: str, value: str) -> None:  # type: ignore[override]
        super().__setitem__(key.lower(), value)

    def get(self, key: str, default: Any = None) -> Any:  # type: ignore[override]
        return super().get(key.lower(), default)


class Request:
    """One inbound HTTP request."""

    def __init__(
        self,
        method: str,
        raw_path: str,
        headers: Mapping[str, str] | None = None,
        body: bytes = b"",
        remote_addr: str = "",
    ) -> None:
        self.method = method.upper()
        self.raw_path = raw_path
        split = urlsplit(raw_path)
        self.path = split.path or "/"
        self.query: dict[str, list[str]] = parse_qs(split.query, keep_blank_values=True)
        self.headers = Headers(headers)
        self.body = body
        self.remote_addr = remote_addr
        # Path params filled in by the router; middleware may also stash
        # per-request state here (e.g. a request id).
        self.params: dict[str, Any] = {}
        self.state: dict[str, Any] = {}

    def query_param(self, name: str, default: str | None = None) -> str | None:
        values = self.query.get(name)
        return values[0] if values else default

    def text(self, encoding: str = "utf-8") -> str:
        return self.body.decode(encoding)

    def json(self) -> Any:
        if not self.body:
            raise ValueError("empty request body")
        try:
            return json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid JSON body: {exc}") from exc

    def form(self) -> dict[str, list[str]]:
        content_type = self.headers.get("content-type", "")
        if "application/x-www-form-urlencoded" not in content_type:
            raise ValueError("request body is not a form submission")
        return parse_qs(self.body.decode("utf-8"), keep_blank_values=True)


class Response:
    """One outbound HTTP response."""

    def __init__(
        self,
        body: bytes | str = b"",
        status: int = 200,
        content_type: str = "text/plain; charset=utf-8",
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.body = body.encode("utf-8") if isinstance(body, str) else body
        self.status = status
        self.headers = Headers(headers)
        self.headers.setdefault("content-type", content_type)
        self.headers.setdefault("content-length", str(len(self.body)))

    def set_header(self, name: str, value: str) -> "Response":
        self.headers[name] = value
        return self


def json_response(data: Any, status: int = 200) -> Response:
    """Build a JSON response from a JSON-serialisable value."""
    return Response(
        json.dumps(data, ensure_ascii=False),
        status=status,
        content_type="application/json; charset=utf-8",
    )


def text_response(text: str, status: int = 200) -> Response:
    return Response(text, status=status)


def html_response(html: str, status: int = 200) -> Response:
    return Response(html, status=status, content_type="text/html; charset=utf-8")


def redirect(location: str, status: int = 302) -> Response:
    return Response(b"", status=status, headers={"Location": location})
