import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from db.database import init_db

if __name__ == "__main__":
    init_db()
    print("✅ Baza uspešno inicijalizovana")
