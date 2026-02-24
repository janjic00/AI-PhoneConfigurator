import time
import json
import sqlite3
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# URL za A1 tarife
TARIFFS_URL = "https://a1.rs/privatni/postpaid/postpaid_tarife"
DB_PATH = "db/phone_offers.db"

def get_db_connection():
    return sqlite3.connect(DB_PATH)

def scrape_a1_tariffs():
    print("⏳ Pokrećem scraping A1 tarifa...")
    
    options = Options()
    options.add_argument("--headless=new") # Run headless for speed/background
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.page_load_strategy = 'eager'
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    tariffs_data = {}

    try:
        print("⏳ Loading URL (Eager Mode)...")
        driver.set_page_load_timeout(60)
        driver.get(TARIFFS_URL)
        print("✅ URL Loaded.")
        
        # Wait for potential hydration
        time.sleep(5)
        
        # Scroll logic
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight/2);")
        time.sleep(2)
        
        print("🔎 searching for elements...")
        
        # Method 1: BS4 Parsing (More robust)
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(driver.page_source, "html.parser")
        
        cards = soup.select(".m-tariff-card")
        print(f"🔎 Found {len(cards)} cards via BS4.")
        
        # FALLBACK: Use local dump if live scrape fails
        if len(cards) == 0:
            import os
            debug_path = "a1_debug.html"
            if os.path.exists(debug_path):
                print(f"⚠️ Live scrape failed. Falling back to local '{debug_path}'...")
                with open(debug_path, "r", encoding="utf-8") as f:
                    soup = BeautifulSoup(f.read(), "html.parser")
                cards = soup.select(".m-tariff-card")
                print(f"🔎 Found {len(cards)} cards via local dump.")

        for card in cards:
            try:
                # Name
                name_el = card.select_one(".m-tariff-card__title, h3, h4")
                name = name_el.get_text(strip=True) if name_el else "Unknown"
                
                # Benefits
                benefits = []
                # Looking for benefits list
                rows = card.select(".m-tariff-card__row, .m-tariff-card__benefits li")
                for row in rows:
                    txt = row.get_text(strip=True)
                    if txt:
                        benefits.append(txt)
                
                # Check for other details in content
                content = card.select_one(".m-tariff-card__content")
                if content:
                    lines = [t.strip() for t in content.stripped_strings]
                    for l in lines:
                        if l not in benefits and len(l) > 3:
                            benefits.append(l)

                if name and name != "Unknown":
                    tariffs_data[name] = benefits
                    print(f"📦 Found tariff: {name} (Benefits: {len(benefits)})")
            except Exception as e:
                print(f"⚠️ Error parsing card via BS4: {e}")
                
    except Exception as e:
        print(f"❌ Selenium/Soup error: {e}")
    finally:
        driver.quit()
        
    return tariffs_data

def update_db(tariffs_data):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Mapping logic:
    # DB Package Name might be "BPO_NEO SUPER" while Scraped is "NEO Super"
    # We need a robust matching.
    
    print("\n💾 Ažuriram bazu...")
    
    # Get all A1 offers
    cursor.execute("SELECT id, package, features FROM phone_offers WHERE operator='A1'")
    rows = cursor.fetchall()
    
    updated_count = 0
    
    for row_id, db_package_name, features_json in rows:
        if not db_package_name:
            continue
            
        # Normalize DB name needed?
        # A1 DB names often look like "BPO_NEO SUPER" -> "NEO SUPER"
        # Scraped might be "NEO Super" (Case sensitive?)
        
        match_found = None
        
        # Simple normalization for matching
        db_pkg_norm = db_package_name.replace("BPO_", "").replace("_", " ").lower()
        
        # Debug logging
        if row_id % 50 == 0:
            print(f"DEBUG DB: '{db_package_name}' -> '{db_pkg_norm}'")

        for scraped_name, details in tariffs_data.items():
            scraped_norm = scraped_name.lower().strip()
            
            # Fuzzy match: if one contains the other
            if (db_pkg_norm in scraped_norm) or (scraped_norm in db_pkg_norm):
                match_found = details
                print(f"MATCH: '{db_package_name}' <-> '{scraped_name}'")
                break
        
        # Log if no match found for A1 packages
        if not match_found and "neo" in db_pkg_norm:
             # Look for close matches
             pass
        
        if match_found:
            try:
                features: dict = json.loads(features_json) if features_json else {}
                
                # Update package_extra_details
                features["package_extra_details"] = match_found
                
                # Save back
                cursor.execute("UPDATE phone_offers SET features=? WHERE id=?", (json.dumps(features, ensure_ascii=False), row_id))
                updated_count += 1
            except Exception as e:
                print(f"⚠️ Greška pri update-u ID {row_id}: {e}")
                
    conn.commit()
    conn.close()
    print(f"✅ Uspešno ažurirano {updated_count} ponuda u bazi.")

if __name__ == "__main__":
    data = scrape_a1_tariffs()
    if data:
        update_db(data)
    else:
        print("⚠️ Nema podataka za ažuriranje.")
