import json

from pydantic import ValidationError

from llm.schema import Triage


class BadAnswer(Exception):
    pass


def find_object(text: str) -> str:
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            _, end = decoder.raw_decode(text, start)
            return text[start:end]
        except (json.JSONDecodeError, RecursionError):
            start = text.find("{", start + 1)
    raise BadAnswer("The answer does not contain a valid JSON object")


def parse_answer(text: str) -> Triage:
    try:
        return Triage.model_validate_json(find_object(text), strict=True)
    except ValidationError as exc:
        problems = []
        for error in exc.errors():
            field = ".".join(str(part) for part in error["loc"]) or "answer"
            problems.append(f"{field}: {error['msg']}")
        raise BadAnswer("; ".join(problems)) from exc
