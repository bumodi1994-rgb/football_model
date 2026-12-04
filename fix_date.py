from pathlib import Path
p = Path("app_full.py")
text = p.read_text(encoding="utf-8")
if "Данные до" not in text:
    text = text.replace(
        "cfg, model, df = load_model()",
        "cfg, model, df = load_model()\n    st.caption(f\"Данные до {df['date'].max().date()}\")"
    )
    p.write_text(text, encoding="utf-8")
    print("УСПЕХ! Надпись добавлена.")
else:
    print("Надпись уже есть.")
