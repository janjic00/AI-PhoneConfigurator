import streamlit as st
import requests

st.set_page_config(page_title="AI Phone Configurator", page_icon="📱")
st.title("📱 AI Phone Configurator (MCP)")

st.write("Unesi specifikacije telefona koje želiš, npr.:")
st.write('"Želim iPhone do 5000 RSD mesečno sa 128GB memorije i paket NEO 30"')

# Polje za unos korisnika
user_input = st.text_area("Specifikacije telefona", height=100)


# -----------------------------------------------------------
#   LEPŠI PRIKAZ PONUDE (link odmah ispod karakteristika)
# -----------------------------------------------------------
def render_offer(offer):
    """Lepši prikaz ponude — link odmah ispod karakteristika"""
    with st.container():
        st.markdown(f"### **📱 {offer['brand']} {offer['name']}**")

        # Cena i paket
        st.markdown(f"**💰 Cena:** {offer['monthly_price']} RSD/mesec")
        st.markdown(f"**📦 Paket:** {offer['package']}")

        # Karakteristike
        st.markdown("#### ⚡ Karakteristike")
        if "features" in offer and offer["features"]:
            for f in offer["features"]:
                st.markdown(f"- {f}")
        else:
            st.markdown("*Nema dodatnih karakteristika.*")

        # Link odmah ispod karakteristika
        st.markdown(f"\n**🔗 Link:** [Otvori ponudu]({offer['link']})")

        st.markdown("---")


# -----------------------------------------------------------
#   Dugme
# -----------------------------------------------------------
if st.button("Pronađi telefone"):
    if not user_input.strip():
        st.warning("Unesi specifikacije!")
    else:
        with st.spinner("⏳ Pozivam AI server..."):
            try:
                response = requests.post(
                    "http://localhost:8000/tool/phone_request_tool",
                    json={"query": user_input}
                )
                data = response.json()

                if (
                    "offers_text" in data
                    and "best_offer_text" in data
                    and "reason_best_offer" in data
                ):
                    # Sve ponude
                    st.markdown("### 📌 Ponude:")

                    if "raw_json" in data and "offers" in data["raw_json"]:
                        for offer in data["raw_json"]["offers"]:
                            render_offer(offer)

                    # Najbolja ponuda
                    if "raw_json" in data and "best_offer" in data["raw_json"]:
                        st.subheader("🏆 Najbolja ponuda:")
                        st.success("")
                        render_offer(data["raw_json"]["best_offer"])

                    # Razlog
                    st.markdown(f"**💡 Razlog:** {data['reason_best_offer']}")

                else:
                    st.json(data)

            except Exception as e:
                st.error("Došlo je do greške prilikom poziva MCP servera.")
                st.text(str(e))
