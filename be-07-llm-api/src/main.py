from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError

load_dotenv()

from errors import error_response
from routes import tasks, triage


@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks.repo.init()
    yield
    tasks.repo.close()


app = FastAPI(title="Task API", version="1.1", lifespan=lifespan)
app.include_router(tasks.router)
app.include_router(triage.router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    if first["type"] == "json_invalid":
        return error_response(400, "Request body is not valid JSON")
    field = ".".join(str(p) for p in first["loc"] if p not in ("body", "path", "query")) or "body"
    return error_response(400, f"{field}: {first['msg']}")


@app.get("/", summary="Describe the API")
def root():
    return {"name": "Task API", "version": "1.1", "endpoints": ["/tasks", "/triage"]}


@app.get("/health", summary="Health check")
def health():
    return {"status": "ok"}
