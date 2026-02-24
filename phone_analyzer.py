import json
import re
import hashlib
from llm_client import call_ollama
from dotenv import load_dotenv

load_dotenv()
from Utils.semantic_search import semantic_search
from db.database import get_connection, search_offers_exact

# -------------------------------------------------
# BRAND ALIASI I PODRŠKA ZA MODELE
# -------------------------------------------------
BRAND_ALIASES = {
    "apple": ["iphone"],
    "samsung": ["samsung", "galaxy"],
    "xiaomi": ["xiaomi", "redmi", "poco"],
    "huawei": ["huawei"],
    "oneplus": ["oneplus"],
    "sony": ["sony", "xperia"],
    "motorola": ["motorola", "moto"],
    "nokia": ["nokia"],
    "oppo": ["oppo"],
    "realme": ["realme"]
}

# -------------------------------------------------
# BUSINESS LOGIC: Ekstrakcija korisničkih preferenci
# -------------------------------------------------
def extract_user_preferences(query: str) -> dict:
    #Parsira korisnički upit i vraća strukturirane preference.
    prefs: dict = {}
    prefs["raw_query"] = query

    # Cena: "do 9000 RSD"
    price_match = re.search(r"do\s*(\d+)\s*RSD", query, re.IGNORECASE)
    if price_match:
        prefs["max_price"] = int(price_match.group(1))

    # RAM: "8GB RAM" (ignorišemo storage kao 128GB)
    ram_match = re.search(r"(\d+)\s*GB\s*RAM", query, re.IGNORECASE)
    if ram_match:
        prefs["min_ram"] = int(ram_match.group(1))

    # Brend i model
    brand, model = _extract_brand_and_model(query)
    if brand:
        prefs["brand"] = brand
    if model:
        prefs["model"] = model.lower()

    return prefs


def _extract_brand_and_model(query: str):
    #Interni helper: izvlači brend i model iz upita.
    q = query.lower()
    detected_brand = None
    detected_model = None

    for brand, aliases in BRAND_ALIASES.items():
        for alias in aliases:
            if alias in q:
                detected_brand = brand.capitalize()
                model_match = re.search(rf"{alias}\s*([a-z0-9\-\+ ]{{1,20}})", q)
                if model_match:
                    detected_model = model_match.group(0).strip()
                break
        if detected_brand:
            break

    return detected_brand, detected_model


# -------------------------------------------------
# BUSINESS LOGIC: Filtriranje kandidata
# -------------------------------------------------
def filter_offers(offers: list, prefs: dict) -> list:
    #Filtrira listu ponuda na osnovu korisničkih preferenci.
    #Primenjuje hard filtere: cena, RAM, brend, i proveru broja modela.
    #Semantic Search je već rangirao po relevantnosti — mi samo eliminišemo
    #očigledne nepodudarnosti.
    filtered = []

    for offer in offers:
        try:
            price_ok = _check_price(offer, prefs)
            ram_ok = _check_ram(offer, prefs)
            brand_ok = _check_brand(offer, prefs)
            model_ok = _check_model(offer, prefs)

            if price_ok and ram_ok and brand_ok and model_ok:
                filtered.append(offer)

        except Exception as e:
            print(f"Error filtering offer '{offer.get('name', '?')}': {e}")
            continue

    return filtered


def _check_price(offer: dict, prefs: dict) -> bool:
    if "max_price" not in prefs:
        return True
    try:
        return int(offer.get("monthly_price", 0)) <= prefs["max_price"]
    except (ValueError, TypeError):
        return True


def _check_ram(offer: dict, prefs: dict) -> bool:
    if "min_ram" not in prefs:
        return True
    min_r = prefs["min_ram"]
    ram_values = []
    for f in offer.get("device_features", []):
        if "gb" in str(f).lower():
            m = re.search(r"(\d+)", str(f))
            if m:
                ram_values.append(int(m.group(1)))
    if ram_values:
        return max(ram_values) >= min_r
    return True  # Nema podataka o RAM-u -> ne eliminišemo


def _check_brand(offer: dict, prefs: dict) -> bool:
    if "brand" not in prefs:
        return True
    user_brand = prefs["brand"].lower()
    offer_text = (offer.get("brand", "") + " " + offer.get("name", "")).lower()
    aliases = BRAND_ALIASES.get(user_brand, [])
    return user_brand in offer_text or any(a in offer_text for a in aliases)


