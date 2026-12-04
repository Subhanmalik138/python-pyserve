"""Route table: pattern compilation and matching.

A pattern is a path template such as ``/users/{id:int}`` or
``/files/{path:path}``. Segments are matched literally except for
``{name}`` placeholders, which capture one path segment, and the typed
converters ``:int`` and ``:path`` (``:path`` captures the rest of the
URL, including slashes).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

__all__ = ["Route", "Router", "RouteNotFound", "MethodNotAllowed"]


class RouteNotFound(Exception):
    """No route matches the requested path at all."""


class MethodNotAllowed(Exception):
    """The path matches a route, but not for this HTTP method."""

    def __init__(self, allowed: list[str]) -> None:
        super().__init__(f"method not allowed; allowed: {', '.join(allowed)}")
        self.allowed = allowed


_CONVERTERS = {
    "int": (r"(\d+)", int),
    "str": (r"([^/]+)", str),
    "path": (r"(.+)", str),
}

_SEGMENT_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)(?::([a-z]+))?\}")


@dataclass(frozen=True)
class Route:
    """A single compiled route."""

    method: str
    pattern: str
    handler: Callable[..., Any]
    regex: re.Pattern = field(init=False, repr=False)
    param_names: tuple[str, ...] = field(init=False, repr=False)
    converters: dict[str, Callable[[str], Any]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        names: list[str] = []
        converters: dict[str, Callable[[str], Any]] = {}
        parts = ["^"]
        pos = 0
        for match in _SEGMENT_RE.finditer(self.pattern):
            parts.append(re.escape(self.pattern[pos : match.start()]))
            name, conv = match.group(1), match.group(2) or "str"
            if conv not in _CONVERTERS:
                raise ValueError(
                    f"unknown converter ':{conv}' in route {self.pattern!r}; "
                    f"expected one of {sorted(_CONVERTERS)}"
                )
            regex_part, caster = _CONVERTERS[conv]
            parts.append(regex_part)
            names.append(name)
            converters[name] = caster
            pos = match.end()
        parts.append(re.escape(self.pattern[pos:]))
        parts.append("$")
        # A {name:path} segment must be the last one; anything after it
        # would be unreachable, so fail loudly at registration time.
        if ":path}" in self.pattern and not self.pattern.rstrip().endswith(":path}"):
            raise ValueError(
                f"{{name:path}} must be the final segment in route {self.pattern!r}"
            )
        object.__setattr__(self, "regex", re.compile("".join(parts)))
        object.__setattr__(self, "param_names", tuple(names))
        object.__setattr__(self, "converters", converters)

    def match(self, path: str) -> dict[str, Any] | None:
        """Return the captured path params, or None if the path differs."""
        match = self.regex.match(path)
        if match is None:
            return None
        return {
            name: self.converters[name](value)
            for name, value in zip(self.param_names, match.groups())
        }


class Router:
    """An ordered table of routes, matched first-registered first."""

    def __init__(self) -> None:
        self._routes: list[Route] = []

    def add(self, method: str, pattern: str, handler: Callable[..., Any]) -> Route:
        route = Route(method.upper(), pattern, handler)
        self._routes.append(route)
        return route

    def match(self, method: str, path: str) -> tuple[Callable[..., Any], dict[str, Any]]:
        """Find the handler for ``method`` + ``path``.

        Raises :class:`RouteNotFound` when no route matches the path and
        :class:`MethodNotAllowed` when the path exists for other methods.
        """
        allowed: list[str] = []
        for route in self._routes:
            params = route.match(path)
            if params is None:
                continue
            if route.method == method.upper():
                return route.handler, params
            allowed.append(route.method)
        if allowed:
            raise MethodNotAllowed(sorted(set(allowed)))
        raise RouteNotFound(path)

    def routes(self) -> list[Route]:
        return list(self._routes)
