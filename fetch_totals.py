"""Скачивает кэфы Over/Under 2.5 из football-data.co.uk в data/odds_totals.csv."""
import csv
import io
import logging
import time
from datetime import datetime
from pathlib import Path

import requests

BASE_URL = "https://www.football-data.co.uk/mmz4281/{season}/{div}.csv"

from data_football_data import EN_TO_RU, LEAGUES, season_code
from data_ruscore import normalize_team

log = logging.getLogger("totals")
TOTALS_PATH = Path("data/odds_totals.csv")
HEADER = ["date", "home", "away", "odd_over25", "odd_under25"]


def download(season, div):
    url = BASE_URL.format(season=season, div=div)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                             "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"}
    for attempt in range(1, 5):
        try:
            r = requests.get(url, timeout=60, headers=headers)
            if r.status_code == 200 and len(r.content) > 100:
                return r.content.decode("latin-1", errors="replace")
        except Exception as e:
            log.warning("attempt %s: %s", attempt, e)
            time.sleep(2)
    return None


def parse_totals(text):
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for r in reader:
        d_str = (r.get("Date") or "").strip()
        home_en = (r.get("HomeTeam") or "").strip()
        away_en = (r.get("AwayTeam") or "").strip()
        over = (r.get("B365>2.5") or "").strip()
        under = (r.get("B365<2.5") or "").strip()
        if not (d_str and home_en and away_en and over and under):
            continue
        d = None
        for fmt in ("%d/%m/%Y", "%d/%m/%y"):
            try:
                d = datetime.strptime(d_str, fmt).date()
                break
            except ValueError:
                pass
        if d is None:
            continue
        home = normalize_team(EN_TO_RU.get(home_en, home_en))
        away = normalize_team(EN_TO_RU.get(away_en, away_en))
        rows.append([d.strftime("%d.%m.%Y"), home, away, over, under])
    return rows


def main():
    seasons = [2021, 2022, 2023, 2024]
    leagues = ["E0", "SP1", "I1", "D1", "F1", "N1", "P1"]

    existing = set()
    file_exists = TOTALS_PATH.exists()
    if file_exists:
        with TOTALS_PATH.open("r", encoding="utf-8-sig") as f:
            r = csv.reader(f)
            next(r, None)
            existing = {(row[0], row[1], row[2]) for row in r if len(row) >= 3}

    added = 0
    with TOTALS_PATH.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if not file_exists:
            w.writerow(HEADER)
        for y in seasons:
            sc = season_code(y)
            for div in leagues:
                text = download(sc, div)
                if not text:
                    print(f"{y}-{y+1} {div}: SKIP")
                    continue
                rows = parse_totals(text)
                for row in rows:
                    key = (row[0], row[1], row[2])
                    if key in existing:
                        continue
                    w.writerow(row)
                    existing.add(key)
                    added += 1
                print(f"{y}-{y+1} {div}: parsed {len(rows)}, running total {added}")
                time.sleep(0.4)
    print(f"\nИтого добавлено: {added} строк в {TOTALS_PATH}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
