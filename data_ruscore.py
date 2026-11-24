"""
Загрузчик матчей с ruscore.ru в data/history.csv. Без Selenium.

Использование:
    python data_ruscore.py sports
    python data_ruscore.py today
    python data_ruscore.py update                        # с последней даты в CSV до сегодня
    python data_ruscore.py backfill 2026-09-01 2026-09-29
"""
from __future__ import annotations

import argparse
import csv
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, Iterator

import requests

log = logging.getLogger("ruscore")

API_BASE = "https://api-statistics.ruscore.ru/v1"
APP_ID = "ruscore"
API_KEY = "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6"

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/150.0.0.0 YaBrowser/26.8.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Origin": "https://ruscore.ru",
    "Referer": "https://ruscore.ru/",
}


# ---------------------------------------------------------------------------
# Клиент API
# ---------------------------------------------------------------------------
class RuscoreClient:
    def __init__(self, api_key: str = API_KEY, timeout: int = 20, retries: int = 3):
        self.api_key = api_key
        self.timeout = timeout
        self.retries = retries
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)

    def _get(self, path: str, **params) -> dict:
        p = {
            "app_id": APP_ID,
            "api_key": self.api_key,
            "lang": "ru",
            "tz": "Europe/Moscow",
        }
        p.update(params)
        url = API_BASE + path
        last_err: object = None
        for attempt in range(1, self.retries + 1):
            try:
                r = self.session.get(url, params=p, timeout=self.timeout)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 500, 502, 503, 504):
                    last_err = f"HTTP {r.status_code}"
                    time.sleep(1.5 * attempt)
                    continue
                r.raise_for_status()
            except Exception as e:  # noqa: BLE001
                last_err = e
                time.sleep(1.5 * attempt)
        raise RuntimeError(f"GET {url} failed after {self.retries} tries: {last_err}")

    def sports(self) -> list[dict]:
        return self._get("/sports").get("data", [])

    def events_by_date(self, d: date) -> list[dict]:
        return self._get("/events", date=d.isoformat()).get("data", [])


# ---------------------------------------------------------------------------
# Модель
# ---------------------------------------------------------------------------
@dataclass
class Match:
    event_id: int
    date_iso: str       # YYYY-MM-DD (внутренний формат)
    time: str
    league: str
    category: str
    sport: str
    home: str
    away: str
    home_goals: int | None
    away_goals: int | None
    status: str

    def to_row(self) -> dict:
        return {
            "date": self.date_iso,           # конкретный формат выберет append_matches
            "home_team": self.home,
            "away_team": self.away,
            "home_goals": "" if self.home_goals is None else self.home_goals,
            "away_goals": "" if self.away_goals is None else self.away_goals,
            "league": self.league,
            "category": self.category,
            "match_id": self.event_id,
            "sport": self.sport,
        }


def _overall_score(score_list: list | None) -> tuple[int | None, int | None]:
    for s in score_list or []:
        if s.get("type") == "overall":
            try:
                return int(s["home"]), int(s["away"])
            except (KeyError, TypeError, ValueError):
                return None, None
    return None, None


def iter_matches(
    tournaments: Iterable[dict],
    only_finished: bool = True,
    only_football: bool = True,
) -> Iterator[Match]:
    for t in tournaments:
        sport = (t.get("sport") or {}).get("label")
        if only_football and sport != "football":
            continue
        league = t.get("name") or ""
        category = t.get("category") or ""
        for ev in t.get("events") or []:
            status_label = (ev.get("status") or {}).get("label", "")
            if only_finished and status_label != "ended":
                continue
            hg, ag = _overall_score(ev.get("score"))
            if only_finished and (hg is None or ag is None):
                continue
            dt_iso = ev.get("time") or ""
            yield Match(
                event_id=int(ev["id"]),
                date_iso=dt_iso[:10],
                time=dt_iso,
                league=league,
                category=category,
                sport=sport or "",
                home=normalize_team((ev.get("home") or {}).get("name") or ""),
                away=normalize_team((ev.get("away") or {}).get("name") or ""),
                home_goals=hg,
                away_goals=ag,
                status=status_label,
            )


# ---------------------------------------------------------------------------
# Работа с датами
# ---------------------------------------------------------------------------
DATE_FORMATS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d")


def _parse_date_any(s: str) -> str:
    """Возвращает ISO-дату или пустую строку."""
    s = (s or "").strip()
    if not s:
        return ""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _detect_date_format(sample: str) -> str:
    s = (sample or "").strip()
    if not s:
        return "%d.%m.%Y"
    if "." in s:
        return "%d.%m.%Y"
    if "/" in s:
        return "%Y/%m/%d" if s[:4].isdigit() else "%d/%m/%Y"
    if "-" in s and s[:4].isdigit():
        return "%Y-%m-%d"
    return "%d.%m.%Y"


