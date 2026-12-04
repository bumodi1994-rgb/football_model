"""РЇРґСЂРѕ РјРѕРґРµР»Рё: Elo, РІРµСЃР°, СЃС‚Р°С‚РёСЃС‚РёРєР°, РІРµСЂРѕСЏС‚РЅРѕСЃС‚Рё."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


# =========================================================
# Elo
# =========================================================

def compute_elo(df: pd.DataFrame, k: float, start: float,
                home_bonus: float) -> dict[str, float]:
    """РЎС‡РёС‚Р°РµС‚ Elo-СЂРµР№С‚РёРЅРі РїРѕСЃР»Рµ РєР°Р¶РґРѕРіРѕ РјР°С‚С‡Р°, РІРѕР·РІСЂР°С‰Р°РµС‚ С„РёРЅР°Р»СЊРЅС‹Рµ."""
    elo: dict[str, float] = {}

    def get(t: str) -> float:
        return elo.get(t, start)

    for _, r in df.iterrows():
        home, away = r["home"], r["away"]
        rh = get(home) + home_bonus
        ra = get(away)

        exp_home = 1 / (1 + 10 ** ((ra - rh) / 400))

        if r["home_goals"] > r["away_goals"]:
            actual = 1.0
        elif r["home_goals"] == r["away_goals"]:
            actual = 0.5
        else:
            actual = 0.0

        elo[home] = get(home) + k * (actual - exp_home)
        elo[away] = get(away) + k * ((1 - actual) - (1 - exp_home))

    return elo


def elo_history(df: pd.DataFrame, k: float, start: float,
                home_bonus: float) -> pd.DataFrame:
    """Р’РѕР·РІСЂР°С‰Р°РµС‚ DataFrame СЃ Elo РєРѕРјР°РЅРґ РїРµСЂРµРґ РєР°Р¶РґС‹Рј РјР°С‚С‡РµРј."""
    elo: dict[str, float] = {}
    rows = []

    def get(t: str) -> float:
        return elo.get(t, start)

    for _, r in df.iterrows():
        home, away = r["home"], r["away"]
        elo_h = get(home)
        elo_a = get(away)

        rows.append({
            "date": r["date"],
            "home": home,
            "away": away,
            "elo_home_before": elo_h,
            "elo_away_before": elo_a,
        })

        rh = elo_h + home_bonus
        ra = elo_a
        exp_home = 1 / (1 + 10 ** ((ra - rh) / 400))

        if r["home_goals"] > r["away_goals"]:
            actual = 1.0
        elif r["home_goals"] == r["away_goals"]:
            actual = 0.5
        else:
            actual = 0.0

        elo[home] = elo_h + k * (actual - exp_home)
        elo[away] = elo_a + k * ((1 - actual) - (1 - exp_home))

    return pd.DataFrame(rows)


# =========================================================
# Р’РµСЃР° РјР°С‚С‡РµР№
# =========================================================

def compute_weights(df: pd.DataFrame, half_life: float,
                    ratings: Optional[dict[str, int]] = None,
                    top_rating: int = 2,
                    weak_rating: int = 4) -> pd.Series:
    """Р’РµСЃ = СЃРІРµР¶РµСЃС‚СЊ Г— СЃРёР»Р° СЃРѕРїРµСЂРЅРёРєР°."""
    today = pd.Timestamp.today()
    days = (today - df["date"]).dt.days.clip(lower=0)
    freshness = 0.5 ** (days / half_life)

    if not ratings:
        return freshness

    def factor(team: str) -> float:
        r = ratings.get(team, 3)
        if r <= top_rating:
            return 0.7
        if r >= weak_rating:
            return 1.3
        return 1.0

    home_opp = df["away"].map(factor)
    away_opp = df["home"].map(factor)
    opp = (home_opp + away_opp) / 2

    return freshness * opp


# =========================================================
# РЎСЂРµРґРЅРёРµ РїРѕ Р»РёРіРµ
# =========================================================

def league_averages(df: pd.DataFrame, weights: pd.Series) -> dict[str, float]:
    w = weights.values

    def avg(col: str, nonzero_only: bool = False) -> float:
        vals = df[col].values
        if nonzero_only:
            mask = vals > 0
            if not mask.any():
                return 0.0
            ww = w * mask
        else:
            ww = w
        wsum = max(ww.sum(), 1e-9)
        return float((vals * ww).sum() / wsum)

    return {
        "home_goals":    avg("home_goals"),
        "away_goals":    avg("away_goals"),
        "home_yellow":   avg("home_yellow",   nonzero_only=True),
        "away_yellow":   avg("away_yellow",   nonzero_only=True),
        "home_corners":  avg("home_corners",  nonzero_only=True),
        "away_corners":  avg("away_corners",  nonzero_only=True),
        "home_offsides": avg("home_offsides", nonzero_only=True),
        "away_offsides": avg("away_offsides", nonzero_only=True),
        "home_fouls":    avg("home_fouls",    nonzero_only=True),
        "away_fouls":    avg("away_fouls",    nonzero_only=True),
    }


# =========================================================
# РЎС‚Р°С‚РёСЃС‚РёРєР° РєРѕРјР°РЅРґ
# =========================================================

@dataclass
class MarketStats:
    """РљРѕСЌС„С„РёС†РёРµРЅС‚С‹ Р°С‚Р°РєРё/РѕР±РѕСЂРѕРЅС‹ РґР»СЏ РѕРґРЅРѕРіРѕ СЂС‹РЅРєР°."""
    attack_home: dict[str, float] = field(default_factory=dict)
    attack_away: dict[str, float] = field(default_factory=dict)
    defense_home: dict[str, float] = field(default_factory=dict)
    defense_away: dict[str, float] = field(default_factory=dict)
    n: dict[str, float] = field(default_factory=dict)


def _attack_defense(df: pd.DataFrame, weights: pd.Series,
                    team: str, home_col: str, away_col: str,
                    league_home: float, league_away: float,
                    bayes_k: float) -> tuple[float, float, float, float, float]:
    w = weights.values
    mask_h = (df["home"] == team).values
    mask_a = (df["away"] == team).values

    wh = w[mask_h].sum()
    wa = w[mask_a].sum()
    
def _attack_defense(df: pd.DataFrame, weights: pd.Series,
                    team: str, home_col: str, away_col: str,
                    league_home: float, league_away: float,
                    bayes_k: float) -> tuple[float, float, float, float, float]:
    w = weights.values
    mask_h = (df["home"] == team).values
    mask_a = (df["away"] == team).values

    # Р”Р»СЏ РІС‚РѕСЂРёС‡РЅС‹С… СЂС‹РЅРєРѕРІ (РЅРµ РіРѕР»С‹) РёРіРЅРѕСЂРёСЂСѓРµРј РјР°С‚С‡Рё Р±РµР· РґР°РЅРЅС‹С…
    is_secondary = "goal" not in home_col
    if is_secondary:
        mask_h = mask_h & (df[home_col].values > 0)
        mask_a = mask_a & (df[away_col].values > 0)

    wh = w[mask_h].sum()
    wa = w[mask_a].sum()

    if wh > 1e-6:
        gh = (df.loc[mask_h, home_col].values * w[mask_h]).sum()
        ch = (df.loc[mask_h, away_col].values * w[mask_h]).sum()
        atk_h = gh / wh / max(league_home, 1e-3)
        def_h = ch / wh / max(league_away, 1e-3)
    else:
        atk_h, def_h = 1.0, 1.0

    if wa > 1e-6:
        ga = (df.loc[mask_a, away_col].values * w[mask_a]).sum()
        ca = (df.loc[mask_a, home_col].values * w[mask_a]).sum()
        atk_a = ga / wa / max(league_away, 1e-3)
        def_a = ca / wa / max(league_home, 1e-3)
    else:
        atk_a, def_a = 1.0, 1.0

    n = wh + wa
    k = bayes_k
    coef = n / (n + k)
    atk_h = coef * atk_h + (1 - coef) * 1.0
    atk_a = coef * atk_a + (1 - coef) * 1.0
    def_h = coef * def_h + (1 - coef) * 1.0
    def_a = coef * def_a + (1 - coef) * 1.0

    return atk_h, atk_a, def_h, def_a, n



def build_market_stats(df: pd.DataFrame, weights: pd.Series,
                           home_col: str, away_col: str,
                           league_home: float, league_away: float,
                           bayes_k: float) -> MarketStats:
        """Строит статистику для одного рынка (голы, ЖК, углы, ...)."""
        df = df.loc[:, ~df.columns.duplicated()]
        teams = sorted(list(set([str(x).strip() for x in df["home"]] + [str(x).strip() for x in df["away"]])))
        ms = MarketStats()

        for t in teams:
            ah, aa, dh, da, n = _attack_defense(
                df, weights, t, home_col, away_col,
                league_home, league_away, bayes_k
            )
            ms.attack_home[t] = ah
            ms.attack_away[t] = aa
            ms.defense_home[t] = dh
            ms.defense_away[t] = da
            ms.n[t] = n

        return ms


# =========================================================
# РњРѕРґРµР»СЊ
# =========================================================

class FootballModel:
    """РџРѕР»РЅР°СЏ РјРѕРґРµР»СЊ С„СѓС‚Р±РѕР»СЊРЅС‹С… РІРµСЂРѕСЏС‚РЅРѕСЃС‚РµР№."""

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.df: Optional[pd.DataFrame] = None
        self.weights: Optional[pd.Series] = None
        self.league: dict[str, float] = {}
        self.elo: dict[str, float] = {}

        # СЃС‚Р°С‚РёСЃС‚РёРєР° РїРѕ СЂС‹РЅРєР°Рј
        self.goals_stats: Optional[MarketStats] = None
        self.cards_stats: Optional[MarketStats] = None
        self.corners_stats: Optional[MarketStats] = None
        self.offsides_stats: Optional[MarketStats] = None
        self.fouls_stats: Optional[MarketStats] = None

    def fit(self, df: pd.DataFrame, ratings: Optional[dict[str, int]] = None,
            verbose: bool = True):
        if df.empty:
            raise ValueError("РџСѓСЃС‚Р°СЏ РёСЃС‚РѕСЂРёСЏ РјР°С‚С‡РµР№")

        mcfg = self.cfg["model"]
        ecfg = self.cfg["elo"]
        dcfg = self.cfg["data"]

        self.df = df
        self.weights = compute_weights(
            df, mcfg["half_life_days"], ratings,
            dcfg["top_rating"], dcfg["weak_rating"]
        )
        self.league = league_averages(df, self.weights)
        self.elo = compute_elo(df, ecfg["k"], ecfg["start"], ecfg["home_bonus"])

        k = mcfg["bayes_k"]
        L = self.league

        self.goals_stats = build_market_stats(
            df, self.weights, "home_goals", "away_goals",
            L["home_goals"], L["away_goals"], k
        )
        self.cards_stats = build_market_stats(
            df, self.weights, "home_yellow", "away_yellow",
            L["home_yellow"], L["away_yellow"], k
        )
        self.corners_stats = build_market_stats(
            df, self.weights, "home_corners", "away_corners",
            L["home_corners"], L["away_corners"], k
        )
        self.offsides_stats = build_market_stats(
            df, self.weights, "home_offsides", "away_offsides",
            L["home_offsides"], L["away_offsides"], k
        )
        self.fouls_stats = build_market_stats(
            df, self.weights, "home_fouls", "away_fouls",
            L["home_fouls"], L["away_fouls"], k
        )

        if verbose:
            print(f"  вњ“ РћР±СѓС‡РµРЅРѕ РЅР° {len(df)} РјР°С‚С‡Р°С…")
            print(f"  вњ“ РљРѕРјР°РЅРґ: {len(self.goals_stats.n)}")

    # -------------------- РџСЂРѕРіРЅРѕР· --------------------

    def predict(self, home: str, away: str) -> dict:
        """РџРѕР»РЅС‹Р№ РїСЂРѕРіРЅРѕР· РЅР° РјР°С‚С‡."""
        from markets import build_matrix, market_from_matrix

        if home not in self.goals_stats.attack_home:
            raise ValueError(f"РљРѕРјР°РЅРґР° РЅРµ РЅР°Р№РґРµРЅР°: {home}")
        if away not in self.goals_stats.attack_home:
            raise ValueError(f"РљРѕРјР°РЅРґР° РЅРµ РЅР°Р№РґРµРЅР°: {away}")

        mcfg = self.cfg["model"]
        ecfg = self.cfg["elo"]
        L = self.league

        gs = self.goals_stats
        cs = self.cards_stats
        cns = self.corners_stats
        ofs = self.offsides_stats
        fs = self.fouls_stats

        # Elo multiplier
        eh = self.elo.get(home, ecfg["start"])
        ea = self.elo.get(away, ecfg["start"])
        elo_mult = float(np.clip(1 + (eh - ea) / 1000, 0.85, 1.15))

        # О» РіРѕР»РѕРІ
        lam_h = gs.attack_home[home] * gs.defense_away[away] * L["home_goals"]
        lam_a = gs.attack_away[away] * gs.defense_home[home] * L["away_goals"]
        lam_h *= elo_mult
        lam_a /= elo_mult

        mtx_goals = build_matrix(
            lam_h, lam_a, mcfg["max_goals"], mcfg["rho"],
            use_dixon_coles=True
        )

        # РњР°С‚СЂРёС†С‹ РґСЂСѓРіРёС… СЂС‹РЅРєРѕРІ
        def lam_pair(stats, lh, la):
            l_h = stats.attack_home[home] * stats.defense_away[away] * lh
            l_a = stats.attack_away[away] * stats.defense_home[home] * la
            return l_h, l_a

        lam_cards = lam_pair(cs, L["home_yellow"], L["away_yellow"])
        lam_corners = lam_pair(cns, L["home_corners"], L["away_corners"])
        lam_offsides = lam_pair(ofs, L["home_offsides"], L["away_offsides"])
        lam_fouls = lam_pair(fs, L["home_fouls"], L["away_fouls"])

        big_max = 30
        mtx_cards = build_matrix(*lam_cards, big_max, mcfg["rho"], False)
        mtx_corners = build_matrix(*lam_corners, big_max, mcfg["rho"], False)
        mtx_offsides = build_matrix(*lam_offsides, big_max, mcfg["rho"], False)
        mtx_fouls = build_matrix(*lam_fouls, big_max, mcfg["rho"], False)

        return {
            "home": home,
            "away": away,
            "elo_home": eh,
            "elo_away": ea,
            "lambda_goals": (lam_h, lam_a),
            "lambda_cards": lam_cards,
            "lambda_corners": lam_corners,
            "lambda_offsides": lam_offsides,
            "lambda_fouls": lam_fouls,
            "mtx_goals": mtx_goals,
            "mtx_cards": mtx_cards,
            "mtx_corners": mtx_corners,
            "mtx_offsides": mtx_offsides,
            "mtx_fouls": mtx_fouls,
        }
