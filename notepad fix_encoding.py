from pathlib import Path

p = Path("data_ruscore.py")
src = p.read_text(encoding="utf-8")

before = src.count('encoding="utf-8"')
after_sig = src.count('encoding="utf-8-sig"')

src = src.replace('encoding="utf-8"', 'encoding="utf-8-sig"')

p.write_text(src, encoding="utf-8")

print(f"Было 'encoding=\"utf-8\"': {before}")
print(f"Было 'encoding=\"utf-8-sig\"': {after_sig}")
print(f"Стало 'encoding=\"utf-8-sig\"': {src.count('encoding=\"utf-8-sig\"')}")
print(f"Осталось 'encoding=\"utf-8\"': {src.count('encoding=\"utf-8\"')}")