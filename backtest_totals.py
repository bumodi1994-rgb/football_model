"""Бэктест value-стратегии на Over/Under 2.5."""
import argparse
from pathlib import Path
import pandas as pd

from football import load_config
from data import load_history, load_ratings
from model import FootballModel
from markets import market_from_matrix


def load_totals(path="data/odds_totals.csv"):
    if not Path(path).exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce")
    return df


def run_window(train_start, train_end, test_end, cfg, df, ratings, tot,
               min_odd, min_val, stake):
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
    tot = tot.copy()
    tot["date_norm"] = tot["date"].dt.normalize()

    merged = test_df.merge(
        tot[["date_norm", "home", "away", "odd_over25", "odd_under25"]],
        on=["date_norm", "home", "away"], how="inner",
    )

    signals = []
    for _, row in merged.iterrows():
        try:
            pred = model.predict(row["home"], row["away"])
        except ValueError:
            continue
        g = market_from_matrix(pred["mtx_goals"])
        total_goals = int(row["home_goals"]) + int(row["away_goals"])
        actual_over = total_goals > 2.5

        for key, odd_col, is_over in (
            ("over_2.5", "odd_over25", True),
            ("under_2.5", "odd_under25", False),
        ):
            odd = row[odd_col]
            if pd.isna(odd):
                continue
            odd = float(odd)
            if odd < min_odd:
                continue
            my_p = g[key]
            v = my_p * odd
            if v < min_val:
                continue
            won = (is_over and actual_over) or (not is_over and not actual_over)
            profit = stake * (odd - 1) if won else -stake
            signals.append({"mkt": "O" if is_over else "U",
                            "odd": odd, "value": v,
                            "won": won, "profit": profit})
    if not signals:
        return None
    sdf = pd.DataFrame(signals)
    n = len(sdf)
    w = int(sdf["won"].sum())
    p = sdf["profit"].sum()
    return {"n": n, "wins": w, "win_rate": w/n*100, "profit": p,
            "roi": p/(stake*n)*100,
            "over_n": int((sdf["mkt"] == "O").sum()),
            "under_n": int((sdf["mkt"] == "U").sum())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=1.05)
    p.add_argument("--min-odd", type=float, default=1.5)
    p.add_argument("--stake", type=float, default=100.0)
    args = p.parse_args()

    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    tot = load_totals()
    if tot.empty:
        print("Нет data/odds_totals.csv. Запустите fetch_totals.py")
        return
    print(f"Тоталы: {len(tot)} строк, диапазон {tot['date'].min().date()} — {tot['date'].max().date()}")

    windows = [
        ("2021-08-01", "2022-08-01", "2023-08-01"),
        ("2021-08-01", "2023-08-01", "2024-08-01"),
        ("2021-08-01", "2024-08-01", "2025-08-01"),
        ("2021-08-01", "2025-08-01", "2026-10-01"),
    ]

    print(f"Параметры: thr={args.threshold} min_odd={args.min_odd}")
    print()
    print(f"{'train до':<12} {'test до':<12} {'n':>6} {'wins':>6} "
          f"{'win%':>6} {'profit':>10} {'ROI%':>8}  (O/U)")
    print("-" * 80)

    rois = []
    for tr_start, tr_end, te_end in windows:
        r = run_window(tr_start, tr_end, te_end, cfg, df, ratings, tot,
                       args.min_odd, args.threshold, args.stake)
        if r is None:
            print(f"{tr_end:<12} {te_end:<12} (мало данных)")
            continue
        print(f"{tr_end:<12} {te_end:<12} {r['n']:>6} {r['wins']:>6} "
              f"{r['win_rate']:>5.1f} {r['profit']:>+10.0f} {r['roi']:>+7.2f} "
              f" ({r['over_n']}/{r['under_n']})")
        rois.append(r["roi"])

    if rois:
        print()
        print(f"Средний ROI: {sum(rois)/len(rois):+.2f}%")
        print(f"Мин ROI:     {min(rois):+.2f}%")
        print(f"Макс ROI:    {max(rois):+.2f}%")
        print(f"В плюсе:     {sum(1 for x in rois if x > 0)} из {len(rois)}")


if __name__ == "__main__":
    main()
