"""See why we need each part of retrieval. Run: uv run -m examples.search_modes"""
from app.rag import answer, condense
from app.retrieval import search


def show(question: str, groups: set[str], modes=("dense", "bm25", "hybrid")) -> None:
    print(f"\n? {question}   groups={sorted(groups)}")
    for mode in modes:
        print(f"  {mode:7}", [f"{h.chunk.id} {h.similarity:.2f}" for h in search(question, groups, k=3, mode=mode)])


print("=== 1. Exact codes: keywords are strong. Other wording: vectors are strong")
show("E-503", {"staff"})
show("my package never arrived", {"staff"})

print("\n=== 2. Permissions: the same question, two users")
show("What does a support agent earn?", {"staff"}, modes=("hybrid",))
show("What does a support agent earn?", {"staff", "hr"}, modes=("hybrid",))
print("  support gets:", answer("What does a support agent earn?", {"staff"}).text)
print("  hr gets     :", answer("What does a support agent earn?", {"staff", "hr"}).text)

print("\n=== 3. Follow-up questions")
history = [{"role": "user", "content": "How long does delivery to the Netherlands take?"},
           {"role": "assistant", "content": "Orders placed before 22:00 arrive the next day [shipping#0]."}]
print("  rewritten:", condense("And to Belgium?", history))
print("  answer   :", answer("And to Belgium?", {"staff"}, history).text)

print("\n=== 4. No answer in the documents")
print("  ", answer("Do you offer a student discount?", {"staff"}).text)
