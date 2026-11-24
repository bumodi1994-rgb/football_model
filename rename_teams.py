import csv
from pathlib import Path

ALIASES = {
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

def ren(name: str) -> str:
    s = (name or "").strip()
    return ALIASES.get(s.lower(), s)

p = Path("data/history.csv")
rows = list(csv.reader(open(p, encoding="utf-8-sig")))
header, data = rows[0], rows[1:]
h_idx = next(i for i, c in enumerate(header) if c.strip().lower() in ("home", "home_team"))
a_idx = next(i for i, c in enumerate(header) if c.strip().lower() in ("away", "away_team"))
changed = 0
for r in data:
    for idx in (h_idx, a_idx):
        new = ren(r[idx])
        if new != r[idx]:
            r[idx] = new
            changed += 1
with open(p, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(data)
print(f"Переименовано ячеек: {changed}, всего строк: {len(data)}")