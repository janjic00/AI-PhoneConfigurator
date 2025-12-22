from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time
import json

A1_URL = "https://a1.rs/privatni/uredjaji/telefoni"


def get_device_features(driver, link):
    """Otvara link uređaja i vraća listu karakteristika"""
    driver.get(link)
    features = []

    try:
        wait = WebDriverWait(driver, 10)

       
        try:
            all_specs_btn = driver.find_element(By.CSS_SELECTOR, "a.js-drawer-button")
            driver.execute_script("arguments[0].click();", all_specs_btn)
            time.sleep(1)
        except:
            pass

        feature_elements = driver.find_elements(
            By.CSS_SELECTOR,
            "div.m-04-text-with-icon__text span.a-01-text__primary-light--sm"
        )

        features = [f.text.strip() for f in feature_elements if f.text.strip()]
        if not features:
            features = ["N/A"]

    except:
        features = ["N/A"]

    return features


def get_offers():
    print("⏳ Otvaram A1 stranicu...")

    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )

    driver.get(A1_URL)
    wait = WebDriverWait(driver, 20)

   
    time.sleep(3)
    driver.execute_script("window.scrollTo(0, 1000);")
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, 2000);")
    time.sleep(2)

    print("⏳ Tražim kartice telefona...")

    try:
        cards = wait.until(
            EC.presence_of_all_elements_located(
                (By.CSS_SELECTOR, "div.re-device-wrapper")
            )
        )
    except:
        print("❌ Nema kartica! Selektor nije pronađen.")
        driver.quit()
        return []

 
    phones = []

    for card in cards:
        try:
            name = card.find_element(
                By.CSS_SELECTOR,
                ".m-device-card__title p"
            ).text.strip()

            link_el = card.find_element(By.XPATH, ".//ancestor::a[1]")
            link = link_el.get_attribute("href")

            try:
                package = link.split("selected_tariff=")[1].split("_R")[0]
                package_name = package.replace("NEO", "NEO ")
            except:
                package_name = "N/A"

            try:
                monthly_price = card.find_element(
                    By.CSS_SELECTOR, ".m-device-card__price span"
                ).text.strip()
            except:
                monthly_price = "N/A"

            price_text = f"Cena uređaja uz {package_name}, {monthly_price}"

            phones.append({
                "name": name,
                "price": price_text,
                "link": link
            })

        except Exception as e:
            print("⚠️ Problem sa čitanjem kartice:", e)
            continue

  
    offers = []

    for phone in phones:
        features = get_device_features(driver, phone["link"])

        offers.append({
            "name": phone["name"],
            "price": phone["price"],
            "link": phone["link"],
            "features": features
        })

    driver.quit()
    return offers


if __name__ == "__main__":
    data = get_offers()
    if not data:
        print("⚠️ Nema ponuda!")
    else:
        print(f"✅ Pronađeno {len(data)} ponuda.")
        for o in data[:5]:
            print(json.dumps(o, indent=2, ensure_ascii=False))
