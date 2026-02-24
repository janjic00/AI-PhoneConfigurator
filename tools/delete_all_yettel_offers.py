# clear_yettel.py
import sqlite3

conn = sqlite3.connect("db/phone_offers.db")  # OVDE ide tvoja baza
cursor = conn.cursor()

cursor.execute("DELETE FROM phone_offers WHERE operator = 'Yettel'")
conn.commit()
conn.close()

print("✅ Obrisane sve Yettel ponude iz baze.")
