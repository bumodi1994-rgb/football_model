"""Бэктест value-стратегии с isotonic-калибровкой."""
import argparse
import pandas as pd

from football import load_config
from data import load_history, load_ratings, load_odds
from model import FootballModel
from markets import market_from_matrix

try:
    from sklearn.isotonic import IsotonicRegression
    HAS_SK = True
except ImportError:
    HAS_SK = False
    print("Установите scikit-learn: py -m pip install scikit-learn")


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
            "date": row["date"],
            "home": row["home"],
            "away": row["away"],
            "p1": g["1"], "px": g["X"], "p2": g["2"],
            "actual": "1" if hg > ag else ("X" if hg == ag else "2"),
        })
    return pd.DataFrame(rows)


def fit_calibrators(train_preds):
    cals = {}
    for key, target in (("p1", "1"), ("px", "X"), ("p2", "2")):
        y = (train_preds["actual"] == target).astype(int).values
        x = train_preds[key].values
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999)
        iso.fit(x, y)
        cals[key] = iso
    return cals


def calibrate_row(probs, cals):
    p1 = cals["p1"].predict([probs["p1"]])[0]
    px = cals["px"].predict([probs["px"]])[0]
    p2 = cals["p2"].predict([probs["p2"]])[0]
    s = p1 + px + p2
    if s <= 1e-9:
        return probs
    return {"p1": p1/s, "px": px/s, "p2": p2/s}


def run_window(train_start, train_end, test_end, cfg, df, ratings, odds_df,
               use_cal, threshold, min_odd, max_value, stake):
    train_df = df[(df["date"] >= pd.Timestamp(train_start)) &
                  (df["date"] < pd.Timestamp(train_end))].copy()
    test_df = df[(df["date"] >= pd.Timestamp(train_end)) &
                 (df["date"] < pd.Timestamp(test_end))].copy()
    if len(train_df) < 1000 or len(test_df) < 100:
        return None

    model = FootballModel(cfg)
    model.fit(train_df, ratings, verbose=False)

    cals = None
    if use_cal:
        cals = fit_calibrators(collect_preds(train_df, model))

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
        probs = {"p1": row["p1"], "px": row["px"], "p2": row["p2"]}
        if use_cal and cals:
            probs = calibrate_row(probs, cals)

        for market, key, odd_col, actual_target in (
            ("П1", "p1", "odd_1", "1"),
            ("X",  "px", "odd_x", "X"),
            ("П2", "p2", "odd_2", "2"),
        ):
            odd = row[odd_col]
            if pd.isna(odd):
                continue
            odd = float(odd)
            if odd < min_odd or odd > 20:
                continue
            v = probs[key] * odd
            if v < threshold or v > max_value:
                continue
            won = (row["actual"] == actual_target)
            profit = stake * (odd - 1) if won else -stake
            signals.append({"market": market, "odd": odd, "value": v,
                            "won": won, "profit": profit})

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
    return {"n": n, "wins": w, "roi": p/(stake*n)*100,
            "profit": p, "by_market": by_market}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=float, default=1.05)
    p.add_argument("--max-value", type=float, default=1.30)
    p.add_argument("--min-odd", type=float, default=1.5)
    p.add_argument("--stake", type=float, default=100.0)
    p.add_argument("--no-calibration", action="store_true")
    args = p.parse_args()

    if not HAS_SK:
        return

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
    mode = "БЕЗ калибровки" if args.no_calibration else "С калибровкой"
    print(f"Режим: {mode}")
    print(f"thr={args.threshold} max_v={args.max_value} min_odd={args.min_odd}")
    print()
    print(f"{'train до':<12} {'test до':<12} {'n':>6} {'win%':>6} "
          f"{'profit':>10} {'ROI%':>8}  (П1/X/П2 profit)")
    print("-" * 95)

    rois = []
    for tr_start, tr_end, te_end in windows:
        r = run_window(tr_start, tr_end, te_end, cfg, df, ratings, odds_df,
                       not args.no_calibration, args.threshold,
                       args.min_odd, args.max_value, args.stake)
        if r is None:
            print(f"{tr_end:<12} {te_end:<12} (мало данных)")
            continue
        bm = r["by_market"]
        print(f"{tr_end:<12} {te_end:<12} {r['n']:>6} "
              f"{r['wins']/r['n']*100:>5.1f} {r['profit']:>+10.0f} "
              f"{r['roi']:>+7.2f}  ({bm['П1']['profit']:+.0f}/"
              f"{bm['X']['profit']:+.0f}/{bm['П2']['profit']:+.0f})")
        rois.append(r["roi"])

    if rois:
        print()
        print(f"Средний ROI: {sum(rois)/len(rois):+.2f}%")
        print(f"Мин: {min(rois):+.2f}%  Макс: {max(rois):+.2f}%")
        print(f"В плюсе: {sum(1 for x in rois if x > 0)} из {len(rois)}")


if __name__ == "__main__":
    main()
