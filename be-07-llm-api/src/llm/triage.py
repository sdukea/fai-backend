import json
import time
from pathlib import Path

from llm.client import TOTAL_SECONDS, complete
from llm.logs import write_log
from llm.parse import BadAnswer, parse_answer
from llm.schema import Triage

PROMPT_VERSION = "triage-v1"
PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def build_messages(text: str) -> list[dict]:
    prompt = (PROMPTS_DIR / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps({"text": text}, ensure_ascii=False)},
    ]


def repair_messages(messages: list[dict], broken: str, problem: str) -> list[dict]:
    return [
        *messages,
        {"role": "assistant", "content": broken},
        {
            "role": "user",
            "content": f"Your previous answer was rejected for this reason: {problem}. "
            "Return only corrected JSON matching the schema.",
        },
    ]


def triage(text: str) -> Triage:
    messages = build_messages(text)
    deadline = time.monotonic() + TOTAL_SECONDS
    first = complete(messages, PROMPT_VERSION, 0, deadline)
    try:
        return parse_answer(first)
    except BadAnswer as exc:
        problem = str(exc)

    second = complete(repair_messages(messages, first, problem), PROMPT_VERSION, 1, deadline)
    try:
        return parse_answer(second)
    except BadAnswer as exc:
        write_log(
            "quarantine.jsonl",
            {
                "prompt_version": PROMPT_VERSION,
                "input": text,
                "error": str(exc),
                "raw_outputs": [first, second],
            },
        )
        raise
