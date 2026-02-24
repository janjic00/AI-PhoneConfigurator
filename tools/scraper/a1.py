# scraper/a1.py
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from db.database import save_offer
import time
import json
import re

A1_URL = "https://a1.rs/privatni/uredjaji/telefoni"

def parse_price(text: str) -> int:
    #Pretvara tekstualnu cenu u int (RSD).
    try:
        match = re.search(r'(\d[\d\.]*)\s*RSD', text)
        if match:
            return int(match.group(1).replace(".", ""))
    except:
        pass
    return 0

def get_device_features(driver, link):
    # Otvara link uređaja i vraća listu karakteristika
    driver.get(link)
    features = []

    try:
        wait = WebDriverWait(driver, 10)

        # Klik na "Sve karakteristike" ako postoji
        try:
            btn = driver.find_element(By.CSS_SELECTOR, "a.js-drawer-button")
            driver.execute_script("arguments[0].click();", btn)
            time.sleep(1)
        except:
            pass

        elems = driver.find_elements(
            By.CSS_SELECTOR,
            "div.m-04-text-with-icon__text span.a-01-text__primary-light--sm"
        )
        features = [f.text.strip() for f in elems if f.text.strip()]
        if not features:
            features = ["N/A"]
    except:
        features = ["N/A"]

    return features

def get_packages_from_detail(driver):
    # Dohvati pakete i benefite sa detaljne stranice
    packages = []
    try:
        cards = driver.find_elements(By.CSS_SELECTOR, "div.m-tariff-card")
        for p in cards:
            try:
                name = p.find_element(By.CSS_SELECTOR, ".m-tariff-card__title").text.strip()
            except:
                name = None

            try:
                price_text = p.find_element(By.CSS_SELECTOR, ".m-tariff-card__price").text.strip()
            except:
                price_text = "0 RSD"
            pkg_price = parse_price(price_text)

            benefits = []
            try:
                ben_elems = p.find_elements(By.CSS_SELECTOR, ".m-tariff-card__benefits li")
                for b in ben_elems:
                    t = b.text.strip()
                    if t:
                        benefits.append(t)
            except:
                pass

            packages.append({
                "package_name": name,
                "package_price": pkg_price,
                "package_benefits": benefits
            })
    except:
        pass
    return packages

def get_offers():
    print("⏳ Otvaram A1 stranicu...")

    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    wait = WebDriverWait(driver, 20)

    driver.get(A1_URL)
    time.sleep(3)

    # Scroll za dinamičko učitavanje
    last_height = driver.execute_script("return document.body.scrollHeight")
    while True:
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            break
        last_height = new_height

    print("⏳ Tražim kartice telefona...")
    try:
        cards = wait.until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.re-device-wrapper"))
        )
    except:
        print("❌ Nema kartica! Selektor nije pronađen.")
        driver.quit()
        return []

    phones = []

    for card in cards:
        try:
            name = card.find_element(By.CSS_SELECTOR, ".m-device-card__title p").text.strip()
            link_el = card.find_element(By.XPATH, ".//ancestor::a[1]")
            link = link_el.get_attribute("href")

            # Paket i cena sa kartice
            try:
                package = link.split("selected_tariff=")[1].split("_R")[0]
                package_name = package.replace("NEO", "NEO ")
            except:
                package_name = "Mobilni paket"

            try:
                price_text = card.find_element(By.CSS_SELECTOR, ".m-device-card__price span").text.strip()
            except:
                price_text = "0 RSD"
            monthly_price = parse_price(price_text)

            phones.append({
                "name": name,
                "link": link,
                "package_name": package_name,
                "monthly_price": monthly_price
            })
        except Exception as e:
            print("⚠️ Problem sa karticom:", e)
            continue

    offers = []

    for phone in phones:
        features = get_device_features(driver, phone["link"])
        detail_packages = get_packages_from_detail(driver)
        pkg_detail = detail_packages[0] if detail_packages else {"package_benefits": []}

        offer_data = {
            "name": phone["name"],
            "monthly_price": phone["monthly_price"],
            "link": phone["link"],
            "features": features,
            "package_name": phone["package_name"],
            "package_price": phone["monthly_price"],
            "package_benefits": pkg_detail.get("package_benefits", [])
        }

        # Čuvanje u bazu
        try:
            save_offer(
                operator="A1",
                name=offer_data["name"],
                monthly_price=offer_data["monthly_price"],
                package=offer_data["package_name"] or "",
                features=json.dumps({
                    "device_features": offer_data["features"],
                    "package_name": offer_data["package_name"],
                    "package_price": offer_data["package_price"],
                    "package_benefits": offer_data["package_benefits"]
                }, ensure_ascii=False),
                link=offer_data["link"]
            )
            print(f"✅ Sačuvano: {offer_data['name']}")
        except Exception as e:
            print("⚠️ Greška pri čuvanju u bazu:", e)

        offers.append(offer_data)

    driver.quit()
    return offers

if __name__ == "__main__":
    data = get_offers()
    print(f"🔎 Ukupno A1 ponuda: {len(data)}")
    for o in data[:5]:
        print(json.dumps(o, indent=2, ensure_ascii=False))
