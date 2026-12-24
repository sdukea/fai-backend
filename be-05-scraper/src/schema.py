import re
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

Text = Annotated[str, Field(min_length=1)]
HttpsUrl = Annotated[str, Field(pattern=r"^https://")]


class Book(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Text
    product_url: HttpsUrl
    price_text: Text
    price_gbp: Annotated[float, Field(gt=0, strict=True)]
    availability_text: Text
    rating_text: Literal["One", "Two", "Three", "Four", "Five"]
    description: Text | None
    source_page: HttpsUrl
    fetched_at: AwareDatetime


def parse_price(text: str | None) -> float | None:
    match = re.fullmatch(r"£(\d+(?:\.\d{2})?)", text or "")
    return float(match.group(1)) if match else None
