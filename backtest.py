"""Бэктест и калибровка модели."""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
import pandas as pd

from markets import build_matrix, market_from_matrix
from model import (
    compute_weights, compute_elo, league_averages,
    build_market_stats,
)


def _predict_from_stats(goals_stats, home, away, league,
                        elo, cfg, elo_home, elo_away):
    mcfg = cfg["model"]
    lam_h = goals_stats.attack_home[home] * goals_stats.defense_away[away] * league["home_goals"]
    lam_a = goals_stats.attack_away[away] * goals_stats.defense_home[home] * league["away_goals"]

    elo_mult = float(np.clip(1 + (elo_home - elo_away) / 1000, 0.85, 1.15))
    lam_h *= elo_mult
    lam_a /= elo_mult

    mtx = build_matrix(lam_h, lam_a, mcfg["max_goals"], mcfg["rho"], True)
    return market_from_matrix(mtx)


def backtest(df: pd.DataFrame, cfg: dict, ratings: Optional[dict] = None,
             train_share: float = 0.8, verbose: bool = True) -> dict:
    """Прогоняет модель на тестовой части истории."""
    df = df.sort_values("date").reset_index(drop=True)
    n = len(df)
    split = int(n * train_share)

    train = df.iloc[:split].reset_index(drop=True)
    test = df.iloc[split:].reset_index(drop=True)

    if len(test) < 5:
        raise ValueError(f"Слишком мало тестовых матчей: {len(test)}")

    if verbose:
        print(f"  Обучение: {len(train)} матчей")
        print(f"  Тест:     {len(test)} матчей")

    mcfg = cfg["model"]
    ecfg = cfg["elo"]

    weights = compute_weights(
        train, mcfg["half_life_days"], ratings,
        cfg["data"]["top_rating"], cfg["data"]["weak_rating"]
    )
    league = league_averages(train, weights)
    elo = compute_elo(train, ecfg["k"], ecfg["start"], ecfg["home_bonus"])

    goals_stats = build_market_stats(
        train, weights, "home_goals", "away_goals",
        league["home_goals"], league["away_goals"], mcfg["bayes_k"]
    )

    # Проверяем все матчи теста
    results = []
    for _, r in test.iterrows():
        home, away = r["home"], r["away"]
        if home not in goals_stats.attack_home or away not in goals_stats.attack_home:
            continue

        pred = _predict_from_stats(
            goals_stats, home, away, league, elo, cfg,
            elo.get(home, ecfg["start"]), elo.get(away, ecfg["start"])
        )

        if r["home_goals"] > r["away_goals"]:
            actual = "1"
        elif r["home_goals"] == r["away_goals"]:
            actual = "X"
        else:
            actual = "2"

        results.append({
            "date": r["date"],
            "home": home,
            "away": away,
            "actual": actual,
            "p1": pred["1"],
            "px": pred["X"],
            "p2": pred["2"],
            "p_actual": pred[actual],
            "total_goals": r["home_goals"] + r["away_goals"],
            "over25_pred": pred["over_2.5"],
            "btts_actual": int(r["home_goals"] > 0 and r["away_goals"] > 0),
            "btts_pred": pred["btts_yes"],
        })

    res_df = pd.DataFrame(results)

    metrics = compute_metrics(res_df)
    if verbose:
        print_metrics(metrics)
    return {"df": res_df, "metrics": metrics}


