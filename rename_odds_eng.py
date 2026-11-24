import csv
from pathlib import Path
from data_odds_auto import EN_TO_RU as ODDS_ALIASES
try:
    from data_football_data import EN_TO_RU as FD_ALIASES
except ImportError:
    FD_ALIASES = {}

def translate(name):
    return ODDS_ALIASES.get(name) or FD_ALIASES.get(name) or name

p = Path("data/odds.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]

changed = 0
unknown = set()
for r in data:
    for i in (1, 2):
        new = translate(r[i])
        if new != r[i]:
            r[i] = new
            changed += 1
        elif r[i] and r[i][0].isascii() and r[i][0].isalpha() and r[i] not in ODDS_ALIASES and r[i] not in FD_ALIASES:
            unknown.add(r[i])

with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(data)

print(f"Переименовано ячеек: {changed}")
if unknown:
    print(f"\nВсё ещё не найдены ({len(unknown)}):")
    for n in sorted(unknown):
        print(f"  {n}")