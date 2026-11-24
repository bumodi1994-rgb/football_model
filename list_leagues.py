import csv
from collections import Counter
from datetime import datetime

rows = list(csv.DictReader(open("data/clean/history_clean.csv", encoding="utf-8-sig")))
c = Counter(r["league"] for r in rows)
print(f"Всего лиг: {len(c)}\n")
for lg, n in c.most_common():
    print(f"  {n:5}  {lg}")
