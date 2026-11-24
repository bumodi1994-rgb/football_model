from data import load_history, load_ratings
from model import compute_weights, league_averages
import football

cfg = football.load_config()
df = load_history(cfg["paths"]["history"])
weights = compute_weights(df, cfg["model"]["half_life_days"],
                           load_ratings(cfg["paths"]["ratings"]),
                           cfg["data"]["top_rating"], cfg["data"]["weak_rating"])
L = league_averages(df, weights)

print("Взвешенные средние по базе:")
for k, v in L.items():
    print(f"  {k:15} = {v:6.2f}")

# Проверим, сколько ruscore-матчей (по лиге)
import collections
lc = collections.Counter()
for lg in df["league"].dropna():
    if lg and ("Лига наций" in str(lg) or "Отбор" in str(lg) or "УЕФА" in str(lg)):
        lc["ruscore"] += 1
    else:
        lc["football_data"] += 1
print(f"\nматчей по источникам (примерно): {dict(lc)}")