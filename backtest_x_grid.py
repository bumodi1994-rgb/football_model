"""
Сетка параметров для X-стратегии.

Прогоняет комбинации:
  min_odd:    2.5, 3.0, 3.5, 4.0
  max_value:  1.15, 1.20, 1.25, 1.30
  threshold:  1.05, 1.10

На каждом train_end из списка. Выводит сводную таблицу,
сортированную по среднему ROI.
"""
import argparse
import pandas as pd
from itertools import product

from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix


def run_one(train_end, cfg, df, ratings, odds_df,
            threshold, max_value, min_odd, stake=100.0):
    train_end_ts = pd.Timestamp(train_end)
    train_df = df[df["date"] < train_end_ts].copy()
    test_df = df[df["date"] >= train_end_ts].copy()

    if len(train_df) < 2000 or len(test_df) < 100:
        return None

    model = FootballModel(cfg)
    model.fit(train_df, ratings, verbose=False)

    test_df = test_df.copy()
    test_df["date_norm"] = test_df["date"].dt.normalize()
    odds_df = odds_df.copy()
    odds_df["date_norm"] = odds_df["date"].dt.normalize()

    merged = test_df.merge(
        odds_df[["date_norm", "home", "away", "odd_x"]],
        on=["date_norm", "home", "away"],
        how="inner",
    )

    n, wins, profit = 0, 0, 0.0
    for _, row in merged.iterrows():
        try:
            pred = model.predict(row["home"], row["away"])
        except ValueError:
            continue
        g = market_from_matrix(pred["mtx_goals"])
        odd_x = row["odd_x"]
        if pd.isna(odd_x):
            continue
        odd_x = float(odd_x)
        if odd_x < min_odd:
            continue
        my_x = g["X"]
        v = my_x * odd_x
        if v < threshold or v > max_value:
            continue
        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        won = (hg == ag)
        profit += stake * (odd_x - 1) if won else -stake
        n += 1
        wins += int(won)

    if n == 0:
        return None
    return {
        "n": n,
        "wins": wins,
        "win_rate": wins / n * 100,
        "profit": profit,
        "roi": profit / (stake * n) * 100,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stake", type=float, default=100.0)
    args = p.parse_args()

    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    train_points = ["2023-06-01", "2023-09-01",
                    "2024-01-01", "2024-06-01", "2024-09-01"]

    min_odds = [2.5, 3.0, 3.5, 4.0]
    max_values = [1.15, 1.20, 1.25, 1.30]
    thresholds = [1.05, 1.10]

    results = []
    combos = list(product(min_odds, max_values, thresholds))
    print(f"Комбинаций: {len(combos)} × {len(train_points)} периодов = "
          f"{len(combos) * len(train_points)} прогонов")
    print()

    for i, (min_odd, max_v, thr) in enumerate(combos, 1):
        rois = []
        total_n = 0
        for tp in train_points:
            r = run_one(tp, cfg, df, ratings, odds_df,
                        thr, max_v, min_odd, args.stake)
            if r and r["n"] >= 30:
                rois.append(r["roi"])
                total_n += r["n"]
        if not rois:
            continue
        avg_roi = sum(rois) / len(rois)
        min_roi = min(rois)
        results.append({
            "min_odd": min_odd,
            "max_value": max_v,
            "threshold": thr,
            "n_total": total_n,
            "avg_roi": avg_roi,
            "min_roi": min_roi,
        })
        print(f"[{i}/{len(combos)}] min_odd={min_odd} max_v={max_v} "
              f"thr={thr}  n={total_n:5d}  avg_roi={avg_roi:+6.2f}%  "
              f"min_roi={min_roi:+6.2f}%")

    print()
    print("=" * 75)
    print("ТОП-15 по средней ROI (учитываем min_roi как устойчивость)")
    print("=" * 75)
    results.sort(key=lambda r: -r["avg_roi"])
    print(f"{'min_odd':>8} {'max_val':>8} {'thr':>6} "
          f"{'n':>7} {'avg_roi':>10} {'min_roi':>10}")
    for r in results[:15]:
        print(f"{r['min_odd']:>8.2f} {r['max_value']:>8.2f} "
              f"{r['threshold']:>6.2f} {r['n_total']:>7d} "
              f"{r['avg_roi']:>+9.2f}% {r['min_roi']:>+9.2f}%")


if __name__ == "__main__":
    main()