def compute_metrics(res_df: pd.DataFrame) -> dict:
    """LogLoss, Brier, accuracy для исходов; калибровка."""
    n = len(res_df)
    if n == 0:
        return {}

    # LogLoss
    p_actual = res_df["p_actual"].clip(lower=1e-9)
    logloss = -np.log(p_actual).mean()

    # Brier (на исход 1)
    hit_1 = (res_df["actual"] == "1").astype(int)
    brier_1 = ((res_df["p1"] - hit_1) ** 2).mean()

    # Точность
    pred_1x2 = res_df[["p1", "px", "p2"]].idxmax(axis=1).map(
        {"p1": "1", "px": "X", "p2": "2"}
    )
    accuracy = (pred_1x2 == res_df["actual"]).mean()

    # BTTS
    btts_brier = ((res_df["btts_pred"] - res_df["btts_actual"]) ** 2).mean()

    # Тотал 2.5
    over25_actual = (res_df["total_goals"] > 2.5).astype(int)
    over25_brier = ((res_df["over25_pred"] - over25_actual) ** 2).mean()

    # Калибровка П1 по группам
    calib = []
    for lo in np.arange(0, 1.0, 0.1):
        hi = lo + 0.1
        mask = (res_df["p1"] >= lo) & (res_df["p1"] < hi)
        if mask.sum() < 5:
            continue
        avg_pred = res_df.loc[mask, "p1"].mean()
        avg_actual = (res_df.loc[mask, "actual"] == "1").mean()
        calib.append({
            "group": f"{int(lo*100)}–{int(hi*100)}%",
            "n": int(mask.sum()),
            "predicted": avg_pred,
            "actual": avg_actual,
            "diff": avg_actual - avg_pred,
        })

    return {
        "n": n,
        "logloss": float(logloss),
        "brier_1": float(brier_1),
        "brier_btts": float(btts_brier),
        "brier_over25": float(over25_brier),
        "accuracy_1x2": float(accuracy),
        "calibration": calib,
    }


def print_metrics(m: dict):
    print()
    print("  МЕТРИКИ")
    print(f"    LogLoss:        {m['logloss']:.4f}   (хорошо <1.00)")
    print(f"    Brier (П1):     {m['brier_1']:.4f}   (хорошо <0.65)")
    print(f"    Brier (BTTS):   {m['brier_btts']:.4f}")
    print(f"    Brier (ТБ 2.5): {m['brier_over25']:.4f}")
    print(f"    Accuracy 1X2:   {m['accuracy_1x2']*100:.2f}%")
    print()
    print("  КАЛИБРОВКА (П1)")
    print(f"    {'Группа':>10} {'N':>6} {'Модель':>10} {'Факт':>10} {'Δ':>8}")
    for row in m["calibration"]:
        print(f"    {row['group']:>10} {row['n']:>6} "
              f"{row['predicted']*100:>9.2f}% {row['actual']*100:>9.2f}% "
              f"{row['diff']*100:>+7.2f}%")
    print()


def optimize_rho(df: pd.DataFrame, cfg: dict,
                 ratings: Optional[dict] = None,
                 rho_values: Optional[list[float]] = None) -> tuple[float, float]:
    """Подбирает оптимальный ρ по logloss на всей истории."""
    if rho_values is None:
        rho_values = [-0.20, -0.15, -0.12, -0.10, -0.08, -0.05, -0.02, 0.0]

    mcfg = cfg["model"]
    ecfg = cfg["elo"]
    best_rho = cfg["model"]["rho"]
    best_ll = float("inf")

    print(f"  Подбор ρ по {len(df)} матчам...")
    for rho in rho_values:
        cfg_copy = {**cfg}
        cfg_copy["model"] = {**mcfg, "rho": rho}

        weights = compute_weights(
            df, mcfg["half_life_days"], ratings,
            cfg["data"]["top_rating"], cfg["data"]["weak_rating"]
        )
        league = league_averages(df, weights)
        goals_stats = build_market_stats(
            df, weights, "home_goals", "away_goals",
            league["home_goals"], league["away_goals"], mcfg["bayes_k"]
        )

        logloss = 0.0
        n = 0
        for _, r in df.iterrows():
            home, away = r["home"], r["away"]
            if home not in goals_stats.attack_home or away not in goals_stats.attack_home:
                continue

            lam_h = goals_stats.attack_home[home] * goals_stats.defense_away[away] * league["home_goals"]
            lam_a = goals_stats.attack_away[away] * goals_stats.defense_home[home] * league["away_goals"]

            mtx = build_matrix(lam_h, lam_a, mcfg["max_goals"], rho, True)
            m = market_from_matrix(mtx)

            if r["home_goals"] > r["away_goals"]:
                p = m["1"]
            elif r["home_goals"] == r["away_goals"]:
                p = m["X"]
            else:
                p = m["2"]

            logloss += -math.log(max(p, 1e-9))
            n += 1

        ll = logloss / max(n, 1)
        print(f"    ρ = {rho:+.3f}  →  LogLoss = {ll:.4f}")
        if ll < best_ll:
            best_ll = ll
            best_rho = rho

    print(f"  ✓ Оптимальный ρ = {best_rho:+.3f} (LogLoss = {best_ll:.4f})")
    return best_rho, best_ll