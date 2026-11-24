"""
Автозагрузка коэффициентов с the-odds-api.com.

Использование:
    python data_odds_auto.py fetch
    python data_odds_auto.py fetch --sport soccer_epl
"""
from __future__ import annotations

import argparse
import csv
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

log = logging.getLogger("odds_auto")

try:
    from data_football_data import EN_TO_RU as _FD_ALIASES
except ImportError:
    _FD_ALIASES = {}

# Импорт словаря переводов из data_football_data (там более полный набор)
try:
    from data_football_data import EN_TO_RU as _FD_ALIASES
except ImportError:
    _FD_ALIASES = {}
API_KEY = "e25e30835ec1f6b2808b127db982360e"
BASE_URL = "https://api.the-odds-api.com/v4"

SPORTS = {
    "soccer_epl":                "АПЛ",
    "soccer_spain_la_liga":      "Ла Лига",
    "soccer_italy_serie_a":      "Серия А",
    "soccer_germany_bundesliga": "Бундеслига",
    "soccer_france_ligue_one":   "Лига 1",
}

EN_TO_RU = {
    # АПЛ
    "Arsenal": "Арсенал", "Aston Villa": "Астон Вилла",
    "Bournemouth": "Борнмут", "Brentford": "Брентфорд",
    "Brighton and Hove Albion": "Брайтон", "Chelsea": "Челси",
    "Crystal Palace": "Кристал Пэлас", "Everton": "Эвертон",
    "Fulham": "Фулхэм", "Ipswich Town": "Ипсвич",
    "Leicester City": "Лестер", "Liverpool": "Ливерпуль",
    "Manchester City": "Манчестер Сити",
    "Manchester United": "Манчестер Юнайтед",
    "Newcastle United": "Ньюкасл Юнайтед",
    "Nottingham Forest": "Ноттингем Форест",
    "Southampton": "Саутгемптон",
    "Tottenham Hotspur": "Тоттенхэм Хотспур",
    "West Ham United": "Вест Хэм Юнайтед",
    "Wolverhampton Wanderers": "Вулверхэмптон Уондерерс",
    # Испания
    "Athletic Bilbao": "Атлетик Бильбао",
    "Atletico Madrid": "Атлетико Мадрид",
    "Barcelona": "Барселона", "Real Betis": "Реал Бетис",
    "Celta Vigo": "Сельта", "Espanyol": "Эспаньол",
    "Getafe": "Хетафе", "Girona": "Жирона",
    "Las Palmas": "Лас-Пальмас", "Leganes": "Леганес",
    "Mallorca": "Мальорка", "Osasuna": "Осасуна",
    "Rayo Vallecano": "Райо Вальекано",
    "Real Madrid": "Реал Мадрид", "Sevilla": "Севилья",
    "Real Sociedad": "Реал Сосьедад", "Valencia": "Валенсия",
    "Valladolid": "Вальядолид", "Villarreal": "Вильярреал",
    # Италия
    "Atalanta": "Аталанта", "Bologna": "Болонья",
    "Cagliari": "Кальяри", "Como": "Комо", "Empoli": "Эмполи",
    "Fiorentina": "Фиорентина", "Genoa": "Дженоа",
    "Inter Milan": "Интер Милан", "Juventus": "Ювентус",
    "Lazio": "Лацио", "Lecce": "Лечче", "AC Milan": "Милан",
    "Monza": "Монца", "Napoli": "Наполи", "Parma": "Парма",
    "Roma": "Рома", "Torino": "Торино", "Udinese": "Удинезе",
    "Venezia": "Венеция", "Verona": "Верона",
    # Германия
    "Augsburg": "Аугсбург", "Bayern Munich": "Бавария Мюнхен",
    "Bochum": "Бохум", "Borussia Dortmund": "Боруссия Дортмунд",
    "Eintracht Frankfurt": "Айнтрахт Франкфурт",
    "FC Cologne": "Кёльн", "Freiburg": "Фрайбург",
    "Heidenheim": "Хайденхайм", "Hoffenheim": "Хоффенхайм",
    "Holstein Kiel": "Хольштайн Киль",
    "Bayer Leverkusen": "Байер Леверкузен",
    "Borussia Monchengladbach": "Боруссия Мёнхенгладбах",
    "Mainz": "Майнц", "RB Leipzig": "РБ Лейпциг",
    "St Pauli": "Санкт-Паули", "Stuttgart": "Штутгарт",
    "Union Berlin": "Унион Берлин",
    "Werder Bremen": "Вердер Бремен", "Wolfsburg": "Вольфсбург",
    # Франция
    "Angers": "Анже", "Auxerre": "Осер", "Brest": "Брест",
    "Le Havre": "Гавр", "Lens": "Ланс", "Lille": "Лилль",
    "Lorient": "Лорьян", "Lyon": "Лион", "Marseille": "Марсель",
    "Metz": "Мец", "Monaco": "Монако", "Montpellier": "Монпелье",
    "Nantes": "Нант", "Nice": "Ницца",
    "Paris Saint Germain": "ПСЖ", "Reims": "Реймс",
    "Rennes": "Ренн", "Strasbourg": "Страсбур",
    "Toulouse": "Тулуза", "Saint Etienne": "Сент-Этьен",
    "Toulouse": "Тулуза", "Saint Etienne": "Сент-Этьен",
    # the-odds-api добавляет эти клубы в 2026 — нормализуем
    "Leeds United": "Лидс", "Sunderland": "Сандерленд",
    "Hull City": "Халл", "Coventry City": "Ковентри",
    "Alavés": "Алавес", "Atlético Madrid": "Атлетико Мадрид",
    "Elche CF": "Эльче", "Elche": "Эльче",
    "Deportivo La Coruña": "Депортиво Ла-Корунья",
    "Real Racing Club de Santander": "Расинг Сантандер",
    "CA Osasuna": "Осасуна",
    "Le Mans FC": "Ле-Ман",
    "Paris FC": "Париж",
    "RC Lens": "Ланс",
    "AS Monaco": "Монако",
    "Troyes": "Труа",
    "FSV Mainz 05": "Майнц",
    "TSG Hoffenheim": "Хоффенхайм",
    "Hamburger SV": "Гамбург",
    "SC Paderborn": "Падерборн",
    "VfB Stuttgart": "Штутгарт",
    "1. FC Köln": "Кёльн", "FC Cologne": "Кёльн",
    "SC Freiburg": "Фрайбург", "FC Schalke 04": "Шальке 04",
    "Elversberg": "Эльверсберг",
    "Atalanta BC": "Аталанта",
    "Frosinone": "Фрозиноне",
    "AS Roma": "Рома",
    "Málaga": "Малага",
}

