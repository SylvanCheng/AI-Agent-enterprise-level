"""Reliable structured output: schema -> validate -> retry once with the error -> give up in a clear way."""
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.llm import chat

T = TypeVar("T", bound=BaseModel)


class StructuredOutputError(Exception):
    """The model could not produce a valid object. The caller decides: a default value or a human."""


def ask_json(messages: list[dict], model: type[T], retries: int = 1, **options) -> T:
    schema = {"type": "json_schema", "json_schema": {"name": model.__name__, "schema": model.model_json_schema()}}
    messages = list(messages)
    for attempt in range(retries + 1):
        text = chat(messages, response_format=schema, **options).choices[0].message.content or ""
        text = text.strip().removeprefix("```json").removesuffix("```")  # some cloud models wrap JSON in Markdown
        try:
            return model.model_validate_json(text)  # checks the types AND our own business rules
        except ValidationError as error:
            if attempt == retries:
                raise StructuredOutputError(f"{model.__name__}: {error.errors()[0]['msg']}") from error
            messages += [{"role": "assistant", "content": text},
                         {"role": "user", "content": f"That was invalid: {error}. Send corrected JSON only."}]
    raise AssertionError("unreachable")
