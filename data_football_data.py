"""
Загрузчик данных с football-data.co.uk в data/history.csv и data/odds.csv.

Даёт: результаты + статистику (жёлтые, углы, фолы) + кэфы Bet365
для топ-чемпионатов Европы. Дополняет ruscore там, где тот не покрывает.

Использование:
    python data_football_data.py fetch                    # 3 последних сезона, топ-7 лиг
    python data_football_data.py fetch --season 2020      # один сезон
    python data_football_data.py fetch --leagues E0 SP1
"""
from __future__ import annotations

import argparse
import csv
import io
import logging
import time
from datetime import datetime
from pathlib import Path

import requests

from data_ruscore import (
    _existing_keys, _read_fieldnames, _build_file_to_our_mapping,
    _detect_existing_date_format, _format_date, normalize_team,
)

log = logging.getLogger("football_data")

BASE_URL = "https://www.football-data.co.uk/mmz4281/{season}/{div}.csv"

LEAGUES = {
    "E0": "АПЛ", "E1": "Чемпионшип",
    "SP1": "Ла Лига", "SP2": "Сегунда",
    "I1": "Серия А", "I2": "Серия B",
    "D1": "Бундеслига", "D2": "Бундеслига 2",
    "F1": "Лига 1", "F2": "Лига 2",
    "N1": "Эредивизи", "P1": "Примейра",
    "T1": "Турция", "G1": "Греция", "B1": "Бельгия",
}

