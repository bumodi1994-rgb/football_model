import requests

API_BASE = "https://api-statistics.ruscore.ru/v1"
API_KEY = "yAUBmZp9XJgh3US6bN1GZKtAYsFRKET6"

BASE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 YaBrowser/24.1.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://ruscore.ru",
    "Referer": "https://ruscore.ru/",
}

# Перебираем типовые заголовки + варианты значения
KEY_VARIANTS = {
    "X-API-Key": API_KEY,
    "x-api-key": API_KEY,
    "Api-Key": API_KEY,
    "api-key": API_KEY,
    "apikey": API_KEY,
    "X-Api-Token": API_KEY,
    "X-Auth-Token": API_KEY,
    "X-Token": API_KEY,
    "Token": API_KEY,
    "Authorization": f"Bearer {API_KEY}",
    "Authorization": API_KEY,
    "Auth": API_KEY,
}

TEST_URL = f"{API_BASE}/sports"   # этот дал 401 -> существует

def try_headers():
    for name, value in KEY_VARIANTS.items():
        h = dict(BASE_HEADERS)
        h[name] = value
        try:
            r = requests.get(TEST_URL, headers=h, timeout=10)
            marker = "OK " if r.status_code == 200 else "   "
            print(f"[{r.status_code}] {marker}{name}: {r.text[:120]}")
        except Exception as e:
            print(f"[ERR] {name} -> {e}")

def try_query():
    # Ключ может передаваться в query
    for param in ("key", "api_key", "apikey", "token", "access_token"):
        try:
            r = requests.get(TEST_URL, headers=BASE_HEADERS,
                             params={param: API_KEY}, timeout=10)
            marker = "OK " if r.status_code == 200 else "   "
            print(f"[{r.status_code}] {marker}?{param}=...  {r.text[:120]}")
        except Exception as e:
            print(f"[ERR] ?{param} -> {e}")

if __name__ == "__main__":
    print("=== Headers ===")
    try_headers()
    print("\n=== Query params ===")
    try_query()