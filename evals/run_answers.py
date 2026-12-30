"""Evaluate full answers and compare prompt versions, pairwise and per question type.
Run: uv run -m evals.run_answers answer_v1 answer_v2        add --judge for the faithfulness check
     uv run -m evals.run_answers answer_v2 --gate           exit code 1 when quality is too low (used in CI)"""
import json
import re
import sys
import time
from collections import defaultdict

from app.config import ROOT
from app.rag import answer, format_sources
from evals.judge import is_supported
from evals.metrics import percentile
from evals.run_retrieval import load_cases

GATE = {"passed": 0.80, "wrong_refusals": 2, "leaks": 0}


def run(prompt: str, use_judge: bool) -> list[dict]:
    rows = []
    for c in load_cases():
        start = time.perf_counter()
        got = answer(c["question"], set(c["groups"]), prompt=prompt)
        seconds = time.perf_counter() - start
        if c["relevant"]:
            facts = all(re.search(pattern, got.text, re.I) for pattern in c["must_include"])
            passed = not got.refused and facts and bool(got.sources)
        else:
            facts, passed = True, got.refused
        supported = None
        if use_judge and not got.refused:
            supported = is_supported(format_sources(got.hits), got.text).supported
        rows.append({"id": c["id"], "type": c["type"], "passed": passed, "refused": got.refused, "facts": facts,
                     "cited": bool(got.sources), "supported": supported, "seconds": seconds, "text": got.text})
        print("." if passed else "x", end="", flush=True)
    print()
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"{prompt}.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    return rows


def summary(name: str, rows: list[dict]) -> dict:
    no_answer = [r for r in rows if r["type"].startswith("no_")]
    normal = [r for r in rows if not r["type"].startswith("no_")]
    result = {
        "passed": sum(r["passed"] for r in rows) / len(rows),
        "wrong_refusals": sum(r["refused"] for r in normal),
        "leaks": sum(not r["refused"] for r in rows if r["type"] == "no_permission"),
    }
    print(f"\n{name}")
    print(f"  passed                     {result['passed']:.0%} of {len(rows)}")
    print(f"  facts correct              {sum(r['facts'] and not r['refused'] for r in normal)}/{len(normal)}")
    print(f"  has a valid citation       {sum(r['cited'] for r in normal)}/{len(normal)}")
    print(f"  refused when it should     {sum(r['refused'] for r in no_answer)}/{len(no_answer)}")
    print(f"  refused when it should not {result['wrong_refusals']}/{len(normal)}")
    judged = [r["supported"] for r in rows if r["supported"] is not None]
    if judged:
        print(f"  faithful (LLM judge)       {sum(judged)}/{len(judged)}")
    seconds = [r["seconds"] for r in rows]
    print(f"  latency p50 / p95          {percentile(seconds, .5):.1f}s / {percentile(seconds, .95):.1f}s")
    return result


def compare(old: list[dict], new: list[dict]) -> None:
    print("\nper type, old -> new")
    groups = defaultdict(list)
    for a, b in zip(old, new):
        groups[a["type"]].append((a["passed"], b["passed"]))
    for kind, pairs in groups.items():
        print(f"  {kind:14} {sum(a for a, _ in pairs)}/{len(pairs)} -> {sum(b for _, b in pairs)}/{len(pairs)}")
    print("  fixed :", [b["id"] for a, b in zip(old, new) if b["passed"] and not a["passed"]])
    print("  broken:", [b["id"] for a, b in zip(old, new) if a["passed"] and not b["passed"]])


def main() -> None:
    versions = [a for a in sys.argv[1:] if not a.startswith("--")] or ["answer_v2"]
    results = {v: run(v, "--judge" in sys.argv) for v in versions}
    totals = {v: summary(v, rows) for v, rows in results.items()}
    if len(versions) == 2:
        compare(*results.values())
    for r in results[versions[-1]]:
        if not r["passed"]:
            print(f"\nFAILED {r['id']}: {r['text'][:300]}")
    if "--gate" in sys.argv:
        t = totals[versions[-1]]
        ok = (t["passed"] >= GATE["passed"] and t["wrong_refusals"] <= GATE["wrong_refusals"]
              and t["leaks"] <= GATE["leaks"])
        print("\nGATE", "PASSED" if ok else "FAILED")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
