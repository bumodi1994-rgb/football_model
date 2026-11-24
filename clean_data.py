import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# --- 1) Настройки ---
SRC = Path("data/history.csv")
OUT_DIR = Path("data/clean"); OUT_DIR.mkdir(parents=True, exist_ok=True)

CLEAN_YEARS = {2021, 2022, 2023, 2024}   # только чистый период

# Явные алиасы (стартовый набор; дополним после проверки)
ALIASES = {
    "МЮ": "Манчестер Юнайтед",
    "МС": "Манчестер Сити",
    "Вулверхэмптон": "Вулверхэмптон Уондерерс",
}

# --- 2) Чтение ---
rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))

def norm(name: str) -> str:
    return ALIASES.get(name.strip(), name.strip())

# --- 3) Поиск похожих имён (информативно, ДО применения алиасов) ---
teams = sorted({r["home"] for r in rows} | {r["away"] for r in rows})
print(f"Уникальных имён: {len(teams)}")
print("\n=== Подозрительные пары (одно входит в другое) ===")
suspicious = []
for i, a in enumerate(teams):
    for b in teams[i+1:]:
        la, lb = a.lower(), b.lower()
        if la != lb and (la in lb or lb in la):
            suspicious.append((a, b))
for a, b in suspicious[:30]:
    print(f"  {a!r}  <->  {b!r}")
print(f"Всего пар: {len(suspicious)}")

# --- 4) Очистка ---
clean = []
skipped_year = 0
skipped_bad_date = 0
skipped_short = 0

for r in rows:
    try:
        d = datetime.strptime(r["date"], "%d.%m.%Y").date()
    except ValueError:
        skipped_bad_date += 1
        continue
    if d.year not in CLEAN_YEARS:
        skipped_year += 1
        continue

    # обязательные поля
    if not r["home"] or not r["away"] or r["home"] == r["away"]:
        skipped_short += 1
        continue

    r = dict(r)
    r["home"] = norm(r["home"])
    r["away"] = norm(r["away"])
    r["league"] = (r["league"] or "").strip()
    if not r["league"]:
        skipped_short += 1
        continue  # в чистом периоде пустой лиги нет, но на всякий случай

    # приведение числовых полей
    for col in ["home_goals","away_goals","home_goals_1h","away_goals_1h",
                "home_yellow","away_yellow","home_corners","away_corners",
                "home_offsides","away_offsides","home_fouls","away_fouls"]:
        v = r.get(col, "").strip()
        r[col] = int(v) if v else None

    clean.append(r)

print(f"\n=== Итог очистки ===")
print(f"  Прочитано:            {len(rows)}")
print(f"  Отброшено (год):      {skipped_year}")
print(f"  Отброшено (дата):     {skipped_bad_date}")
print(f"  Отброшено (прочее):   {skipped_short}")
print(f"  Осталось:             {len(clean)}")

# --- 5) Проверка: back-to-back в чистых данных ---
by_team = defaultdict(list)
for r in clean:
    by_team[r["home"]].append(datetime.strptime(r["date"], "%d.%m.%Y").date())
    by_team[r["away"]].append(datetime.strptime(r["date"], "%d.%m.%Y").date())
bb = sum(1 for games in by_team.values() for a, b in zip(sorted(games), sorted(games)[1:]) if (b-a).days < 3)
print(f"  Back-to-back (<3 дней): {bb}")

# --- 6) Сохранение ---
csv_out = OUT_DIR / "history_clean.csv"
with open(csv_out, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=clean[0].keys())
    w.writeheader(); w.writerows(clean)
print(f"\nСохранено: {csv_out}  ({len(clean)} строк)")

# --- 7) Parquet (быстрее читать; если нет pyarrow — пропустим) ---
try:
    import pyarrow  # noqa: F401
    import pandas as pd
    df = pd.DataFrame(clean)
    df["date"] = pd.to_datetime(df["date"], format="%d.%m.%Y")
    pq_out = OUT_DIR / "history_clean.parquet"
    df.to_parquet(pq_out, index=False)
    print(f"Сохранено: {pq_out}")
except ImportError:
    print("\n(pyarrow не установлен — parquet пропущен. Установить: pip install pyarrow pandas)")
