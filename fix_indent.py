from pathlib import Path

p = Path("football.py")
lines = p.read_text(encoding="utf-8").splitlines()

fixed = 0
for i, line in enumerate(lines):
    stripped = line.lstrip(" ")
    # Ищем строку импорта с лишним отступом
    if stripped == "from pathlib import Path":
        indent = len(line) - len(stripped)
        # Внутри функции должно быть 4 пробела
        if indent != 4:
            lines[i] = "    " + stripped
            print(f"Строка {i+1}: отступ был {indent}, стал 4")
            fixed += 1

p.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Исправлено строк: {fixed}")