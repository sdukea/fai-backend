# BE-04: Containerize your stack

The BE-02 Task API, now storing tasks in **Postgres** running in Docker. `docker compose up` starts the database and the API together, and the data lives in a Docker volume, so it survives restarts of the app and of the containers. Week 3 of the FlyRank Backend AI Engineering track.

## Run it

Requires Docker (Docker Desktop on a Mac).

```bash
cd be-04-docker
cp .env.example .env        # then set your own POSTGRES_PASSWORD (and the same password in DATABASE_URL)
docker compose up --build
```

The API runs at <http://localhost:8000> and the docs at <http://localhost:8000/docs>. Postgres is also published on `localhost:5432` so `psql` or a local `uvicorn` can reach it.

On the first start, with an empty volume, Postgres runs `schema.sql`, which creates the `tasks` table and the three example tasks.

## What's in the stack

```text
docker-compose.yml
  db    postgres:17, data in the named volume pgdata, healthcheck with pg_isready
  app   built from the Dockerfile, waits until db is healthy, connects to db:5432
```

| File | What it does |
|------|--------------|
| `schema.sql` | Creates the table (identity id, real `BOOLEAN`, `created_at`) and seeds it only if it is empty |
| `postgres_repository.py` | `PostgresTaskRepository`: the same methods as BE-02's `SqliteTaskRepository`, using psycopg 3 and a connection pool |
| `Dockerfile` | Python 3.13 slim image; installs requirements before copying the code so rebuilds after a code change are fast |
| `.env.example` | The settings to copy into `.env`. `.env` holds the real password and is ignored by git and by Docker builds |

## The service and routes did not change

The Postgres repository has the same interface as the SQLite one, so swapping storage changed one place in `main.py`: which repository gets built. No route, model or error handler changed. This is the whole difference from BE-02's `main.py`:

```diff
+from postgres_repository import PostgresTaskRepository
 from repository import SqliteTaskRepository

-DB_PATH = os.environ.get("TASKS_DB", "tasks.db")
-repo = SqliteTaskRepository(DB_PATH)
+DATABASE_URL = os.environ.get("DATABASE_URL")
+if DATABASE_URL:
+    repo = PostgresTaskRepository(DATABASE_URL)
+else:
+    repo = SqliteTaskRepository(os.environ.get("TASKS_DB", "tasks.db"))
```

To be honest about it: the SQLite repository is still there. It's the fallback when `DATABASE_URL` isn't set, which keeps the tests fast and runnable without Docker. Inside Compose, `DATABASE_URL` is always set, so the app always uses Postgres.

## Proof that data persists

I created two tasks, restarted the app container, then removed both containers and the network with `docker compose down` and started everything again. The tasks were still there each time, because the data is in the `pgdata` volume, not in a container.

```text
$ curl -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title": "Survive a restart"}'
{"id":4,"title":"Survive a restart","done":false}
$ curl -s -X POST http://localhost:8000/tasks -H 'Content-Type: application/json' -d '{"title": "Stored in Postgres"}'
{"id":5,"title":"Stored in Postgres","done":false}

$ docker compose restart app
$ curl -s http://localhost:8000/tasks
[{"id":1,"title":"Read the BE-01 brief","done":true},{"id":2,"title":"Build the CRUD endpoints","done":false},{"id":3,"title":"Push to GitHub","done":false},{"id":4,"title":"Survive a restart","done":false},{"id":5,"title":"Stored in Postgres","done":false}]

$ docker compose down
 Container be-04-docker-app-1 Removed
 Container be-04-docker-db-1 Removed
 Network be-04-docker_default Removed
$ docker compose up -d
$ curl -s http://localhost:8000/tasks
[{"id":1,"title":"Read the BE-01 brief","done":true},{"id":2,"title":"Build the CRUD endpoints","done":false},{"id":3,"title":"Push to GitHub","done":false},{"id":4,"title":"Survive a restart","done":false},{"id":5,"title":"Stored in Postgres","done":false}]
```

The same rows, read straight from Postgres:

```text
$ docker compose exec db psql -U tasks -d tasks -c 'SELECT id, title, done, created_at FROM tasks ORDER BY id;'
 id |          title           | done |          created_at
----+--------------------------+------+-------------------------------
  1 | Read the BE-01 brief     | t    | 2026-12-19 18:09:58.94464+00
  2 | Build the CRUD endpoints | f    | 2026-12-19 18:09:58.94464+00
  3 | Push to GitHub           | f    | 2026-12-19 18:09:58.94464+00
  4 | Survive a restart        | f    | 2026-12-19 18:10:08.965739+00
  5 | Stored in Postgres       | f    | 2026-12-19 18:10:08.980085+00
```

Only `docker compose down -v` would delete the data, because `-v` also removes the volume.

## Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest                                                   # SQLite only, no Docker needed
TEST_DATABASE_URL=postgresql://tasks:<password>@localhost:5432/tasks_test pytest   # SQLite and Postgres
```

With `TEST_DATABASE_URL` set, every test runs twice, once per database. The Postgres run recreates the table from `schema.sql` before each test, so point it at a separate database (`CREATE DATABASE tasks_test;`), never the real one.

| Run | Result |
|-----|--------|
| SQLite | 35 passed |
| SQLite + Postgres 17 in Docker | 67 passed, 3 skipped |
| Line coverage (`main.py`, both repositories, `db.py`) | 99% |

The 3 skipped tests check SQLite-specific behaviour. One shows a real difference between the databases: after the table is emptied, SQLite starts ids at 1 again, while a Postgres identity column keeps counting and never reuses an id.

## Stretch: an index, before and after

I seeded the test database with 200,000 tasks and searched by title.

Before, Postgres had to read every row (a sequential scan):

```text
Seq Scan on tasks  (cost=0.00..3971.04 rows=1 width=8) (actual time=5.988..9.987 rows=1 loops=1)
  Filter: (title = 'task 123456'::text)
  Rows Removed by Filter: 200002
Execution Time: 10.022 ms
```

After `CREATE INDEX tasks_title_idx ON tasks (title);` it jumps straight to the row:

```text
Index Scan using tasks_title_idx on tasks  (cost=0.42..8.44 rows=1 width=8) (actual time=0.029..0.030 rows=1 loops=1)
  Index Cond: (title = 'task 123456'::text)
Execution Time: 0.060 ms
```

About 170 times faster. I didn't add the index to `schema.sql`: the API never searches by title, and every index slows down inserts and updates a little.

## Design decisions

- **Postgres 17, pinned.** The `postgres:18` image keeps its data in a different folder, so the volume path in `docker-compose.yml` would no longer match. Pinning also means the stack doesn't change under me when a new version ships.
- **The app waits for a healthy database.** `depends_on` with `condition: service_healthy` and a `pg_isready` healthcheck, so the app never connects before Postgres is ready.
- **A connection pool, opened at startup.** Opening a Postgres connection per request is slow. The pool opens connections once, and startup fails within 30 seconds if the database is unreachable instead of serving errors.
- **Secrets stay out of git and out of the image.** The password lives only in `.env`, which is in `.gitignore` and `.dockerignore`. Compose fills it into the containers at run time.
- **Inside Compose the database host is `db`, not `localhost`.** Each container has its own `localhost`, so the app reaches Postgres by its service name.
