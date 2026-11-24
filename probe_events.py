import requests
import json

API = "https://api-statistics.ruscore.ru/v1"
COMMON = {
    "app_id": "ruscore",
    "api_key": "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6",
    "lang": "ru",
    "tz": "Europe/Moscow",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/150.0.0.0 YaBrowser/26.8.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Origin": "https://ruscore.ru",
    "Referer": "https://ruscore.ru/",
}

def get(path, **extra):
    p = dict(COMMON); p.update(extra)
    r = requests.get(API + path, params=p, headers=HEADERS, timeout=15)
    print(f"\n=== {path} {extra} -> {r.status_code} ===")
    print("URL:", r.url)
    try:
        data = r.json()
        print(json.dumps(data, ensure_ascii=False, indent=2)[:1500])
    except Exception:
        print(r.text[:500])
    return r

# 1) Тот самый рабочий /events (на сегодня)
get("/events", date="2026-09-29")

# 2) Пробуем родственные эндпоинты
get("/sports")
get("/seasons")
get("/countries")
get("/leagues")
get("/events", date="2026-09-28")