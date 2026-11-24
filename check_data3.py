import csv
from collections import Counter, defaultdict
from datetime import datetime

rows = list(csv.DictReader(open("data/history.csv", encoding="utf-8-sig")))

def year(r):
    try: return datetime.strptime(r["date"], "%d.%m.%Y").year
    except ValueError: return None

# 1) Распределение по годам — сколько строк всего / с пустой лигой
print("=== По годам: всего / пустая league ===")
y_total, y_empty = Counter(), Counter()
for r in rows:
    y = year(r)
    if y is None: continue
    y_total[y] += 1
    if not (r["league"] or "").strip():
        y_empty[y] += 1
for y in sorted(y_total):
    print(f"  {y}: {y_total[y]:5} всего, {y_empty[y]:5} без лиги")

# 2) Back-to-back: распределение по годам
by_team = defaultdict(list)
for r in rows:
    try: d = datetime.strptime(r["date"], "%d.%m.%Y").date()
    except ValueError: continue
    by_team[r["home"]].append((d, r["league"]))
    by_team[r["away"]].append((d, r["league"]))

print("\n=== Back-to-back (<3 дней) по годам ===")
bb_year = Counter()
for games in by_team.values():
    games.sort()
    for a, b in zip(games, games[1:]):
        if (b[0] - a[0]).days < 3:
            bb_year[a[0].year] += 1
for y in sorted(bb_year):
    print(f"  {y}: {bb_year[y]}")

# 3) У Астон Виллы за 2025 — что за матчи?
print("\n=== Астон Вилла, 2025+ ===")
av = [(d, lg) for d, lg in by_team["Астон Вилла"] if d.year >= 2025]
av.sort()
print(f"  матчей 2025+: {len(av)}")
for d, lg in av[:20]:
    print(f"  {d}  league={lg!r}")

# 4) Сколько матчей за сезон у АПЛ-клуба (2023–2024 как baseline)
print("\n=== АПЛ-клубы: матчей за сезон ===")
for season_start, season_end, label in [(2023,2024,"2023/24"), (2024,2025,"2024/25"), (2025,2026,"2025/26")]:
    n_teams = defaultdict(int)
    for r in rows:
        try: d = datetime.strptime(r["date"], "%d.%m.%Y").date()
        except ValueError: continue
        if season_start <= d.year <= season_end and (r["league"] or "").strip() == "АПЛ":
            n_teams[r["home"]] += 1
    if n_teams:
        counts = sorted(n_teams.values())
        print(f"  {label}: клубов={len(n_teams)}, матчей мин/мед/макс = {counts[0]}/{counts[len(counts)//2]}/{counts[-1]}")

# 5) Проверим: у Астон Виллы два матча в 2025 подряд с разными соперниками за 1-2 дня?
print("\n=== Астон Вилла, 2025+, детально (10 первых) ===")
for d, lg in av[:10]:
    # все матчи в этот день для команды
    same = [(r["date"], r["home"], r["away"], r["league"]) for r in rows
            if r["home"] == "Астон Вилла" or r["away"] == "Астон Вилла"]
    same = [s for s in same if s[0] == d.strftime("%d.%m.%Y")]
    for s in same:
        print(f"  {s}")

# 6) Все distinct team names — есть ли варианты написания?
teams = set()
for r in rows:
    teams.add(r["home"]); teams.add(r["away"])
print(f"\nУникальных названий команд: {len(teams)}")
# проверим похожие
for probe in ["МЮ", "Манчестер Юнайтед", "Ман Юнайтед", "Манчестер Сити", "МС"]:
    if probe in teams:
        print(f"  есть: {probe!r}")
