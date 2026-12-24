import os
from dataclasses import dataclass

from openai import OpenAI

TIMEOUT_SECONDS = 30
MAX_TOKENS = 1000


@dataclass
class Answer:
    text: str


def complete(messages: list[dict]) -> Answer:
    options = {}
    if os.environ.get("LLM_REASONING_EFFORT"):
        options["reasoning_effort"] = os.environ["LLM_REASONING_EFFORT"]
    with OpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ["LLM_API_KEY"],
        timeout=TIMEOUT_SECONDS,
        max_retries=0,
    ) as client:
        response = client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=messages,
            temperature=0,
            max_tokens=MAX_TOKENS,
            **options,
        )
    text = response.choices[0].message.content if response.choices else None
    return Answer(text or "")
