"""Финальный эксперимент: фильтрация «плохих» диапазонов вероятностей."""
import argparse
import pandas as pd

from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix


BUCKETS = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.15), (0.15, 0.20),
           (0.20, 0.25), (0.25, 0.30), (0.30, 0.35), (0.35, 0.40),
           (0.40, 0.45), (0.45, 0.50), (0.50, 0.60), (0.60, 0.70),
           (0.70, 0.80), (0.80, 1.01)]


def bucket_of(p):
    for lo, hi in BUCKETS:
        if lo <= p < hi:
            return (lo, hi)
    return BUCKETS[-1]


def collect_preds(df, model):
    rows = []
    for _, row in df.iterrows():
        try:
            pred = model.predict(row["home"], row["away"])
        except ValueError:
            continue
        g = market_from_matrix(pred["mtx_goals"])
        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        rows.append({
            "date": row["date"], "home": row["home"], "away": row["away"],
            "p1": g["1"], "px": g["X"], "p2": g["2"],
            "actual": "1" if hg > ag else ("X" if hg == ag else "2"),
        })
    return pd.DataFrame(rows)


def learn_good_buckets(train_preds, min_delta, min_n):
    good = {"П1": set(), "X": set(), "П2": set()}
    for market, pcol, tgt in (("П1", "p1", "1"),
                              ("X", "px", "X"),
                              ("П2", "p2", "2")):
        hit = (train_preds["actual"] == tgt).astype(int)
        df = pd.DataFrame({"p": train_preds[pcol], "hit": hit})
        df["bucket"] = df["p"].apply(bucket_of)
        for b, grp in df.groupby("bucket"):
            if len(grp) < min_n:
                continue
            delta = grp["hit"].mean() - grp["p"].mean()
            if delta > min_delta:
                good[market].add(b)
    return good


def run_window(train_start, train_end, test_end, cfg, df, ratings, odds_df,
               min_delta, min_n, threshold, min_odd, max_value, stake):
    train_df = df[(df["date"] >= pd.Timestamp(train_start)) &
                  (df["date"] < pd.Timestamp(train_end))].copy()
    test_df = df[(df["date"] >= pd.Timestamp(train_end)) &
                 (df["date"] < pd.Timestamp(test_end))].copy()
    if len(train_df) < 1000 or len(test_df) < 100:
        return None

    model = FootballModel(cfg)
    model.fit(train_df, ratings, verbose=False)

    train_preds = collect_preds(train_df, model)
    good = learn_good_buckets(train_preds, min_delta, min_n)

    test_preds = collect_preds(test_df, model)
    if test_preds.empty:
        return None
    test_preds["date_norm"] = pd.to_datetime(test_preds["date"]).dt.normalize()

    odds_df = odds_df.copy()
    odds_df["date_norm"] = odds_df["date"].dt.normalize()
    merged = test_preds.merge(
        odds_df[["date_norm", "home", "away", "odd_1", "odd_x", "odd_2"]],
        on=["date_norm", "home", "away"], how="inner",
    )

    signals = []
    for _, row in merged.iterrows():
        for market, pcol, odd_col, tgt in (("П1", "p1", "odd_1", "1"),
                                            ("X",  "px", "odd_x", "X"),
                                            ("П2", "p2", "odd_2", "2")):
            p = row[pcol]
            if bucket_of(p) not in good[market]:
                continue
            odd = row[odd_col]
            if pd.isna(odd):
                continue
            odd = float(odd)
            if odd < min_odd or odd > 20:
                continue
            v = p * odd
            if v < threshold or v > max_value:
                continue
            won = (row["actual"] == tgt)
            profit = stake * (odd - 1) if won else -stake
            signals.append({"market": market, "won": won, "profit": profit})

    if not signals:
        return None
    sdf = pd.DataFrame(signals)
    n = len(sdf)
    w = int(sdf["won"].sum())
    p = sdf["profit"].sum()
    by_market = {}
    for m in ("П1", "X", "П2"):
        sub = sdf[sdf["market"] == m]
        by_market[m] = {"n": len(sub), "profit": sub["profit"].sum()}
    return {"n": n, "wins": w, "roi": p/(stake*n)*100, "profit": p,
            "by_market": by_market}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=0.95,
                   help="Value-порог (0.95 — ловим случаи, где модель врёт в минус)")
    p.add_argument("--max-value", type=float, default=1.40)
    p.add_argument("--min-odd", type=float, default=1.5)
    p.add_argument("--min-delta", type=float, default=0.03,
                   help="Минимум Δ (3 п.п.) для bucket")
    p.add_argument("--min-n", type=int, default=80,
                   help="Минимум матчей в bucket")
    p.add_argument("--stake", type=float, default=100.0)
    args = p.parse_args()

    cfg = load_config()
    print("Загрузка...")
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    odds_df = load_odds(cfg["paths"]["odds"])

    windows = [
        ("2021-08-01", "2022-08-01", "2023-08-01"),
        ("2021-08-01", "2023-08-01", "2024-08-01"),
        ("2021-08-01", "2024-08-01", "2025-08-01"),
    ]
    print(f"Фильтр: Δ > {args.min_delta}, n >= {args.min_n}")
    print(f"Value: thr={args.threshold} max_v={args.max_value} min_odd={args.min_odd}")
    print()
    print(f"{'train до':<12} {'test до':<12} {'n':>6} {'win%':>6} "
          f"{'profit':>10} {'ROI%':>8}  (П1/X/П2 n)")
    print("-" * 95)

    rois = []
    for tr_start, tr_end, te_end in windows:
        r = run_window(tr_start, tr_end, te_end, cfg, df, ratings, odds_df,
                       args.min_delta, args.min_n, args.threshold,
                       args.min_odd, args.max_value, args.stake)
        if r is None:
            print(f"{tr_end:<12} {te_end:<12} (мало данных)")
            continue
        bm = r["by_market"]
        print(f"{tr_end:<12} {te_end:<12} {r['n']:>6} "
              f"{r['wins']/r['n']*100:>5.1f} {r['profit']:>+10.0f} "
              f"{r['roi']:>+7.2f}  ({bm['П1']['n']}/"
              f"{bm['X']['n']}/{bm['П2']['n']})")
        rois.append(r["roi"])

    if rois:
        print()
        print(f"Средний ROI: {sum(rois)/len(rois):+.2f}%")
        print(f"Мин: {min(rois):+.2f}%  Макс: {max(rois):+.2f}%")
        print(f"В плюсе: {sum(1 for x in rois if x > 0)} из {len(rois)}")


if __name__ == "__main__":
    main()
