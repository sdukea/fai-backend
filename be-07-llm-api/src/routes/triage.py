import os
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from errors import Error
from llm.schema import STUB
from llm.triage import triage

router = APIRouter(tags=["triage"])


class TriageRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post(
    "/triage",
    responses={400: {"model": Error, "description": "Invalid input"}},
    summary="Triage a customer message",
)
def triage_message(body: TriageRequest):
    """Label one message with a category and an urgency."""
    if os.environ.get("LLM_STUB") == "1":
        return STUB
    return {"answer": triage(body.text)}