def _format_date(iso: str, fmt: str) -> str:
    try:
        return datetime.strptime(iso, "%Y-%m-%d").date().strftime(fmt)
    except Exception:  # noqa: BLE001
        return iso


# ---------------------------------------------------------------------------
# CSV: чтение/запись с автоопределением формата
# ---------------------------------------------------------------------------
HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "date":       ("date", "match_date", "дата"),
    "home_team":  ("home_team", "home", "hometeam", "team_home", "хозяева"),
    "away_team":  ("away_team", "away", "awayteam", "team_away", "гости"),
    "home_goals": ("home_goals", "hg", "fthg", "home_score", "goals_home", "голы_хозяев"),
    "away_goals": ("away_goals", "ag", "ftag", "away_score", "goals_away", "голы_гостей"),
    "league":     ("league", "tournament", "competition", "div", "лига", "чемпионат"),
    "match_id":   ("match_id", "event_id", "id"),
    "sport":      ("sport", "sport_slug"),
}

DEFAULT_COLUMNS = [
    "date", "home", "away",
    "home_goals", "away_goals",
    "home_goals_1h", "away_goals_1h",
    "home_yellow", "away_yellow",
    "home_corners", "away_corners",
    "home_offsides", "away_offsides",
    "home_fouls", "away_fouls",
    "league",
]


def _normalize(name: str) -> str:
    return name.strip().lower().replace(" ", "_")
# ---------------------------------------------------------------------------
# Канонизация имён команд
# ---------------------------------------------------------------------------
# Ключ — name.strip().lower(), значение — как писать в history.csv.
# Сюда добавлять пары «короткое/полное написание» по мере обнаружения.
_TEAM_ALIASES: dict[str, str] = {
    "ман сити":                 "Манчестер Сити",
    "манчестер сити":           "Манчестер Сити",
    "вест хэм":                 "Вест Хэм Юнайтед",
    "вест хэм юнайтед":         "Вест Хэм Юнайтед",
    "вулверхэмптон":            "Вулверхэмптон Уондерерс",
    "вулверхэмптон уондерерс":  "Вулверхэмптон Уондерерс",
    "ньюкасл":                  "Ньюкасл Юнайтед",
    "ньюкасл юнайтед":          "Ньюкасл Юнайтед",
    "тоттенхэм":                "Тоттенхэм Хотспур",
    "тоттенхэм хотспур":        "Тоттенхэм Хотспур",
}


def normalize_team(name: str) -> str:
    """Приводит имя команды к каноничной форме; алиасы — в _TEAM_ALIASES."""
    if not name:
        return name
    s = name.strip()
    return _TEAM_ALIASES.get(s.lower(), s)

def _read_fieldnames(path: Path) -> list[str] | None:
    if not path.exists() or path.stat().st_size == 0:
        return None
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f), None)


