import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictBool, StringConstraints

from postgres_repository import PostgresTaskRepository
from repository import SqliteTaskRepository

DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    repo = PostgresTaskRepository(DATABASE_URL)
else:
    repo = SqliteTaskRepository(os.environ.get("TASKS_DB", "tasks.db"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    repo.init()
    yield
    repo.close()


app = FastAPI(title="Task API", version="1.0", lifespan=lifespan)

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Task(BaseModel):
    id: int
    title: str
    done: bool


class TaskCreate(BaseModel):
    title: Title


class TaskUpdate(BaseModel):
    title: Title | None = None
    done: StrictBool | None = None


class Error(BaseModel):
    error: str


NOT_FOUND = {404: {"model": Error, "description": "Task not found"}}
BAD_INPUT = {400: {"model": Error, "description": "Invalid input"}}


def not_found(task_id: int):
    return JSONResponse(status_code=404, content={"error": f"Task {task_id} not found"})


def bad_request(message: str):
    return JSONResponse(status_code=400, content={"error": message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    if first["type"] == "json_invalid":
        return bad_request("Request body is not valid JSON")
    field = ".".join(str(p) for p in first["loc"] if p not in ("body", "path", "query")) or "body"
    return bad_request(f"{field}: {first['msg']}")


@app.get("/", summary="Describe the API")
def root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}


@app.get("/tasks", response_model=list[Task], summary="List all tasks")
def list_tasks():
    """Return every task."""
    return repo.list_all()


@app.post("/tasks", status_code=201, response_model=Task, responses=BAD_INPUT, summary="Create a task")
def create_task(body: TaskCreate):
    """Create a task. Title is required."""
    return repo.create(body.title)


@app.get("/tasks/{task_id}", response_model=Task, responses={**NOT_FOUND, **BAD_INPUT}, summary="Get one task")
def get_task(task_id: int):
    """Return one task by id."""
    task = repo.get(task_id)
    if task is None:
        return not_found(task_id)
    return task


@app.put("/tasks/{task_id}", response_model=Task, responses={**NOT_FOUND, **BAD_INPUT}, summary="Update a task")
def update_task(task_id: int, body: TaskUpdate):
    """Update the title and/or done status of a task."""
    if repo.get(task_id) is None:
        return not_found(task_id)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return bad_request("Send title and/or done")
    if any(value is None for value in changes.values()):
        return bad_request("title and done cannot be null")
    task = repo.update(task_id, **changes)
    if task is None:
        return not_found(task_id)
    return task


@app.delete("/tasks/{task_id}", status_code=204, responses={**NOT_FOUND, **BAD_INPUT}, summary="Delete a task")
def delete_task(task_id: int):
    """Delete a task by id."""
    if not repo.delete(task_id):
        return not_found(task_id)
    return Response(status_code=204)
