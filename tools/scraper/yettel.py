from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from db.database import save_offer, get_all_offers_from_db

import time
import json

YETTEL_URL = "https://www.yettel.rs/webshop/sr/Privatni-korisnici/Mobilni-telefoni/?purchase=cosmos&cosmosInstallments=36"


def parse_price_to_int(price_text):
    try:
        return int(price_text.replace("RSD", "").replace(".", "").strip())
    except:
        return 0


def get_device_features_from_card(card):
    features = []
    try:
        specs = card.find_elements(By.CSS_SELECTOR, "ul.product-specs li.product-specs__spec")
        for s in specs:
            txt = s.text.strip()
            if txt:
                features.append(txt)
    except:
        pass
    return features


def get_full_specs_from_detail(driver):
    specs = []
    try:
        spec_container = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.specification-columns"))
        )

        categories = spec_container.find_elements(By.CSS_SELECTOR, "div.inner")

        for category in categories:
            try:
                category_name = category.find_element(By.CSS_SELECTOR, ".category-title span").text.strip()
            except:
                continue

            rows = category.find_elements(By.CSS_SELECTOR, ".category-row")

            for row in rows:
                try:
                    key = row.find_element(By.CSS_SELECTOR, ".float-start").text.strip()
                    value = row.find_element(By.CSS_SELECTOR, ".float-end").text.strip()

                    if value and value != "-":
                        specs.append(f"{category_name} - {key}: {value}")
                except:
                    continue
    except Exception as e:
        print("⚠️ Ne mogu da učitam specifikacije:", e)

    return specs


def get_total_price_from_detail(driver):
    try:
        price_el = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "div.total-price-summary.total-price-lime div.text-20")
            )
        )
        return parse_price_to_int(price_el.text.strip())
    except:
        return 0


def get_available_packages(driver):
    packages = []

    dropdown = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "div.yettel-dropdown"))
    )

    driver.execute_script("arguments[0].click();", dropdown)
    time.sleep(1)

    options = driver.find_elements(By.CSS_SELECTOR, ".yettel-dropdown__options__option article")

    for opt in options:
        try:
            name = opt.find_element(By.XPATH, ".//div[1]").text.strip()
            price_text = opt.find_element(By.CSS_SELECTOR, ".text-20").text.strip()

            packages.append({
                "name": name,
                "price": parse_price_to_int(price_text),
                "element": opt
            })
        except:
            continue

    return packages


def get_package_benefits(driver):
    benefits = []
    full_description = ""

    try:
        info_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, "img[alt='more information']"))
        )
        driver.execute_script("arguments[0].click();", info_button)

        popup = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "div.tp-info-button-popover"))
        )

        try:
            paket_ime = popup.find_element(By.ID, "test").text.strip()
            benefits.append(f"{paket_ime}")
        except:
            pass

        try:
            cena = popup.find_element(By.CSS_SELECTOR, "p.price span.number").text.strip()
            benefits.append(f"{cena} RSD")
        except:
            pass

        sections = popup.find_elements(By.CSS_SELECTOR, "div.main-content.row.middle .section-border")

        for sec in sections:
            try:
                title = sec.find_element(By.CSS_SELECTOR, ".title").text.strip()
                value = sec.find_element(By.CSS_SELECTOR, ".value, .value-sm").text.strip()
                benefits.append(f"{title}: {value}")
            except:
                continue

        try:
            detaljnije_link = popup.find_element(By.CSS_SELECTOR, "a.read-more").get_attribute("href")
            driver.execute_script("window.open(arguments[0]);", detaljnije_link)
            driver.switch_to.window(driver.window_handles[-1])

            content = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.mng-Html-content"))
            )
            full_description = content.text.strip()

            driver.close()
            driver.switch_to.window(driver.window_handles[-1])
        except:
            pass

        try:
            close_button = popup.find_element(By.CSS_SELECTOR, "img.tp-info-button-image-close")
            driver.execute_script("arguments[0].click();", close_button)
            time.sleep(0.3)
        except:
            pass

    except Exception as e:
        print("⚠️ Problem pri skidanju benefita:", e)

    return benefits, full_description


def get_offers():
    options = Options()
    options.add_argument("--start-maximized")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    driver.get(YETTEL_URL)
    wait = WebDriverWait(driver, 20)

    time.sleep(3)
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2)

    cards = wait.until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.device-list-item--phone"))
    )

    for card in cards:
        try:
            brand = card.find_element(By.CSS_SELECTOR, "[data-test-device-brand]").text.strip()
            model = card.find_element(By.CSS_SELECTOR, ".brand-model__model").text.strip()
            name = f"{brand} {model}"

            link = card.find_element(By.CSS_SELECTOR, "a.btn-blue-yettel-anchor").get_attribute("href")
            if link.startswith("/"):
                link = "https://www.yettel.rs" + link

            base_features = get_device_features_from_card(card)

            driver.execute_script("window.open(arguments[0]);", link)
            driver.switch_to.window(driver.window_handles[1])
            time.sleep(3)

            base_features.extend(get_full_specs_from_detail(driver))
            packages = get_available_packages(driver)

            for pkg in packages:
                driver.execute_script("arguments[0].click();", pkg["element"])
                time.sleep(2)

                total_price = get_total_price_from_detail(driver)
                benefits, full_desc = get_package_benefits(driver)

                save_offer(
                    operator="Yettel",
                    name=name,
                    monthly_price=total_price,
                    package=pkg["name"],
                    features=json.dumps({
                        "device_features": base_features,
                        "package_name": pkg["name"],
                        "package_price": pkg["price"],
                        "package_benefits": benefits,
                        "package_full_description": full_desc
                    }, ensure_ascii=False),
                    link=link
                )

            driver.close()
            driver.switch_to.window(driver.window_handles[0])

        except Exception as e:
            print("⚠️ Greška:", e)

    driver.quit()


if __name__ == "__main__":
    get_offers()

    all_offers = get_all_offers_from_db()
    yettel = [o for o in all_offers if o["operator"] == "Yettel"]

    for o in yettel[:5]:
        features = o["features"]
        if isinstance(features, str):
            features = json.loads(features)  # ako je string
        elif isinstance(features, dict):
            pass  # ako je već dict, ništa ne radimo

        print(f"\n📱 {o['name']}")
        print(f"💰 Cena: {features.get('package_price', o.get('monthly_price', 0))}")
        print(f"📦 Paket ime: {features.get('package_name', '')}")
        print(f"📄 Paket cena: {features.get('package_price', 0)}")
        print("📡 Benefiti:", features.get("package_benefits", []))
        print("📄 Detaljno:", features.get("package_full_description", "")[:400])
