import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

SRC = Path("data/clean/history_clean.csv")
OUT = Path("data/clean/history_model.csv")

# --- ВАЙТЛИСТ ЛИГ: заполните после просмотра list_leagues.py ---
LEAGUE_WHITELIST = {
    "АПЛ", "Чемпионшип",
    "Ла Лига", "Сегунда",
    "Серия А", "Серия B",
    "Лига 1", "Лига 2",
    "Бундеслига", "Бундеслига 2",
    "Эредивизи", "Примейра",
    "Турция", "Бельгия",
}

# --- Известные сборные (исключаем всегда) ---
NATIONAL_TEAMS = {
    "Австралия","Австрия","Армения","Аргентина","Боливия","Ливия",
    "Бразилия","Германия","Испания","Италия","Франция","Англия",
    "Португалия","Нидерланды","Бельгия","Хорватия","Сербия","Польша",
    "Украина","Россия","Турция","Швейцария","Дания","Швеция","Норвегия",
    "Япония","Корея","Мексика","США","Канада","Уругвай","Чили","Перу",
    "Колумбия","Эквадор","Парагвай","Венесуэла","Египет","Марокко",
    "Тунис","Алжир","Сенегал","Нигерия","Гана","Камерун","ЮАР",
}

ALIASES = {
    "МЮ": "Манчестер Юнайтед",
    "МС": "Манчестер Сити",
    "Вулверхэмптон": "Вулверхэмптон Уондерерс",
    "АФК Борнмут": "Борнмут",
}

rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))

def norm(n): return ALIASES.get(n.strip(), n.strip())
def is_women(n): return "(Ж)" in n or "жен" in n.lower()

clean = []
skipped = Counter()
for r in rows:
    lg = r["league"]
    h, a = norm(r["home"]), norm(r["away"])

    if lg not in LEAGUE_WHITELIST:
        skipped["лига не в вайтлисте"] += 1
        continue
    if is_women(r["home"]) or is_women(r["away"]):
        skipped["женский футбол"] += 1
        continue
    if h in NATIONAL_TEAMS or a in NATIONAL_TEAMS:
        skipped["сборные"] += 1
        continue
    if h == a:
        skipped["home == away"] += 1
        continue

    r = dict(r); r["home"], r["away"] = h, a
    clean.append(r)

print(f"Вход: {len(rows)}, выход: {len(clean)}")
for k, v in skipped.items():
    print(f"  отброшено ({k}): {v}")

# уникальных команд и лиг после фильтра
teams = {r["home"] for r in clean} | {r["away"] for r in clean}
print(f"Уникальных команд: {len(teams)}")
print(f"Лиг: {len({r['league'] for r in clean})}")

# back-to-back
from collections import defaultdict
by_team = defaultdict(list)
for r in clean:
    d = datetime.strptime(r["date"], "%d.%m.%Y").date()
    by_team[r["home"]].append(d); by_team[r["away"]].append(d)
bb = sum(1 for g in by_team.values() for a, b in zip(sorted(g), sorted(g)[1:]) if (b-a).days < 3)
print(f"Back-to-back: {bb}")

# сохранение
with open(OUT, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=clean[0].keys())
    w.writeheader(); w.writerows(clean)
print(f"Сохранено: {OUT}  ({len(clean)} строк)")
