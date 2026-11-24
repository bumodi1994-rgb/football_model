import csv
from collections import Counter
from datetime import datetime

rows = list(csv.DictReader(open("data/history.csv", encoding="utf-8-sig")))
print("Всего строк:", len(rows))
print("Колонки:", list(rows[0].keys()))

empty_league = sum(1 for r in rows if not (r.get("league") or "").strip())
print("Пустая league:", empty_league, "из", len(rows))

keys = Counter((r["date"], r["home"], r["away"]) for r in rows)
dups = {k: v for k, v in keys.items() if v > 1}
print("Дублей (date, home, away):", len(dups))
for k, v in list(dups.items())[:5]:
    print("  ", k, "x", v)

by_team = {}
for r in rows:
    try:
        d = datetime.strptime(r["date"], "%d.%m.%Y").date()
    except ValueError:
        continue
    by_team.setdefault(r["home"], []).append(d)
    by_team.setdefault(r["away"], []).append(d)

suspicious = []
for team, dates in by_team.items():
    dates.sort()
    for a, b in zip(dates, dates[1:]):
        if (b - a).days < 3:
            suspicious.append((team, a, b))
            break
print("Команд с интервалом <3 дней:", len(suspicious))
for s in suspicious[:5]:
    print("  ", s)

ds = [datetime.strptime(r["date"], "%d.%m.%Y").date() for r in rows if r["date"]]
print("Диапазон:", min(ds), "-", max(ds))
