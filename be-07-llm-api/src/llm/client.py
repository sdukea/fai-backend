import os
import random
import time

from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError, OpenAI

from llm.logs import write_log

TIMEOUT_SECONDS = 30
TOTAL_SECONDS = 60
MAX_ATTEMPTS = 4
MAX_TOKENS = 1000


class ModelError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ModelError(503, f"{name} is not set")
    return value


def should_retry(exc: APIError) -> bool:
    if isinstance(exc, APIStatusError):
        return exc.status_code == 429 or exc.status_code >= 500
    return isinstance(exc, APIConnectionError)


def wait_before_retry(exc: APIError, attempt: int) -> float:
    if isinstance(exc, APIStatusError) and exc.status_code == 429:
        try:
            return max(0.0, float(exc.response.headers["retry-after"]))
        except (KeyError, ValueError):
            pass
    return 2 ** (attempt - 1) + random.uniform(0, 0.5)


def describe(exc: APIError) -> str:
    if isinstance(exc, APITimeoutError):
        return "timeout"
    if isinstance(exc, APIStatusError):
        return f"HTTP {exc.status_code}"
    return type(exc).__name__


def to_model_error(exc: APIError) -> ModelError:
    if isinstance(exc, APITimeoutError):
        return ModelError(504, "The model took too long to answer. Try again later")
    if isinstance(exc, APIStatusError):
        if exc.status_code in (401, 403):
            return ModelError(502, "The model provider rejected the API key")
        if exc.status_code == 429:
            return ModelError(503, "The model provider is rate limiting us. Try again later")
        return ModelError(502, f"The model provider returned HTTP {exc.status_code}")
    return ModelError(502, "Could not get a usable response from the model provider")


def complete(messages: list[dict], prompt_version: str, repairs: int, deadline: float) -> str:
    model = setting("LLM_MODEL")
    options = {}
    if os.environ.get("LLM_REASONING_EFFORT"):
        options["reasoning_effort"] = os.environ["LLM_REASONING_EFFORT"]

    with OpenAI(
        base_url=setting("LLM_BASE_URL"),
        api_key=setting("LLM_API_KEY"),
        max_retries=0,
    ) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            started = time.monotonic()
            timeout = min(TIMEOUT_SECONDS, deadline - started)
            if timeout <= 0:
                raise ModelError(504, "The model took too long to answer. Try again later")
            entry = {
                "prompt_version": prompt_version,
                "model": model,
                "attempt": attempt,
                "repairs": repairs,
                "input_tokens": None,
                "output_tokens": None,
            }
            failure = None
            text = None
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0,
                    max_tokens=MAX_TOKENS,
                    timeout=timeout,
                    **options,
                )
            except APIError as exc:
                failure = exc
                outcome = describe(exc)
            except ValueError:
                outcome = "unreadable response"
            else:
                usage = getattr(response, "usage", None)
                if usage:
                    entry["input_tokens"] = usage.prompt_tokens
                    entry["output_tokens"] = usage.completion_tokens
                if getattr(response, "choices", None):
                    text = response.choices[0].message.content or ""
                    outcome = "ok"
                else:
                    outcome = "no answer in response"

            duration_ms = round((time.monotonic() - started) * 1000)
            write_log("calls.jsonl", {**entry, "duration_ms": duration_ms, "outcome": outcome})

            if text is not None:
                return text
            if failure is None:
                raise ModelError(502, "Could not get a usable response from the model provider")
            if attempt == MAX_ATTEMPTS or not should_retry(failure):
                raise to_model_error(failure)
            wait = wait_before_retry(failure, attempt)
            if time.monotonic() + wait >= deadline:
                raise to_model_error(failure)
            time.sleep(wait)
