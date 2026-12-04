"""Router tests: pattern compilation, converters, precedence, errors."""

import pytest

from pyserve.router import MethodNotAllowed, RouteNotFound, Router


def test_literal_route_matches():
    router = Router()
    handler = object()
    router.add("GET", "/about", handler)
    found, params = router.match("GET", "/about")
    assert found is handler
    assert params == {}


def test_method_is_case_insensitive():
    router = Router()
    handler = object()
    router.add("get", "/x", handler)
    found, _ = router.match("GeT", "/x")
    assert found is handler


def test_str_param_captures_one_segment():
    router = Router()
    router.add("GET", "/users/{name}", lambda r: None)
    _, params = router.match("GET", "/users/ada")
    assert params == {"name": "ada"}


def test_str_param_does_not_cross_slashes():
    router = Router()
    router.add("GET", "/users/{name}", lambda r: None)
    with pytest.raises(RouteNotFound):
        router.match("GET", "/users/ada/lovelace")


def test_int_param_converts_to_int():
    router = Router()
    router.add("GET", "/users/{user_id:int}", lambda r: None)
    _, params = router.match("GET", "/users/42")
    assert params == {"user_id": 42}
    assert isinstance(params["user_id"], int)


def test_int_param_rejects_non_digits():
    router = Router()
    router.add("GET", "/users/{user_id:int}", lambda r: None)
    with pytest.raises(RouteNotFound):
        router.match("GET", "/users/abc")


def test_path_param_captures_rest_of_url():
    router = Router()
    router.add("GET", "/files/{path:path}", lambda r: None)
    _, params = router.match("GET", "/files/a/b/c.txt")
    assert params == {"path": "a/b/c.txt"}


def test_path_converter_must_be_last_segment():
    router = Router()
    with pytest.raises(ValueError, match="must be the final segment"):
        router.add("GET", "/files/{path:path}/more", lambda r: None)


def test_unknown_converter_rejected():
    router = Router()
    with pytest.raises(ValueError, match="unknown converter"):
        router.add("GET", "/x/{y:float}", lambda r: None)


def test_first_registered_route_wins():
    router = Router()
    first, second = object(), object()
    router.add("GET", "/users/{name}", first)
    router.add("GET", "/users/{name}", second)
    found, _ = router.match("GET", "/users/ada")
    assert found is first


def test_literal_beats_param_when_registered_first():
    router = Router()
    literal, param = object(), object()
    router.add("GET", "/users/me", literal)
    router.add("GET", "/users/{name}", param)
    found, _ = router.match("GET", "/users/me")
    assert found is literal


def test_method_not_allowed_lists_allowed_methods():
    router = Router()
    router.add("GET", "/users", lambda r: None)
    router.add("POST", "/users", lambda r: None)
    with pytest.raises(MethodNotAllowed) as exc_info:
        router.match("DELETE", "/users")
    assert exc_info.value.allowed == ["GET", "POST"]


def test_unknown_path_raises_not_found():
    router = Router()
    router.add("GET", "/users", lambda r: None)
    with pytest.raises(RouteNotFound):
        router.match("GET", "/nope")


def test_trailing_slash_is_significant():
    router = Router()
    router.add("GET", "/users", lambda r: None)
    with pytest.raises(RouteNotFound):
        router.match("GET", "/users/")
