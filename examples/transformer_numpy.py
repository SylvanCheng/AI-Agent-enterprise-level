"""What happens inside the model, in plain NumPy. No LLM needed. Run: uv run -m examples.transformer_numpy"""
import numpy as np


def softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


# 1. Sampling: from scores (logits) to the next token
words = ["Amsterdam", "Rotterdam", "Utrecht", "pizza"]
logits = np.array([4.0, 3.0, 2.0, -1.0])
print("next token after 'The biggest city in the Netherlands is':")
for t in (0.2, 1.0, 2.0):
    print(f"  temperature {t}:", dict(zip(words, softmax(logits / t).round(3).tolist())))


def top_p(probs: np.ndarray, p: float) -> np.ndarray:
    order = np.argsort(-probs)
    keep = order[: int(np.searchsorted(np.cumsum(probs[order]), p)) + 1]  # smallest set that reaches p
    out = np.zeros_like(probs)
    out[keep] = probs[keep]
    return out / out.sum()


print("  top-p 0.9      :", dict(zip(words, top_p(softmax(logits), 0.9).round(3).tolist())))

# 2. Self-attention with a causal mask
rng = np.random.default_rng(0)
tokens, d = ["the", "robot", "is", "broken"], 8
x = rng.normal(size=(4, d))                               # one vector per token
q, k, v = (x @ rng.normal(size=(d, d)) for _ in range(3))  # three learned projections
scores = q @ k.T / np.sqrt(d)                             # how much does each token care about each other token
scores[np.triu_indices(4, k=1)] = -np.inf                 # causal mask: never look at the future
weights = softmax(scores)
output = weights @ v
print("\nattention weights (row = reader, column = token it reads; upper right is 0 because of the mask):")
for token, row in zip(tokens, weights):
    print(f"  {token:7}", row.round(2))

# 3. Memory: why long context and big models are expensive
layers, kv_heads, head_dim, bytes_fp16 = 32, 8, 128, 2
per_token = 2 * layers * kv_heads * head_dim * bytes_fp16  # 2 = one key and one value
print(f"\nKV cache: {per_token / 1024:.0f} KB per token, {per_token * 8192 / 1024**3:.1f} GB for 8K context, per user")
for name, bits in (("FP16", 16), ("INT8", 8), ("4 bit", 4)):
    print(f"7B model weights in {name:5}: {7e9 * bits / 8 / 1e9:.1f} GB")
