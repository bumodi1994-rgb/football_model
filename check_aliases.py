from data_football_data import EN_TO_RU as FD
try:
    from data_odds_auto import EN_TO_RU as ODDS
except ImportError:
    ODDS = {}

names = [
    "Ajax", "Porto", "Benfica", "Leeds", "Cremonese", "FC Emmen",
    "NAC Breda", "Sp Lisbon", "Sp Braga", "Levante", "Vallecano",
    "Bielefeld", "Greuther Furth", "Bordeaux", "Troyes",
]

print(f"{'English':<25} {'data_odds_auto':<20} {'data_football_data':<20}")
print("-" * 70)
for n in names:
    o = ODDS.get(n, "—")
    f = FD.get(n, "—")
    print(f"{n:<25} {o:<20} {f:<20}")
