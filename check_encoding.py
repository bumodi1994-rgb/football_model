from pathlib import Path

p = Path("data/history.csv")
raw = p.read_bytes()

print("Первые 10 байт (hex):")
print(" ".join(f"{b:02X}" for b in raw[:10]))

# Определяем кодировку
if raw[:3] == b"\xef\xbb\xbf":
    enc = "utf-8-sig"
    print("→ BOM обнаружен. Кодировка: utf-8-sig (UTF-8 with BOM)")
else:
    # Пробуем разные варианты
    for candidate in ("utf-8", "cp1251"):
        try:
            raw.decode(candidate)
            enc = candidate
            break
        except UnicodeDecodeError:
            continue
    print(f"→ BOM нет. Похоже на кодировку: {enc}")

print()
print(f"Первые 2 строки (декодированы как {enc}):")
text = raw.decode(enc)
for line in text.splitlines()[:2]:
    print(repr(line))