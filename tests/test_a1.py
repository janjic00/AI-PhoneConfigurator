# a1.py
import re
import json
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from db.database import save_offer  # tvoj DB modul

A1_URL = "https://www.a1.rs/telefoni"

# -----------------------------------------------------------
# POMOĆNE FUNKCIJE
# -----------------------------------------------------------
def clean_price(text):
    """Pretvori cenu '3.999 RSD/mes' u integer"""
    if not text:
        return 0
    return int(re.sub(r"[^\d]", "", text))

def normalize_features(features):
    """Normalize features u listu stringova"""
    normalized = []
    for f in features:
        f = f.strip()
        if f:
            normalized.append(f)
    return normalized

# -----------------------------------------------------------
# Dohvatanje paketa
# -----------------------------------------------------------
def get_packages(item_div):
    packages = []

    try:
        item_titles = item_div.find_elements(By.CSS_SELECTOR, "div.o-slide-up-down__item-title.expandable")
        for item in item_titles:
            try:
                name_elem = item.find_element(By.CSS_SELECTOR, "span.basket-tariff-label-desktop")
                name = name_elem.text.strip()
            except:
                name = None

            try:
                price_elem = item.find_element(By.CSS_SELECTOR, "span.basket-tariff-price-desktop")
                price = clean_price(price_elem.text)
            except:
                price = 0

            benefits = []
            try:
                # Ako ima listu benefita unutar item-a
                ben_elems = item.find_elements(By.CSS_SELECTOR, "ul li")
                for b in ben_elems:
                    t = b.text.strip()
                    if t:
                        benefits.append(t)
            except:
                pass

            if name:
                packages.append({
                    "package_name": name,
                    "package_price": price,
                    "package_benefits": benefits
                })
    except Exception as e:
        print("⚠️ Greška pri dohvatu paketa:", e)

    return packages

# -----------------------------------------------------------
# Dohvatanje uređaja i paketa
# -----------------------------------------------------------
def get_offers():
    options = Options()
    options.add_argument("--headless")  # možeš ukloniti za debug
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    driver = webdriver.Chrome(options=options)

    driver.get(A1_URL)
    time.sleep(5)  # sačekaj da se stranica učita

    offers = []

    try:
        items = driver.find_elements(By.CSS_SELECTOR, "div.m-device-card")
        print(f"📌 Pronađeno {len(items)} uređaja")
        for item in items:
            try:
                name = item.find_element(By.CSS_SELECTOR, "span.m-device-card__name").text.strip()
            except:
                name = "Nepoznat uređaj"

            try:
                # Features
                features = []
                feat_elems = item.find_elements(By.CSS_SELECTOR, "ul.m-device-card__features li")
                for f in feat_elems:
                    features.append(f.text.strip())
            except:
                features = []

            # Dohvati pakete i cene
            packages = get_packages(item)
            if packages:
                for p in packages:
                    offer = {
                        "name": name,
                        "monthly_price": p["package_price"],
                        "features": features,
                        "device_features": normalize_features(features),
                        "package_name": p["package_name"],
                        "package_benefits": p["package_benefits"],
                        "link": item.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
                    }
                    offers.append(offer)
            else:
                # fallback, ako nema paketa
                offers.append({
                    "name": name,
                    "monthly_price": 0,
                    "features": features,
                    "device_features": normalize_features(features),
                    "package_name": "Mobilni paket",
                    "package_benefits": [],
                    "link": item.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
                })

    except Exception as e:
        print("⚠️ Greška pri dohvatu uređaja:", e)

    driver.quit()
    return offers

# -----------------------------------------------------------
# Snimanje u bazu
# -----------------------------------------------------------
if __name__ == "__main__":
    data = get_offers()
    print(f"📌 Ukupno A1 ponuda: {len(data)}")

    for d in data:
        save_offer(d)
    print("✅ Sačuvane sve ponude u bazu.")
