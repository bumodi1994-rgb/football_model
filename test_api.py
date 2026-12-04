import requests
import json

API = "https://api-statistics.ruscore.ru/v1"
COMMON = {"app_id": "ruscore", "api_key": "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6", "lang": "ru", "tz": "Europe/Moscow"}

# Запрашиваем данные за 4 декабря
r = requests.get(API + "/events", params={**COMMON, "date": "2026-12-04"})
data = r.json()

# Ищем первый футбольный матч и показываем, как он выглядит
for t in data.get("data", []):
    if t.get("sport", {}).get("label") == "football":
        for ev in t.get("events", []):
            print("Название турнира:", t.get("name"))
            print("Домашняя команда (как пришло):", ev.get("home"))
            print("Гостевая команда (как пришло):", ev.get("away"))
            break
        break
