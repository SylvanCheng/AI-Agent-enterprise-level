"""Evaluate retrieval only, without the answer model, so it is fast. Run: uv run -m evals.run_retrieval"""
import json

from app.config import ROOT
from app.rag import MIN_SIMILARITY
from app.retrieval import search
from evals.metrics import recall_at_k, reciprocal_rank


def load_cases(name: str = "rag_cases") -> list[dict]:
    lines = (ROOT / "data" / "eval" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def main() -> None:
    cases = load_cases()
    answerable = [c for c in cases if c["relevant"]]
    print(f"{len(answerable)} questions with a known correct chunk\n")
    print("mode     recall@1  recall@3  MRR    missed in top 3")
    for mode in ("dense", "bm25", "hybrid", "rerank"):
        r1 = r3 = rr = 0.0
        missed = []
        try:
            for c in answerable:
                ids = [h.chunk.id for h in search(c["question"], set(c["groups"]), k=10, mode=mode)]
                r1 += recall_at_k(ids, c["relevant"], 1)
                r3 += recall_at_k(ids, c["relevant"], 3)
                rr += reciprocal_rank(ids, c["relevant"])
                if not recall_at_k(ids, c["relevant"], 3):
                    missed.append(c["id"])
        except Exception as error:  # the reranker needs a download from Hugging Face
            print(f"{mode:8} skipped: {type(error).__name__}")
            continue
        n = len(answerable)
        print(f"{mode:8} {r1 / n:7.2f} {r3 / n:9.2f} {rr / n:7.2f}   {missed}")

    print("\nBest similarity per question: where should the refusal threshold be?")
    rows = [(max((h.similarity for h in search(c["question"], set(c["groups"]))), default=0.0), c) for c in cases]
    for similarity, c in sorted(rows, key=lambda row: row[0]):
        should = "answer" if c["relevant"] else "REFUSE"
        mark = "<-- threshold is above this" if similarity < MIN_SIMILARITY else ""
        print(f"  {similarity:.2f}  should {should:6}  {c['question'][:60]:60} {mark}")


if __name__ == "__main__":
    main()
