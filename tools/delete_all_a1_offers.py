# clear_a1.py
import sqlite3

# Povezivanje sa bazom
conn = sqlite3.connect("db/phone_offers.db")  # OVDE ide tvoja baza
cursor = conn.cursor()

# Brisanje samo A1 ponuda
cursor.execute("DELETE FROM phone_offers WHERE operator = 'A1'")
conn.commit()
conn.close()

print("✅ Obrisane sve A1 ponude iz baze.")
