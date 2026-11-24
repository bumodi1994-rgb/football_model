"""
Walk-forward валидация X-стратегии.

Правильная проверка без data leakage:
- Train на N лет, test на следующий год
- Сдвигаем окно вперёд
- Никогда не тестируем на том, что видели
"""
import argparse
import pandas as pd

from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix


def run_window(train_start, train_end, test_end, cfg, df, ratings, odds_df,
               threshold, max_value, min_odd, stake):
    train_df = df[(df["date"] >= pd.Timestamp(train_start)) &
                  (df["date"] < pd.Timestamp(train_end))].copy()
    test_df = df[(df["date"] >= pd.Timestamp(train_end)) &
                 (df["date"] < pd.Timestamp(test_end))].copy()

    if len(train_df) < 1000 or len(test_df) < 50:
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

    signals = []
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
        v = g["X"] * odd_x
        if v < threshold or v > max_value:
            continue
        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        won = (hg == ag)
        profit = stake * (odd_x - 1) if won else -stake
        signals.append({
            "home": row["home"], "away": row["away"], "odd": odd_x,
            "value": v, "won": won, "profit": profit,
        })

    if not signals:
        return None
    sdf = pd.DataFrame(signals)
    n = len(sdf)
    wins = int(sdf["won"].sum())
    profit = sdf["profit"].sum()
    return {
        "n": n,
        "wins": wins,
        "win_rate": wins / n * 100,
        "profit": profit,
        "roi": profit / (stake * n) * 100,
        "avg_odd": sdf["odd"].mean(),
        "avg_value": sdf["value"].mean(),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=1.10)
    p.add_argument("--max-value", type=float, default=1.20)
    p.add_argument("--min-odd", type=float, default=3.5)
    p.add_argument("--stake", type=float, default=100.0)
    args = p.parse_args()

    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    # Walk-forward: train всегда начинается с начала данных,
    # test — следующий период
    windows = [
        ("2021-08-01", "2022-08-01", "2023-08-01"),
        ("2021-08-01", "2023-08-01", "2024-08-01"),
        ("2021-08-01", "2024-08-01", "2025-08-01"),
        ("2021-08-01", "2025-08-01", "2026-10-01"),
    ]

    print(f"Параметры: thr={args.threshold} max_val={args.max_value} "
          f"min_odd={args.min_odd}")
    print()
    print(f"{'train до':<12} {'test до':<12} {'n':>6} {'win%':>6} "
          f"{'avg_odd':>8} {'avg_val':>8} {'profit':>10} {'ROI%':>8}")
    print("-" * 85)

    all_rois = []
    all_n = 0
    for tr_start, tr_end, te_end in windows:
        r = run_window(tr_start, tr_end, te_end, cfg, df, ratings, odds_df,
                       args.threshold, args.max_value, args.min_odd, args.stake)
        if r is None:
            print(f"{tr_end:<12} {te_end:<12} (мало данных)")
            continue
        print(f"{tr_end:<12} {te_end:<12} {r['n']:>6} "
              f"{r['win_rate']:>5.1f} {r['avg_odd']:>8.2f} "
              f"{r['avg_value']:>8.3f} {r['profit']:>+10.0f} "
              f"{r['roi']:>+7.2f}")
        all_rois.append(r["roi"])
        all_n += r["n"]

    print()
    if all_rois:
        print(f"Общий n: {all_n}")
        print(f"Средний ROI: {sum(all_rois)/len(all_rois):+.2f}%")
        print(f"Мин ROI:     {min(all_rois):+.2f}%")
        print(f"Макс ROI:    {max(all_rois):+.2f}%")
        print(f"В плюсе:     {sum(1 for x in all_rois if x > 0)} из {len(all_rois)}")


if __name__ == "__main__":
    main()
