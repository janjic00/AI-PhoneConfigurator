import streamlit as st
import re
import json
from Utils.semantic_search import semantic_search
from phone_analyzer import extract_user_preferences, filter_offers, llm_select_best_offer
from db.database import get_offers_by_price

# -----------------------------------------------------------
# PAGE SETUP
# -----------------------------------------------------------
st.set_page_config(page_title="AI Phone Configurator", page_icon="📱")
st.title("📱 AI Phone Configurator")

st.write("Unesi specifikacije telefona koje želiš, npr.:")
st.write('"Želim telefon sa dobrom kamerom do 5000 RSD mesečno, 128GB memorije i 5000 mAh baterije"')

user_input = st.text_area("Specifikacije telefona", height=100)

# -----------------------------------------------------------
# NORMALIZACIJA (OSTAJE ISTA)
# -----------------------------------------------------------
def normalize_feature(text):
    text = text.lower()
    prefixes = [
        r"^kamera\s*-\s*kamera\s*prednja\s*:\s*",
        r"^kamera\s*-\s*kamera\s*zadnja\s*:\s*",
        r"^kamera\s*prednja\s*:\s*",
        r"^kamera\s*zadnja\s*:\s*",
        r"^kamera\s*-\s*",
        r"^kamera\s*:\s*",
        r"^blic\s*:\s*",
        r"^memorija\s*-\s*",
        r"^interna memorija\s*:\s*",
        r"^radna memorija\s*:\s*",
        r"^ram\s*:\s*",
        r"^memorijska kartica\s*:\s*",
        r"^ekran\s*-\s*",
        r"^ekran\s*:\s*",
        r"^baterija\s*:\s*",
        r"^osnovne karakteristike\s*-\s*",
        r"^platforma\s*:\s*",
        r"^rezolucija\s*:\s*",
        r"^tip ekrana\s*:\s*",
        r"^ekran dijagonala\s*:\s*",
    ]
    for p in prefixes:
        text = re.sub(p, "", text)
    return text.strip().capitalize()


def normalize_camera(text):
    text = text.lower()
    prefixes = [
        r"^kamera\s*-\s*kamera\s*prednja\s*:\s*",
        r"^kamera\s*-\s*kamera\s*zadnja\s*:\s*",
        r"^kamera\s*prednja\s*:\s*",
        r"^kamera\s*zadnja\s*:\s*",
        r"^kamera\s*-\s*",
        r"^kamera\s*:\s*",
    ]
    for p in prefixes:
        text = re.sub(p, "", text)
    return text.strip().upper()

