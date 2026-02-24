import os
from pinecone import Pinecone
from .vectorize_offers import create_embedding

# -------------------------------------------------
# ENV
# -------------------------------------------------
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
PINECONE_INDEX = os.getenv("PINECONE_INDEX")

# -------------------------------------------------
# Pinecone
# -------------------------------------------------
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(PINECONE_INDEX)

# -------------------------------------------------
# Semantic Search
# -------------------------------------------------
def semantic_search(query: str, top_k: int = 5):
    # 1️⃣ Napravi embedding od query-ja
    query_embedding = create_embedding(query)

    # 2️⃣ Pretraga u Pinecone indeksu
    results = index.query(
        vector=query_embedding,
        top_k=top_k,
        include_metadata=True
    )

    # 3️⃣ Izdvoj ponude iz rezultata
    top_offers = []
    for match in results.matches:
        metadata = match.metadata
        package_benefits = metadata.get("package_benefits", [])
        
        # Ime paketa je već očišćeno u vectorize_offers.py (BPO_ prefix uklonjen, _ zamenjeno razmakom)
        package_name = metadata.get("package_name") or metadata.get("package") or "Mobilni paket"

        top_offers.append({
            "name": metadata.get("name"),
            "brand": metadata.get("operator"),
            "monthly_price": metadata.get("monthly_price"),
            "package_name": package_name,  
            "package": metadata.get("package"),  
            "package_benefits": package_benefits,
            "device_features": metadata.get("device_features", []),
            "link": metadata.get("link"),
            "package_extra_details": metadata.get("package_extra_details", []) 
        })

    return top_offers
