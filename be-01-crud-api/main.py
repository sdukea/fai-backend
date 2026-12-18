from typing import Annotated

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictBool, StringConstraints

app = FastAPI()

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class TaskCreate(BaseModel):
    title: Title


class TaskUpdate(BaseModel):
    title: Title | None = None
    done: StrictBool | None = None


tasks = [
    {"id": 1, "title": "Read the BE-01 brief", "done": True},
    {"id": 2, "title": "Build the CRUD endpoints", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": False},
]


def find_task(task_id: int):
    for task in tasks:
        if task["id"] == task_id:
            return task
    return None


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


@app.get("/")
def root():
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/tasks")
def list_tasks():
    return tasks


@app.post("/tasks", status_code=201)
def create_task(body: TaskCreate):
    new_id = max((task["id"] for task in tasks), default=0) + 1
    task = {"id": new_id, "title": body.title, "done": False}
    tasks.append(task)
    return task


@app.get("/tasks/{task_id}")
def get_task(task_id: int):
    task = find_task(task_id)
    if task is None:
        return not_found(task_id)
    return task


@app.put("/tasks/{task_id}")
def update_task(task_id: int, body: TaskUpdate):
    task = find_task(task_id)
    if task is None:
        return not_found(task_id)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return bad_request("Send title and/or done")
    if any(value is None for value in changes.values()):
        return bad_request("title and done cannot be null")
    task.update(changes)
    return task


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    task = find_task(task_id)
    if task is None:
        return not_found(task_id)
    tasks.remove(task)
    return Response(status_code=204)
