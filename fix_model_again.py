import re
from pathlib import Path

p = Path("model.py")
text = p.read_text(encoding="utf-8")

# Находим сломанную функцию и заменяем её на правильную
pattern = r"def build_market_stats\(.*?return ms"
replacement = """def build_market_stats(df: pd.DataFrame, weights: pd.Series,
                           home_col: str, away_col: str,
                           league_home: float, league_away: float,
                           bayes_k: float) -> MarketStats:
        \"\"\"Строит статистику для одного рынка (голы, ЖК, углы, ...).\"\"\"
        df = df.loc[:, ~df.columns.duplicated()]
        teams = sorted(list(set([str(x).strip() for x in df["home"]] + [str(x).strip() for x in df["away"]])))
        ms = MarketStats()

        for t in teams:
            ah, aa, dh, da, n = _attack_defense(
                df, weights, t, home_col, away_col,
                league_home, league_away, bayes_k
            )
            ms.attack_home[t] = ah
            ms.attack_away[t] = aa
            ms.defense_home[t] = dh
            ms.defense_away[t] = da
            ms.n[t] = n

        return ms"""

text = re.sub(pattern, replacement, text, flags=re.DOTALL)
p.write_text(text, encoding="utf-8")
print("УСПЕХ! Файл model.py полностью исправлен.")
