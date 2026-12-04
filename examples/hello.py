"""Demo app: a tiny JSON API with middleware and static files.

Run it with:

    pyserve run examples/hello.py --port 8000

Then visit http://127.0.0.1:8000/ and http://127.0.0.1:8000/users/42
"""

from pyserve import PyServe, cors, json_response, logger, request_id

app = PyServe("hello")
app.use(logger())
app.use(cors())
app.use(request_id())

USERS = {1: "Ada", 2: "Grace", 3: "Linus"}


@app.get("/")
def index(request):
    return {"message": "Hello from PyServe", "docs": "/users/{id}"}


@app.get("/users/{user_id:int}")
def get_user(request):
    user_id = request.params["user_id"]
    if user_id not in USERS:
        return json_response({"error": "user not found"}, status=404)
    return {"id": user_id, "name": USERS[user_id]}


@app.post("/echo")
def echo(request):
    try:
        payload = request.json()
    except ValueError as exc:
        return json_response({"error": str(exc)}, status=400)
    return {"you_sent": payload}


@app.error_handler(404)
def not_found(request):
    return json_response({"error": "nothing here", "path": request.path}, status=404)