# -----------------------------------------------------------
# PRIKAZ JEDNE PONUDE (KONAČNA VERZIJA SA SVIM DETALJIMA)
# -----------------------------------------------------------
def render_offer(offer):
    st.markdown(f"## 📱 {offer['name']}")
    st.markdown(f"💰 Cena: {offer['monthly_price']} RSD / mesec")

    # ✅ PRAVO IME PAKETA ZA SVE OPERATERE
    package_name = offer.get("package_name") or offer.get("package") or "Mobilni paket"
    operator = offer.get("brand", "").lower()
    
    # ✅ OČISTI BPO_ PREFIKS IZ NAZIVA PAKETA (A1 specifično)
    if package_name.startswith("BPO_"):
        package_name = package_name[4:]  # Ukloni "BPO_" prefix
    
    # Zameni underscore sa razmakom ako postoji
    package_name = package_name.replace("_", " ").strip()
    
    # ✅ DEFINIŠI is_yettel ODMAH NAKON operator-a
    is_yettel = "yettel" in operator or "yettel" in package_name.lower()
    
    # Fallback samo ako je potpuno prazno
    if not package_name or package_name.lower() == "mobilni paket":
        benefits = offer.get("package_benefits", [])
        found_in_benefits = False
        
        if benefits and isinstance(benefits, list):
            for b in benefits:
                b_str = str(b).strip()
                if any(op in b_str.lower() for op in ["yettel", "a1", "bpo", "neo", "super", "mts", "telenor"]):
                    if "rsd" not in b_str.lower() and len(b_str) > 3:
                        package_name = b_str
                        found_in_benefits = True
                        break
        
        if not found_in_benefits:
            if "a1" in operator:
                package_name = "A1 Paket"
            elif "yettel" in operator:
                package_name = "Yettel Paket"
    
    st.markdown(f"📦 Paket: **{package_name}**")

    # ✅ PRIKAZ package_benefits SAMO ZA NE-YETTEL PONUDE
    if offer.get("package_benefits") and not is_yettel:
        st.markdown("📡 **Šta paket uključuje:**")
        seen = set()
        for b in offer["package_benefits"]:
            b_clean = b.strip()
            if not b_clean or b_clean.lower() == "saznaj više":
                continue
            if package_name.lower() == b_clean.lower() or "rsd" in b_clean.lower():
                continue
            # Preskoči stringove koji su samo brojevi sa decimalnom tačkom ili zarezom
            if re.match(r'^[\d.,]+$', b_clean):
                continue
            # Preskoči ako je previše kratko (manje od 3 karaktera) i nije smislen tekst
            if len(b_clean) < 3:
                continue
            if b_clean not in seen:
                st.markdown(f"- {b_clean}")
                seen.add(b_clean)

    #  PRIKAZ package_extra_details ZA YETTEL I A1
    if is_yettel or "a1" in operator:
        extra_details = offer.get("package_extra_details", [])
        if extra_details and isinstance(extra_details, list):
            #  DODATA KLJUČNA REČ "izaberi" ZA HVATANJE LINIJE O STRIMING USLUGAMA
            keywords = ["internet", "minuti", "sms", "roaming", "aplikacije", "digitalne usluge", "eco bonus", "mesečna", "neograničen", "izaberi", "hbo", "deezer", "gb", "mreži"]
            
            #  PRVO: Očisti i filtriraj listu
            cleaned_details = []
            for item in extra_details:
                clean = item.strip()
                if not clean or len(clean) > 150:
                    continue
                # Filtriraj numeričke artifakte (npr. "3.999", "1.499")
                if re.match(r'^[\d.,]+$', clean):
                    continue
                # Preskoči Safe Net liniju za Yettel
                if is_yettel and "poseti yettel aplikaciju" in clean.lower():
                    continue
                cleaned_details.append(clean)
            
            # ✅ DRUGO: Spoji fragmente koji pripadaju istom benefitu
            # Linije koje počinju sa malim slovom, "u ", "sa ", "za ", "i ", "+" su nastavak prethodne
            merged_details = []
            for detail in cleaned_details:
                # Proveri da li je ovo nastavak prethodne linije
                is_continuation = False
                if merged_details:
                    first_char = detail[0] if detail else ''
                    # Nastavak ako počinje malim slovom ili specifičnim predlozima
                    if first_char.islower():
                        is_continuation = True
                    elif detail.lower().startswith(("u ", "sa ", "za ", "i ", "+ ", "do ")):
                        is_continuation = True
                
                if is_continuation and merged_details:
                    # Spoji sa prethodnom linijom
                    merged_details[-1] = merged_details[-1] + " " + detail
                else:
                    merged_details.append(detail)
            
            # ✅ TREĆE: Filtriraj po dužini i ključnim rečima
            important_details: list[str] = []
            min_len = 5 if "a1" in operator else 15
            
            # ✅ Lista nepotpunih fragmenata koji se završavaju predlogom
            incomplete_endings = (" za", " sa", " u", " do", " i", " na", " od")
            
            for detail in merged_details:
                if len(detail) < min_len:
                    continue
                # ✅ Preskoči nepotpune fragmente koji se završavaju predlogom (npr. "Net za")
                if len(detail) < 15 and detail.lower().endswith(incomplete_endings):
                    continue
                # Za A1 prikazujemo sve što je prošlo filter dužine, za Yettel tražimo keywords
                if "a1" in operator or any(kw in detail.lower() for kw in keywords):
                    if detail not in important_details:
                        important_details.append(detail)
            
            if important_details:
                st.markdown("📡 **Šta paket uključuje:**")
                for detail in important_details[:10]:
                    if ":" in detail and is_yettel:
                        key, val = detail.split(":", 1)
                        st.markdown(f"- **{key.strip()}:** {val.strip()}")
                    else:
                        st.markdown(f"- {detail}")
                st.markdown("")

    # ✅ KARAKTERISTIKE – BEZ IZMENA (VEĆ RADI PERFECT)
    device_features: list[str] = []
    
    raw_df = offer.get("device_features")
    if raw_df:
        if isinstance(raw_df, list):
            device_features = [str(f).strip() for f in raw_df if f and str(f).strip()]
        elif isinstance(raw_df, str):
            try:
                parsed = json.loads(raw_df)
                if isinstance(parsed, list):
                    device_features = [str(f).strip() for f in parsed if f and str(f).strip()]
                elif isinstance(parsed, dict) and "device_features" in parsed:
                    df_list = parsed["device_features"]
                    if isinstance(df_list, list):
                        device_features = [str(f).strip() for f in df_list if f and str(f).strip()]
            except:
                lines = [line.strip() for line in raw_df.split('\n') if line.strip() and len(line.strip()) > 3]
                device_features = lines[:20]
    
    if not device_features:
        raw_feats = offer.get("features")
        if raw_feats:
            if isinstance(raw_feats, list):
                device_features = [str(f).strip() for f in raw_feats if f and str(f).strip()]
            elif isinstance(raw_feats, dict):
                df_list = raw_feats.get("device_features", [])
                if isinstance(df_list, list):
                    device_features = [str(f).strip() for f in df_list if f and str(f).strip()]
            elif isinstance(raw_feats, str):
                try:
                    parsed = json.loads(raw_feats)
                    if isinstance(parsed, list):
                        device_features = [str(f).strip() for f in parsed if f and str(f).strip()]
                    elif isinstance(parsed, dict):
                        df_list = parsed.get("device_features", [])
                        if isinstance(df_list, list):
                            device_features = [str(f).strip() for f in df_list if f and str(f).strip()]
                except:
                    lines = [line.strip() for line in raw_feats.split('\n') if line.strip() and len(line.strip()) > 5 and not line.strip().startswith('{')]
                    device_features = lines[:20]
    
    device_features = [str(f) for f in device_features if f and len(str(f)) > 3]
    # Ukloni egzaktne duplikate (čuva redosled)
    device_features = list(dict.fromkeys(device_features))
    
    grouped = {
        "📺 Ekran": set(),
        "📸 Kamera": set(),
        "💾 Memorija": set(),
        "🔋 Baterija": set(),
        "🧠 Platforma": set()
    }

    for f in device_features:
        fl = f.lower()
        clean_f = f.strip()
        
        if "ekran" in fl or "rezolucija" in fl or "inch" in fl or "oled" in fl or "amoled" in fl or "super retina" in fl or "xdr" in fl or "display" in fl:
            grouped["📺 Ekran"].add(normalize_feature(clean_f))
        elif "kamera" in fl or "camera" in fl or "mp" in fl or "megapiksel" in fl or "megapixel" in fl:
            grouped["📸 Kamera"].add(normalize_camera(clean_f))
        elif "ram" in fl or "interna" in fl or "memorija" in fl or "storage" in fl or ("gb" in fl and "internet" not in fl and "minut" not in fl):
            grouped["💾 Memorija"].add(normalize_feature(clean_f))
        elif "mah" in fl or "baterija" in fl or "battery" in fl or "akumulator" in fl:
            grouped["🔋 Baterija"].add(normalize_feature(clean_f))
        elif "cpu" in fl or "chip" in fl or "platforma" in fl or "procesor" in fl or "hexa" in fl or "core" in fl or "snapdragon" in fl or "a1" in fl or "apple" in fl:
            grouped["🧠 Platforma"].add(normalize_feature(clean_f))

    st.markdown("⚡ **Karakteristike:**")
    has_content = False
    
    for title, items in grouped.items():
        if items:
            # Semantička deduplikacija: ukloni kraće stavke koje su sadržane u dužim
            # Primer: "8gb" + "8gb ram" → samo "8gb ram"
            sorted_items = sorted(items, key=len, reverse=True)
            deduped = []
            for candidate in sorted_items:
                candidate_lower = candidate.lower()
                # Zadrži samo if nijedna već prihvaćena stavka ne sadrži ovu kao substring
                already_covered = any(candidate_lower in accepted.lower() for accepted in deduped)
                if not already_covered:
                    deduped.append(candidate)
            deduped = sorted(deduped)

            has_content = True
            st.markdown(f"**{title}**")
            for item in deduped:
                st.markdown(f"- {item}")
    
    if not has_content and device_features:
        has_content = True
        st.markdown("**Dodatne karakteristike:**")
        for f in device_features[:12]:
            st.markdown(f"- {f}")
    
    if not has_content:
        st.markdown("⚠️ Karakteristike nisu dostupne u ovoj ponudi.")
    
    st.markdown(f"[🔗 Otvori ponudu]({offer.get('link', '#')})")
    st.markdown("---")

