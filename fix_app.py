from pathlib import Path

p = Path("app_full.py")
text = p.read_text(encoding="utf-8")

# Заменяем уязвимую строку на защищенную
old_line = 'teams = sorted(set(df["home"]) | set(df["away"]))'
new_code = '''df = df.loc[:, ~df.columns.duplicated()]
        df = df.dropna(subset=["home", "away"])
        teams = sorted(list(set(df["home"].astype(str).str.strip()) | set(df["away"].astype(str).str.strip())))'''

if old_line in text:
    text = text.replace(old_line, new_code)
    p.write_text(text, encoding="utf-8")
    print("УСПЕХ! app_full.py исправлен.")
else:
    print("ОШИБКА: Не удалось найти нужную строку в app_full.py.")
