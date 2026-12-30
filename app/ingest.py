"""Offline path: files -> chunks -> vectors -> index. Run: uv run -m app.ingest"""
from app import store
from app.config import ROOT


def main() -> None:
    files = {f.stem: f.read_text(encoding="utf-8") for f in sorted((ROOT / "data" / "docs").glob("*.md"))}
    for doc_id, raw in files.items():
        print(f"{doc_id:22} {store.upsert(doc_id, raw)}")
    for gone in store.doc_ids() - set(files):  # deleted at the source -> delete in the index too
        store.delete(gone)
        print(f"{gone:22} deleted")


if __name__ == "__main__":
    main()
