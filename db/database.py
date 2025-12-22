import sqlite3
import json
from pathlib import Path

DB_PATH = Path(__file__).parent / "phone_offers.db"

def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS phone_offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operator TEXT,
            name TEXT,
            monthly_price INTEGER,
            package TEXT,
            features TEXT,
            link TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# 🔹 UPIS JEDNE PONUDE
def save_offer(operator, name, monthly_price, package, features, link):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO phone_offers (
            operator, name, monthly_price, package, features, link
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        operator,
        name,
        monthly_price,
        package,
        json.dumps(features, ensure_ascii=False),
        link
    ))

    conn.commit()
    conn.close()


# 🔹 ČITANJE SVIH PONUDA
def get_all_offers_from_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT operator, name, monthly_price, package, features, link
        FROM phone_offers
    """)

    rows = cursor.fetchall()
    conn.close()

    offers = []
    for r in rows:
        offers.append({
            "operator": r[0],
            "name": r[1],
            "monthly_price": r[2],
            "package": r[3],
            "features": json.loads(r[4]) if r[4] else {},
            "link": r[5]
        })

    return offers
