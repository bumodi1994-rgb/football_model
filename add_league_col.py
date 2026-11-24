import csv
from pathlib import Path

p = Path("data/history.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]

if "league" in header:
    print("Колонка league уже есть — ничего не делаем.")
else:
    new_header = header + ["league"]
    new_data = [r + [""] for r in data]
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(new_header)
        w.writerows(new_data)
    print(f"Добавлена колонка 'league'. Строк: {len(new_data)}")