def _check_model(offer: dict, prefs: dict) -> bool:
    if "model" not in prefs:
        return True
    user_model = prefs["model"].lower()
    offer_name = offer.get("name", "").lower()

    # Provera broja modela: ako korisnik traži "16", telefon mora imati "16"
    # Ignorišemo velike brojeve (128, 256) koji su storage, ne model
    user_nums = [n for n in re.findall(r"(\d+)", user_model) if int(n) < 100]
    if user_nums:
        for num in user_nums:
            if num not in offer_name:
                return False
    return True


# -------------------------------------------------
# RAG: FORMATIRANJE PONUDA ZA LLM
# -------------------------------------------------
def _format_offers_for_llm(offers: list) -> str:
    #Formatira listu ponuda u čitljiv tekst za LLM prompt.
    #Svaka karakteristika je jasno označena kategorijom da model ne brka GB (storage) sa baterijom.
    lines = []
    for i, o in enumerate(offers, 1):
        name = o.get("name", "Nepoznat")
        price = o.get("monthly_price", 0)
        package = o.get("package_name", "") or o.get("package", "Mobilni paket")
        features = o.get("device_features", [])
        benefits = o.get("package_benefits", [])

        # Grupiši features po kategoriji da bi LLM tačno razumeo svaku spec
        ekran, kamera, memorija, baterija, procesor, ostalo = [], [], [], [], [], []
        for f in features:
            fl = str(f).lower()
            if any(k in fl for k in ["ekran", "inch", '"', "display", "hz", "x", "amoled", "oled", "lcd", "2736", "2796", "2622", "2868", "1170", "1200"]):
                ekran.append(f)
            elif any(k in fl for k in ["mp", "kamera", "camera", "blic", "zoom", "prednja", "glavna"]):
                kamera.append(f)
            elif any(k in fl for k in ["mah", "baterija", "battery"]):
                baterija.append(str(f).replace("Do ", "").replace("do ", ""))  # nikad ne sadrži GB
            elif any(k in fl for k in ["gb", "tb", "memorija", "storage", "ram", "rom", "sd"]):
                memorija.append(f)
            elif any(k in fl for k in ["procesor", "cpu", "core", "snapdragon", "helio", "bionic", "unisoc", "platforma"]):
                procesor.append(f)
            else:
                ostalo.append(f)

        spec_parts = []
        if ekran:    spec_parts.append(f"Ekran: {', '.join(str(e) for e in ekran[:2])}")
        if kamera:   spec_parts.append(f"Kamera: {', '.join(str(k) for k in kamera[:2])}")
        if memorija: spec_parts.append(f"Memorija/Storage: {', '.join(str(m) for m in memorija[:3])}")
        if baterija: spec_parts.append(f"Baterija: {', '.join(str(b) for b in baterija[:2])} (mAh)")
        if procesor: spec_parts.append(f"Procesor: {', '.join(str(p) for p in procesor[:2])}")
        if ostalo:   spec_parts.append(f"Ostalo: {', '.join(str(x) for x in ostalo[:2])}")

        ben_str = ", ".join(str(b) for b in benefits[:5]) if benefits else "nema podataka"

        block = (
            f"{i}. {name}\n"
            f"   - Cena: {price} RSD/mesec\n"
            f"   - Paket: {package}\n"
            f"   - Specifikacije:\n"
        )
        for s in spec_parts:
            block += f"       * {s}\n"
        block += f"   - Benefiti paketa: {ben_str}"
        lines.append(block)

    return "\n\n".join(lines)


