import re
import os
import json
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)

def filter_offers(all_offers, query, prefs):
    filtered_offers = []
    for o in all_offers:
        price_text = o.get("price", "")
        price_match = re.findall(r"(\d[\d\.]*)\s*RSD/mes", price_text)
        if not price_match:
            continue
        price = int(price_match[-1].replace(".", ""))

        if price > prefs["max_price"]:
            continue
        if prefs["brand"] and prefs["brand"].lower() not in o["name"].lower():
            continue
        if prefs["memory"] and prefs["memory"] not in o["name"]:
            continue
        if prefs["package"] and prefs["package"].lower() not in price_text.lower():
            continue

       
        features = o.get("features", [])
        if not features:
            features = {"N/A": "N/A"} 

       
        if "kamera" in query.lower():
            if isinstance(features, dict):
                if not any("kamera" in k.lower() or "kamera" in str(v).lower() for k,v in features.items()):
                    continue
            else:
                if not any("kamera" in f.lower() for f in features):
                    continue

        filtered_offers.append({
            "name": o["name"],
            "brand": o["name"].split()[0],
            "monthly_price": price,
            "package": price_text,
            "features": features,
            "link": o.get("link", "")
        })

    return filtered_offers

def choose_best_offer(filtered_offers, query):
    
    if not filtered_offers:
        return None

    offers_json = json.dumps(filtered_offers, ensure_ascii=False)

    prompt = f"""
You are a senior mobile phone expert and professional sales consultant.

User request:
"{query}"

First, infer the user's PRIMARY INTENT (photography, performance, battery, premium experience, or balanced use).

You are given a list of phones in JSON format.
Each phone includes:
- name
- monthly_price
- package
- features (raw specs from website)

EVALUATION RULES:
Use weighted scoring:
- Performance (CPU + RAM): 30%
- Camera quality: 25%
- Display quality: 15%
- Storage capacity: 10%
- Battery & efficiency: 10%
- Value for money: 10%

IMPORTANT RULES:
- Do NOT prefer any brand by default.
- Price alone is NOT enough.
- If a cheaper phone delivers near-flagship experience, prefer it unless the user explicitly asks for premium.
- Compare the TOP 3 strongest phones before making a final decision.
- Be objective and realistic, like a real phone expert.

OUTPUT REQUIREMENTS:
- Select ONE best phone.
- Clearly explain WHY it is better than the others.
- Mention why other strong phones were not selected.

OUTPUT FORMAT (STRICT JSON ONLY):
{{
  "best_offer": {{
    "name": "...",
    "monthly_price": number,
    "package": "...",
    "features": [...]
  }},
  "score_breakdown": {{
    "performance": "high/medium/low",
    "camera": "high/medium/low",
    "display": "high/medium/low",
    "value_for_money": "excellent/good/average"
  }},
  "reason": "Clear, professional explanation written for a real customer"
}}

DATA:
{offers_json}
"""

    try:
        model = genai.GenerativeModel("gemini-2.5-flash")
        response = model.generate_content(prompt)

        result = json.loads(response.text.strip())
        return result

    except Exception as e:
        print("⚠️ AI izbor nije uspeo:", e)
        # fallback: najbolji odnos cena/spec (najviše memorije + RAM za cenu)
        return {
            "best_offer": min(filtered_offers, key=lambda x: x["monthly_price"]),
            "reason": "AI nije dostupan – izabrana najpovoljnija ponuda po ceni."
        }

