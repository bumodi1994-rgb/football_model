import pandas as pd
df = pd.read_csv("data/history.csv", encoding="utf-8-sig")
df = df[df["home"].notna() & df["away"].notna()]
df = df[df["home"].astype(str).str.strip() != ""]
df = df[df["away"].astype(str).str.strip() != ""]
df.to_csv("data/history.csv", index=False, encoding="utf-8-sig")
print("Готово! База очищена.")
