from .filters import *  # po potrebi, ako koristiš
import google.generativeai as genai

def format_offers_for_user(filtered_offers, best_offer, reason_best_offer):
    """Vraća lepši izlaz za UI"""
    offers_lines = []
    if filtered_offers:
        for i, o in enumerate(filtered_offers, 1):
            line = f"{i}. {o['name']} ({o['brand']})\n   Cena: {o['monthly_price']} RSD/mesec\n   Paket: {o['package']}\n   Link: {o['link']}\n   ⚡ Karakteristike: {', '.join(o['features'])}"
            offers_lines.append(line)
        offers_text = "📱 Ponude:\n" + "\n".join(offers_lines)
    else:
        offers_text = "📱 Ponude:\nNema ponuda"

    if best_offer:
        best_offer_text = f"🏆 Najbolja ponuda:\n{best_offer['name']} ({best_offer['brand']}) - {best_offer['monthly_price']} RSD/mesec\nPaket: {best_offer['package']}\nLink: {best_offer['link']}\n⚡ Karakteristike: {', '.join(best_offer['features'])}"
    else:
        best_offer_text = "🏆 Najbolja ponuda:\nNema najbolje ponude"
        reason_best_offer = "Nema razloga"

    return {
        "offers_text": offers_text,
        "best_offer_text": best_offer_text,
        "reason_best_offer": reason_best_offer
    }


def generate_reason_for_best_offer(best_offer, user_query, model):
    """Koristi AI da generiše reason_best_offer"""
    if not best_offer:
        return "Nema ponuda koje odgovaraju kriterijumima korisnika."

    prompt_reason = f"""
User je poslao zahtev: "{user_query}"
Ponuda koja je najbolja: {best_offer['name']} ({best_offer['brand']}) - {best_offer['monthly_price']} RSD/mesec, paket: {best_offer['package']}.
Objasni korisniku, u jednoj ili dve rečenice, zašto je ovo najbolja ponuda za njega prema njegovim kriterijumima.
Vrati odgovor isključivo kao čitljiv tekst na srpskom jeziku.
"""
    try:
        response = model.generate_content(prompt_reason)
        reason = response.text.strip()
    except Exception as e:
        print("⚠️ Problem sa AI generisanjem razloga:", e)
        reason = "Ovaj telefon je najbolje rešenje na osnovu unetih kriterijuma."
    return reason
