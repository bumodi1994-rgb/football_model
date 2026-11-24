"""
Бэктест value-стратегии на исторических матчах.

Идея:
1. Загружаем history и odds.
2. Делим history на train (до TRAIN_END) и test (от TRAIN_END).
3. Обучаем модель на train (защита от data leakage).
4. Для каждого test-матча с кэфами считаем прогноз и ищем value.
5. Симулируем ставки, считаем P&L, win rate, ROI.

Использование:
    python backtest_value.py
    python backtest_value.py --train-end 2024-01-01 --threshold 1.05
    python backtest_value.py --train-end 2024-06-01 --threshold 1.20
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix


def parse_args():
    p = argparse.ArgumentParser(description="Бэктест value-стратегии")
    p.add_argument("--train-end", default="2024-01-01",
                   help="Дата окончания обучения (YYYY-MM-DD)")
    p.add_argument("--test-start", default=None,
                   help="Дата начала теста (по умолчанию = train-end)")
    p.add_argument("--test-end", default=None,
                   help="Дата окончания теста")
    p.add_argument("--threshold", type=float, default=1.05,
                   help="Минимальный value (по умолчанию 1.05)")
    p.add_argument("--stake", type=float, default=100.0,
                   help="Размер ставки (по умолчанию 100)")
    p.add_argument("--min-odd", type=float, default=1.9,
                   help="Минимальный кэф (по умолчанию 1.9)")
    p.add_argument("--max-value", type=float, default=1.40,
                   help="Максимальный value (по умолчанию 1.40)")
    return p.parse_args()


def main():
    args = parse_args()

    cfg = load_config()
    print("Загрузка данных...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    if odds_df.empty:
        print("Нет данных в odds.csv")
        return

    odds_df = odds_df.dropna(subset=["date"]).copy()

    # Делим
    train_end = pd.Timestamp(args.train_end)
    test_start = pd.Timestamp(args.test_start) if args.test_start else train_end
    test_end = pd.Timestamp(args.test_end) if args.test_end else None

    train_df = df[df["date"] < train_end].copy()
    test_mask = df["date"] >= test_start
    if test_end is not None:
        test_mask &= df["date"] <= test_end
    test_df = df[test_mask].copy()

    print(f"Train: {len(train_df)} матчей (до {train_end.date()})")
    print(f"Test:  {len(test_df)} матчей (от {test_start.date()})")
    print()

    if len(train_df) < 1000:
        print("В train слишком мало матчей. Сдвиньте --train-end позже.")
        return

    print("Обучение модели (только на train)...")
    model = FootballModel(cfg)
    model.fit(train_df, ratings, verbose=False)

    print("Сопоставление test-матчей с кэфами...")
    test_df["date_norm"] = test_df["date"].dt.normalize()
    odds_df["date_norm"] = odds_df["date"].dt.normalize()

    merged = test_df.merge(
        odds_df[["date_norm", "home", "away", "odd_1", "odd_x", "odd_2"]],
        on=["date_norm", "home", "away"],
        how="inner",
    )
    print(f"Матчей с кэфами: {len(merged)}")
    print()

    # Прогон
    signals = []
    skipped = 0

    for _, row in merged.iterrows():
        home, away = row["home"], row["away"]
        try:
            pred = model.predict(home, away)
        except ValueError:
            skipped += 1
            continue

        g = market_from_matrix(pred["mtx_goals"])

        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        if hg > ag:
            actual = "1"
        elif hg == ag:
            actual = "X"
        else:
            actual = "2"

        for market, key, odd_col in (("П1", "1", "odd_1"),
                                     ("X", "X", "odd_x"),
                                     ("П2", "2", "odd_2")):
            odd = row[odd_col]
            if pd.isna(odd):
                continue
            odd = float(odd)
            if odd < args.min_odd:
                continue
            my_p = g[key]
            value = my_p * odd
            if value < args.threshold or value > args.max_value:
                continue

            won = (key == actual)
            profit = args.stake * (odd - 1) if won else -args.stake

            signals.append({
                "date": row["date"].date(),
                "match": f"{home} - {away}",
                "market": market,
                "model": my_p,
                "odd": odd,
                "value": value,
                "actual": actual,
                "won": won,
                "profit": profit,
            })

    print(f"Пропущено (нет команды): {skipped}")
    print(f"Найдено сигналов: {len(signals)}")
    print()

    if not signals:
        print("Сигналов не найдено.")
        return

    sdf = pd.DataFrame(signals)

    total_stake = args.stake * len(sdf)
    total_profit = sdf["profit"].sum()
    wins = int(sdf["won"].sum())
    win_rate = wins / len(sdf) * 100
    roi = total_profit / total_stake * 100

    print("=" * 60)
    print("ОБЩИЙ ИТОГ")
    print("=" * 60)
    print(f"  Всего сигналов:  {len(sdf)}")
    print(f"  Побед:           {wins} ({win_rate:.1f}%)")
    print(f"  Поражений:       {len(sdf) - wins}")
    print(f"  Всего ставок:    {total_stake:.0f}")
    print(f"  Чистая прибыль:  {total_profit:+.0f}")
    print(f"  ROI:             {roi:+.2f}%")
    print()

    print("=" * 60)
    print("ПО РЫНКАМ")
    print("=" * 60)
    for market in ("П1", "X", "П2"):
        sub = sdf[sdf["market"] == market]
        if sub.empty:
            continue
        w = int(sub["won"].sum())
        p = sub["profit"].sum()
        st = args.stake * len(sub)
        print(f"  {market:3}  сигналов {len(sub):4}  побед {w:4} "
              f"({w/len(sub)*100:5.1f}%)  прибыль {p:+8.0f}  "
              f"ROI {p/st*100:+6.2f}%")
    print()

    print("=" * 60)
    print("ПО ДИАПАЗОНАМ VALUE")
    print("=" * 60)
    buckets = [(1.00, 1.05), (1.05, 1.10), (1.10, 1.20),
               (1.20, 1.30), (1.30, 1.40), (1.40, 99.0)]
    for lo, hi in buckets:
        sub = sdf[(sdf["value"] >= lo) & (sdf["value"] < hi)]
        if sub.empty:
            continue
        w = int(sub["won"].sum())
        p = sub["profit"].sum()
        st = args.stake * len(sub)
        print(f"  value {lo:.2f}-{hi:.2f}  сигналов {len(sub):4}  "
              f"побед {w:4} ({w/len(sub)*100:5.1f}%)  "
              f"прибыль {p:+8.0f}  ROI {p/st*100:+6.2f}%")
    print()

    out = Path("backtest_signals.csv")
    sdf.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"Все сигналы сохранены в {out}")


if __name__ == "__main__":
    main()