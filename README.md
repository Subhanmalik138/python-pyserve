# PyServe

A zero-dependency Python micro web framework — routing, middleware, JSON
APIs and static files on the standard library only. No Flask, no
FastAPI, no `pip install` beyond the package itself: the whole framework
is a few hundred lines you can read in one sitting.

## Why

Big frameworks hide the interesting parts. PyServe exists to show how a
web framework actually works: a route table compiled to regexes, a
middleware chain built from plain functions, and a threaded HTTP server
that turns socket bytes into a `Request` and a `Response` back into
bytes. It is small enough to learn from and complete enough to build a
real JSON API with.

## Quick start

```python
from pyserve import PyServe, json_response

app = PyServe()

@app.get("/hello/{name}")
def hello(request):
    return {"hello": request.params["name"]}

@app.post("/echo")
def echo(request):
    return request.json()
```

Run it with the dev server:

```bash
pip install .
pyserve run app.py --port 8000
```

Or serve it from your own code:

```python
app.run(host="127.0.0.1", port=8000)
```

A complete demo lives in [`examples/hello.py`](examples/hello.py).

## Design decisions

1. **Handlers are pure functions.** A handler takes a `Request` and
   returns a `Response` (or a shorthand: `str`, `dict`, or
   `(body, status)` tuple). Nothing in a handler touches a socket, so
   you can test routing and logic with `app.handle(request)` and no
   server at all.
2. **Routes compile to regexes at registration time.** `/users/{id:int}`
   becomes a pattern that only matches digits and hands the handler an
   `int`; `{path:path}` captures the rest of the URL. Bad patterns
   (unknown converters, a `:path` segment that is not last) fail loudly
   when the route is added, not on the first request.
3. **Middleware is a function, not a class.** `middleware(request, next)`
   runs before and after the rest of the chain; registration order is
   execution order. A middleware can short-circuit (auth, CORS
   preflight) or decorate the response (request ids, logging).
4. **Errors are values.** Unknown paths are 404, wrong methods 405
   (with an `Allow` header), handler exceptions 500 — and each can be
   overridden with `@app.error_handler(404)` or
   `@app.exception_handler(ValueError)`. One bad request never kills
   the server.
5. **Static files never escape their directory.** The requested path is
   resolved and checked against the served root, so `../` cannot leak
   files. A missing file falls through to the route table instead of
   forcing a 404.

## Features

- Route patterns with `{name}`, `{id:int}` and `{path:path}` segments
- Method shortcuts: `@app.get`, `.post`, `.put`, `.patch`, `.delete`
- Middleware chain with built-ins: request logging, CORS (incl.
  preflight), request-id stamping
- JSON, text, HTML and redirect response helpers
- Custom error (404/405/500) and exception handlers
- Static file serving with traversal protection and MIME detection
- Threaded dev server (`ThreadingHTTPServer`); HEAD is served by GET
  routes with the body stripped
- CLI: `pyserve run app.py [--host] [--port]`

## Running the tests

```bash
python -m pytest
```

59 tests: router matching and converters, request/response parsing,
dispatch and error handling, middleware, static files, the CLI, and
live-server round trips over real sockets.

## Project structure

```
src/pyserve/
  __init__.py    public API
  app.py         PyServe: registration, dispatch, dev server
  router.py      route patterns -> regex, matching, 404/405
  request.py     Request, Response, Headers, response helpers
  middleware.py  logger, CORS, request-id
  static.py      traversal-safe static file serving
  cli.py         `pyserve run` command
examples/hello.py  demo JSON API
tests/             pytest suite
```

## License

MIT — see [LICENSE](LICENSE).
