import os
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from errors import Error, error_response
from llm.client import ModelError
from llm.parse import BadAnswer
from llm.schema import FALLBACK, STUB, Triage
from llm.triage import triage

router = APIRouter(tags=["triage"])


class TriageRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


@router.post(
    "/triage",
    response_model=Triage,
    responses={
        400: {"model": Error, "description": "Invalid input"},
        422: {"model": Error, "description": "The model's answer failed the schema twice"},
        502: {"model": Error, "description": "The model provider failed or refused the request"},
        503: {"model": Error, "description": "The model is rate limited or not configured"},
        504: {"model": Error, "description": "The model took too long"},
    },
    summary="Triage a customer message",
)
def triage_message(body: TriageRequest):
    """Label one message with a category and an urgency."""
    if os.environ.get("LLM_ENABLED", "true").strip().lower() == "false":
        return FALLBACK
    if os.environ.get("LLM_STUB") == "1":
        return STUB
    try:
        return triage(body.text)
    except BadAnswer:
        return error_response(422, "The model could not produce a valid answer for this message")
    except ModelError as exc:
        return error_response(exc.status, exc.message)
