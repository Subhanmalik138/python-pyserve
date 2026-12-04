"""App dispatch tests: routing, shorthands, error handling, middleware."""

import json

import pytest

from pyserve import PyServe, Request, json_response, text_response


def make_app():
    app = PyServe("test")

    @app.get("/")
    def index(request):
        return {"ok": True}

    @app.get("/hello/{name}")
    def hello(request):
        return f"hello {request.params['name']}"

    @app.get("/html")
    def html(request):
        return "<h1>hi</h1>"

    @app.get("/users/{user_id:int}")
    def user(request):
        return json_response({"id": request.params["user_id"]})

    @app.post("/echo")
    def echo(request):
        return request.json()

    @app.get("/boom")
    def boom(request):
        raise RuntimeError("kaboom")

    @app.get("/custom-error")
    def custom_error(request):
        raise ValueError("bad value")

    @app.exception_handler(ValueError)
    def value_error_handler(request):
        return json_response({"error": str(request.state["exception"])}, status=422)

    return app


def test_dict_handler_becomes_json():
    app = make_app()
    response = app.handle(Request("GET", "/"))
    assert response.status == 200
    assert json.loads(response.body) == {"ok": True}
    assert "application/json" in response.headers["content-type"]


def test_str_handler_plain_vs_html_sniffing():
    app = make_app()
    plain = app.handle(Request("GET", "/hello/ada"))
    assert plain.body == b"hello ada"
    assert "text/plain" in plain.headers["content-type"]
    html = app.handle(Request("GET", "/html"))
    assert html.body == b"<h1>hi</h1>"
    assert "text/html" in html.headers["content-type"]


def test_path_params_reach_handler():
    app = make_app()
    response = app.handle(Request("GET", "/users/7"))
    assert json.loads(response.body) == {"id": 7}


def test_post_json_body_echo():
    app = make_app()
    response = app.handle(
        Request("POST", "/echo", {"Content-Type": "application/json"}, b'{"x": 1}')
    )
    assert json.loads(response.body) == {"x": 1}


def test_unknown_path_is_404_text():
    app = make_app()
    response = app.handle(Request("GET", "/missing"))
    assert response.status == 404
    assert response.body == b"404 Not Found"


def test_unknown_path_is_404_json_when_client_accepts_json():
    app = make_app()
    response = app.handle(Request("GET", "/missing", {"Accept": "application/json"}))
    assert response.status == 404
    assert json.loads(response.body) == {"error": "Not Found", "status": 404}


def test_wrong_method_is_405_with_allow_header():
    app = make_app()
    response = app.handle(Request("DELETE", "/"))
    assert response.status == 405
    assert response.headers["allow"] == "GET"


def test_custom_404_handler():
    app = make_app()

    @app.error_handler(404)
    def not_found(request):
        return json_response({"error": "nope", "path": request.path}, status=404)

    response = app.handle(Request("GET", "/missing"))
    assert response.status == 404
    assert json.loads(response.body) == {"error": "nope", "path": "/missing"}


def test_handler_exception_becomes_500():
    app = make_app()
    response = app.handle(Request("GET", "/boom"))
    assert response.status == 500


def test_registered_exception_handler_runs():
    app = make_app()
    response = app.handle(Request("GET", "/custom-error"))
    assert response.status == 422
    assert json.loads(response.body) == {"error": "bad value"}


def test_middleware_runs_in_registration_order():
    app = PyServe("order")
    seen = []

    @app.use
    def first(request, next_):
        seen.append("first-in")
        response = next_(request)
        seen.append("first-out")
        return response

    @app.use
    def second(request, next_):
        seen.append("second-in")
        response = next_(request)
        seen.append("second-out")
        return response

    @app.get("/")
    def index(request):
        seen.append("handler")
        return text_response("ok")

    app.handle(Request("GET", "/"))
    assert seen == ["first-in", "second-in", "handler", "second-out", "first-out"]


def test_middleware_can_short_circuit():
    app = PyServe("gate")

    @app.use
    def gate(request, next_):
        if request.headers.get("x-token") != "secret":
            return text_response("forbidden", status=403)
        return next_(request)

    @app.get("/")
    def index(request):
        return text_response("ok")

    assert app.handle(Request("GET", "/")).status == 403
    assert app.handle(Request("GET", "/", {"X-Token": "secret"})).status == 200


def test_tuple_shorthand_sets_status():
    app = PyServe("tuple")

    @app.get("/created")
    def created(request):
        return ({"id": 1}, 201)

    response = app.handle(Request("GET", "/created"))
    assert response.status == 201
    assert json.loads(response.body) == {"id": 1}


def test_none_handler_returns_204():
    app = PyServe("none")

    @app.delete("/x")
    def delete_x(request):
        return None

    response = app.handle(Request("DELETE", "/x"))
    assert response.status == 204
    assert response.body == b""


def test_head_request_reaches_get_route_via_server():
    # HEAD is dispatched through the same table; the server strips the body.
    app = make_app()
    response = app.handle(Request("HEAD", "/"))
    assert response.status == 200
