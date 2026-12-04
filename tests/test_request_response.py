"""Request/Response tests: parsing, headers, body helpers, shorthands."""

import json

import pytest

from pyserve.request import (
    Headers,
    Request,
    Response,
    html_response,
    json_response,
    redirect,
    text_response,
)


def test_headers_are_case_insensitive():
    headers = Headers({"Content-Type": "text/html", "X-Custom": "1"})
    assert headers["content-type"] == "text/html"
    assert headers["CONTENT-TYPE"] == "text/html"
    assert headers.get("x-custom") == "1"
    headers["X-New"] = "2"
    assert headers["x-new"] == "2"


def test_request_splits_path_and_query():
    request = Request("GET", "/search?q=py&lang=en&lang=fr")
    assert request.path == "/search"
    assert request.query == {"q": ["py"], "lang": ["en", "fr"]}
    assert request.query_param("q") == "py"
    assert request.query_param("missing") is None
    assert request.query_param("missing", "dflt") == "dflt"


def test_request_json_parses_body():
    request = Request(
        "POST", "/x", {"Content-Type": "application/json"}, b'{"a": 1}'
    )
    assert request.json() == {"a": 1}


def test_request_json_rejects_bad_body():
    request = Request("POST", "/x", {}, b"{not json")
    with pytest.raises(ValueError, match="invalid JSON"):
        request.json()


def test_request_json_rejects_empty_body():
    request = Request("POST", "/x", {}, b"")
    with pytest.raises(ValueError, match="empty request body"):
        request.json()


def test_request_form_parses_urlencoded_body():
    body = b"name=ada&tag=a&tag=b"
    request = Request(
        "POST", "/x", {"Content-Type": "application/x-www-form-urlencoded"}, body
    )
    assert request.form() == {"name": ["ada"], "tag": ["a", "b"]}


def test_request_form_rejects_wrong_content_type():
    request = Request("POST", "/x", {"Content-Type": "text/plain"}, b"a=1")
    with pytest.raises(ValueError, match="not a form"):
        request.form()


def test_response_defaults():
    response = Response("hello")
    assert response.status == 200
    assert response.body == b"hello"
    assert response.headers["content-type"].startswith("text/plain")
    assert response.headers["content-length"] == "5"


def test_json_response_sets_content_type_and_body():
    response = json_response({"a": 1}, status=201)
    assert response.status == 201
    assert response.headers["content-type"].startswith("application/json")
    assert json.loads(response.body) == {"a": 1}


def test_html_and_text_helpers():
    assert html_response("<b>x</b>").headers["content-type"].startswith("text/html")
    assert text_response("x").headers["content-type"].startswith("text/plain")


def test_redirect_sets_location():
    response = redirect("/new", status=301)
    assert response.status == 301
    assert response.headers["location"] == "/new"
