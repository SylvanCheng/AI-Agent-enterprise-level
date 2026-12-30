"""LLM as judge for one narrow question: is every claim supported by the source?
Run this file to calibrate the judge against human labels: uv run -m evals.judge"""
from pydantic import BaseModel

from app.structured import ask_json
from evals.metrics import cohen_kappa

PROMPT = """You check whether an answer is supported by a source.
List every fact in the answer and compare it with the source. Then decide.
supported = true only if the source states or directly implies every fact. Extra or changed facts mean false.
Different wording with the same meaning is fine. Ignore source ids in square brackets."""


class Verdict(BaseModel):
    reason: str       # first the reason, then the verdict: this order gives better verdicts
    supported: bool


def is_supported(source: str, answer: str) -> Verdict:
    return ask_json([{"role": "system", "content": PROMPT},
                     {"role": "user", "content": f"<source>\n{source}\n</source>\n<answer>\n{answer}\n</answer>"}],
                    Verdict, max_tokens=300)


def main() -> None:
    from evals.run_retrieval import load_cases
    rows = load_cases("judge_labels")
    machine = []
    for row in rows:
        verdict = is_supported(row["source"], row["answer"])
        machine.append(verdict.supported)
        mark = "ok  " if verdict.supported == row["human"] else "DIFF"
        print(f"{mark} human={row['human']!s:5} judge={verdict.supported!s:5} {row['answer'][:70]}")
    human = [r["human"] for r in rows]
    agree = sum(m == h for m, h in zip(machine, human)) / len(rows)
    print(f"\nagreement {agree:.0%}, Cohen's kappa {cohen_kappa(human, machine):.2f}  (use the judge above about 0.6)")


if __name__ == "__main__":
    main()
