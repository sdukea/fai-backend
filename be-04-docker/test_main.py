import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main
from postgres_repository import PostgresTaskRepository
from repository import SqliteTaskRepository

POSTGRES_URL = os.environ.get("TEST_DATABASE_URL")
BACKENDS = ["sqlite", "postgres"] if POSTGRES_URL else ["sqlite"]
SCHEMA = (Path(__file__).parent / "schema.sql").read_text()

client = TestClient(main.app)
SEED = [
    {"id": 1, "title": "Read the BE-01 brief", "done": True},
    {"id": 2, "title": "Build the CRUD endpoints", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": False},
]


@pytest.fixture(scope="session")
def postgres_repo():
    repo = PostgresTaskRepository(POSTGRES_URL)
    repo.pool.kwargs["prepare_threshold"] = None
    repo.init()
    yield repo
    repo.close()


@pytest.fixture(autouse=True, params=BACKENDS)
def fresh_db(request, tmp_path, monkeypatch):
    if request.param == "sqlite":
        repo = SqliteTaskRepository(str(tmp_path / "test.db"))
        repo.init()
    else:
        repo = request.getfixturevalue("postgres_repo")
        with repo.pool.connection() as conn:
            conn.execute("DROP TABLE IF EXISTS tasks")
            conn.execute(SCHEMA)
            conn.commit()
    monkeypatch.setattr(main, "repo", repo)


def sqlite_only():
    if not isinstance(main.repo, SqliteTaskRepository):
        pytest.skip("SQLite-specific behaviour")


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json() == {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_list_tasks():
    r = client.get("/tasks")
    assert r.status_code == 200
    assert len(r.json()) == 3


def test_get_task():
    r = client.get("/tasks/1")
    assert r.status_code == 200
    assert r.json() == {"id": 1, "title": "Read the BE-01 brief", "done": True}


def test_get_unknown_task_is_404():
    r = client.get("/tasks/99")
    assert r.status_code == 404
    assert r.json() == {"error": "Task 99 not found"}


def test_get_non_numeric_id_is_400():
    r = client.get("/tasks/abc")
    assert r.status_code == 400
    assert "error" in r.json()


def test_create_task():
    r = client.post("/tasks", json={"title": "Buy milk"})
    assert r.status_code == 201
    assert r.json() == {"id": 4, "title": "Buy milk", "done": False}
    assert client.get("/tasks/4").status_code == 200


def test_create_trims_title():
    r = client.post("/tasks", json={"title": "  Buy milk  "})
    assert r.json()["title"] == "Buy milk"


def test_create_ignores_client_id_and_done():
    r = client.post("/tasks", json={"title": "Buy milk", "id": 50, "done": True})
    assert r.json() == {"id": 4, "title": "Buy milk", "done": False}


def test_create_after_delete_does_not_reuse_id():
    client.delete("/tasks/2")
    r = client.post("/tasks", json={"title": "New"})
    assert r.json()["id"] == 4


def test_create_in_empty_list_starts_at_1():
    sqlite_only()
    for task in main.repo.list_all():
        main.repo.delete(task["id"])
    r = client.post("/tasks", json={"title": "First"})
    assert r.json()["id"] == 1


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "   "}, {"title": None}, {"title": 5}])
def test_create_invalid_title_is_400(body):
    r = client.post("/tasks", json=body)
    assert r.status_code == 400
    assert "error" in r.json()
    assert len(main.repo.list_all()) == 3


def test_create_invalid_json_is_400():
    r = client.post("/tasks", content="not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"error": "Request body is not valid JSON"}


def test_create_without_body_is_400():
    r = client.post("/tasks")
    assert r.status_code == 400


def test_update_done_keeps_title():
    r = client.put("/tasks/2", json={"done": True})
    assert r.status_code == 200
    assert r.json() == {"id": 2, "title": "Build the CRUD endpoints", "done": True}


def test_update_title_keeps_done():
    r = client.put("/tasks/1", json={"title": "Renamed"})
    assert r.status_code == 200
    assert r.json() == {"id": 1, "title": "Renamed", "done": True}


def test_update_both_fields():
    r = client.put("/tasks/3", json={"title": "Push", "done": True})
    assert r.json() == {"id": 3, "title": "Push", "done": True}
    assert client.get("/tasks/3").json() == r.json()


def test_update_unknown_task_is_404():
    r = client.put("/tasks/99", json={"done": True})
    assert r.status_code == 404
    assert r.json() == {"error": "Task 99 not found"}


@pytest.mark.parametrize(
    "body",
    [{}, {"title": ""}, {"title": None}, {"done": None}, {"done": "yes"}, {"done": 1}],
)
def test_update_invalid_body_is_400(body):
    r = client.put("/tasks/2", json=body)
    assert r.status_code == 400
    assert "error" in r.json()
    assert client.get("/tasks/2").json() == SEED[1]


def test_delete_task():
    r = client.delete("/tasks/1")
    assert r.status_code == 204
    assert r.content == b""
    assert client.get("/tasks/1").status_code == 404


def test_delete_twice_is_404():
    client.delete("/tasks/1")
    r = client.delete("/tasks/1")
    assert r.status_code == 404
    assert r.json() == {"error": "Task 1 not found"}


def test_full_crud_cycle():
    task_id = client.post("/tasks", json={"title": "Cycle"}).json()["id"]
    assert client.get(f"/tasks/{task_id}").json()["title"] == "Cycle"
    assert client.put(f"/tasks/{task_id}", json={"done": True}).json()["done"] is True
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert len(client.get("/tasks").json()) == 3


def test_startup_creates_and_seeds_a_missing_database(tmp_path, monkeypatch):
    path = tmp_path / "new.db"
    monkeypatch.setattr(main, "repo", SqliteTaskRepository(str(path)))
    with TestClient(main.app) as started:
        assert path.exists()
        assert started.get("/tasks").json() == SEED


def test_seeding_twice_keeps_three_tasks():
    sqlite_only()
    main.repo.init()
    main.repo.init()
    assert main.repo.list_all() == SEED


def test_data_survives_a_new_repository_on_the_same_file():
    sqlite_only()
    created = client.post("/tasks", json={"title": "Still here"}).json()
    reopened = SqliteTaskRepository(main.repo.path)
    assert reopened.get(created["id"]) == created


def test_update_of_a_task_deleted_meanwhile_is_404(monkeypatch):
    monkeypatch.setattr(main.repo, "update", lambda task_id, **changes: None)
    r = client.put("/tasks/2", json={"done": True})
    assert r.status_code == 404
