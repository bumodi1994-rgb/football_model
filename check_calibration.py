"""Диагностика калибровки: где модель врёт."""
import pandas as pd
import numpy as np

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix


def collect_preds(windows, cfg, df, ratings):
    """Собираем (pred_prob, actual) для X через walk-forward."""
    rows = []
    for tr_start, tr_end, te_end in windows:
        train_df = df[(df["date"] >= pd.Timestamp(tr_start)) &
                      (df["date"] < pd.Timestamp(tr_end))].copy()
        test_df = df[(df["date"] >= pd.Timestamp(tr_end)) &
                     (df["date"] < pd.Timestamp(te_end))].copy()
        if len(train_df) < 1000 or len(test_df) < 100:
            continue

        print(f"  обучаем на {tr_end[:10]}, тестируем до {te_end[:10]} "
              f"(train {len(train_df)}, test {len(test_df)})")
        model = FootballModel(cfg)
        model.fit(train_df, ratings, verbose=False)

        for _, row in test_df.iterrows():
            try:
                pred = model.predict(row["home"], row["away"])
            except ValueError:
                continue
            g = market_from_matrix(pred["mtx_goals"])
            hg, ag = int(row["home_goals"]), int(row["away_goals"])
            rows.append({
                "p1": g["1"], "px": g["X"], "p2": g["2"],
                "actual": "1" if hg > ag else ("X" if hg == ag else "2"),
            })
    return pd.DataFrame(rows)


def report_for_market(df, prob_col, target, title):
    print()
    print("=" * 65)
    print(title)
    print("=" * 65)
    sub = df[[prob_col, "actual"]].copy()
    sub["hit"] = (sub["actual"] == target).astype(int)

    # Brier
    brier = ((sub[prob_col] - sub["hit"]) ** 2).mean()
    print(f"  Brier: {brier:.4f}")
    print(f"  N:     {len(sub)}")
    print()

    # buckets
    edges = [0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60, 1.0]
    sub["bucket"] = pd.cut(sub[prob_col], bins=edges, include_lowest=True)
    print(f"  {'диапазон':>12}  {'N':>6}  {'модель':>8}  {'факт':>8}  {'Δ':>8}")
    print(f"  {'-'*12}  {'-'*6}  {'-'*8}  {'-'*8}  {'-'*8}")
    for b, grp in sub.groupby("bucket", observed=True):
        if len(grp) < 10:
            continue
        avg_p = grp[prob_col].mean() * 100
        act = grp["hit"].mean() * 100
        delta = act - avg_p
        flag = ""
        if abs(delta) > 5:
            flag = " !!" if abs(delta) > 10 else " !"
        print(f"  {str(b):>12}  {len(grp):>6}  {avg_p:>7.2f}%  "
              f"{act:>7.2f}%  {delta:>+7.2f}%{flag}")


def main():
    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])

    windows = [
        ("2021-08-01", "2022-08-01", "2023-08-01"),
        ("2021-08-01", "2023-08-01", "2024-08-01"),
        ("2021-08-01", "2024-08-01", "2025-08-01"),
    ]
    print("Сбор прогнозов через walk-forward:")
    preds = collect_preds(windows, cfg, df, ratings)
    print(f"\nВсего прогнозов: {len(preds)}")

    report_for_market(preds, "px", "X", "КАЛИБРОВКА X (ничья)")
    report_for_market(preds, "p1", "1", "КАЛИБРОВКА П1 (хозяева)")
    report_for_market(preds, "p2", "2", "КАЛИБРОВКА П2 (гости)")


if __name__ == "__main__":
    main()
