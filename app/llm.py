"""The only file that talks to a model. Now with retry, circuit breaker, fallback model and tracing."""
from collections.abc import Iterator

from openai import APIConnectionError, APITimeoutError, InternalServerError, OpenAI, RateLimitError

from app.config import settings
from app.resilience import CircuitBreaker, with_retry
from app.trace import span

RETRYABLE = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)  # not 400 or 401
client = OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=120, max_retries=0)
breaker = CircuitBreaker()


class LLMUnavailable(Exception):
    pass


def _params(messages: list[dict], **options) -> dict:
    params = {"model": settings.chat_model, "messages": messages, "temperature": 0, "max_tokens": 700}
    if settings.reasoning_effort:
        params["reasoning_effort"] = settings.reasoning_effort
    return params | options


def _call(params: dict):
    with span("llm", model=params["model"]) as s:
        result = with_retry(lambda: client.chat.completions.create(**params), RETRYABLE)
        s["tokens_in"], s["tokens_out"] = result.usage.prompt_tokens, result.usage.completion_tokens
        s["finish"] = result.choices[0].finish_reason  # "length" means the answer was cut off
        return result


def chat(messages: list[dict], **options):
    """Main model first. If it keeps failing, the fallback model. If that fails too, a clear error."""
    params = _params(messages, **options)
    if not breaker.is_open:
        try:
            result = _call(params)
            breaker.record(ok=True)
            return result
        except RETRYABLE as error:
            breaker.record(ok=False)
            last = error
    else:
        last = LLMUnavailable("circuit is open")
    if settings.fallback_model:
        try:
            return _call(params | {"model": settings.fallback_model})
        except RETRYABLE as error:
            last = error
    raise LLMUnavailable("no model is available right now") from last


def ask(prompt: str, **options) -> str:
    """Shortcut for one question and one text answer."""
    return chat([{"role": "user", "content": prompt}], **options).choices[0].message.content or ""


def stream(messages: list[dict], **options) -> Iterator[str]:
    """Yield the answer piece by piece while the model is still writing."""
    for chunk in client.chat.completions.create(**_params(messages, **options), stream=True):
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
