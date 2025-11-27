from scraper.a1 import get_offers
import json

offers = get_offers()

if not offers:
    print("⚠️ Nema ponuda!")
else:
    print(f"✅ Pronađeno {len(offers)} ponuda.")
    for o in offers[:5]:
        print(json.dumps(o, indent=2, ensure_ascii=False))