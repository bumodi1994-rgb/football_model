"""
Быстрое добавление коэффициентов в data/odds.csv.

Использование:
    python add_odds.py "Манчестер Сити" "Арсенал" 1.70 3.80 4.50
    python add_odds.py "Зенит" "Спартак Москва" 2.20 3.40 3.30 --date 30.09.2026
    python add_odds.py --list
    python add_odds.py --rm 5
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

ODDS_PATH = Path("data/odds.csv")
HEADER = ["date", "home", "away", "odd_1", "odd_x", "odd_2"]

_TEAM_ALIASES = {
    "ман сити": "Манчестер Сити",
    "манчестер сити": "Манчестер Сити",
    "вест хэм": "Вест Хэм Юнайтед",
    "вест хэм юнайтед": "Вест Хэм Юнайтед",
    "вулверхэмптон": "Вулверхэмптон Уондерерс",
    "вулверхэмптон уондерерс": "Вулверхэмптон Уондерерс",
    "ньюкасл": "Ньюкасл Юнайтед",
    "ньюкасл юнайтед": "Ньюкасл Юнайтед",
    "тоттенхэм": "Тоттенхэм Хотспур",
    "тоттенхэм хотспур": "Тоттенхэм Хотспур",
}


def normalize_team(name: str) -> str:
    s = (name or "").strip()
    return _TEAM_ALIASES.get(s.lower(), s)


def load_all():
    if not ODDS_PATH.exists():
        return []
    with ODDS_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0] != HEADER:
        return []
    return rows[1:]


def save_all(rows):
    ODDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with ODDS_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)


def cmd_list():
    rows = load_all()
    if not rows:
        print("data/odds.csv пуст.")
        return
    print(f"{'#':>3}  {'дата':>10}  {'хозяева':<25} {'гости':<25} {'1':>5} {'X':>5} {'2':>5}")
    for i, r in enumerate(rows, 1):
        print(f"{i:>3}  {r[0]:>10}  {r[1]:<25} {r[2]:<25} {r[3]:>5} {r[4]:>5} {r[5]:>5}")


def cmd_rm(n: int):
    rows = load_all()
    if not (1 <= n <= len(rows)):
        print(f"Нет строки с номером {n} (всего {len(rows)})")
        sys.exit(1)
    removed = rows.pop(n - 1)
    save_all(rows)
    print(f"Удалено: {removed}")


def cmd_add(home, away, o1, ox, o2, date_str):
    home = normalize_team(home)
    away = normalize_team(away)
    rows = load_all()
    new_row = [date_str, home, away, f"{o1:.2f}", f"{ox:.2f}", f"{o2:.2f}"]
    for i, r in enumerate(rows):
        if r[0] == date_str and r[1] == home and r[2] == away:
            print(f"Строка уже есть (№{i+1}): {r}")
            print(f"Обновляю: {r[3]}/{r[4]}/{r[5]} -> {new_row[3]}/{new_row[4]}/{new_row[5]}")
            rows[i] = new_row
            save_all(rows)
            return
    rows.append(new_row)
    save_all(rows)
    print(f"Добавлено: {new_row}")


def main():
    parser = argparse.ArgumentParser(description="Добавление кэфов в data/odds.csv")
    parser.add_argument("home", nargs="?", help="Хозяева")
    parser.add_argument("away", nargs="?", help="Гости")
    parser.add_argument("o1", nargs="?", type=float, help="Кэф на П1")
    parser.add_argument("ox", nargs="?", type=float, help="Кэф на X")
    parser.add_argument("o2", nargs="?", type=float, help="Кэф на П2")
    parser.add_argument("--date", default=None, help="Дата DD.MM.YYYY (по умолчанию — сегодня)")
    parser.add_argument("--list", action="store_true", help="Показать все матчи")
    parser.add_argument("--rm", type=int, default=None, help="Удалить строку по номеру")
    args = parser.parse_args()

    if args.list:
        cmd_list()
        return
    if args.rm is not None:
        cmd_rm(args.rm)
        return
    if not (args.home and args.away and args.o1 and args.ox and args.o2):
        parser.print_help()
        sys.exit(1)
    date_str = args.date or date.today().strftime("%d.%m.%Y")
    cmd_add(args.home, args.away, args.o1, args.ox, args.o2, date_str)


if __name__ == "__main__":
    main()