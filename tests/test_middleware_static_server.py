"""Middleware + static files + live-server tests."""

import http.client
import json
import threading

import pytest

from pyserve import PyServe, Request, cors, logger, request_id, text_response
from pyserve.static import StaticFiles


def test_logger_records_method_path_status():
    lines = []
    app = PyServe("log")
    app.use(logger(lines.append))

    @app.get("/ping")
    def ping(request):
        return text_response("pong")

    app.handle(Request("GET", "/ping"))
    assert len(lines) == 1
    assert lines[0].startswith("GET /ping -> 200 (")


def test_cors_adds_origin_header():
    app = PyServe("cors")
    app.use(cors(allow_origin="https://example.com"))

    @app.get("/")
    def index(request):
        return text_response("ok")

    response = app.handle(Request("GET", "/", {"Origin": "https://example.com"}))
    assert response.headers["access-control-allow-origin"] == "https://example.com"


def test_cors_answers_preflight_without_hitting_handler():
    app = PyServe("cors-preflight")
    app.use(cors())
    called = []

    @app.get("/")
    def index(request):
        called.append(True)
        return text_response("ok")

    response = app.handle(
        Request(
            "OPTIONS",
            "/",
            {"Origin": "https://x.test", "Access-Control-Request-Method": "POST"},
        )
    )
    assert response.status == 204
    assert called == []
    assert response.headers["access-control-allow-methods"].startswith("GET")


def test_request_id_reuses_client_id_and_echoes_it():
    app = PyServe("rid")
    app.use(request_id())

    @app.get("/")
    def index(request):
        return text_response(request.state["request_id"])

    response = app.handle(Request("GET", "/", {"X-Request-Id": "abc-123"}))
    assert response.body == b"abc-123"
    assert response.headers["x-request-id"] == "abc-123"


def test_request_id_generates_one_when_missing():
    app = PyServe("rid2")
    app.use(request_id())

    @app.get("/")
    def index(request):
        return text_response("ok")

    response = app.handle(Request("GET", "/"))
    assert response.headers["x-request-id"]  # non-empty UUID


def test_static_serves_file_with_content_type(tmp_path):
    (tmp_path / "style.css").write_text("body { color: red; }")
    files = StaticFiles(tmp_path)
    response = files.serve(Request("GET", "/style.css"), "/style.css")
    assert response is not None
    assert response.status == 200
    assert response.body == b"body { color: red; }"
    assert "text/css" in response.headers["content-type"]


def test_static_missing_file_returns_none(tmp_path):
    files = StaticFiles(tmp_path)
    assert files.serve(Request("GET", "/nope.txt"), "/nope.txt") is None


def test_static_traversal_is_blocked(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("top secret")
    public = tmp_path / "public"
    public.mkdir()
    files = StaticFiles(public)
    assert files.serve(Request("GET", "/../secret.txt"), "/../secret.txt") is None
    assert files.serve(Request("GET", "/..%2Fsecret.txt"), "/..%2Fsecret.txt") is None


def test_static_rejects_nonexistent_directory(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        StaticFiles(tmp_path / "nope")


def test_static_mount_falls_through_to_route(tmp_path):
    (tmp_path / "real.txt").write_text("file")
    app = PyServe("mixed")
    app.static("/static", tmp_path)

    @app.get("/static/missing.txt")
    def missing(request):
        return text_response("from route")

    assert app.handle(Request("GET", "/static/real.txt")).body == b"file"
    assert app.handle(Request("GET", "/static/missing.txt")).body == b"from route"


# -- live server ------------------------------------------------------


@pytest.fixture()
def live_server():
    app = PyServe("live")

    @app.get("/hello/{name}")
    def hello(request):
        return {"hello": request.params["name"]}

    @app.post("/echo")
    def echo(request):
        return request.json()

    server = app._make_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def test_live_server_get_and_json(live_server):
    conn = http.client.HTTPConnection("127.0.0.1", live_server, timeout=5)
    conn.request("GET", "/hello/world")
    response = conn.getresponse()
    assert response.status == 200
    assert json.loads(response.read()) == {"hello": "world"}
    conn.close()


def test_live_server_post_echo(live_server):
    conn = http.client.HTTPConnection("127.0.0.1", live_server, timeout=5)
    conn.request(
        "POST", "/echo", body=b'{"a": 2}', headers={"Content-Type": "application/json"}
    )
    response = conn.getresponse()
    assert response.status == 200
    assert json.loads(response.read()) == {"a": 2}
    conn.close()


def test_live_server_404(live_server):
    conn = http.client.HTTPConnection("127.0.0.1", live_server, timeout=5)
    conn.request("GET", "/nope")
    response = conn.getresponse()
    assert response.status == 404
    response.read()
    conn.close()
