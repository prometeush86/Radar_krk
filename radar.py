import os
import requests

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]
URL = "https://api.adsb.lol/v2/point/50.077/19.784/80"

r = requests.get(URL, timeout=15).json()

for ac in r.get("ac", []):
    typ = str(ac.get("t", "Brak")).upper()
    alt = ac.get("alt_baro")
    baro_rate = ac.get("baro_rate", 0)

    if isinstance(alt, int) and alt < 20000 and baro_rate < -100:
        callsign = ac.get("flight", "Brak").strip()
        hex_code = ac.get("hex", "")
        link = f"https://globe.adsbexchange.com/?icao={hex_code}"
        msg = f"TEST EPKK! {typ} ({callsign})\nWysokosc: {alt} ft\nZnizanie: {baro_rate} ft/min\n{link}"
        requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": CHAT_ID, "text": msg},
            timeout=10
        )
