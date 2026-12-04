"""Static file serving with path-traversal protection.

A request for ``/static/../secret`` must never escape the served
directory: the requested path is resolved and checked to still live
under the root before anything is read.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path

from .request import Request, Response

__all__ = ["StaticFiles"]


class StaticFiles:
    def __init__(self, directory: str | Path) -> None:
        self.root = Path(directory).resolve()
        if not self.root.is_dir():
            raise ValueError(f"static directory does not exist: {directory}")

    def serve(self, request: Request, subpath: str) -> Response | None:
        """Serve ``subpath`` or return None when the file does not exist.

        Returning None (instead of a 404) lets the app fall through to a
        route registered for the same URL.
        """
        if request.method not in ("GET", "HEAD"):
            return None
        candidate = (self.root / subpath.lstrip("/")).resolve()
        if not candidate.is_relative_to(self.root) or not candidate.is_file():
            return None
        content_type, _ = mimetypes.guess_type(candidate.name)
        return Response(
            candidate.read_bytes(),
            status=200,
            content_type=content_type or "application/octet-stream",
            headers={"Cache-Control": "public, max-age=3600"},
        )
