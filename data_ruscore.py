"""Заглушка для Streamlit Cloud: обновление с ruscore недоступно в облаке."""
from pathlib import Path


def update_from_last(csv_path, max_days=30):
    """В облаке данные не обновляются — только локально."""
    raise RuntimeError(
        "Обновление с ruscore недоступно в облачной версии. "
        "Запустите локально: python football.py update --retrain"
    )
