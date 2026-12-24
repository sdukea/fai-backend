import os
from typing import Annotated

from fastapi import APIRouter, Response
from pydantic import BaseModel, StrictBool, StringConstraints

from errors import Error, error_response
from repository import SqliteTaskRepository

router = APIRouter(tags=["tasks"])
repo = SqliteTaskRepository(os.environ.get("TASKS_DB", "tasks.db"))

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


NOT_FOUND = {404: {"model": Error, "description": "Task not found"}}
BAD_INPUT = {400: {"model": Error, "description": "Invalid input"}}


def not_found(task_id: int):
    return error_response(404, f"Task {task_id} not found")


@router.get("/tasks", response_model=list[Task], summary="List all tasks")
def list_tasks():
    """Return every task."""
    return repo.list_all()


@router.post("/tasks", status_code=201, response_model=Task, responses=BAD_INPUT, summary="Create a task")
def create_task(body: TaskCreate):
    """Create a task. Title is required."""
    return repo.create(body.title)


@router.get("/tasks/{task_id}", response_model=Task, responses={**NOT_FOUND, **BAD_INPUT}, summary="Get one task")
def get_task(task_id: int):
    """Return one task by id."""
    task = repo.get(task_id)
    if task is None:
        return not_found(task_id)
    return task


@router.put("/tasks/{task_id}", response_model=Task, responses={**NOT_FOUND, **BAD_INPUT}, summary="Update a task")
def update_task(task_id: int, body: TaskUpdate):
    """Update the title and/or done status of a task."""
    if repo.get(task_id) is None:
        return not_found(task_id)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        return error_response(400, "Send title and/or done")
    if any(value is None for value in changes.values()):
        return error_response(400, "title and done cannot be null")
    task = repo.update(task_id, **changes)
    if task is None:
        return not_found(task_id)
    return task


@router.delete("/tasks/{task_id}", status_code=204, responses={**NOT_FOUND, **BAD_INPUT}, summary="Delete a task")
def delete_task(task_id: int):
    """Delete a task by id."""
    if not repo.delete(task_id):
        return not_found(task_id)
    return Response(status_code=204)
