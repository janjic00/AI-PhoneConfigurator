# llm_client.py
# Svrha: LLM wrapper — koristi lokalni Ollama (llama3.2:3b).

import requests
import time


# -------------------------------------------------
# Konfiguracija
# -------------------------------------------------
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3.2:1b"


def call_ollama(prompt: str, max_tokens: int = 500, temperature: float = 0.2) -> str | None:
    
    # Poziva lokalni Ollama LLM i vraća generisani tekst.

    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "top_p": 0.9,
            "num_predict": max_tokens
        }
    }

    for attempt in range(2):
        try:
            response = requests.post(OLLAMA_URL, json=payload, timeout=300)
            if response.status_code == 200:
                text = response.json().get("response", "").strip()
                if text:
                    return text
                print("⚠️ Ollama vratio prazan odgovor.")
            else:
                print(f"⚠️ Ollama HTTP {response.status_code}")
        except requests.exceptions.Timeout:
            print(f"⚠️ Ollama timeout (pokušaj {attempt + 1}/2) — model se učitava ili skida...")
            time.sleep(5)
        except requests.exceptions.ConnectionError:
            print("❌ Ollama nije pokrenut! Pokreni: ollama serve")
            return None
        except Exception as e:
            print(f"⚠️ Ollama greška: {e}")
            time.sleep(2)

    return None


# -------------------------------------------------
# Test
# -------------------------------------------------
if __name__ == "__main__":
    result = call_ollama("Reci 'Zdravo!' na srpskom. Jedna rečenica.")
    if result:
        print(f"✅ Ollama odgovara: {result}")
    else:
        print("❌ Ollama nije odgovorio. Proveri da li je pokrenut (ollama serve).")