# -------------------------------------------------
# RAG: LLM BIRA NAJBOLJU PONUDU
# -------------------------------------------------
def llm_select_best_offer(query: str, offers: list) -> dict:
    #Šalje filtrirane ponude LLM-u koji bira najboljeg kandidata i objašnjava zašto.
    if not offers:
        return {"best_offer": None, "reason": "Nema dostupnih ponuda."}

    offers_text = _format_offers_for_llm(offers)

    # Napravi listu validnih imena za model
    valid_names = "\n".join(f"- {o.get('name', '')}" for o in offers)

    prompt = f"""Ti si stručnjak za mobilne telefone i tarife u Srbiji. Na osnovu korisničkog upita i liste dostupnih ponuda, izaberi JEDNU NAJBOLJJU ponudu i daj detaljno obrazloženje.

<upit_korisnika>
{query}
</upit_korisnika>

<dostupne_ponude>
{offers_text}
</dostupne_ponude>

<vazno>
Jedina validna imena telefona koja smeš da izabereš su:
{valid_names}

NIKADA ne smeš da napišeš ime telefona koje nije na gornjoj listi!
</vazno>

<pravila_o_specifikacijama>
OBRAZLOŽENJE mora biti tehnički ispravno:
- GB se odnosi ISKLJUČIVO na memoriju ili storage (npr. "128GB memorije", "8GB RAM")
- BATERIJA se meri u mAh (npr. "5000mAh"), NIKAD u GB!
- MP se odnosi na kameru (megapixeli)
- Hz se odnosi na ekran (refresh rate)
- Ako podaci o bateriji nisu navedeni za telefon, NE POMINJEŠ bateriju!
</pravila_o_specifikacijama>

<pravila>
1. U NAJBOLJA: liniji napiši TAČNO ime telefona sa liste (kopiraj ga)
2. U OBRAZLOŽENJE: OBAVEZNO piši o ISTOM telefonu koji si izabrao — nikad o drugom!
3. Koristi srpski jezik
4. Ne spominji "listu", "dokument", "podatke" — piši kao stručnjak
5. Napiši DETALJNO obrazloženje od 7-8 rečenica
6. Pokrij: zašto je cena dobra, karakteristike ekrana, performanse procesora, kamera, memorija, paket — sve što imaš podataka
7. Koristi **bold** za ključne specifikacije
</pravila>

<format_odgovora>
NAJBOLJA: [tačno ime telefona sa liste]
OBRAZLOŽENJE: [detaljno stručno obrazloženje od 7-8 rečenica]
</format_odgovora>

<primer>
NAJBOLJA: Xiaomi Redmi Note 13
OBRAZLOŽENJE: Za korisnike koji traže **odličan odnos cene i kvaliteta**, Redmi Note 13 je jasna pobeda. **Kamera od 108MP** hvata izuzetno oštre detalje čak i u lošim uslovima osvetljenja. **Baterija od 5000mAh** bez problema podnosi ceo dan intenzivnog korišćenja. Ekran od **6.67 inča** sa AMOLED panelom i **120Hz** čini gledanje sadržaja pravim zadovoljstvom. Sa **8GB RAM-a** aplikacije rade brzo i bez sekanja. Paket uključuje neograničen internet što je idealno za svakodnevnu upotrebu.
</primer>

ZAPAMTI: GB = memorija/storage, mAh = baterija. Ne brci ove dve jedinice!"""

    raw = call_ollama(prompt, max_tokens=900, temperature=0.4)
    if raw:
        return _parse_llm_selection(raw, offers)
    return _fallback_selection(offers)


def _parse_llm_selection(raw_response: str, offers: list) -> dict:
    #Parsira LLM odgovor i pronalazi odabranu ponudu u listi.
    best_name: str | None = None
    reason = raw_response

    for line in raw_response.split("\n"):
        if line.strip().upper().startswith("NAJBOLJA:"):
            parts = line.split(":", 1)
            if len(parts) > 1:
                best_name = parts[1].strip()
        elif line.strip().upper().startswith("OBRAZLOŽENJE:"):
            idx = raw_response.find(line)
            if idx >= 0:
                try:
                    reason = raw_response[idx:].split(":", 1)[1].strip()
                except IndexError:
                    pass

    # Pronađi ponudu koja odgovara imenu
    best_offer = None
    if best_name:
        best_name_lower = best_name.lower().strip('"\' ')
        for o in offers:
            o_name = str(o.get("name", "")).lower()
            if best_name_lower in o_name or o_name in best_name_lower:
                best_offer = o
                break

    # Hallucination check: LLM izmislio telefon koji nije na listi → uzmi prvog iz liste
    if not best_offer:
        best_offer = offers[0]
        # Generiši pravu preporuku za stvarni telefon (ne pominjemo halucinirani model)
        actual_name = best_offer.get('name', 'Telefon')
        actual_price = best_offer.get('monthly_price', 0)
        actual_package = best_offer.get('package_name') or best_offer.get('package', 'Mobilni paket')
        actual_features = best_offer.get('device_features', [])
        feat_str = ", ".join(str(f) for f in actual_features[:5]) if actual_features else ""
        reason = (
            f"**{actual_name}** je naša preporuka za ovaj upit. "
            f"Cena od **{actual_price} RSD/mesec** uz paket **{actual_package}** "
            f"pruža odličan odnos cene i kvaliteta."
        )
        if feat_str:
            reason += f" Ovaj model nudi: {feat_str}."

    # Ciscenje odgovora od format-tag artefakata koje lokalni modeli kopiraju iz prompta
    reason = reason.strip()
    # Ukloni sve sto se pojavi posle prvog XML/format taga u odgovoru
    for artifact in ["</format", "</primer", "</pravila", "<primer", "<format", "<pravila", "ZAPAMTI:"]:
        if artifact.lower() in reason.lower():
            idx = reason.lower().find(artifact.lower())
            reason = reason[:idx].strip()

    forbidden_phrases = ["Tvoj tekst", "[Tvoj tekst]", "Ovde napiši", "Unesite obrazloženje"]
    for phrase in forbidden_phrases:
        if phrase.lower() in reason.lower():
            reason = reason.replace(phrase, "").replace("[]", "").strip()

    if not reason or len(reason) < 10:
        reason = f"Ovaj model ({best_offer.get('name')}) je odličan izbor na osnovu tvojih kriterijuma."
    if not reason.endswith((".", "!", "?")):
        reason += "."
    reason = reason.replace("NAJBOLJA:", "").strip()

    return {"best_offer": best_offer, "reason": reason}


