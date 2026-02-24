import sqlite3
import os
from pinecone import Pinecone
from dotenv import load_dotenv

load_dotenv()
DB_PATH = os.path.join("db", "phone_offers.db")

if not os.path.exists(DB_PATH):
    print(f"❌ Baza nije pronađena: {os.path.abspath(DB_PATH)}")
    exit(1)

print(f"✅ Baza: {os.path.abspath(DB_PATH)}\n")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# ✅ TAČNO IME TABELE: phone_offers
TABLE_NAME = "phone_offers"

# Pronađi zapise sa iPhone 15 i cenom 0
cursor.execute(f"""
    SELECT id, name, monthly_price, link, operator 
    FROM {TABLE_NAME} 
    WHERE name LIKE '%iPhone 15%' AND monthly_price = 0
    ORDER BY id DESC
""")
results = cursor.fetchall()

if not results:
    print("❌ Nema zapisa sa iPhone 15 i cenom 0 RSD")
    # Prikaži SVE zapise sa cenom 0 da vidiš šta postoji
    cursor.execute(f"SELECT id, name, monthly_price, operator FROM {TABLE_NAME} WHERE monthly_price = 0")
    zero_price = cursor.fetchall()
    if zero_price:
        print("\nPostojeći zapisi sa cenom 0 RSD:")
        for row in zero_price:
            print(f"  ID: {row[0]:<6} | {row[1]:<40} | {row[2]:>5} RSD | {row[3]}")
    else:
        print("Nema zapisa sa cenom 0 RSD u bazi.")
    conn.close()
    exit()

print("📱 Pronađeni LOŠI zapisi za brisanje:")
for row in results:
    print(f"  ID: {row[0]:<6} | {row[1]:<40} | {row[2]:>5} RSD | {row[4]:<10} | Link: {row[3][:40]}...")

# ✅ POTVRDA I BRISANJE
confirm = input(f"\n⚠️  Našao sam {len(results)} zapis(a) sa cenom 0 RSD. Obriši ih? (da/ne): ")

if confirm.lower() == "da":
    deleted_ids = []
    pinecone_links = []
    
    for row in results:
        offer_id, name, price, link, operator = row
        # Briši iz SQL baze
        cursor.execute(f"DELETE FROM {TABLE_NAME} WHERE id = ?", (offer_id,))
        deleted_ids.append(offer_id)
        pinecone_links.append(link)
        print(f"✅ OBRISAN: ID={offer_id} | {name} | {price} RSD")
    
    conn.commit()
    conn.close()
    
    # Briši iz Pinecone
    print(f"\n🗑️  Brišem {len(pinecone_links)} zapisa iz Pinecone...")
    try:
        pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        index = pc.Index(os.getenv("PINECONE_INDEX"))
        index.delete(ids=pinecone_links)
        print("✅ Uspešno obrisano iz Pinecone")
    except Exception as e:
        print(f"⚠️  Pinecone brisanje nije uspelo: {e}")
        print(f"💡 Ručno obriši na: https://app.pinecone.io")
        print(f"   IDs za brisanje: {pinecone_links}")
    
    print(f"\n🎉 UKUPNO OBRISANO: {len(deleted_ids)} zapis(a)")
    print("\n✅ SAVET: Restartuj aplikaciju da se promene primene:")
    print("   streamlit run UI_streamlit.py")
else:
    print("Brisanje otkazano")
    conn.close()