ODDS_PATH = Path("data/odds.csv")
HEADER = ["date", "home", "away", "odd_1", "odd_x", "odd_2"]


def ru_name(en: str) -> str:
    return EN_TO_RU.get(en, _FD_ALIASES.get(en, en))

    # Сначала наш локальный словарь, потом из football-data
    return EN_TO_RU.get(en, _FD_ALIASES.get(en, en))


def load_existing() -> set:
    if not ODDS_PATH.exists():
        return set()
    with ODDS_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        hdr = next(r, None)
        if hdr != HEADER:
            return set()
        return {(row[0], row[1], row[2]) for row in r if len(row) >= 3}


def append_rows(rows: list) -> int:
    ODDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = load_existing()
    need_header = not ODDS_PATH.exists() or ODDS_PATH.stat().st_size == 0
    added = 0
    with ODDS_PATH.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if need_header:
            w.writerow(HEADER)
        for row in rows:
            key = (row[0], row[1], row[2])
            if key in existing:
                continue
            w.writerow(row)
            existing.add(key)
            added += 1
    return added


def fetch_league(sport: str) -> list:
    url = f"{BASE_URL}/sports/{sport}/odds"
    params = {
        "apiKey": API_KEY,
        "regions": "eu",
        "markets": "h2h",
        "oddsFormat": "decimal",
    }
    try:
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 200:
            log.warning("HTTP %s: %s", r.status_code, r.text[:200])
            return []
        events = r.json()
    except Exception as e:
        log.warning("%s: %s", sport, e)
        return []

    remaining = r.headers.get("x-requests-remaining", "?")
    log.info("%s: %d матчей (осталось запросов: %s)", sport, len(events), remaining)

    rows = []
    for ev in events:
        home_en = ev.get("home_team") or ""
        away_en = ev.get("away_team") or ""
        home = ru_name(home_en)
        away = ru_name(away_en)
        if not home or not away:
            continue
        o1_list, ox_list, o2_list = [], [], []
        for bm in ev.get("bookmakers") or []:
            for mk in bm.get("markets") or []:
                if mk.get("key") != "h2h":
                    continue
                for oc in mk.get("outcomes") or []:
                    name = oc.get("name")
                    price = oc.get("price")
                    if not price:
                        continue
                    if name == home_en:
                        o1_list.append(price)
                    elif name == away_en:
                        o2_list.append(price)
                    elif name == "Draw":
                        ox_list.append(price)
        if not (o1_list and ox_list and o2_list):
            continue

        def median(lst):
            s = sorted(lst)
            n = len(s)
            return s[n // 2] if n % 2 else (s[n//2 - 1] + s[n//2]) / 2

        o1 = round(median(o1_list), 2)
        ox = round(median(ox_list), 2)
        o2 = round(median(o2_list), 2)

        commence = ev.get("commence_time") or ""
        try:
            dt = datetime.fromisoformat(commence.replace("Z", "+00:00"))
            d_str = dt.strftime("%d.%m.%Y")
        except Exception:
            continue

        rows.append([d_str, home, away, f"{o1:.2f}", f"{ox:.2f}", f"{o2:.2f}"])
    return rows


def fetch(sports: list):
    total = 0
    for s in sports:
        rows = fetch_league(s)
        if not rows:
            continue
        added = append_rows(rows)
        total += added
        print(f"{s:30} -> получено {len(rows):3d}, добавлено {added:3d}")
        time.sleep(1.0)
    print(f"\nИтого добавлено в odds.csv: {total}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch"])
    p.add_argument("--sport", default=None)
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    sports = [a.sport] if a.sport else list(SPORTS.keys())
    fetch(sports)


if __name__ == "__main__":
    main()