import csv
from collections import defaultdict, deque
from datetime import datetime
from pathlib import Path
import pandas as pd

SRC = Path("data/clean/history_model.csv")
OUT_DIR = Path("data/features"); OUT_DIR.mkdir(parents=True, exist_ok=True)

N_FORM, N_H2H = 5, 5
ELO_K, ELO_BASE = 20, 1500

rows = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
for r in rows:
    r["date"] = datetime.strptime(r["date"], "%d.%m.%Y").date()
    for c in ["home_goals","away_goals"]:
        v = r.get(c, "")
        r[c] = int(v) if v and v.strip() else None

rows.sort(key=lambda r: r["date"])

team_form      = defaultdict(lambda: deque(maxlen=N_FORM))
team_last_date = {}
team_elo       = defaultdict(lambda: ELO_BASE)
h2h            = defaultdict(lambda: deque(maxlen=N_H2H))

def agg(form, default_pts=1.0, default_g=1.2):
    if not form: return default_pts, default_g, default_g, 0
    n = len(form)
    return (sum(x[0] for x in form)/n, sum(x[1] for x in form)/n,
            sum(x[2] for x in form)/n, n)

out = []
for r in rows:
    h, a, hg, ag = r["home"], r["away"], r["home_goals"], r["away_goals"]
    if hg is None or ag is None: continue

    h_pts,h_gf,h_ga,h_n = agg(list(team_form[h]))
    a_pts,a_gf,a_ga,a_n = agg(list(team_form[a]))

    h_rest = (r["date"]-team_last_date[h]).days if h in team_last_date else 30
    a_rest = (r["date"]-team_last_date[a]).days if a in team_last_date else 30

    pair = tuple(sorted([h,a]))
    hh = list(h2h[pair])
    if hh:
        h_wins = h_draws = 0
        for (ph, pa, phg, pag) in hh:
            hg_win = phg > pag
            if ph == h:
                if hg_win: h_wins += 1
                elif phg == pag: h_draws += 1
            else:
                if not hg_win and phg != pag: h_wins += 1
                elif phg == pag: h_draws += 1
        h2h_win  = h_wins  / len(hh)
        h2h_draw = h_draws / len(hh)
    else:
        h2h_win, h2h_draw = 0.33, 0.27

    elo_h, elo_a = team_elo[h], team_elo[a]
    elo_exp_h = 1 / (1 + 10 ** ((elo_a - elo_h) / 400))

    result = 2 if hg > ag else (1 if hg == ag else 0)

    out.append(dict(
        date=r["date"], league=r["league"], home=h, away=a,
        home_goals=hg, away_goals=ag, result=result,
        h_form_pts=h_pts, h_form_gf=h_gf, h_form_ga=h_ga, h_form_n=h_n,
        a_form_pts=a_pts, a_form_gf=a_gf, a_form_ga=a_ga, a_form_n=a_n,
        h_rest_days=h_rest, a_rest_days=a_rest,
        h2h_win_home=h2h_win, h2h_draw=h2h_draw,
        elo_home=elo_h, elo_away=elo_a,
        elo_diff=elo_h - elo_a, elo_exp_home=elo_exp_h,
    ))

    # update
    team_form[h].append((3 if hg>ag else (1 if hg==ag else 0), hg, ag))
    team_form[a].append((3 if ag>hg else (1 if hg==ag else 0), ag, hg))
    team_last_date[h] = team_last_date[a] = r["date"]
    h2h[pair].append((h, a, hg, ag))

    s_h = 1.0 if hg>ag else (0.5 if hg==ag else 0.0)
    team_elo[h] = elo_h + ELO_K * (s_h - elo_exp_h)
    team_elo[a] = elo_a + ELO_K * ((1-s_h) - (1-elo_exp_h))

df = pd.DataFrame(out)
df.to_parquet(OUT_DIR / "features.parquet", index=False)
df.to_csv(OUT_DIR / "features.csv", index=False, encoding="utf-8-sig")

print(f"Features: {len(df)} rows, {len(df.columns)} cols")
print(f"Период:   {df['date'].min()} — {df['date'].max()}")
print(f"Цель:     {dict(df['result'].value_counts())}")
print(f"Средние:  h_form_pts={df['h_form_pts'].mean():.2f}, "
      f"a_form_pts={df['a_form_pts'].mean():.2f}, "
      f"elo_diff={df['elo_diff'].mean():.1f}")
