"""Is this computer ready for the project? Checks memory, chat, JSON, tools, embeddings and speed.
Run: uv run check_setup.py"""
import json
import os
import subprocess
import sys
import time

from openai import OpenAI
from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    llm_base_url: str
    llm_api_key: str
    chat_model: str
    reasoning_effort: str = ""
    embed_base_url: str
    embed_api_key: str
    embed_model: str


env = Env()
local = "localhost" in env.llm_base_url
if sys.platform == "darwin":
    memory = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"])) / 1024**3
else:
    memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
print(f"memory      {memory:.0f} GB")
print(f"chat model  {env.chat_model} ({'local' if local else 'cloud'})")

llm = OpenAI(base_url=env.llm_base_url, api_key=env.llm_api_key, timeout=180)
extra = {"reasoning_effort": env.reasoning_effort} if env.reasoning_effort else {}
failed = 0


def chat(text: str, **options):
    return llm.chat.completions.create(model=env.chat_model, messages=[{"role": "user", "content": text}],
                                       temperature=0, max_tokens=200, **extra, **options)


def check(name: str, test) -> None:
    global failed
    try:
        print(f"ok    {name}: {test()}")
    except Exception as error:
        failed += 1
        print(f"FAIL  {name}: {type(error).__name__}: {str(error)[:200]}")


def json_test() -> str:
    schema = {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}
    reply = chat("Which city is the capital of the Netherlands? Answer as JSON with the key city.",
                 response_format={"type": "json_schema", "json_schema": {"name": "City", "schema": schema}})
    return json.loads(reply.choices[0].message.content.strip().removeprefix("```json").removesuffix("```"))["city"]


def tool_test() -> str:
    tool = {"type": "function", "function": {"name": "get_order", "description": "Get one order", "parameters": {
        "type": "object", "properties": {"order_id": {"type": "integer"}}, "required": ["order_id"]}}}
    call = chat("What is the status of order 1004?", tools=[tool]).choices[0].message.tool_calls[0].function
    return f"{call.name}({call.arguments})"


def embedding_test() -> str:
    client = OpenAI(base_url=env.embed_base_url, api_key=env.embed_api_key, timeout=180)
    return f"{len(client.embeddings.create(model=env.embed_model, input=['hello']).data[0].embedding)} numbers per text"


check("chat answers", lambda: chat("Say hello in three words.").choices[0].message.content.strip())
check("JSON output", json_test)
check("tool calling", tool_test)
check("embeddings", embedding_test)
if failed:
    sys.exit("\nFix the FAIL lines first.")

start = time.perf_counter()
usage = chat("Write 120 words about web shops.").usage
speed = usage.completion_tokens / (time.perf_counter() - start)
print(f"speed       {speed:.0f} tokens per second")
if not local:
    print("\nReady. You use the cloud model.")
elif memory < 15:
    print("\nIt works, but with less than 16 GB memory your Mac can get slow. Better: option B in .env")
elif speed < 12:
    print("\nIt works, but slowly. You can go on, or use option B in .env")
else:
    print("\nReady. Your computer can run the project locally.")
