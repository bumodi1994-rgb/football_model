from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

YANDEXDRIVER_PATH = r"C:\Users\User\Documents\football_model\yandexdriver-26.8.1.1019-linux"
YANDEX_BROWSER_PATH = r"C:\Users\User\AppData\Local\Yandex\YandexBrowser\Application\browser.exe"


def test():
    print("Запускаю Яндекс.Браузер...")

    options = Options()
    options.binary_location = YANDEX_BROWSER_PATH
    options.add_argument("--start-maximized")

    service = Service(YANDEXDRIVER_PATH)
    driver = webdriver.Chrome(service=service, options=options)

    try:
        driver.get("https://yandex.ru")
        print(f"✓ Открылся Яндекс. Заголовок: {driver.title}")
        input("Нажми Enter, чтобы закрыть браузер...")
    finally:
        driver.quit()
        print("Браузер закрыт.")


if __name__ == "__main__":
    test()