# -----------------------------------------------------------
# DUGME ZA PRETRAGU
# -----------------------------------------------------------
if st.button("Pronađi telefone"):
    if not user_input.strip():
        st.warning("Unesi specifikacije!")
    else:
        with st.spinner("🔍 Tražim ponude u bazi..."):
            raw_offers = semantic_search(user_input, top_k=10)

        if not raw_offers:
            st.warning("📱 Trenutno nemamo ponude koje odgovaraju tvom zahtevu.")
        else:
            prefs = extract_user_preferences(user_input)
            max_price = prefs.get("max_price")
            has_brand_or_model = "brand" in prefs or "model" in prefs

            # Ako korisnik traži po ceni (bez specifičnog brenda/modela)
            # → uvek koristi SQL pretragu koja je pouzdanija za budget upite
            if max_price and not has_brand_or_model:
                filtered_offers = get_offers_by_price(max_price=max_price, limit=20)

                if not filtered_offers:
                    # Nema ni u bazi za taj budžet — prikaži najjeftinije
                    db_cheapest = get_offers_by_price(max_price=None, limit=10)
                    min_price = db_cheapest[0].get("monthly_price", 0) if db_cheapest else 0
                    st.info(
                        f"ℹ️ Nema ponuda do **{max_price} RSD/mesec** u bazi. "
                        f"Najjeftinija dostupna ponuda je od **{min_price} RSD/mesec**. "
                        f"Prikazujem najpovoljnije opcije:"
                    )
                    filtered_offers = db_cheapest
            else:
                # Standardni tok: semantic search + filteri (brend, model, RAM...)
                filtered_offers = filter_offers(raw_offers, prefs) if prefs else raw_offers[:5]

                if not filtered_offers:
                    if has_brand_or_model:
                        st.warning(
                            "📱 Nema ponuda za traženi upit.\n\n"
                            "👉 Pokušaj sa višom cenom ili opštijim zahtevom."
                        )
                        st.stop()
                    else:
                        filtered_offers = raw_offers  # Vrati sve semantic rezultate

            st.success(f"Pronađeno {len(filtered_offers)} ponuda")
            st.markdown("📌 **Ponuđene opcije**")

            for o in filtered_offers:
                render_offer(o)

            with st.spinner("🤖 AI analizira sve ponude i bira najbolju..."):
                # KORISTI SAMO TOP 3 PONUDE ZA LLM (radi brzine)
                top_3_offers = filtered_offers[:3]
                llm_result = llm_select_best_offer(user_input, top_3_offers)
                best_offer = llm_result["best_offer"]
                reason = llm_result["reason"]

            st.markdown("# 🏆 **Najbolja ponuda (AI izbor)**")
            render_offer(best_offer)

            st.markdown("💡 **Zašto je ovo najbolji izbor?**")
            if reason:
                st.write(reason)
            else:
                st.write(
                    "AI trenutno nije dostupan za objašnjenje, "
                    "ali ponuda je odabrana na osnovu najboljeg odnosa cene i karakteristika."
                )