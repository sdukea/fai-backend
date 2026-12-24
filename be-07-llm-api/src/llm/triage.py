import json
from pathlib import Path

from llm.client import complete

PROMPT_VERSION = "triage-v1"
PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def build_messages(text: str) -> list[dict]:
    prompt = (PROMPTS_DIR / f"{PROMPT_VERSION}.md").read_text(encoding="utf-8")
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps({"text": text}, ensure_ascii=False)},
    ]


def triage(text: str) -> str:
    return complete(build_messages(text)).text