# Английское имя (football-data) → русское (наш history.csv)
EN_TO_RU = {
    # АПЛ
    "Arsenal": "Арсенал", "Aston Villa": "Астон Вилла",
    "Bournemouth": "Борнмут", "Brentford": "Брентфорд",
    "Brighton": "Брайтон", "Chelsea": "Челси",
    "Crystal Palace": "Кристал Пэлас", "Everton": "Эвертон",
    "Fulham": "Фулхэм", "Ipswich": "Ипсвич", "Leicester": "Лестер",
    "Liverpool": "Ливерпуль", "Man City": "Манчестер Сити",
    "Man United": "Манчестер Юнайтед", "Newcastle": "Ньюкасл Юнайтед",
    "Nott'm Forest": "Ноттингем Форест", "Southampton": "Саутгемптон",
    "Tottenham": "Тоттенхэм Хотспур", "West Ham": "Вест Хэм Юнайтед",
    "Wolves": "Вулверхэмптон Уондерерс",
    # Испания
    "Ath Bilbao": "Атлетик Бильбао", "Ath Madrid": "Атлетико Мадрид",
    "Barcelona": "Барселона", "Betis": "Реал Бетис", "Celta": "Сельта",
    "Espanol": "Эспаньол", "Getafe": "Хетафе", "Girona": "Жирона",
    "Las Palmas": "Лас-Пальмас", "Leganes": "Леганес",
    "Mallorca": "Мальорка", "Osasuna": "Осасуна",
    "Rayo Vallecano": "Райо Вальекано", "Real Madrid": "Реал Мадрид",
    "Sevilla": "Севилья", "Sociedad": "Реал Сосьедад",
    "Valencia": "Валенсия", "Valladolid": "Вальядолид",
    "Villarreal": "Вильярреал",
    # Италия
    "Atalanta": "Аталанта", "Bologna": "Болонья", "Cagliari": "Кальяри",
    "Como": "Комо", "Empoli": "Эмполи", "Fiorentina": "Фиорентина",
    "Genoa": "Дженоа", "Inter": "Интер Милан", "Juventus": "Ювентус",
    "Lazio": "Лацио", "Lecce": "Лечче", "Milan": "Милан",
    "Monza": "Монца", "Napoli": "Наполи", "Parma": "Парма",
    "Roma": "Рома", "Torino": "Торино", "Udinese": "Удинезе",
    "Venezia": "Венеция", "Verona": "Верона",
    # Германия
    "Augsburg": "Аугсбург", "Bayern Munich": "Бавария Мюнхен",
    "Bochum": "Бохум", "Dortmund": "Боруссия Дортмунд",
    "Ein Frankfurt": "Айнтрахт Франкфурт", "FC Koln": "Кёльн",
    "Freiburg": "Фрайбург", "Heidenheim": "Хайденхайм",
    "Hertha": "Герта", "Hoffenheim": "Хоффенхайм",
    "Holstein Kiel": "Хольштайн Киль", "Leverkusen": "Байер Леверкузен",
    "M'gladbach": "Боруссия Мёнхенгладбах", "Mainz": "Майнц",
    "RB Leipzig": "РБ Лейпциг", "St Pauli": "Санкт-Паули",
    "Stuttgart": "Штутгарт", "Union Berlin": "Унион Берлин",
    "Werder Bremen": "Вердер Бремен", "Wolfsburg": "Вольфсбург",
    # Франция
    "Angers": "Анже", "Auxerre": "Осер", "Brest": "Брест",
    "Clermont": "Клермон", "Lens": "Ланс", "Lille": "Лилль",
    "Lorient": "Лорьян", "Lyon": "Лион", "Marseille": "Марсель",
    "Metz": "Мец", "Monaco": "Монако", "Montpellier": "Монпелье",
    "Nantes": "Нант", "Nice": "Ницца", "Paris SG": "ПСЖ",
    "Reims": "Реймс", "Rennes": "Ренн", "Strasbourg": "Страсбур",
    "Toulouse": "Тулуза", "Le Havre": "Гавр", "St Etienne": "Сент-Этьен",
    "Toulouse": "Тулуза", "Le Havre": "Гавр", "St Etienne": "Сент-Этьен",
    # Португалия
    "AVS": "АВС", "Arouca": "Ароука", "Boavista": "Боавишта",
    "Casa Pia": "Каза Пия", "Chaves": "Шавеш", "Estoril": "Эшторил",
    "Estrela": "Эстрела", "Famalicao": "Фамаликан", "Farense": "Фаренсе",
    "Gil Vicente": "Жил Висенте", "Moreirense": "Морейренсе",
    "Nacional": "Насьонал", "Portimonense": "Портимоненсе",
    "Porto": "Порту", "Rio Ave": "Риу Аве", "Santa Clara": "Санта-Клара",
    "Benfica": "Бенфика", "Guimaraes": "Витория Гимарайнш",
    # Нидерланды
    "AZ Alkmaar": "АЗ Алкмар", "Ajax": "Аякс",
    "Almere City": "Алмере Сити", "Excelsior": "Эксельсиор",
    "Feyenoord": "Фейеноорд", "For Sittard": "Фортуна Ситтард",
    "Go Ahead Eagles": "Гоу Эхед Иглз", "Groningen": "Гронинген",
    "Heerenveen": "Херенвен", "Heracles": "Хераклес",
    "NAC Breda": "НАК Бреда", "Nijmegen": "НЕК Неймеген",
    "PSV Eindhoven": "ПСВ Эйндховен",
    # Англия / Испания / Италия / Германия
    "Burnley": "Бернли", "Luton": "Лутон", "Watford": "Уотфорд",
    "Norwich": "Норвич", "Leeds": "Лидс",
    "Sheffield United": "Шеффилд Юнайтед",
    "Alaves": "Алавес", "Almeria": "Альмерия", "Cadiz": "Кадис",
    "Granada": "Гранада", "Elche": "Эльче", "Levante": "Леванте",
    "Vallecano": "Райо Вальекано",
    "Darmstadt": "Дармштадт", "Frosinone": "Фрозиноне",
    "Salernitana": "Салернитана", "Sassuolo": "Сассуоло",
    "Sampdoria": "Сампдория", "Spezia": "Специя",
    "Bielefeld": "Арминия Билефельд",
    "Greuther Furth": "Гройтер Фюрт",
    "Bordeaux": "Бордо", "Troyes": "Труа",
    # Португалия (продолжение)
    "Sp Braga": "Брага", "Sp Lisbon": "Спортинг Лиссабон",
    "Vizela": "Визела",
    # Нидерланды (продолжение)
    "Sparta Rotterdam": "Спарта Роттердам", "Twente": "Твенте",
    "Utrecht": "Утрехт", "Vitesse": "Витессе",
    "Volendam": "Волендам", "Waalwijk": "Валвейк",
    "Willem II": "Виллем II", "Zwolle": "Зволле",
    # Португалия (доп)
    "Belenenses": "Белененсеш", "Maritimo": "Маритиму",
    "Pacos Ferreira": "Пасуш де Феррейра", "Tondela": "Тондела",
    # Нидерланды (доп)
    "Cambuur": "Камбюр",
    "Cambuur": "Камбюр",
    # Серия А / Эредивизи — недостающие
    "Cremonese": "Кремонезе",
    "FC Emmen": "Эммен",
}
FD_TO_OURS = {
    "FTHG": "home_goals", "FTAG": "away_goals",
    "HTHG": "home_goals_1h", "HTAG": "away_goals_1h",
    "HY": "home_yellow", "AY": "away_yellow",
    "HC": "home_corners", "AC": "away_corners",
    "HF": "home_fouls", "AF": "away_fouls",
}

ODDS_HEADER = ["date", "home", "away", "odd_1", "odd_x", "odd_2"]
FD_ODDS = {"B365H": "odd_1", "B365D": "odd_x", "B365A": "odd_2"}


def season_code(y: int) -> str:
    return f"{y % 100:02d}{(y + 1) % 100:02d}"


def ru_name(en: str) -> str:
    return EN_TO_RU.get(en, en)


