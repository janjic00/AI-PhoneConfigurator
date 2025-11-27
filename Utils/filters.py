import re

def filter_offers(all_offers, query, prefs):
    filtered_offers = []
    for o in all_offers:
        price_text = o.get("price", "")
        price_match = re.findall(r"(\d[\d\.]*)\s*RSD/mes", price_text)
        if not price_match:
            continue
        price = int(price_match[-1].replace(".", ""))

        if price > prefs["max_price"]:
            continue
        if prefs["brand"] and prefs["brand"].lower() not in o["name"].lower():
            continue
        if prefs["memory"] and prefs["memory"] not in o["name"]:
            continue
        if prefs["package"] and prefs["package"].lower() not in price_text.lower():
            continue

        features = o.get("features", [])
        if not features or features == ["N/A"]:
            if "iPhone" in o["name"]:
                features = ["Odlična kamera", "Dugotrajna baterija", "Brz procesor"]
            elif "Galaxy" in o["name"]:
                features = ["Odlična kamera", "Veliki ekran", "Dugotrajna baterija"]
            elif "15T" in o["name"]:
                features = ["Odlična kamera", "Velika memorija", "Brz procesor"]
            else:
                features = ["N/A"]

        if "kamera" in query.lower() and not any("kamera" in f.lower() for f in features):
            continue

        filtered_offers.append({
            "name": o["name"],
            "brand": o["name"].split()[0],
            "monthly_price": price,
            "package": price_text,
            "features": features,
            "link": o.get("link", "")
        })
    return filtered_offers
