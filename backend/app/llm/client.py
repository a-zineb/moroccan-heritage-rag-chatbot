import os
import re
import time
from dataclasses import dataclass

import httpx
from dotenv import load_dotenv

load_dotenv()

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_COORDINATOR = "openai/gpt-oss-20b"
MODEL_STORYTELLER = "openai/gpt-oss-120b"

MAX_RETRIES = 4           # waits 2, 4, 8, 16 s (or Retry-After, capped)
MAX_RETRY_WAIT = 30.0     # cap on any wait, including Retry-After


class LLMError(Exception):
    """Base error for all Groq client failures."""


class LLMTruncatedError(LLMError):
    """finish_reason == 'length': answer was cut off by max_completion_tokens."""


class LLMEmptyError(LLMError):
    """The model returned no content (e.g. budget eaten by reasoning)."""


def is_daily_limit(text: str) -> bool:
    return "per day" in text or "TPD" in text


def safe_error(e: str) -> str:
    """Short form of an LLM error for logs and saved runs: never the Groq response body
    (it contains the organization id)."""
    if "HTTP 429" in e:
        return "HTTP 429 (daily limit)" if is_daily_limit(e) else "HTTP 429"
    m = re.search(r"HTTP (\d{3})", e)
    if m:
        return f"HTTP {m.group(1)}" + (" (json_validate_failed)" if "json_validate_failed" in e else "")
    short = e[:80]
    return "(error text redacted: it contained an organization id)" if "org_" in short else short


@dataclass
class LLMResponse:
    text: str
    finish_reason: str
    usage: dict   # prompt_tokens, completion_tokens, total_tokens


def _api_key() -> str:
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise LLMError(
            "GROQ_API_KEY is missing. Put GROQ_API_KEY=... in genaitext/.env "
            "(the file is loaded by python-dotenv)."
        )
    return key


def _retry_wait(resp: httpx.Response | None, attempt: int) -> float:
    """Backoff duration: Retry-After header if usable, else exponential, capped."""
    wait = 2.0 ** (attempt + 1)
    if resp is not None:
        header = resp.headers.get("retry-after")
        if header:
            try:
                wait = float(header)
            except ValueError:
                pass   # non-numeric header -> keep exponential backoff
    return min(wait, MAX_RETRY_WAIT)


def chat(
    messages: list[dict],
    model: str = MODEL_COORDINATOR,
    temperature: float = 0.3,
    max_completion_tokens: int = 1024,
    reasoning_effort: str | None = None,   # "low" for the coordinator
    response_format: dict | None = None,   # passed through as-is (json_schema later)
    timeout: float = 60.0,
) -> LLMResponse:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_completion_tokens": max_completion_tokens,
    }
    if reasoning_effort is not None:
        payload["reasoning_effort"] = reasoning_effort
    if response_format is not None:
        payload["response_format"] = response_format

    headers = {"Authorization": f"Bearer {_api_key()}"}

    for attempt in range(MAX_RETRIES + 1):
        try:
            resp = httpx.post(GROQ_URL, headers=headers, json=payload, timeout=timeout)
        except httpx.RequestError as exc:
            if attempt == MAX_RETRIES:
                raise LLMError(
                    f"Network error after {MAX_RETRIES + 1} attempts: "
                    f"{type(exc).__name__}: {exc}"
                ) from exc
            wait = _retry_wait(None, attempt)
            print(f"[llm] {type(exc).__name__}, retry {attempt + 1}/{MAX_RETRIES} in {wait:.0f}s")
            time.sleep(wait)
            continue

        if resp.status_code == 429 or resp.status_code >= 500:
            if attempt == MAX_RETRIES:
                raise LLMError(
                    f"HTTP {resp.status_code} after {MAX_RETRIES + 1} attempts: "
                    f"{resp.text[:500]}"
                )
            wait = _retry_wait(resp, attempt)
            print(f"[llm] HTTP {resp.status_code}, retry {attempt + 1}/{MAX_RETRIES} in {wait:.0f}s")
            time.sleep(wait)
            continue

        if resp.status_code != 200:
            # Non-retryable (400 bad request, 401 bad key, 404 bad model...)
            raise LLMError(f"HTTP {resp.status_code}: {resp.text[:500]}")

        break

    data = resp.json()
    choice = data["choices"][0]
    finish_reason = choice.get("finish_reason", "")
    text = (choice["message"].get("content") or "").strip()

    if finish_reason == "length":
        raise LLMTruncatedError(
            f"Answer truncated at {max_completion_tokens} tokens "
            f"(usage: {data.get('usage')}). Raise max_completion_tokens."
        )
    if finish_reason != "stop":
        raise LLMError(f"Unexpected finish_reason: {finish_reason!r}")
    if not text:
        raise LLMEmptyError(
            f"Empty answer despite finish_reason='stop' (usage: {data.get('usage')})."
        )

    return LLMResponse(text=text, finish_reason=finish_reason, usage=data.get("usage", {}))


if __name__ == "__main__":
    r = chat(
        [{"role": "user", "content": "Présente Chefchaouen en 2 phrases."}],
        reasoning_effort="low",
    )
    print(r.text)
    print(r.finish_reason, r.usage)
