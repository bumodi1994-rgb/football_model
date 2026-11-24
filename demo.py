"""Генерация демо-данных."""

from __future__ import annotations

import random
from datetime import datetime

import numpy as np
import pandas as pd


def generate_demo(n: int = 400, n_teams: int = 16,
                  path: str = "data/history.csv",
                  seed: int = 42) -> str:
    """Создаёт синтетическую историю матчей."""
    random.seed(seed)
    np.random.seed(seed)

    teams = [
        "Арсенал", "Челси", "Ливерпуль", "Ман Сити", "Тоттенхэм",
        "МЮ", "Ньюкасл", "Астон Вилла", "Брайтон", "Вест Хэм",
        "Эвертон", "Фулхэм", "Вулверхэмптон", "Кристал Пэлас",
        "Брентфорд", "Борнмут",
    ][:n_teams]

    strength = {t: random.uniform(0.9, 1.2) for t in teams}
    home_boost = 0.25

    rows = []
    today = datetime.today()

    for i in range(n):
        home, away = random.sample(teams, 2)
        date = today - pd.Timedelta(days=(n - i))

        lam_h = 1.4 * strength[home] * (1 + home_boost) / strength[away]
        lam_a = 1.1 * strength[away] / (strength[home] * (1 + home_boost * 0.5))

        hg = np.random.poisson(max(lam_h, 0.1))
        ag = np.random.poisson(max(lam_a, 0.1))
        hg1 = np.random.binomial(hg, 0.45)
        ag1 = np.random.binomial(ag, 0.45)

        hy = np.random.poisson(2.0 + 0.3 * (hg + ag))
        ay = np.random.poisson(2.2 + 0.3 * (hg + ag))
        hc = np.random.poisson(5.5)
        ac = np.random.poisson(4.5)
        ho = np.random.poisson(1.8)
        ao = np.random.poisson(2.0)
        hf = np.random.poisson(11)
        af = np.random.poisson(13)

        rows.append({
            "date": date.strftime("%d.%m.%Y"),
            "home": home, "away": away,
            "home_goals": hg, "away_goals": ag,
            "home_goals_1h": hg1, "away_goals_1h": ag1,
            "home_yellow": hy, "away_yellow": ay,
            "home_corners": hc, "away_corners": ac,
            "home_offsides": ho, "away_offsides": ao,
            "home_fouls": hf, "away_fouls": af,
        })

    df = pd.DataFrame(rows)
    import os
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")

    # Рейтинги
    ratings_df = pd.DataFrame({
        "team": teams,
        "rating": [1 if strength[t] > 1.3 else
                   2 if strength[t] > 1.1 else
                   3 if strength[t] > 0.95 else
                   4 if strength[t] > 0.85 else 5
                   for t in teams]
    })
    ratings_df.to_csv("data/ratings.csv", index=False, encoding="utf-8-sig")

    print(f"  ✓ Создано {n} матчей, {len(teams)} команд → {path}")
    return path