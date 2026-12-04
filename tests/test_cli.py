"""CLI tests: app loading, error paths, and the example app."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pyserve import PyServe
from pyserve.cli import load_app, main

BUILD_DIR = Path(__file__).resolve().parents[1]


def test_load_app_finds_named_app(tmp_path):
    app_file = tmp_path / "myapp.py"
    app_file.write_text(
        "from pyserve import PyServe\n"
        "app = PyServe('mine')\n"
        "@app.get('/')\n"
        "def index(request):\n"
        "    return {'ok': True}\n"
    )
    app = load_app(app_file)
    assert isinstance(app, PyServe)
    assert app.name == "mine"


def test_load_app_finds_unnamed_instance(tmp_path):
    app_file = tmp_path / "other.py"
    app_file.write_text("from pyserve import PyServe\nthing = PyServe('other')\n")
    assert load_app(app_file).name == "other"


def test_load_app_missing_file():
    with pytest.raises(FileNotFoundError):
        load_app("/definitely/not/here.py")


def test_load_app_without_instance(tmp_path):
    app_file = tmp_path / "empty.py"
    app_file.write_text("x = 1\n")
    with pytest.raises(ValueError, match="no PyServe instance"):
        load_app(app_file)


def test_cli_run_missing_file_returns_2(capsys):
    assert main(["run", "/definitely/not/here.py"]) == 2
    assert "not found" in capsys.readouterr().err


def test_example_app_loads_and_answers():
    app = load_app(BUILD_DIR / "examples" / "hello.py")
    from pyserve import Request

    response = app.handle(Request("GET", "/users/2"))
    assert response.status == 200
    assert b"Grace" in response.body
