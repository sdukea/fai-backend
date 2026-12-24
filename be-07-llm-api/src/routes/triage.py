import os
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from errors import Error, error_response
from llm.schema import STUB, Triage

router = APIRouter(tags=["triage"])


class TriageRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post(
    "/triage",
    response_model=Triage,
    responses={400: {"model": Error, "description": "Invalid input"}},
    summary="Triage a customer message",
)
def triage_message(body: TriageRequest):
    """Label one message with a category and an urgency."""
    if os.environ.get("LLM_STUB") == "1":
        return STUB
    return error_response(503, "No model is connected yet")
