import csv
from pathlib import Path

p = Path("data/history.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]

seen, out, removed = set(), [], 0
for r in data:
    r = [c.strip() for c in r]
    key = (r[0], r[1], r[2])
    if key in seen:
        removed += 1
        continue
    seen.add(key)
    out.append(r)

with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(out)

print(f"Удалено дублей: {removed}, осталось: {len(out)}")