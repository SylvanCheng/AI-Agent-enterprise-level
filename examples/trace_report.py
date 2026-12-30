"""The dashboard an on-call engineer looks at. Run: uv run -m examples.trace_report"""
import json
from contextlib import closing

from app import chats, trace
from evals.metrics import percentile

chats.connect().close()  # makes sure the messages table exists
with closing(trace.connect()) as con:
    rows = con.execute("SELECT t.*, m.feedback FROM traces t LEFT JOIN messages m ON m.id = t.message_id "
                       "ORDER BY t.created_at").fetchall()
if not rows:
    raise SystemExit("No traces yet. Ask some questions in the web page first.")

n = len(rows)
seconds = [r["seconds"] for r in rows]
print(f"requests {n}, errors {sum(r['status'] == 'error' for r in rows)}")
print(f"latency  p50 {percentile(seconds, .5):.1f}s   p95 {percentile(seconds, .95):.1f}s")
print(f"tokens   in {sum(r['tokens_in'] for r in rows)}   out {sum(r['tokens_out'] for r in rows)}")
average = sum(r["cost"] for r in rows) / n
print(f"cost     {average * 100:.4f} cents per question -> {average * 10_000 * 30:.0f} euros per month for 10,000 questions a day")
print(f"quality  thumbs up {sum(r['feedback'] == 1 for r in rows)}, thumbs down {sum(r['feedback'] == -1 for r in rows)}")

spans = [(r, s) for r in rows for s in json.loads(r["spans"])]
print("\nwhere does the time go?")
for name in sorted({s["name"] for _, s in spans}):
    group = [s["seconds"] for _, s in spans if s["name"] == name]
    print(f"  {name:22} {len(group):4} calls {sum(group):7.1f}s total {sum(group) / len(group):6.2f}s average")

bad = [r for r in rows if r["feedback"] == -1] or [max(rows, key=lambda r: r["seconds"])]
print("\none trace in detail (a thumbs down, or else the slowest):")
print("  question:", bad[-1]["question"], "\n  answer  :", bad[-1]["answer"][:200])
for s in json.loads(bad[-1]["spans"]):
    print("   ", s)
