import sys
import os
# Prikazuje kompletnu JSON strukturu jedne A1 ponude.
# Brzi pregled tačno onoga što je sačuvano.
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import get_connection
import sqlite3
import json

conn = get_connection()
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

print("📦 Inspecting A1 Offers features...")
cursor.execute("SELECT id, name, features FROM phone_offers WHERE operator='A1' LIMIT 1")
row = cursor.fetchone()
if row:
    print(f"ID: {row[0]}, Name: {row[1]}")
    features = json.loads(row[2])
    print(json.dumps(features, indent=2, ensure_ascii=False))
else:
    print("No A1 offers found.")

conn.close()
