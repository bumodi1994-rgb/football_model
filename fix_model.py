import re
from pathlib import Path

p = Path("model.py")
text = p.read_text(encoding="utf-8")

# 1. Добавляем защиту от дубликатов колонок
if "df = df.loc[:, ~df.columns.duplicated()]" not in text:
    text = text.replace(
        "def build_market_stats(df: pd.DataFrame, weights: pd.Series,",
        "def build_market_stats(df: pd.DataFrame, weights: pd.Series,"
        "\n    df = df.loc[:, ~df.columns.duplicated()]"
    )
    
# 2. Безопасно собираем список команд
pattern = r"teams\s*=\s*sorted\(set\(.*?\.union\(.*?\)\)\)"
replacement = 'teams = sorted(list(set([str(x).strip() for x in df["home"]] + [str(x).strip() for x in df["away"]])))'
text = re.sub(pattern, replacement, text)

p.write_text(text, encoding="utf-8")
print("УСПЕХ! model.py исправлен.")
