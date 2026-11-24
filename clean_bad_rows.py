import csv
from pathlib import Path

p = Path("data/history.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]

before = len(data)
clean = [r for r in data if r[1].strip() and r[2].strip()]
removed = before - len(clean)

with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(clean)

print(f"Удалено мусорных строк: {removed}, осталось: {len(clean)}")
