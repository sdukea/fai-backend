# BE-01: Task API

A CRUD REST API for a to-do list, built with **FastAPI**. Week 2 of the FlyRank Backend AI Engineering track.

Tasks are stored in an in-memory Python list (no database), so every restart begins with the same three example tasks.

## Run it

Requires Python 3.10 or newer.

```bash
cd be-01-crud-api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

The API runs at <http://localhost:8000>, and the interactive docs are at <http://localhost:8000/docs>.

## Endpoints

| Method | Path | What it does | Success | Errors |
|--------|------|--------------|---------|--------|
| GET | `/` | Describes the API | 200 | |
| GET | `/health` | Health check, returns `{"status": "ok"}` | 200 | |
| GET | `/tasks` | Lists every task | 200 | |
| GET | `/tasks/{id}` | Gets one task | 200 | 404 unknown id, 400 id is not a number |
| POST | `/tasks` | Creates a task from `{"title": "..."}` | 201 + the new task | 400 missing or empty title |
| PUT | `/tasks/{id}` | Updates `title` and/or `done`; only the fields sent change | 200 + the updated task | 404 unknown id, 400 empty body, empty title or non-boolean `done` |
| DELETE | `/tasks/{id}` | Deletes a task | 204, empty body | 404 unknown id |

A task looks like `{"id": 1, "title": "Buy milk", "done": false}`. Every error is JSON shaped like `{"error": "Task 99 not found"}`.

## Example

```text
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title": "Buy milk"}'
HTTP/1.1 201 Created
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

```text
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{}'
HTTP/1.1 400 Bad Request
server: uvicorn
content-length: 33
content-type: application/json

{"error":"title: Field required"}
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest --cov=main --cov-report=term-missing
```

31 tests with FastAPI's `TestClient` cover every endpoint and every status code, including each 400 and 404 case, partial updates, id reuse after a delete, and a full create, read, update, delete cycle. Each test starts from the same three tasks.

## Results

| Metric | Value |
|--------|-------|
| Tests | 31 passing |
| Line coverage of `main.py` | 100% |
| Test run time | under 1 second |

## Swagger UI

![Swagger UI](docs/swagger.png)

## Design decisions

- **400 instead of 422.** FastAPI answers invalid input with 422 by default. The brief asks for 400, so a `RequestValidationError` handler turns every validation failure into a 400 with a short `{"error": ...}` message.
- **Ids are `max(existing ids) + 1`, not `len + 1`.** After a delete, `len + 1` would hand out an id that is still in use.
- **The server chooses `id` and `done`.** The create model only accepts `title`, so a client can't set them.
- **Titles are trimmed.** A title of only spaces counts as empty and gets a 400.
- **PUT is a partial update.** `model_dump(exclude_unset=True)` changes only the fields that were sent, so `{"done": true}` keeps the title. `null` values and an empty body `{}` get a 400.
- **`done` must be a real boolean.** `StrictBool` rejects `"yes"` or `1`, which Pydantic would otherwise convert to `true`.

## What happens on restart?

I created a fourth task, restarted the server, and listed the tasks again: only the three example tasks came back. The list lives in the server process's memory, so it disappears when the process stops. A database (coming in a later week) fixes that.