def _build_file_to_our_mapping(fieldnames: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for col in fieldnames:
        n = _normalize(col)
        for our_key, aliases in HEADER_ALIASES.items():
            if n in {_normalize(a) for a in aliases}:
                result[col] = our_key
                break
    return result


def _existing_keys(path: Path, fieldnames: list[str]) -> set[tuple[str, str, str]]:
    """Ключи (ISO-date, home, away) уже присутствующих матчей."""
    mapping = _build_file_to_our_mapping(fieldnames)
    if not {"date", "home_team", "away_team"}.issubset(set(mapping.values())):
        return set()
    keys: set[tuple[str, str, str]] = set()
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            k: dict[str, str] = {}
            for file_col, our_key in mapping.items():
                k[our_key] = (row.get(file_col) or "").strip()
            iso = _parse_date_any(k.get("date", ""))
            key = (
                iso,
                normalize_team(k.get("home_team", "")),
                normalize_team(k.get("away_team", "")),
            )
            if all(key):
                keys.add(key)
    return keys


def _detect_existing_date_format(path: Path, fieldnames: list[str]) -> str:
    """Смотрим на первую непустую дату в файле и выбираем формат."""
    mapping = _build_file_to_our_mapping(fieldnames)
    date_col = next((c for c, k in mapping.items() if k == "date"), None)
    if date_col is None:
        return "%d.%m.%Y"
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sample = (row.get(date_col) or "").strip()
            if sample:
                return _detect_date_format(sample)
    return "%d.%m.%Y"


def _latest_date_in_csv(path: Path, fieldnames: list[str]) -> date | None:
    mapping = _build_file_to_our_mapping(fieldnames)
    date_col = next((c for c, k in mapping.items() if k == "date"), None)
    if date_col is None:
        return None
    latest: date | None = None
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            iso = _parse_date_any((row.get(date_col) or "").strip())
            if not iso:
                continue
            d = datetime.strptime(iso, "%Y-%m-%d").date()
            if latest is None or d > latest:
                latest = d
    return latest


def append_matches(path: Path, matches: Iterable[Match]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = _read_fieldnames(path)

    if fieldnames is None:
        fieldnames = list(DEFAULT_COLUMNS)
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            csv.DictWriter(f, fieldnames=fieldnames).writeheader()
        mapping: dict[str, str] = {c: c for c in fieldnames}
        date_format = "%d.%m.%Y"
    else:
        mapping = _build_file_to_our_mapping(fieldnames)
        unknown = [c for c in fieldnames if c not in mapping]
        if unknown:
            log.debug("В history.csv нет соответствующих наших полей для колонок: %s — оставим пустыми.", unknown)
        date_format = _detect_existing_date_format(path, fieldnames)

    existing = _existing_keys(path, fieldnames)
    added = 0
    with path.open("a", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        for m in matches:
            key = (m.date_iso, m.home, m.away)
            if key in existing:
                continue
            src = m.to_row()
            src["date"] = _format_date(m.date_iso, date_format)  # адаптируем формат
            file_row = {col: src.get(our_key, "") for col, our_key in mapping.items()}
            for col in fieldnames:
                file_row.setdefault(col, "")
            writer.writerow(file_row)
            existing.add(key)
            added += 1
    return added


# ---------------------------------------------------------------------------
# Основной сценарий
# ---------------------------------------------------------------------------
def daterange(start: date, end: date) -> Iterator[date]:
    d = start
    while d <= end:
        yield d
        d += timedelta(days=1)


def fetch_day(client: RuscoreClient, csv_path: Path, d: date,
              only_finished: bool = True) -> tuple[int, int]:
    tours = client.events_by_date(d)
    matches = list(iter_matches(tours, only_finished=only_finished))
    added = append_matches(csv_path, matches)
    return len(matches), added


def backfill(csv_path: Path, start: date, end: date,
             client: RuscoreClient | None = None,
             sleep_between: float = 0.3) -> int:
    client = client or RuscoreClient()
    total = 0
    for d in daterange(start, end):
        try:
            found, added = fetch_day(client, csv_path, d)
        except Exception as e:  # noqa: BLE001
            log.warning("date %s: %s", d, e)
            continue
        print(f"{d}: найдено футбольных завершённых {found:3d}, добавлено {added:3d}")
        total += added
        time.sleep(sleep_between)
    return total


def update_from_last(csv_path: Path, client: RuscoreClient | None = None,
                     max_days: int = 30) -> int:
    """Докачивает с последней даты в CSV (или за последние max_days) до сегодня."""
    fieldnames = _read_fieldnames(csv_path)
    last = _latest_date_in_csv(csv_path, fieldnames) if fieldnames else None
    today = date.today()

    if last is None:
        start = today - timedelta(days=max_days)
        print(f"В CSV нет данных — качаю с {start}")
    else:
        start = last + timedelta(days=1)
        if start > today:
            print(f"Уже свежие данные (последняя дата {last}) — нечего докачивать.")
            return 0
        print(f"Последняя дата в CSV: {last} → докачиваю с {start} по {today}")

    return backfill(csv_path, start, today, client=client)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _main() -> None:
    parser = argparse.ArgumentParser(description="ruscore -> data/history.csv")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_today = sub.add_parser("today", help="загрузить матчи за сегодня")
    p_today.add_argument("--csv", default="data/history.csv")

    p_upd = sub.add_parser("update", help="докачать с последней даты в CSV до сегодня")
    p_upd.add_argument("--csv", default="data/history.csv")

    p_range = sub.add_parser("backfill", help="загрузить диапазон дат")
    p_range.add_argument("start", help="YYYY-MM-DD")
    p_range.add_argument("end", help="YYYY-MM-DD")
    p_range.add_argument("--csv", default="data/history.csv")

    sub.add_parser("sports", help="показать виды спорта (проверка)")

    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.cmd == "sports":
        for s in RuscoreClient().sports():
            print(s)
        return

    if args.cmd == "today":
        csv_path = Path(args.csv)
        total = backfill(csv_path, date.today(), date.today())
        print(f"Итого добавлено: {total}")
        return

    if args.cmd == "update":
        csv_path = Path(args.csv)
        total = update_from_last(csv_path)
        print(f"Итого добавлено: {total}")
        return

    if args.cmd == "backfill":
        csv_path = Path(args.csv)
        start = datetime.strptime(args.start, "%Y-%m-%d").date()
        end = datetime.strptime(args.end, "%Y-%m-%d").date()
        total = backfill(csv_path, start, end)
        print(f"Итого добавлено: {total}")


if __name__ == "__main__":
    _main()