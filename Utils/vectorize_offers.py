# vectorize_offers.py
# Uključuje preprocessing pipeline za čišćenje podataka pre embeddinga.

import os
import re
import json
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dotenv import load_dotenv
from db.database import get_all_offers_from_db
from sentence_transformers import SentenceTransformer
from pinecone import Pinecone

# -------------------------------------------------
# ENV
# -------------------------------------------------
load_dotenv()
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")

# -------------------------------------------------
# Embedding model
# -------------------------------------------------
#Hugging face model
model = SentenceTransformer("all-MiniLM-L6-v2")

# -------------------------------------------------
# Pinecone init
# -------------------------------------------------
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(PINECONE_INDEX)


def create_embedding(text: str):
    return model.encode(text).tolist()


# =================================================
# PREPROCESSING PIPELINE — Čišćenje pre embeddinga
# =================================================

def clean_text_list(items):
   # Čisti listu stringova od šuma skrapovanja:
   # - prazni stringovi
   # - numerički artefakti ("3.999", "1.499")
   # - predugačke linije (>150 chars)
   # - poznate beskorisne fraze
   # - linije sa cenama (RSD)
    
    if not items or not isinstance(items, list):
        return []

    junk_phrases = [
        "saznaj više", "poseti yettel aplikaciju",
        "više informacija", "opšti uslovi"
    ]

    cleaned = []
    for item in items:
        if not isinstance(item, str):
            item = str(item)
        text = item.strip()

        # Preskoči prazne i predugačke
        if not text or len(text) > 150:
            continue

        # Preskoči čisto numeričke artefakte ("3.999", "1.499")
        if re.match(r'^[\d.,]+$', text):
            continue

        # Preskoči poznate junk fraze
        if text.lower() in junk_phrases:
            continue

        # Preskoči linije sa cenama
        if "rsd" in text.lower() and re.search(r'\d', text):
            continue

        # Preskoči prekratke (manje od 3 karaktera)
        if len(text) < 3:
            continue

        cleaned.append(text)

    return cleaned


def merge_broken_lines(items):
    #Spaja prekinute linije koje pripadaju istom benefitu.
    # Primer:
    #    ["Neograničeni Minuti i SMS", "u Evropi"]
    #    → ["Neograničeni Minuti i SMS u Evropi"]
    
    if not items:
        return []

    merged = []
    continuation_starters = ("u ", "sa ", "za ", "i ", "+ ", "do ", "na ", "od ")
    incomplete_endings = (" za", " sa", " u", " do", " i", " na", " od")

    for item in items:
        is_continuation = False
        if merged:
            first_char = item[0] if item else ''
            # Nastavak ako počinje malim slovom
            if first_char.islower():
                is_continuation = True
            # Nastavak ako počinje predlogom
            elif item.lower().startswith(continuation_starters):
                is_continuation = True

        if is_continuation and merged:
            merged[-1] = merged[-1] + " " + item
        else:
            merged.append(item)

    # Ukloni nepotpune fragmente (kratke linije koje se završavaju predlogom)
    final = []
    for item in merged:
        if len(item) < 15 and item.lower().endswith(incomplete_endings):
            continue
        if len(item) < 5:
            continue
        final.append(item)

    return final


def normalize_package_name(package):
    #Čisti ime paketa za embedding: BPO_NEO_ULTRA → NEO ULTRA
    if not package:
        return "Mobilni paket"
    name = str(package)
    if name.startswith("BPO_"):
        name = name[4:]
    name = name.replace("_", " ").strip()
    return name if name else "Mobilni paket"


def deduplicate(items):
    #Uklanja duplikate čuvajući redosled.
    seen = set()
    result = []
    for item in items:
        key = item.lower().strip()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def build_clean_embedding_text(offer, features_dict):
   
   # Gradi čist, normalizovan tekst za embedding.
   #Primenjuje kompletni preprocessing pipeline.
    
    name = offer.get("name", "Nepoznat telefon")
    price = offer.get("monthly_price", 0)
    package = normalize_package_name(offer.get("package"))
    operator = offer.get("operator", "")

    # Izvuci sirove podatke
    device_features = features_dict.get("device_features", [])
    package_benefits = features_dict.get("package_benefits", [])
    package_extra_details = features_dict.get("package_extra_details", [])

    # Pipeline: Čisti → Spoji fragmente → Dedupliciraj
    clean_features = deduplicate(clean_text_list(device_features))
    clean_benefits = deduplicate(merge_broken_lines(clean_text_list(package_benefits)))
    clean_extras = deduplicate(merge_broken_lines(clean_text_list(package_extra_details)))

    # Izgradi strukturiran tekst za embedding
    parts = [f"{name}"]

    if clean_features:
        parts.append(f"Karakteristike: {', '.join(clean_features[:10])}")

    if clean_benefits:
        parts.append(f"Benefiti: {', '.join(clean_benefits[:8])}")

    if clean_extras:
        parts.append(f"Detalji paketa: {', '.join(clean_extras[:6])}")

    parts.append(f"Paket: {package}")
    parts.append(f"Operater: {operator}")
    parts.append(f"Cena: {price} RSD/mesec")

    return " | ".join(parts)


# =================================================
# GLAVNA VEKTORIZACIJA
# =================================================

def vectorize_all_offers():
    print("🚀 Pokrećem vektorizaciju sa preprocessing pipeline-om...")

    offers = get_all_offers_from_db()
    vectors = []
    skipped = 0

    for offer in offers:
        raw_features = offer.get("features", {})

        # Parse JSON
        if isinstance(raw_features, str):
            try:
                features_dict = json.loads(raw_features)
            except json.JSONDecodeError:
                features_dict = {}
        else:
            features_dict = raw_features

        # Izvuci i očisti podatke
        device_features = features_dict.get("device_features", [])
        package_benefits = features_dict.get("package_benefits", [])
        package_extra_details = features_dict.get("package_extra_details", [])

        clean_features = deduplicate(clean_text_list(device_features))
        clean_benefits = deduplicate(merge_broken_lines(clean_text_list(package_benefits)))
        clean_extras = deduplicate(merge_broken_lines(clean_text_list(package_extra_details)))

        # Izgradi čist embedding tekst
        text = build_clean_embedding_text(offer, features_dict)

        # Preskoči ponude bez korisnih podataka
        if not offer.get("name") or not offer.get("link"):
            skipped += 1
            continue

        embedding = create_embedding(text)

        # Metadata — čuvamo OČIŠĆENE verzije
        metadata = {
            "operator": offer.get("operator", ""),
            "name": offer.get("name", ""),
            "monthly_price": int(offer.get("monthly_price", 0)),
            "package_name": normalize_package_name(offer.get("package")),
            "package": offer.get("package", ""),
            "link": offer.get("link", ""),
            "device_features": clean_features,
            "package_benefits": clean_benefits,
            "package_extra_details": clean_extras
        }

        vectors.append({
            "id": offer.get("link"),
            "values": embedding,
            "metadata": metadata
        })

    if vectors:
        # Upsert u batch-ovima od 100 (Pinecone limit)
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            index.upsert(vectors=batch)
            print(f"   📦 Batch {i // batch_size + 1}: {len(batch)} vektora")

        print(f"\n✅ Ubačeno {len(vectors)} ponuda u Pinecone! (preskočeno: {skipped})")
        print(f"   📊 Preprocessing: čišćenje, spajanje fragmenata, deduplikacija")
    else:
        print("⚠️ Nema ponuda za vektorizaciju.")


# -------------------------------------------------
# MAIN
# -------------------------------------------------
if __name__ == "__main__":
    vectorize_all_offers()
