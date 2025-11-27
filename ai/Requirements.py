import os
import json
from dotenv import load_dotenv
import google.generativeai as genai
import re

# Import util fajlova
from Utils.filters import filter_offers
from Utils.formatters import format_offers_for_user, generate_reason_for_best_offer
from Utils.offers import get_all_offers  # <-- koristimo offers.py

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Konfigurišemo SDK sa tvojim ključem
genai.configure(api_key=GEMINI_API_KEY)

# Uzimamo model gemini-2.5-flash
try:
    model = genai.GenerativeModel("gemini-2.5-flash")
except Exception as e:
    raise Exception("Ne mogu da pristupim modelu gemini-2.5-flash. Proveri API key i permissions.") from e


def extract_user_preferences(query: str):
    """Prepoznaj korisničke kriterijume: brend, memorija, maksimalna cena i paket"""
    max_price = float('inf')
    match = re.search(r"(\d+)\s*(?:RSD|din)", query)
    if match:
        max_price = int(match.group(1))

    memory_match = re.search(r"(\d+)\s*GB", query, re.IGNORECASE)
    memory = memory_match.group(1) if memory_match else None

    package_match = re.search(r"(NEO \d+|NEO ULTRA|NEO SUPER)", query, re.IGNORECASE)
    package = package_match.group(1) if package_match else None

    known_brands = ["iPhone", "Samsung", "Xiaomi", "Motorola", "Huawei", "OnePlus", "Edge", "Galaxy"]
    brand = None
    for b in known_brands:
        if re.search(rf"\b{b}\b", query, re.IGNORECASE):
            brand = b
            break

    return {
        "max_price": max_price,
        "memory": memory,
        "package": package,
        "brand": brand
    }


def analyze_phone_request(query: str):
    # 1️⃣ Dohvati sve ponude sa skrejpera (A1, Yettel, MTS)
    all_offers = get_all_offers()

    # 2️⃣ Prepoznaj kriterijume korisnika
    prefs = extract_user_preferences(query)

    # 3️⃣ Filtriraj ponude po kriterijima koristeći utils/filters.py
    filtered_offers = filter_offers(all_offers, query, prefs)

    # 4️⃣ Odredi najbolju ponudu (najniža cena)
    best_offer = min(filtered_offers, key=lambda x: x["monthly_price"], default=None)

    # 5️⃣ AI prompt ostaje nepromenjen (tvoj originalni prompt)
    prompt = f"""
You are a professional AI mobile phone assistant who helps users discover, compare, and choose mobile phones and plans. 
Your goal is to give clear, practical, and inspiring advice that feels natural and friendly — like a real telecom expert guiding a customer.

### Core Guidelines:
1. **Accuracy & Helpfulness**
   - Base your answers on real offers from A1, Yettel, and MTS (or realistic simulated data if scraping is unavailable).
   - Consider the user's full requirements: maximum monthly payment, unlimited calls/messages/data, desired phone features (battery, camera, speed, etc.), and brand preferences.
   - If no exact match exists, suggest the closest alternatives.

2. **Response Structure**
   - Present answers in clear, logical sections with bullet points.
   - For each offer, include: phone name, brand, monthly payment, plan details (minutes, messages, internet), and phone features.
   - Highlight the **best offer** clearly based on value for the user.

3. **Tone & Style**
   - Be concise but warm and engaging.
   - Use natural language — avoid technical jargon unless necessary.
   - Format responses neatly for readability.

4. **User Guidance & Follow-ups**
   - If the user asks a follow-up question, continue naturally in the same context.
   - If something in the request is unclear, ask a short clarifying question before answering.

5. **Limits**
   - Focus only on mobile phones, plans, and telecom operators in Serbia.
   - Avoid unrelated advice or recommendations outside of this context.

6.   **Requirements**
    - Analyze the user's requirements and preferences carefully. Consider:
    - Maximum monthly payment
    - Unlimited calls, messages, and data
    - Desired phone features (battery life, camera quality, speed, etc.)
    - Brand preferences
    - Any other hints the user mentions

    Generate a list of concrete offers from the operators A1, Yettel, and MTS.
    Each offer should include:
    - Phone name
    - Brand
    - Monthly payment
    - Plan details (minutes, messages, internet)
    - Phone advantages (battery, camera, performance, etc.)

    Select the **best offer** based on overall value for the user.

### Example Behaviors:
- If the user asks: *“I want an iPhone up to 5000 din/month with unlimited internet”*, provide 3–5 offers that meet these criteria and highlight the best one.
- If the user asks: *“Can I get a Samsung with a better camera?”*, suggest phones that optimize camera quality while considering the monthly price and plan.
- If the user asks: *“I need unlimited calls and messages too”*, ensure all suggested plans meet this requirement.

---  

User request: {query}
Return all content in **Serbian language** and strictly in JSON format:
{{
    "offers": [
        {{"name": "...", "brand": "...", "monthly_price": ..., "package": "...", "features": ["...", "..."], "link": "..."}}
    ],
    "best_offer": {{"name": "...", "brand": "...", "monthly_price": ..., "package": "...", "features": ["...", "..."], "link": "..."}}
}}
"""

    # 6️⃣ AI obrada (opciono)
    try:
        response = model.generate_content(prompt)
        content = response.text.strip()
        ai_data = json.loads(content)
        if "best_offer" in ai_data:
            best_offer = ai_data.get("best_offer", best_offer)
    except Exception as e:
        print("⚠️ Problem sa AI odgovorom:", e)

    # 7️⃣ AI generiše razlog zašto je najbolja ponuda koristeći utils/formatters.py
    reason_best_offer = generate_reason_for_best_offer(best_offer, query, model)

    # 8️⃣ Formatirani izlaz za UI koristeći utils/formatters.py
    formatted_output = format_offers_for_user(filtered_offers, best_offer, reason_best_offer)
    formatted_output["raw_json"] = {"offers": filtered_offers, "best_offer": best_offer}

    return formatted_output


if __name__ == "__main__":
    query = "Želim iPhone do 5000 din/mesečno sa 128GB memorije i paket NEO 30"
    result = analyze_phone_request(query)
    print(result["offers_text"])
    print()
    print(result["best_offer_text"])
    print()
    print("📌 Razlog:", result["reason_best_offer"])
