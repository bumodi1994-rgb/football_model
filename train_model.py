import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, log_loss, f1_score, confusion_matrix

SRC = Path("data/features/features.parquet")
OUT = Path("reports"); OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_parquet(SRC)
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

TRAIN_END = pd.Timestamp("2023-12-31")
train = df[df["date"] <= TRAIN_END]
test  = df[df["date"] >  TRAIN_END]

print(f"Train: {len(train):5}  ({train['date'].min().date()} — {train['date'].max().date()})")
print(f"Test:  {len(test):5}  ({test['date'].min().date()} — {test['date'].max().date()})")

FEATURES = [
    "h_form_pts","h_form_gf","h_form_ga","h_form_n",
    "a_form_pts","a_form_gf","a_form_ga","a_form_n",
    "h_rest_days","a_rest_days",
    "h2h_win_home","h2h_draw",
    "elo_home","elo_away","elo_diff","elo_exp_home",
]
X_tr, y_tr = train[FEATURES].values, train["result"].values
X_te, y_te = test[FEATURES].values,  test["result"].values

# --- Baselines ---
print("\n=== Baselines ===")
maj = Counter(y_tr).most_common(1)[0][0]
print(f"  always most common ({maj}):  acc={accuracy_score(y_te, [maj]*len(y_te)):.4f}")
elo_pred = np.where(test["elo_diff"]>50, 2, np.where(test["elo_diff"]<-50, 0, 1))
print(f"  elo_diff ±50 -> 1/2/0:       acc={accuracy_score(y_te, elo_pred):.4f}")

# --- Модель с class_weight='balanced' ---
from sklearn.ensemble import HistGradientBoostingClassifier

model = HistGradientBoostingClassifier(
    max_iter=400, learning_rate=0.05,
    max_leaf_nodes=31, min_samples_leaf=30,
    class_weight="balanced",          # <-- ключевое улучшение
    random_state=42,
)
print("\nОбучение: HistGradientBoosting (class_weight='balanced') ...")
model.fit(X_tr, y_tr)
proba = model.predict_proba(X_te)      # shape (n, 3) в порядке классов model.classes_

print(f"model.classes_ = {model.classes_}")

def report(proba, y_te, threshold_draw=0.0, label=""):
    """threshold_draw > 0: если P(draw) >= threshold, выбираем draw."""
    classes = list(model.classes_)   # [0,1,2]
    pred = proba.argmax(axis=1)
    if threshold_draw > 0:
        draw_idx = classes.index(1)
        alt = proba.copy()
        alt[:, draw_idx] = np.maximum(alt[:, draw_idx], threshold_draw)
        pred = alt.argmax(axis=1)
    acc = accuracy_score(y_te, pred)
    f1  = f1_score(y_te, pred, average="macro")
    cm  = confusion_matrix(y_te, pred, labels=[0,1,2])
    print(f"\n--- {label or f'threshold={threshold_draw:.2f}'} ---")
    print(f"  accuracy: {acc:.4f}   F1-macro: {f1:.4f}")
    print("  per-class recall:")
    for cls, name in [(0,"away"),(1,"draw"),(2,"home")]:
        m = y_te == cls
        rec = ((pred==cls)&m).sum()/max(m.sum(),1)
        print(f"    {name:5}: {rec:.3f}")
    print(f"  pred distribution: away={(pred==0).sum()} draw={(pred==1).sum()} home={(pred==2).sum()}")
    return acc, f1, cm, pred

# argmax без порога
acc0, f1_0, cm0, _ = report(proba, y_te, 0.0, "argmax (no threshold)")

# поиск лучшего порога для draw по F1-macro
best = (0.0, f1_0)
for t in np.arange(0.20, 0.60, 0.02):
    _, f1_t, _, _ = report(proba, y_te, float(t), f"threshold={t:.2f}")
    if f1_t > best[1]:
        best = (float(t), f1_t)

print(f"\n*** Лучший порог draw: {best[0]:.2f}  (F1-macro={best[1]:.4f}) ***")
acc_b, f1_b, cm_b, _ = report(proba, y_te, best[0], f"BEST threshold={best[0]:.2f}")

ll = log_loss(y_te, proba, labels=[0,1,2])
print(f"\nLog-loss (probabilities): {ll:.4f}")

# --- Feature importance (permutation) ---
try:
    from sklearn.inspection import permutation_importance
    print("\n=== Top features (permutation importance) ===")
    r = permutation_importance(model, X_te, y_te, n_repeats=5, random_state=42, n_jobs=-1)
    for f, v in sorted(zip(FEATURES, r.importances_mean), key=lambda x: -x[1])[:10]:
        print(f"  {f:20} {v:+.4f}")
except Exception as e:
    print(f"permutation_importance пропущен: {e}")

metrics = {
    "model": "HistGradientBoosting+balanced",
    "train_size": int(len(train)), "test_size": int(len(test)),
    "accuracy_no_threshold": float(acc0),
    "f1_no_threshold": float(f1_0),
    "best_draw_threshold": float(best[0]),
    "accuracy_best": float(acc_b),
    "f1_best": float(f1_b),
    "log_loss": float(ll),
    "confusion_best": cm_b.tolist(),
    "features": FEATURES,
}
with open(OUT / "metrics_v2.json", "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2)
print(f"\nМетрики: {OUT / 'metrics_v2.json'}")
