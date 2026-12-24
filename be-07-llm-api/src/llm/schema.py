from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class Category(str, Enum):
    bug = "bug"
    billing = "billing"
    feature = "feature"
    question = "question"
    other = "other"


class Urgency(str, Enum):
    low = "low"
    normal = "normal"
    high = "high"


class Triage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    urgency: Urgency
    confidence: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


STUB = Triage(
    category=Category.bug,
    urgency=Urgency.high,
    confidence=0.9,
    reason="Sample answer from stub mode; no model was called.",
)

FALLBACK = Triage(
    category=Category.other,
    urgency=Urgency.normal,
    confidence=0,
    reason="Automatic triage is switched off; a person needs to read this.",
)
