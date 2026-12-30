"""Classical ML in one file: baseline, leakage, overfitting, imbalance, threshold, drift, A/B test size.
Run: uv run -m ml.train"""
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from ml.data import FEATURES, make

X, y, month = make()
train, valid, test = month <= 7, (month >= 8) & (month <= 9), month >= 10     # split by TIME, not at random
print(f"{len(y)} orders, {y.mean():.1%} returned. train {train.sum()}, validation {valid.sum()}, test {test.sum()}")

print("\n=== 1. Overfitting: the training score goes up, the validation score goes down (PR-AUC)")
for depth in (2, 5, 10, 20):
    tree = DecisionTreeClassifier(max_depth=depth, random_state=0).fit(X[train], y[train])
    a, b = (average_precision_score(y[p], tree.predict_proba(X[p])[:, 1]) for p in (train, valid))
    print(f"  depth {depth:2}: train {a:.2f}   validation {b:.2f}")

print("\n=== 2. Model comparison on the validation set")
models = {
    "always 'no return'": DummyClassifier(),
    "logistic regression": make_pipeline(StandardScaler(), LogisticRegression()),  # the scaler sees training data only
    "random forest": RandomForestClassifier(300, min_samples_leaf=10, n_jobs=-1, random_state=0),
    "gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=.05, random_state=0),
}
print(f"  {'':20} accuracy  ROC-AUC  PR-AUC")
scores = {}
for name, model in models.items():
    p = model.fit(X[train], y[train]).predict_proba(X[valid])[:, 1]
    scores[name] = average_precision_score(y[valid], p)
    print(f"  {name:20} {accuracy_score(y[valid], p > .5):8.2f} {roc_auc_score(y[valid], p):8.2f} {scores[name]:7.2f}")
best_name = max(scores, key=scores.get)
best = models[best_name]
print("  best:", best_name)

print("\n=== 3. Data leakage: one feature that we only know AFTER the return")
refund_sent = (y * (np.random.default_rng(0).random(len(y)) < .95)).reshape(-1, 1)
leaky = HistGradientBoostingClassifier(max_depth=3, random_state=0).fit(np.hstack([X, refund_sent])[train], y[train])
print(f"  PR-AUC with 'refund_sent': {average_precision_score(y[valid], leaky.predict_proba(np.hstack([X, refund_sent])[valid])[:, 1]):.2f}"
      "  too good to be true, so check when each feature is known")

print("\n=== 4. Cross-validation for time data: always train on the past, test on the future")
cv = cross_val_score(best, X[train], y[train], cv=TimeSeriesSplit(4), scoring="average_precision")
print("  PR-AUC per fold:", cv.round(2))

print("\n=== 5. Choose the threshold by money, not 0.5")
MISSED, FALSE_ALARM = 20, 3    # euros: an unexpected return / an unnecessary check before shipping
p = best.predict_proba(X[valid])[:, 1]
cost = {t: MISSED * ((p < t) & (y[valid] == 1)).sum() + FALSE_ALARM * ((p >= t) & (y[valid] == 0)).sum()
        for t in np.arange(.02, .9, .02).round(2)}
threshold = min(cost, key=cost.get)
for t in (.5, threshold):
    hit = p >= t
    print(f"  threshold {t:.2f}: precision {precision_score(y[valid], hit, zero_division=0):.2f}, "
          f"recall {recall_score(y[valid], hit):.2f}, cost {cost[t]} euros")

print("\n=== 6. Drift: is the new data still like the training data?")


def psi(old: np.ndarray, new: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index. Above about 0.2 means: look at this feature."""
    edges = np.unique(np.quantile(old, np.linspace(0, 1, bins + 1)))[1:-1]
    a, b = (np.bincount(np.searchsorted(edges, v, side="right"), minlength=len(edges) + 1) / len(v) + 1e-4 for v in (old, new))
    return float(((b - a) * np.log(b / a)).sum())


december = month == 11
for i in (0, 4, 5):
    print(f"  PSI {FEATURES[i]:22} {psi(X[train][:, i], X[december][:, i]):.2f}")
print(f"  final test on months nobody looked at before: PR-AUC {average_precision_score(y[test], best.predict_proba(X[test])[:, 1]):.2f}")

print("\n=== 7. A/B test: how many users per group? (5% level, 80% power)")
for base, better in ((.60, .65), (.60, .61)):
    n = (1.96 + .84) ** 2 * (base * (1 - base) + better * (1 - better)) / (better - base) ** 2
    print(f"  solved {base:.0%} -> {better:.0%}: {n:,.0f} users per group")
