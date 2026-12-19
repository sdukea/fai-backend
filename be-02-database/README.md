# BE-02: Connecting to the database

The BE-01 Task API, now storing tasks in **SQLite** instead of a Python list. The endpoints, request bodies and responses are exactly the same as BE-01. The difference is that tasks survive a restart. Week 3 of the FlyRank Backend AI Engineering track.

## Why SQLite

SQLite is a full SQL database stored in a single file. It needs no server, no install and no password, and Python ships with a driver for it (`sqlite3`), so there are no new dependencies. For one small API it is all the database needed; BE-04 moves the same API to Postgres.

## Where the data lives

In `be-02-database/tasks.db`. The file does not need to exist: on startup the app creates it, creates the `tasks` table if it is missing, and inserts the three example tasks only if the table is empty. Restarting never adds them twice. The file is in `.gitignore`, because data does not belong in the repository. To use a different file, set `TASKS_DB=/path/to/file.db`.

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    done BOOLEAN NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
)
```

## Run it

Requires Python 3.10 or newer.

```bash
cd be-02-database
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

The API runs at <http://localhost:8000>, and the interactive docs are at <http://localhost:8000/docs>.

## Endpoints

Unchanged from BE-01.

| Method | Path | What it does | Success | Errors |
|--------|------|--------------|---------|--------|
| GET | `/` | Describes the API | 200 | |
| GET | `/health` | Health check | 200 | |
| GET | `/tasks` | Lists every task | 200 | |
| GET | `/tasks/{id}` | Gets one task | 200 | 404 unknown id, 400 id is not a number |
| POST | `/tasks` | Creates a task from `{"title": "..."}` | 201 + the new task | 400 missing or empty title |
| PUT | `/tasks/{id}` | Updates `title` and/or `done` | 200 + the updated task | 404 unknown id, 400 invalid body |
| DELETE | `/tasks/{id}` | Deletes a task | 204 | 404 unknown id |

## How it's built

```text
main.py         routes: HTTP in, status codes and JSON out (no SQL)
repository.py   SqliteTaskRepository: list_all, get, create, update, delete (all the SQL)
db.py           opening connections, transactions, creating and seeding the table
```

The routes call `repo.list_all()`, `repo.get(id)` and so on, and never see a query. Replacing the in-memory list meant rewriting the storage, not the API.

## Data survives a restart

```text
$ curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d '{"title": "Buy milk"}'
HTTP/1.1 201 Created
server: uvicorn
content-length: 40
content-type: application/json

{"id":4,"title":"Buy milk","done":false}
```

Then stop the server with Ctrl+C, start it again, and list the tasks:

```text
$ curl http://localhost:8000/tasks
[{"id":1,"title":"Read the BE-01 brief","done":true},{"id":2,"title":"Build the CRUD endpoints","done":false},{"id":3,"title":"Push to GitHub","done":false},{"id":4,"title":"Buy milk","done":false}]
```

In BE-01 "Buy milk" was gone after a restart. Now it stays.

## Exploring the database by hand

I opened `tasks.db` with the `sqlite3` command-line tool and with sqlite-web, a browser-based SQLite viewer, while the API was running. The queries are in [`queries.sql`](queries.sql).

![tasks.db in sqlite-web](docs/sqlite-viewer.png)

One of the queries and its output:

```text
sqlite> SELECT * FROM tasks WHERE done = 1;
┌────┬──────────────────────┬──────┐
│ id │        title         │ done │
├────┼──────────────────────┼──────┤
│ 1  │ Read the BE-01 brief │ 1    │
└────┴──────────────────────┴──────┘
```

After `UPDATE tasks SET done = 1;` the API immediately returned every task with `"done": true`, with no code change and no restart. After `DELETE FROM tasks WHERE done = 1;` it returned `[]`. On the next restart the three example tasks came back, because the table was empty again.

## Tests

```bash
pip install -r requirements-dev.txt
pytest --cov=main --cov=repository --cov=db --cov-report=term-missing
```

The 31 BE-01 tests run unchanged against SQLite, which is the proof that the API did not change. Before each test, a fixture builds a fresh database in a temporary folder and swaps it in, so tests never touch `tasks.db` or each other. Four more tests cover startup creating a missing database, seeding twice, data read back by a new connection, and an update racing with a delete.

| Metric | Value |
|--------|-------|
| Tests | 35 passing |
| Line coverage of `main.py`, `repository.py`, `db.py` | 100% |
| Test run time | under 1 second |

## Design decisions

- **The database assigns ids.** `id INTEGER PRIMARY KEY` gives the next free number automatically, so `max(id) + 1` in Python is gone. That also removes a race where two requests computed the same id.
- **Placeholders everywhere.** Values go in through `?`, never by building SQL strings, so input can't be run as SQL.
- **One query per write.** `INSERT ... RETURNING` gives back the new row with its id, and `UPDATE ... SET title = COALESCE(?, title)` handles "title only", "done only" and both.
- **Every request runs in a transaction.** It commits when it succeeds and rolls back on an error, and the connection is always closed.
- **Booleans are stored as 0 and 1.** SQLite has no real boolean type. A `CHECK` keeps the column to those two values, and the repository turns them back into `true`/`false`.
