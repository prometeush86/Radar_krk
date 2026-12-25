import os
import requests

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

# Współrzędne Balic (EPKK), promień 45 mil morskich (~83 km)
URL = "https://api.adsb.lol/v2/point/50.077/19.784/45"

# Szukane typy samolotów
DOKLADNE_TYPY = {"C17", "A400"}
PREFIKSY_TYPOW = ("B74", "E3")

r = requests.get(URL, timeout=15).json()

for ac in r.get("ac", []):
    typ = str(ac.get("t", "")).upper()
    alt = ac.get("alt_baro")
    baro_rate = ac.get("baro_rate", 0)

    # Sprawdzenie czy to jeden z poszukiwanych samolotów
    pasuje_typ = (typ in DOKLADNE_TYPY) or typ.startswith(PREFIKSY_TYPOW)

    # Warunek wysokości (< 20000 ft) i zniżania (baro_rate < -100)
    if pasuje_typ and isinstance(alt, int) and alt < 20000 and baro_rate < -100:
        callsign = ac.get("flight", "Brak").strip()
        hex_code = ac.get("hex", "")
        link = f"https://globe.adsbexchange.com/?icao={hex_code}"

        msg = (
            f"✈️ Alert EPKK (zniżanie)!\n"
            f"Typ: {typ} ({callsign})\n"
            f"Wysokość: {alt} ft\n"
            f"Zniżanie: {baro_rate} ft/min\n"
            f"Mapa: {link}"
        )

        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": msg},
            timeout=10
        )
