"""
Проверка X-only стратегии на разных train-периодах.

Прогоняет 6 train точек, для каждой:
- обучает модель
- тестирует только X-сигналы
- выводит ROI

Если X даёт + везде — реальное преимущество.
Если колеблется — случайность.
"""
import argparse
import pandas as pd
from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix


def run_one(train_end, cfg, df, ratings, odds_df,
            threshold, max_value, min_odd, stake):
    train_end = pd.Timestamp(train_end)
    train_df = df[df["date"] < train_end].copy()
    test_df = df[df["date"] >= train_end].copy()

    if len(train_df) < 1500 or len(test_df) < 100:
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
        my_x = g["X"]
        v = my_x * odd_x
        if v < threshold or v > max_value:
            continue
        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        won = (hg == ag)
        profit = stake * (odd_x - 1) if won else -stake
        signals.append({
            "match": f"{row['home']} - {row['away']}",
            "odd": odd_x,
            "value": v,
            "won": won,
            "profit": profit,
        })

    if not signals:
        return None
    sdf = pd.DataFrame(signals)
    n = len(sdf)
    wins = int(sdf["won"].sum())
    profit = sdf["profit"].sum()
    roi = profit / (stake * n) * 100
    return {
        "train_end": train_end.date(),
        "n": n,
        "wins": wins,
        "win_rate": wins / n * 100,
        "profit": profit,
        "roi": roi,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=1.05)
    p.add_argument("--max-value", type=float, default=1.30)
    p.add_argument("--min-odd", type=float, default=2.5,
                   help="X кэф обычно 2.5+, ниже брать не стоит")
    p.add_argument("--stake", type=float, default=100.0)
    args = p.parse_args()

    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    print(f"Диапазон дат: {df['date'].min().date()} — {df['date'].max().date()}")
    print()
    print("Распределение по годам:")
    for y, n in df.groupby(df['date'].dt.year).size().items():
        print(f"  {y}: {n}")
    print()

    train_points = [
        "2023-01-01", "2023-06-01", "2023-09-01",
        "2024-01-01", "2024-06-01", "2024-09-01",
    ]

    print(f"Параметры: threshold={args.threshold} max_value={args.max_value} min_odd={args.min_odd}")
    print()
    print(f"{'train_end':<12} {'signals':>8} {'wins':>6} {'win%':>6} {'profit':>10} {'ROI%':>8}")
    print("-" * 65)

    for tp in train_points:
        try:
            r = run_one(tp, cfg, df, ratings, odds_df,
                        args.threshold, args.max_value, args.min_odd, args.stake)
        except Exception as e:
            print(f"{tp:<12} ERROR: {e}")
            continue
        if r is None:
            print(f"{tp:<12} (мало данных)")
            continue
        print(f"{str(r['train_end']):<12} {r['n']:>8} {r['wins']:>6} "
              f"{r['win_rate']:>5.1f} {r['profit']:>+10.0f} {r['roi']:>+7.2f}")


if __name__ == "__main__":
    main()