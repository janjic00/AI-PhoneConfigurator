# reset_pinecone.py
# Svrha: Briše postojeći Pinecone indeks i kreira nov prazan.
# Pokrenuti JEDNOM pre re-vektorizacije.

import os
import time
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")

if not PINECONE_API_KEY or not PINECONE_INDEX:
    print("❌ PINECONE_API_KEY ili PINECONE_INDEX nisu postavljeni u .env!")
    exit(1)

pc = Pinecone(api_key=PINECONE_API_KEY)

# -------------------------------------------------
# Korak 1: Obriši postojeći indeks
# -------------------------------------------------
existing = pc.list_indexes().names()
if PINECONE_INDEX in existing:
    print(f"🗑️ Brišem indeks '{PINECONE_INDEX}'...")
    pc.delete_index(PINECONE_INDEX)
    print(f"✅ Indeks '{PINECONE_INDEX}' obrisan.")
    # Sačekaj da se potpuno obriše
    time.sleep(5)
else:
    print(f"ℹ️ Indeks '{PINECONE_INDEX}' ne postoji, preskačem brisanje.")

# -------------------------------------------------
# Korak 2: Kreiraj nov indeks
# -------------------------------------------------
print(f"🔨 Kreiram nov indeks '{PINECONE_INDEX}'...")
pc.create_index(
    name=PINECONE_INDEX,
    dimension=384,          # all-MiniLM-L6-v2 = 384 dimenzija
    metric="cosine",        # kosinusna sličnost
    spec=ServerlessSpec(
        cloud="aws",
        region="us-east-1"
    )
)

# Sačekaj da indeks bude spreman
print("⏳ Čekam da indeks bude spreman...")
while not pc.describe_index(PINECONE_INDEX).status.get("ready", False):
    time.sleep(2)

print(f"✅ Nov indeks '{PINECONE_INDEX}' kreiran i spreman!")
print(f"   Dimenzija: 384")
print(f"   Metrika: cosine")
print(f"   Region: us-east-1")
print(f"\n👉 Sledeći korak: python Utils/vectorize_offers.py")
