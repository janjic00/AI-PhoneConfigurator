import sqlite3
import os
# What tables exist? What columns do they have? What does the data look like?
DB_PATH = os.path.join("db", "phone_offers.db")

if not os.path.exists(DB_PATH):
    print(f"❌ Baza nije pronađena: {os.path.abspath(DB_PATH)}")
    exit(1)

print(f"✅ Baza: {os.path.abspath(DB_PATH)}\n")
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# 1. Liste svih tabela
print("📋 TABELE U BAZI:")
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cursor.fetchall()
if not tables:
    print("  Nema tabela u bazi!")
else:
    for table in tables:
        print(f"  - {table[0]}")

# 2. Liste svih view-ova (ako postoje)
print("\n👁️  VIEW-OVI U BAZI:")
cursor.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")
views = cursor.fetchall()
if views:
    for view in views:
        print(f"  - {view[0]}")
else:
    print("  Nema view-ova")

# 3. Proveri sadržaj svake tabele
if tables:
    print("\n📊 SADRŽAJ TABELE (prvih 5 zapisa):")
    for table in tables:
        table_name = table[0]
        try:
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]
            print(f"\nTabela: {table_name}")
            print(f"Kolone: {columns}")
            print(f"Broj zapisa: {len(rows)}")
            if rows:
                print("Prvi zapis:")
                for col, val in zip(columns, rows[0]):
                    print(f"  {col}: {val}")
        except Exception as e:
            print(f"\nTabela: {table_name} - GREŠKA: {e}")

conn.close()
print("\n💡 AKO SI PRONAŠAO TABELU SA PODACIMA O PONUDAMA:")
print("   1. Zapiši tačno ime tabele (npr. 'phone_offers', 'yettel_offers', itd.)")
print("   2. Reci mi kolone koje sadrže: 'name', 'monthly_price', 'link'")
print("   3. Napraviću tačnu skriptu za brisanje lošeg zapisa")