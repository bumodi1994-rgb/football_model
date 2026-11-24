"""CLI для ручного ввода кэфов на вторичные рынки.

Использование:
    py add_odds_secondary.py "Барселона" "Реал Мадрид" cards 4.5 1.85 1.95
    py add_odds_secondary.py "Барселона" "Реал Мадрид" corners 10.5 1.90 1.90
    py add_odds_secondary.py --list
"""
import argparse
import csv
from datetime import date
from pathlib import Path

PATH = Path("data/odds_secondary.csv")
HEADER = ["date", "home", "away", "market", "line", "odd_over", "odd_under"]
MARKETS = ("cards", "corners", "fouls", "offsides")


def load_rows():
    if not PATH.exists():
        return []
    with PATH.open("r", encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        hdr = next(r, None)
        if hdr != HEADER:
            return []
        return list(r)


def save_rows(rows):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)


def cmd_add(home, away, market, line, odd_over, odd_under, date_str):
    market = market.lower()
    if market not in MARKETS:
        print(f"Ошибка: market = {market}, допустимо: {MARKETS}")
        return
    rows = load_rows()
    new_row = [date_str, home, away, market, f"{line:.2f}",
               f"{odd_over:.2f}", f"{odd_under:.2f}"]
    for i, r in enumerate(rows):
        if (r[0] == date_str and r[1] == home and r[2] == away
                and r[3] == market and abs(float(r[4]) - line) < 0.01):
            print(f"Обновляю: {r} -> {new_row}")
            rows[i] = new_row
            save_rows(rows)
            return
    rows.append(new_row)
    save_rows(rows)
    print(f"Добавлено: {new_row}")


def cmd_list():
    rows = load_rows()
    if not rows:
        print("Файл пуст")
        return
    for r in rows:
        print(r)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("home", nargs="?")
    p.add_argument("away", nargs="?")
    p.add_argument("market", nargs="?")
    p.add_argument("line", nargs="?", type=float)
    p.add_argument("odd_over", nargs="?", type=float)
    p.add_argument("odd_under", nargs="?", type=float)
    p.add_argument("--date", default=None)
    p.add_argument("--list", action="store_true")
    args = p.parse_args()
    if args.list:
        cmd_list()
        return
    if not (args.home and args.away and args.market
            and args.line and args.odd_over and args.odd_under):
        p.print_help()
        return
    d = args.date or date.today().strftime("%d.%m.%Y")
    cmd_add(args.home, args.away, args.market, args.line,
            args.odd_over, args.odd_under, d)


if __name__ == "__main__":
    main()
