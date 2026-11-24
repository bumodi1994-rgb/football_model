import csv
from collections import Counter, defaultdict
from datetime import datetime

rows = list(csv.DictReader(open("data/history.csv", encoding="utf-8-sig")))

# 1) Какие значения принимает league
print("=== Значения league (топ-15) ===")
for v, n in Counter((r["league"] or "<пусто>") for r in rows).most_common(15):
    print(f"  {v!r:40} {n}")

# 2) Пустая лига — по годам
print("\n=== Пустая league по годам ===")
by_year = Counter()
for r in rows:
    if not (r["league"] or "").strip():
        try:
            y = datetime.strptime(r["date"], "%d.%m.%Y").year
        except ValueError:
            y = "?"
        by_year[y] += 1
for y in sorted(by_year, key=str):
    print(f"  {y}: {by_year[y]}")

# 3) Топ-10 команд по числу back-to-back (<3 дней)
by_team = defaultdict(list)
for r in rows:
    try:
        d = datetime.strptime(r["date"], "%d.%m.%Y").date()
    except ValueError:
        continue
    by_team[r["home"]].append((d, "H", r["away"], r["league"]))
    by_team[r["away"]].append((d, "A", r["home"], r["league"]))

print("\n=== Топ-10 команд по back-to-back ===")
bb_counts = {}
for team, games in by_team.items():
    games.sort()
    cnt = sum(1 for a, b in zip(games, games[1:]) if (b[0] - a[0]).days < 3)
    bb_counts[team] = cnt
for team, cnt in sorted(bb_counts.items(), key=lambda x: -x[1])[:10]:
    print(f"  {team:35} {cnt}")

# 4) Пример: все матчи одной «подозрительной» команды вокруг проблемных дат
example_team = max(bb_counts, key=bb_counts.get)
print(f"\n=== Все матчи команды «{example_team}» (первые 10) ===")
for g in sorted(by_team[example_team])[:10]:
    print(f"  {g[0]}  {g[1]}  vs {g[2]:30} league={g[3]!r}")

# 5) Одна и та же команда home И away в один день (явная ошибка)
print("\n=== Команда играет сама с собой в один день ===")
same_day = []
for r in rows:
    if r["home"] == r["away"]:
        same_day.append((r["date"], r["home"]))
print("  строк:", len(same_day))
for s in same_day[:5]:
    print("  ", s)
