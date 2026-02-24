import requests
from bs4 import BeautifulSoup
import sqlite3
import json

# -----------------------------------------------------------
# CONFIG
# -----------------------------------------------------------
DB_PATH = "db/phone_offers.db"

PACKAGE_URLS = {
    "Yettel Mobile XL": "https://www.yettel.rs/sr/privatni/ponuda/tarifni-paketi/yettel-mobile-xl/yettel-mobile-xl-dodatne-informacije/"
}

# -----------------------------------------------------------
# SCRAPER FUNCTION
# -----------------------------------------------------------
def scrape_package_extra_details(url):
    print("🌐 Skidam podatke sa:", url)

    r = requests.get(url, timeout=15)
    r.raise_for_status()

    soup = BeautifulSoup(r.text, "html.parser")

    # Glavni content blok
    content = soup.select_one(".mng-Html-content")

    if not content:
        return []

    extracted = []

    # Uzimamo sve naslove i tekstove
    for tag in content.find_all(["p", "h3", "h5", "li"]):
        text = tag.get_text(" ", strip=True)
        if not text:
            continue

        # Filter junk
        if "saznaj više" in text.lower():
            continue

        extracted.append(text)

    # Ukloni duplikate
    clean = []
    seen = set()
    for item in extracted:
        if item not in seen:
            clean.append(item)
            seen.add(item)

    return clean

# -----------------------------------------------------------
# SAVE INTO EXISTING FEATURES JSON
# -----------------------------------------------------------
def save_extra_details_to_db(details):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Uzimamo sve redove
    cursor.execute("SELECT id, features FROM phone_offers")
    rows = cursor.fetchall()

    for row_id, features_json in rows:
        if features_json:
            try:
                features = json.loads(features_json)
            except:
                features = {}
        else:
            features = {}

        # Dodajemo package_extra_details
        features["package_extra_details"] = details

        # UPDATE features kolone
        cursor.execute("""
            UPDATE phone_offers
            SET features = ?
            WHERE id = ?
        """, (json.dumps(features, ensure_ascii=False), row_id))

    conn.commit()
    conn.close()
    print(f"✅ Sačuvano dodatne informacije u features koloni za sve pakete")

# -----------------------------------------------------------
# MAIN RUNNER
# -----------------------------------------------------------
def run():
    for package_name, url in PACKAGE_URLS.items():
        details = scrape_package_extra_details(url)

        if not details:
            print("❌ Nema pronađenih detalja za:", package_name)
            continue

        save_extra_details_to_db(details)


if __name__ == "__main__":
    run()
