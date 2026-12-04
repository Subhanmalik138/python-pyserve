"""The application: route registration, middleware chain, dispatch, server.

Design decisions:

* Handlers are plain functions ``handler(request) -> Response`` (or a
  ``str``/``dict``/``tuple`` shorthand, normalised by the dispatcher).
  Nothing in a handler knows about sockets, so it can be unit-tested by
  calling ``app.handle(request)`` directly.
* Middleware wraps the dispatcher as ``middleware(request, next)`` where
  ``next`` is the rest of the chain. Registration order is execution
  order, outermost first.
* Errors are values, not crashes: unknown paths become 404, wrong
  methods 405, handler exceptions 500 (or a registered handler). The
  dev server never dies because of one bad request.
"""

from __future__ import annotations

import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Iterable

from .request import Headers, Request, Response, html_response, json_response, text_response
from .router import MethodNotAllowed, RouteNotFound, Router
from .static import StaticFiles

__all__ = ["PyServe", "Middleware"]

Handler = Callable[[Request], Any]
Middleware = Callable[[Request, Callable[[Request], Response]], Response]


class PyServe:
    """A tiny web application."""

    def __init__(self, name: str = "pyserve") -> None:
        self.name = name
        self.router = Router()
        self._middlewares: list[Middleware] = []
        self._error_handlers: dict[int, Handler] = {}
        self._exception_handlers: dict[type[Exception], Handler] = {}
        self._static_mounts: list[tuple[str, StaticFiles]] = []

    # -- route registration -------------------------------------------

    def route(self, pattern: str, methods: Iterable[str] = ("GET",)) -> Callable[[Handler], Handler]:
        def decorator(handler: Handler) -> Handler:
            for method in methods:
                self.router.add(method, pattern, handler)
            return handler

        return decorator

    def get(self, pattern: str) -> Callable[[Handler], Handler]:
        return self.route(pattern, ("GET",))

    def post(self, pattern: str) -> Callable[[Handler], Handler]:
        return self.route(pattern, ("POST",))

    def put(self, pattern: str) -> Callable[[Handler], Handler]:
        return self.route(pattern, ("PUT",))

    def patch(self, pattern: str) -> Callable[[Handler], Handler]:
        return self.route(pattern, ("PATCH",))

    def delete(self, pattern: str) -> Callable[[Handler], Handler]:
        return self.route(pattern, ("DELETE",))

    def add_route(self, method: str, pattern: str, handler: Handler) -> None:
        self.router.add(method, pattern, handler)

    def use(self, middleware: Middleware) -> Middleware:
        """Register middleware; runs in registration order, outermost first."""
        self._middlewares.append(middleware)
        return middleware

    def error_handler(self, status: int) -> Callable[[Handler], Handler]:
        """Register a handler for an HTTP error status (404, 405, 500...)."""

        def decorator(handler: Handler) -> Handler:
            self._error_handlers[status] = handler
            return handler

        return decorator

    def exception_handler(self, exc_type: type[Exception]) -> Callable[[Handler], Handler]:
        """Register a handler for a raised exception type."""

        def decorator(handler: Handler) -> Handler:
            self._exception_handlers[exc_type] = handler
            return handler

        return decorator

    def static(self, url_prefix: str, directory: str | Path) -> None:
        """Serve files from ``directory`` under ``url_prefix`` (e.g. ``/static``)."""
        prefix = "/" + url_prefix.strip("/")
        self._static_mounts.append((prefix, StaticFiles(directory)))

    # -- dispatch ------------------------------------------------------

    def handle(self, request: Request) -> Response:
        """Run one request through middleware + routing, never raising."""
        chain = self._build_chain()
        try:
            return chain(request)
        except Exception:  # pragma: no cover - defensive; dispatch guards below
            traceback.print_exc()
            return self._error_response(request, 500, "Internal Server Error")

    def _build_chain(self) -> Callable[[Request], Response]:
        handler: Callable[[Request], Response] = self._dispatch
        for middleware in reversed(self._middlewares):
            nxt = handler

            def wrapped(request: Request, mw=middleware, nxt=nxt) -> Response:
                return self._normalise(mw(request, nxt))

            handler = wrapped
        return handler

    def _dispatch(self, request: Request) -> Response:
        # Static files win over routes only when the file exists; a missing
        # file falls through so a route can still answer the same URL.
        for prefix, files in self._static_mounts:
            if request.path == prefix or request.path.startswith(prefix + "/"):
                response = files.serve(request, request.path[len(prefix):] or "/")
                if response is not None:
                    return response
        try:
            handler, params = self.router.match(request.method, request.path)
        except MethodNotAllowed as exc:
            # A HEAD request may be served by a GET route; the server
            # strips the body, so the handler never needs to know.
            if request.method == "HEAD":
                try:
                    handler, params = self.router.match("GET", request.path)
                except (MethodNotAllowed, RouteNotFound):
                    response = self._error_response(request, 405, "Method Not Allowed")
                    response.set_header("Allow", ", ".join(exc.allowed))
                    return response
            else:
                response = self._error_response(request, 405, "Method Not Allowed")
                response.set_header("Allow", ", ".join(exc.allowed))
                return response
        except RouteNotFound:
            return self._error_response(request, 404, "Not Found")
        request.params = params
        try:
            return self._normalise(handler(request))
        except Exception as exc:
            for exc_type, exc_handler in self._exception_handlers.items():
                if isinstance(exc, exc_type):
                    request.state["exception"] = exc
                    return self._normalise(exc_handler(request))
            traceback.print_exc()
            return self._error_response(request, 500, "Internal Server Error")

    def _error_response(self, request: Request, status: int, message: str) -> Response:
        if status in self._error_handlers:
            try:
                return self._normalise(self._error_handlers[status](request))
            except Exception:
                traceback.print_exc()
        if "application/json" in request.headers.get("accept", ""):
            return json_response({"error": message, "status": status}, status=status)
        return text_response(f"{status} {message}", status=status)

    @staticmethod
    def _normalise(result: Any) -> Response:
        """Accept handler shorthands: Response, str, dict, (body, status)."""
        if isinstance(result, Response):
            return result
        if isinstance(result, dict):
            return json_response(result)
        if isinstance(result, str):
            return html_response(result) if result.lstrip().startswith("<") else text_response(result)
        if isinstance(result, tuple) and len(result) == 2:
            body, status = result
            if isinstance(body, dict):
                return json_response(body, status=status)
            return Response(body, status=status)
        if result is None:
            return Response(b"", status=204)
        raise TypeError(f"handler returned unsupported value of type {type(result).__name__}")

    # -- serving --------------------------------------------------------

    def run(self, host: str = "127.0.0.1", port: int = 8000) -> None:
        """Serve forever on a threaded HTTP server (development use)."""
        server = self._make_server(host, port)
        print(f"pyserve: {self.name} listening on http://{host}:{server.server_address[1]}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\npyserve: shutting down")
        finally:
            server.server_close()

    def _make_server(self, host: str, port: int) -> ThreadingHTTPServer:
        app = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                request = Request(
                    method,
                    self.path,
                    headers=Headers(dict(self.headers.items())),
                    body=body,
                    remote_addr=self.client_address[0],
                )
                response = app.handle(request)
                self.send_response(response.status)
                for name, value in response.headers.items():
                    self.send_header(name, value)
                self.end_headers()
                if method != "HEAD":
                    self.wfile.write(response.body)

            def do_GET(self) -> None:
                self._handle("GET")

            def do_HEAD(self) -> None:
                self._handle("HEAD")

            def do_POST(self) -> None:
                self._handle("POST")

            def do_PUT(self) -> None:
                self._handle("PUT")

            def do_PATCH(self) -> None:
                self._handle("PATCH")

            def do_DELETE(self) -> None:
                self._handle("DELETE")

            def do_OPTIONS(self) -> None:
                self._handle("OPTIONS")

            def log_message(self, fmt: str, *args: Any) -> None:
                pass  # logging is the logger middleware's job, not stdlib's

        return ThreadingHTTPServer((host, port), Handler)
