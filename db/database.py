import sqlite3
from pathlib import Path
import json

DB_PATH = Path(__file__).parent / "phone_offers.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
   # Inicijalizuje bazu i tabelu phone_offers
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
            link TEXT UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS llm_cache (
            query_hash TEXT PRIMARY KEY,
            query_text TEXT,
            response_json TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    conn.close()
    print("✅ Baza uspešno inicijalizovana")

def save_offer(operator, name, monthly_price, package, features, link):
    # Čuva ponudu u bazu, update ako već postoji link
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO phone_offers (operator, name, monthly_price, package, features, link)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(link) DO UPDATE SET
            operator=excluded.operator,
            name=excluded.name,
            monthly_price=excluded.monthly_price,
            package=excluded.package,
            features=excluded.features,
            updated_at=CURRENT_TIMESTAMP
    """, (operator, name, monthly_price, package, features, link))

    conn.commit()
    conn.close()

def get_all_offers_from_db(operator=None):
# Vraća sve ponude iz baze, po operatoru ako je prosleđen
    conn = get_connection()
    cursor = conn.cursor()

    if operator:
        cursor.execute("""
            SELECT operator, name, monthly_price, package, features, link 
            FROM phone_offers WHERE operator = ?
        """, (operator,))
    else:
        cursor.execute("""
            SELECT operator, name, monthly_price, package, features, link 
            FROM phone_offers
        """)

    rows = cursor.fetchall()
    conn.close()

    offers = []
    for row in rows:
        offers.append({
            "operator": row[0],
            "name": row[1],
            "monthly_price": row[2],
            "package": row[3],
            "features": json.loads(row[4]) if row[4] else [],
            "link": row[5]
        })

    return offers


def search_offers_exact(brand: str | None = None, model: str | None = None, limit: int = 20) -> list:
    #SQL-based fallback search. Used when vector search returns no results.
    #Searches directly in the database using LIKE operators on brand and model name.
    
    if not brand and not model:
        return []

    conn = get_connection()
    cursor = conn.cursor()

    sql = "SELECT operator, name, monthly_price, package, features, link FROM phone_offers WHERE 1=1"
    params = []

    if brand:
        sql += " AND (operator LIKE ? OR name LIKE ?)"
        brand_pattern = f"%{brand}%"
        params.extend([brand_pattern, brand_pattern])

    if model:
        sql += " AND name LIKE ?"
        model_pattern = f"%{model}%"
        params.append(model_pattern)

    sql += f" LIMIT {limit}"

    try:
        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
    except Exception as e:
        print(f"SQL Error in search_offers_exact: {e}")
        return []
    finally:
        conn.close()

    offers = []
    for row in rows:
        offers.append({
            "brand": row[0],
            "name": row[1],
            "monthly_price": row[2],
            "package_name": row[3],
            "device_features": json.loads(row[4]) if row[4] else [],
            "link": row[5]
        })
    return offers


def get_offers_by_price(max_price: int | None = None, limit: int = 20) -> list:
    #Vraća ponude iz baze sortirane po ceni (rastuće).
    #Ako je max_price zadat, vraća samo ponude <= max_price.
    #Koristi se kada semantic search ne pokriva budget opseg.
    
    conn = get_connection()
    cursor = conn.cursor()

    if max_price is not None:
        cursor.execute("""
            SELECT operator, name, monthly_price, package, features, link
            FROM phone_offers
            WHERE monthly_price <= ?
            ORDER BY monthly_price ASC
            LIMIT ?
        """, (max_price, limit))
    else:
        cursor.execute("""
            SELECT operator, name, monthly_price, package, features, link
            FROM phone_offers
            ORDER BY monthly_price ASC
            LIMIT ?
        """, (limit,))

    rows = cursor.fetchall()
    conn.close()

    offers = []
    for row in rows:
        features_raw = row[4]
        try:
            features_parsed = json.loads(features_raw) if features_raw else {}
        except Exception:
            features_parsed = {}

        offers.append({
            "brand": row[0],
            "name": row[1],
            "monthly_price": row[2],
            "package_name": row[3],
            "device_features": features_parsed.get("device_features", []) if isinstance(features_parsed, dict) else [],
            "package_benefits": features_parsed.get("package_benefits", []) if isinstance(features_parsed, dict) else [],
            "package_extra_details": features_parsed.get("package_extra_details", []) if isinstance(features_parsed, dict) else [],
            "link": row[5]
        })
    return offers
