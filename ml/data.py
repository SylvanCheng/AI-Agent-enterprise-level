"""Synthetic orders with a hidden rule for "will this order be returned?" (about 8% yes)."""
import numpy as np

FEATURES = ["price", "quantity", "discount", "is_audio", "customer_past_returns", "delivery_days", "december"]


def make(n: int = 12_000, seed: int = 3) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rows are sorted by time. Returns X, y, month (0 to 11)."""
    rng = np.random.default_rng(seed)
    month = np.sort(rng.integers(0, 12, n))
    price = rng.gamma(2.0, 60, n)
    quantity = rng.choice([1, 2, 3], n, p=[.8, .15, .05])
    discount = rng.choice([0, 10, 30], n, p=[.6, .25, .15])
    audio = rng.random(n) < .3
    past = rng.poisson(.4, n)
    days = 1 + rng.poisson(1.2, n) + (month == 11) * rng.poisson(1.5, n)     # December is busy: drift
    signal = (-4.0 + .9 * past + 1.3 * audio * (price > 120) + .45 * np.maximum(days - 2, 0)
              + .03 * discount + .3 * (month == 11))
    y = rng.random(n) < 1 / (1 + np.exp(-signal))
    X = np.column_stack([price, quantity, discount, audio, past, days, month == 11]).astype(float)
    return X, y.astype(int), month
