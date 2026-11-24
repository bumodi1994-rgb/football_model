"""
Разведочный скрипт. Открывает страницу ruscore.ru,
сохраняет HTML в файл и делает скриншот.
"""

import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


# ⚠️ ЗАМЕНИ НА СВОЙ URL
URL = "https://ruscore.ru/football/russia/premier-league/results/"


def explore():
    print(f"Открываю: {URL}")

    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver = webdriver.Chrome(options=options)

    try:
        driver.get(URL)
        print("Жду 8 секунд, чтобы JavaScript успел отрисовать...")
        time.sleep(8)

        html = driver.page_source
        with open("ruscore_page.html", "w", encoding="utf-8") as f:
            f.write(html)
        print(f"✓ HTML сохранён: ruscore_page.html ({len(html):,} символов)")

        try:
            driver.save_screenshot("ruscore_page.png")
            print("✓ Скриншот сохранён: ruscore_page.png")
        except Exception as e:
            print(f"Не удалось сделать скриншот: {e}")

        print(f"Заголовок: {driver.title}")
        print(f"Фактический URL: {driver.current_url}")

        rows = driver.find_elements("css selector", "tr")
        print(f"Найдено <tr>: {len(rows)}")

        divs = driver.find_elements("css selector", "div")
        print(f"Найдено <div>: {len(divs)}")

        links = driver.find_elements("css selector", "a")
        print(f"Найдено <a>: {len(links)}")

    finally:
        driver.quit()
        print("Браузер закрыт.")


if __name__ == "__main__":
    explore()