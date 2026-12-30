"""Text -> vectors. Documents and questions must use the same model."""
import numpy as np
from openai import OpenAI

from app.config import settings

client = OpenAI(base_url=settings.embed_base_url, api_key=settings.embed_api_key, timeout=120)

QUERY_PREFIX = "Instruct: Given a question from a support agent, retrieve the policy text that answers it\nQuery: "


def embed(texts: list[str], is_query: bool = False) -> np.ndarray:
    """Return one normalised row per text. After normalising, dot product = cosine similarity."""
    if is_query:
        texts = [QUERY_PREFIX + t for t in texts]
    data = client.embeddings.create(model=settings.embed_model, input=texts).data
    vectors = np.array([d.embedding for d in data], dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
