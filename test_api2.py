import requests
import json

API = "https://api-statistics.ruscore.ru/v1"
COMMON = {"app_id": "ruscore", "api_key": "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6", "lang": "ru", "tz": "Europe/Moscow"}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Accept": "*/*",
    "Origin": "https://ruscore.ru",
    "Referer": "https://ruscore.ru/",
}

r = requests.get(API + "/events", params={**COMMON, "date": "2026-12-04"}, headers=HEADERS)
if r.status_code != 200:
    print("Ошибка HTTP:", r.status_code)
else:
    data = r.json()
    for t in data.get("data", []):
        if t.get("sport", {}).get("label") == "football":
            for ev in t.get("events", []):
                print("--- НАШЛИ МАТЧ ---")
                print("Команды (как их видит API):")
                print(json.dumps(ev.get("home"), ensure_ascii=False, indent=2))
                print(json.dumps(ev.get("away"), ensure_ascii=False, indent=2))
                break
            break