def download(season: str, div: str) -> str | None:
    """Скачивает CSV с повторными попытками и заголовками браузера."""
    url = BASE_URL.format(season=season, div=div)
    
    # Заголовки, чтобы сайт не блокировал запрос
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/csv,application/csv,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    
    # Увеличиваем таймаут и делаем до 3 попыток
    for attempt in range(1, 4):
        try:
            # Используем сессию для сохранения заголовков
            with requests.Session() as s:
                s.headers.update(headers)
                r = s.get(url, timeout=60)  # Таймаут 60 секунд
                
            if r.status_code == 200 and len(r.content) > 100:
                log.info("Успешно скачан: %s", url)
                return r.content.decode("latin-1", errors="replace")
            
            log.warning("Попытка %s: HTTP %s для %s", attempt, r.status_code, url)
            time.sleep(2)  # Пауза перед повтором
            
        except Exception as e:
            log.warning("Попытка %s: ошибка %s для %s", attempt, e, url)
            time.sleep(3)  # Пауза перед повтором
            
    log.error("Не удалось скачать %s после 3 попыток", url)
    return None

def parse(text: str, league: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for r in reader:
        d_str = (r.get("Date") or "").strip()
        home_en = (r.get("HomeTeam") or "").strip()
        away_en = (r.get("AwayTeam") or "").strip()
        if not (d_str and home_en and away_en):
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
        home = normalize_team(ru_name(home_en))
        away = normalize_team(ru_name(away_en))
        row = {"date_iso": d.isoformat(), "home": home, "away": away, "league": league}
        for src, dst in FD_TO_OURS.items():
            row[dst] = (r.get(src) or "").strip()
        for src, dst in FD_ODDS.items():
            row[dst] = (r.get(src) or "").strip()
        rows.append(row)
    return rows


def append_history(path: Path, rows: list[dict]) -> int:
    fieldnames = _read_fieldnames(path)
    if not fieldnames:
        raise RuntimeError("history.csv не найден/пуст")
    mapping = _build_file_to_our_mapping(fieldnames)
    date_fmt = _detect_existing_date_format(path, fieldnames)
    existing = _existing_keys(path, fieldnames)
    added = 0
    with path.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        for row in rows:
            key = (row["date_iso"], row["home"], row["away"])
            if key in existing:
                continue
            fr = {}
            for col, our_key in mapping.items():
                if our_key == "date":
                    fr[col] = _format_date(row["date_iso"], date_fmt)
                elif our_key == "home_team":
                    fr[col] = row["home"]
                elif our_key == "away_team":
                    fr[col] = row["away"]
                else:
                    fr[col] = row.get(our_key, "")
            for col in fieldnames:
                fr.setdefault(col, "")
            w.writerow(fr)
            existing.add(key)
            added += 1
    return added


def append_odds(path: Path, rows: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: set[tuple] = set()
    need_header = not path.exists() or path.stat().st_size == 0
    if not need_header:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            r = csv.reader(f)
            hdr = next(r, None)
            if hdr == ODDS_HEADER:
                for row in r:
                    if len(row) >= 3:
                        existing.add((row[0], row[1], row[2]))
    added = 0
    with path.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        if need_header:
            w.writerow(ODDS_HEADER)
        for row in rows:
            o1, ox, o2 = row.get("odd_1"), row.get("odd_x"), row.get("odd_2")
            if not (o1 and ox and o2):
                continue
            d_str = datetime.strptime(row["date_iso"], "%Y-%m-%d").strftime("%d.%m.%Y")
            key = (d_str, row["home"], row["away"])
            if key in existing:
                continue
            w.writerow([d_str, row["home"], row["away"], o1, ox, o2])
            existing.add(key)
            added += 1
    return added


def fetch(seasons: list[int], leagues: list[str],
          history: Path, odds: Path) -> None:
    th = to = 0
    for s in seasons:
        sc = season_code(s)
        for div in leagues:
            text = download(sc, div)
            if not text:
                continue
            rows = parse(text, LEAGUES.get(div, div))
            if not rows:
                continue
            h = append_history(history, rows)
            o = append_odds(odds, rows)
            th += h
            to += o
            print(f"{s}-{s+1}  {div:4}  {LEAGUES.get(div,div):18} "
                  f"скачано {len(rows):4d}, история +{h:3d}, кэфы +{o:3d}")
            time.sleep(0.5)
    print(f"\nИтого: в историю +{th}, в кэфы +{to}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["fetch"])
    p.add_argument("--season", type=int, default=None,
                   help="Год старта сезона (2025 → 2025-26). Без флага — 3 последних.")
    p.add_argument("--leagues", nargs="*", default=None,
                   help="Коды лиг (E0 SP1 I1 D1 F1). По умолчанию — топ-7.")
    p.add_argument("--history", default="data/history.csv")
    p.add_argument("--odds", default="data/odds.csv")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    leagues = a.leagues or ["E0", "SP1", "I1", "D1", "F1", "N1", "P1"]
    if a.season is not None:
        seasons = [a.season]
    else:
        y = datetime.now().year
        seasons = [y - 3, y - 2, y - 1]
    fetch(seasons, leagues, Path(a.history), Path(a.odds))


if __name__ == "__main__":
    main()