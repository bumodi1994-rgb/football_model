"""Сохранение состояния модели и лога прогнозов."""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Optional

import pandas as pd


LOG_COLUMNS = [
    "date_added", "match_date", "home", "away",
    "market", "my_prob", "odd", "value", "stake", "result", "profit",
]


def ensure_dir(path: str):
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)


def save_state(path: str, elo: dict[str, float], league: dict[str, float],
               last_date: str):
    ensure_dir(path)
    state = {
        "saved_at": datetime.now().isoformat(),
        "last_match_date": last_date,
        "elo": elo,
        "league": league,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def load_state(path: str) -> Optional[dict]:
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_log(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        return pd.DataFrame(columns=LOG_COLUMNS)
    df = pd.read_csv(path)
    for c in LOG_COLUMNS:
        if c not in df.columns:
            df[c] = None
    return df[LOG_COLUMNS]


def save_log(path: str, df: pd.DataFrame):
    ensure_dir(path)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def add_prediction(path: str, match_date, home, away,
                   market: str, my_prob: float, odd: float,
                   stake: float) -> int:
    """Добавляет прогноз в лог. Возвращает индекс записи."""
    df = load_log(path)
    value = my_prob * odd
    new = {
        "date_added": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "match_date": match_date,
        "home": home,
        "away": away,
        "market": market,
        "my_prob": round(my_prob, 4),
        "odd": round(odd, 3),
        "value": round(value, 3),
        "stake": stake,
        "result": None,
        "profit": None,
    }
    df = pd.concat([df, pd.DataFrame([new])], ignore_index=True)
    save_log(path, df)
    return len(df) - 1


def update_result(path: str, idx: int, won: bool):
    """Отмечает результат прогноза."""
    df = load_log(path)
    if idx < 0 or idx >= len(df):
        raise IndexError(f"Нет записи №{idx}")
    stake = float(df.at[idx, "stake"])
    odd = float(df.at[idx, "odd"])
    df.at[idx, "result"] = 1 if won else 0
    df.at[idx, "profit"] = stake * (odd - 1) if won else -stake
    save_log(path, df)


def compute_roi(path: str) -> dict:
    df = load_log(path)
    resolved = df[df["result"].notna()].copy()
    if resolved.empty:
        return {"n": 0, "roi": 0.0, "profit": 0.0, "staked": 0.0,
                "hit_rate": 0.0, "avg_odd": 0.0}

    resolved["result"] = resolved["result"].astype(int)
    resolved["profit"] = resolved["profit"].astype(float)
    resolved["stake"] = resolved["stake"].astype(float)

    staked = resolved["stake"].sum()
    profit = resolved["profit"].sum()

    return {
        "n": int(len(resolved)),
        "roi": float(profit / staked) if staked > 0 else 0.0,
        "profit": float(profit),
        "staked": float(staked),
        "hit_rate": float(resolved["result"].mean()),
        "avg_odd": float(resolved["odd"].mean()),
    }