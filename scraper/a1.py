import requests
from bs4 import BeautifulSoup
import json

A1_URL = "https://a1.rs/privatni/uredjaji/telefoni"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
                  " AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
}

def get_device_features(link):
    """Dohvati karakteristike uređaja sa stranice proizvoda"""
    try:
        r = requests.get(link, headers=HEADERS, timeout=5)
        soup = BeautifulSoup(r.text, "html.parser")

        # pokušavamo da dohvatimo sve karakteristike
        features = soup.select("div.m-04-text-with-icon__text span.a-01-text__primary-light--sm")
        features_list = [f.get_text(strip=True) for f in features if f.get_text(strip=True)]
        return features_list if features_list else ["N/A"]
    except:
        return ["N/A"]

def get_offers():
    print("⏳ Dohvat A1 telefona...")

    r = requests.get(A1_URL, headers=HEADERS, timeout=10)
    soup = BeautifulSoup(r.text, "html.parser")

    cards = soup.select("div.re-device-wrapper")
    if not cards:
        print("❌ Nema kartica!")
        return []

    offers = []

    for card in cards:
        try:
            name = card.select_one(".m-device-card__title p").get_text(strip=True)
            link_el = card.find_parent("a")
            link = link_el["href"] if link_el else "#"

            try:
                package = link.split("selected_tariff=")[1].split("_R")[0]
                package_name = package.replace("NEO", "NEO ")
            except:
                package_name = "N/A"

            try:
                monthly_price = card.select_one(".m-device-card__price span").get_text(strip=True)
            except:
                monthly_price = "N/A"

            price_text = f"Cena uređaja uz {package_name}, {monthly_price}"

            # ➤ Dohvat karakteristika direktno
            features = get_device_features(link)

            offers.append({
                "name": name,
                "price": price_text,
                "link": link,
                "features": features
            })

        except Exception as e:
            print("⚠️ Problem sa karticom:", e)
            continue

    return offers

if __name__ == "__main__":
    data = get_offers()
    if not data:
        print("⚠️ Nema ponuda!")
    else:
        print(f"✅ Pronađeno {len(data)} ponuda.")
        for o in data[:5]:
            print(json.dumps(o, indent=2, ensure_ascii=False))
