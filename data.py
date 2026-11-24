"""Загрузка и подготовка данных."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import pandas as pd


REQUIRED_COLUMNS = {
    "date", "home", "away", "home_goals", "away_goals",
    "home_goals_1h", "away_goals_1h",
    "home_yellow", "away_yellow",
    "home_corners", "away_corners",
    "home_offsides", "away_offsides",
    "home_fouls", "away_fouls",
}


@dataclass
class MatchData:
    df: pd.DataFrame
    ratings: dict[str, int]


def load_history(path: str) -> pd.DataFrame:
    """Загружает историю матчей из CSV или Excel."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Файл не найден: {path}")

    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(path)
    elif ext == ".csv":
        df = pd.read_csv(path)
    else:
        raise ValueError(f"Неподдерживаемый формат: {ext}")

    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"В файле нет обязательных столбцов:\n  {sorted(missing)}\n"
            f"Обязательны: {sorted(REQUIRED_COLUMNS)}"
        )

    df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce")
    if df["date"].isna().any():
        raise ValueError("Некоторые даты не распознаны. Формат: ДД.ММ.ГГГГ")

    numeric = [c for c in df.columns if c not in ("date", "home", "away")]
    for c in numeric:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)

    df["home"] = df["home"].astype(str).str.strip()
    df["away"] = df["away"].astype(str).str.strip()
    df = df.sort_values("date").reset_index(drop=True)
    return df


def load_ratings(path: str) -> dict[str, int]:
    """Загружает рейтинги команд (1 — топ, 5 — аутсайдер)."""
    if not os.path.exists(path):
        return {}
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    if "team" not in df.columns or "rating" not in df.columns:
        return {}
    return dict(zip(df["team"].astype(str), df["rating"].astype(int)))


def load_odds(path: str) -> pd.DataFrame:
    """Загружает коэффициенты букмекера.

    Формат CSV: date,home,away,odd_1,odd_x,odd_2
    """
    if not os.path.exists(path):
        return pd.DataFrame()
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], dayfirst=True, errors="coerce")
    return df


def load_all(cfg: dict) -> MatchData:
    """Загружает всё, что нужно для работы."""
    df = load_history(cfg["paths"]["history"])
    ratings = load_ratings(cfg["paths"]["ratings"])
    return MatchData(df=df, ratings=ratings)