def _fallback_selection(offers: list) -> dict:
    #Fallback kada LLM nije dostupan — vraća najjeftiniju ponudu.
    best = min(offers, key=lambda x: int(x.get("monthly_price", 0)))
    name = best.get("name", "Telefon")
    price = int(best.get("monthly_price", 0))
    package = best.get("package_name", "Mobilni paket")
    reason = (
        f"📱 **{name}** predstavlja odličan balans cene i kvaliteta. "
        f"💰 Cena od {price} RSD mesečno ga čini veoma isplativim izborom. "
        f"📦 Paket '{package}' dodatno povećava vrednost ponude. "
        f"💡 Preporučujemo ga kao pametan izbor za naredne 2 godine."
    )
    return {"best_offer": best, "reason": reason}


# -------------------------------------------------
# CACHE ZA ANALIZE
# -------------------------------------------------
def _cache_key(query: str) -> str:
    return hashlib.sha256(query.strip().lower().encode("utf-8")).hexdigest()


def _get_cached(query: str):
    key = _cache_key(query)
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT response_json FROM llm_cache WHERE query_hash = ?", (key,))
        row = cursor.fetchone()
        if row:
            return json.loads(row[0])
    except Exception:
        pass
    finally:
        conn.close()
    return None


def _set_cache(query: str, result):
    key = _cache_key(query)
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO llm_cache (query_hash, query_text, response_json) VALUES (?, ?, ?)",
            (key, query, json.dumps(result))
        )
        conn.commit()
    except Exception:
        pass
    finally:
        conn.close()


# -------------------------------------------------
# GLAVNA FUNKCIJA — ORCHESTRATOR
# -------------------------------------------------
def analyze_phone_request(query: str) -> dict:
    #Glavni ulaz: prima korisnički upit, vraća preporučene ponude i AI obrazloženje.
    
    #Tok:
    #1. Cache provera
    #2. Semantic Search (Pinecone vektori) -> top-K kandidati
    #3. filter_offers() -> eliminacija nepodudarnih ponuda
    #4. SQL Fallback (db.search_offers_exact) -> ako vektori nisu dali rezultat
    #5. LLM bira najboljeg kandidata
    
    # 1. Cache
    cached = _get_cached(query)
    if cached:
        return cached

    # 2. Semantic Search
    prefs = extract_user_preferences(query)
    candidates = semantic_search(query, top_k=20)
    filtered = filter_offers(candidates, prefs)

    # 3. SQL Fallback — ako semantic search nije dao rezultat za specifičan model/brend
    if not filtered and ("model" in prefs or "brand" in prefs):
        print(f"⚠️ Semantic search vratio 0 rezultata. Aktiviram SQL Fallback za: '{query}'")
        sql_results = search_offers_exact(
            brand=prefs.get("brand"),
            model=prefs.get("model")
        )
        if sql_results:
            filtered = filter_offers(sql_results, prefs)
            if filtered:
                print(f"✅ SQL Fallback pronašao {len(filtered)} ponuda.")

    # 4. Nema ništa ni posle fallback-a
    if not filtered and ("brand" in prefs or "model" in prefs):
        result = {
            "offers": [],
            "error": "NO_MATCH",
            "message": f"📱 Trenutno nemamo ponude za: {prefs.get('brand', '')} {prefs.get('model', '')}."
        }
        _set_cache(query, result)
        return result

    # Ako nema ni brend/model filtera, vrati sve semantic rezultate
    if not filtered:
        filtered = candidates

    # 5. LLM bira najboljeg
    llm_result = llm_select_best_offer(query, filtered)

    result = {
        "offers": filtered,
        "best_offer": llm_result["best_offer"],
        "reason_best_offer": llm_result["reason"]
    }

    _set_cache(query, result)
    return result
