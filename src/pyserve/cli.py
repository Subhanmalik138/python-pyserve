"""Command line interface: ``pyserve run app.py``.

The ``run`` command imports an app module by path and serves the first
:class:`~pyserve.app.PyServe` instance it finds (an attribute named
``app`` wins, otherwise any PyServe instance in module scope).
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

from . import __version__
from .app import PyServe

__all__ = ["main", "load_app"]


def load_app(path: str | Path) -> PyServe:
    """Import ``path`` as a module and return its PyServe instance."""
    module_path = Path(path).resolve()
    if not module_path.is_file():
        raise FileNotFoundError(f"app file not found: {path}")
    spec = importlib.util.spec_from_file_location("pyserve_user_app", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import app file: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["pyserve_user_app"] = module
    spec.loader.exec_module(module)
    if isinstance(getattr(module, "app", None), PyServe):
        return module.app
    for value in vars(module).values():
        if isinstance(value, PyServe):
            return value
    raise ValueError(f"no PyServe instance found in {path} (expected an `app` variable)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="pyserve", description="Zero-dependency Python micro web framework."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="serve an app file")
    run.add_argument("app", help="path to a .py file defining a PyServe app")
    run.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    run.add_argument("--port", type=int, default=8000, help="port (default: 8000)")

    args = parser.parse_args(argv)
    if args.command == "run":
        try:
            app = load_app(args.app)
        except (FileNotFoundError, ImportError, ValueError) as exc:
            print(f"pyserve: {exc}", file=sys.stderr)
            return 2
        app.run(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
