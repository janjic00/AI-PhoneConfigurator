import sqlite3
import json

# Da li su package_extra_details zaista sačuvani u bazi
DB_PATH = "db/phone_offers.db"
TABLE_NAME = "phone_offers"  
def check_features():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute(f"SELECT package, features FROM {TABLE_NAME}")
    rows = cursor.fetchall()

    for package, features_json in rows:
        print(f"\n📦 Paket: {package}")

        if not features_json:
            print("❌ Nema podataka u features")
            continue

        try:
            features = json.loads(features_json)
            extra = features.get("package_extra_details", None)
            if extra:
                print("✅ package_extra_details:")
                for i, item in enumerate(extra, 1):
                    print(f"  {i}. {item}")
            else:
                print("⚠️ Nema package_extra_details u ovom paketu")
        except Exception as e:
            print("⚠️ Ne mogu da parsiram features JSON:", e)

    conn.close()


if __name__ == "__main__":
    check_features()
