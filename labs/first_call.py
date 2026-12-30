"""Five small experiments with one LLM call. Run: uv run -m labs.s01_first_call"""
import time

from app.llm import ask, chat, stream


def title(text: str) -> None:
    print(f"\n=== {text} ===")


title("1. The model has no memory")
chat([{"role": "user", "content": "My name is Emma."}])
print("1st time ask:", ask("What is my name? Answer in one short sentence."))
print("2nd time ask:", ask("What is my name? Answer in one short sentence."))
history = [
    {"role": "user", "content": "My name is Emma."},
    {"role": "assistant", "content": "Nice to meet you, Emma."},
    {"role": "user", "content": "What is my name? Answer in one short sentence."},
]
print("with history   :", chat(history).choices[0].message.content)

title("2. Tokens: same meaning, different cost")
overhead = chat([{"role": "user", "content": "a"}], max_tokens=1).usage.prompt_tokens - 1
for lang, text in {
    "English": "The customer wants to return the headphones because the sound is bad.",
    "Dutch": "De klant wil de koptelefoon retourneren omdat het geluid slecht is.",
    "Chinese": "客户想退回耳机,因为音质不好。",
    "Number": "8301947265519203847561",
}.items():
    used = chat([{"role": "user", "content": text}], max_tokens=1).usage.prompt_tokens - overhead
    print(f"{lang:8} {len(text):3} characters -> {used:3} tokens")

title("3. Temperature")
for temperature in (0, 1.5):
    names = [ask("Invent a name for a web shop. Reply with the name only.", temperature=temperature, max_tokens=12)
             for _ in range(3)]
    print(f"temperature {temperature}:", names)

title("4. Streaming: first token vs total time")
start, first = time.perf_counter(), None
for piece in stream([{"role": "user", "content": "Explain in 60 words what a web shop is."}]):
    first = first or time.perf_counter() - start
    print(piece, end="", flush=True)
print(f"\nfirst token after {first:.2f}s, finished after {time.perf_counter() - start:.2f}s")

title("5. Hallucination: a fluent answer without a source")
print(ask("What is the return window of the web shop Polder Shop in the Netherlands? One sentence."))
