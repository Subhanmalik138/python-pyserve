"""PyServe — a zero-dependency Python micro web framework.

Routing, middleware, JSON APIs and static files on the standard library
only. Start here::

    from pyserve import PyServe, json_response

    app = PyServe()

    @app.get("/hello/{name}")
    def hello(request):
        return json_response({"hello": request.params["name"]})
"""

from .app import PyServe
from .middleware import cors, logger, request_id
from .request import Headers, Request, Response, html_response, json_response, redirect, text_response
from .router import MethodNotAllowed, RouteNotFound

__version__ = "0.1.0"

__all__ = [
    "PyServe",
    "Request",
    "Response",
    "Headers",
    "RouteNotFound",
    "MethodNotAllowed",
    "json_response",
    "text_response",
    "html_response",
    "redirect",
    "logger",
    "cors",
    "request_id",
    "__version__",
]
