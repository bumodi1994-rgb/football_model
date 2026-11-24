import csv
from pathlib import Path

from data_football_data import EN_TO_RU

p = Path("data/history.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]

h_idx = next(i for i, c in enumerate(header) if c.strip().lower() in ("home", "home_team"))
a_idx = next(i for i, c in enumerate(header) if c.strip().lower() in ("away", "away_team"))

changed = 0
unknown = set()
for r in data:
    for idx in (h_idx, a_idx):
        name = r[idx]
        if name in EN_TO_RU and EN_TO_RU[name] != name:
            r[idx] = EN_TO_RU[name]
            changed += 1
        elif name and name[0].isalpha() and name.isascii() and name not in EN_TO_RU:
            unknown.add(name)

with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(data)

print(f"Переименовано ячеек: {changed}")
if unknown:
    print(f"\nНе найдены в EN_TO_RU ({len(unknown)}):")
    for n in sorted(unknown):
        print(f"  {n}")