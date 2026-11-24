from pathlib import Path

p = Path("data/history.csv")
raw = p.read_bytes()
text = raw.decode("utf-8-sig")
lines = text.splitlines()

kept = [lines[0]]
removed = 0
for line in lines[1:]:
    parts = line.split(",")
    if len(parts) >= 3 and parts[1].strip() == "" and parts[2].strip() == "":
        removed += 1
        continue
    kept.append(line)

p.write_text("\n".join(kept) + "\n", encoding="utf-8-sig")
print(f"Удалено битых строк: {removed}")
print(f"Осталось строк: {len(kept) - 1}")