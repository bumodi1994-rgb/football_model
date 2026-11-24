import requests
import json

API_BASE = "https://api-statistics.ruscore.ru/v1"
API_KEY = "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6"

# Типичные варианты передачи ключа — проверим несколько
def make_headers():
    return {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 YaBrowser/24.1.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://ruscore.ru",
        "Referer": "https://ruscore.ru/",
        "X-API-Key": API_KEY,          # вариант 1
        "Authorization": f"Bearer {API_KEY}",  # вариант 2
    }

# Список «пристрелочных» путей — куда обычно смотрит такой API
probe_paths = [
    "/",
    "/leagues",
    "/football/leagues",
    "/sports",
    "/countries",
    "/matches",
    "/football/matches",
    "/seasons",
    "/tournaments",
    "/competitions",
]

def probe():
    s = requests.Session()
    s.headers.update(make_headers())
    for path in probe_paths:
        url = API_BASE + path
        try:
            r = s.get(url, timeout=10)
            body = r.text[:300].replace("\n", " ")
            print(f"[{r.status_code}] {url}")
            print(f"    {body}")
        except Exception as e:
            print(f"[ERR] {url} -> {e}")

if __name__ == "__main__":
    probe()