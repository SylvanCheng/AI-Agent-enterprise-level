"""Split documents into chunks. By heading first; long sections are cut again with overlap."""
import re
from dataclasses import dataclass


@dataclass
class Chunk:
    id: str        # e.g. "return-policy#0": the model cites this, our code turns it into a link
    doc_id: str
    group: str     # who may read it
    title: str
    text: str      # title + heading + body, so a chunk still makes sense on its own


def parse(raw: str) -> tuple[dict, str]:
    """Split a file into its metadata (between the --- lines) and its body."""
    _, meta, body = raw.split("---\n", 2)
    return dict(line.split(": ", 1) for line in meta.strip().splitlines()), body.strip()


def split_with_overlap(words: list[str], size: int = 200, overlap: int = 30) -> list[list[str]]:
    if not 0 <= overlap < size:
        raise ValueError("overlap must be in [0, size)")
    step = size - overlap
    return [words[i:i + size] for i in range(0, max(len(words) - overlap, 1), step)]


def chunk_document(doc_id: str, raw: str) -> list[Chunk]:
    meta, body = parse(raw)
    chunks: list[Chunk] = []
    for section in re.split(r"^## ", body, flags=re.M):
        if not section.strip():
            continue
        heading, _, text = section.partition("\n")
        for words in split_with_overlap(text.split()):
            content = f"{meta['title']} > {heading.strip()}\n{' '.join(words)}"
            chunks.append(Chunk(f"{doc_id}#{len(chunks)}", doc_id, meta["group"], meta["title"], content))
    return chunks
