from fastapi.responses import JSONResponse
from pydantic import BaseModel


class Error(BaseModel):
    error: str


def error_response(status: int, message: str):
    return JSONResponse(status_code=status, content={"error": message})
