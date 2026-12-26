import math
import os
import requests

# --- KONFIGURACJA ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")

EPKK_LAT = 50.0777
EPKK_LON = 19.7848
RADIUS_NM = 100
MAX_ALT_FT = 20000
MIN_DESCENT_RATE = -100  # baro_rate < -100 ft/min

HEADERS = {"User-Agent": "RadarEPKK/1.0"}

# Wykluczone typy (CASA, Bryza)
EXCLUDED_TYPES = {"C295", "M28"}

# Dozwolone typy: wojskowe, tankowce, AWACS/zwiad, duże/nietypowe cargo i cywilne + Dreamlinery
TARGET_TYPES = {
    # Ciężkie i średnie wojskowe / transportowe
    "C17",    # C-17 Globemaster III
    "A400",   # Airbus A400M Atlas
    "C130",   # C-130 Hercules
    "C30J",   # C-130J Super Hercules
    "L100",   # L-100 (cywilny/cargo Hercules)
    "C27J",   # C-27J Spartan
    "C5M",    # C-5M Super Galaxy
    "C2",     # Kawasaki C-2
    "IL76",   # Ił-76

    # AWACS / wczesne ostrzeganie / zwiad
    "E3TF",   # E-3A/F AWACS
    "E3CF",   # E-3CF AWACS
    "E737",   # E-7 Wedgetail
    "R135",   # RC-135 Rivet Joint
    "E8",     # E-8 JSTARS
    "P8",     # P-8 Poseidon

    # Cysterny (tankowce)
    "K35R",   # KC-135 Stratotanker
    "KC46",   # KC-46 Pegasus
    "KC10",   # KC-10 Extender
    "IL78",   # Ił-78

    # Antonovy
    "A124",   # An-124 Rusłan
    "AN12",   # An-12
    "AN26",   # An-26
    "AN32",   # An-32
    "AN72",   # An-72

    # Boeing 747 (wszystkie wersje)
    "B742", "B743", "B744", "B748", "B74F", "B74S", "BLCF",

    # Dreamlinery
    "B788", "B789", "B78X",

    # Inne duże / nietypowe cywilne i cargo
    "A388",   # Airbus A380
    "A342", "A343", "A346",  # Airbus A340
    "A3ST", "A337",          # Airbus Beluga / BelugaXL
    "B772", "B77W", "B77L",  # Boeing 777
    "B763", "B764",          # Boeing 767
    "MD11",                  # McDonnell Douglas MD-11
    "A310",                  # Airbus A310
}


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def get_destination(callsign):
    if not callsign:
        return "BRAK"
    url = f"https://api.adsbdb.com/v0/callsign/{callsign.strip()}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=5)
        if r.status_code == 200:
            route = r.json().get("response", {}).get("flightroute", {})
            dest = route.get("destination", {})
            icao = dest.get("icao_code")
            if icao:
                return icao
    except Exception as e:
        print(f"   [Trasa] Błąd dla {callsign}: {e}")
    return "UNKNOWN"


def get_photo(hex_code, reg=None):
    browser_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }

    # 1. planespotters.net (hex -> reg)
    ps_urls = []
    if hex_code:
        ps_urls.append(f"https://api.planespotters.net/pub/photos/hex/{hex_code}")
    if reg:
        ps_urls.append(f"https://api.planespotters.net/pub/photos/reg/{reg}")

    for url in ps_urls:
        try:
            r = requests.get(url, headers=browser_headers, timeout=5)
            if r.status_code == 200:
                photos = r.json().get("photos", [])
                if photos:
                    return (
                        photos[0].get("thumbnail_large", {}).get("src")
                        or photos[0].get("thumbnail", {}).get("src")
                    )
            else:
                print(f"   [Foto PS] HTTP {r.status_code} dla {url}")
        except Exception as e:
            print(f"   [Foto PS] Błąd dla {url}: {e}")

    # 2. airport-data.com (hex -> reg)
    ad_urls = []
    if hex_code:
        ad_urls.append(f"https://airport-data.com/api/ac_thumb.json?m={hex_code}&n=1")
    if reg:
        ad_urls.append(f"https://airport-data.com/api/ac_thumb.json?r={reg}&n=1")

    for url in ad_urls:
        try:
            r = requests.get(url, headers=browser_headers, timeout=5)
            if r.status_code == 200:
                data = r.json().get("data", [])
                if data and data[0].get("image"):
                    return data[0]["image"]
        except Exception as e:
            print(f"   [Foto AD] Błąd dla {url}: {e}")

    return None


def send_telegram(caption, photo_url=None):
    if not TELEGRAM_TOKEN or not CHAT_ID:
        print("BŁĄD: Brak TELEGRAM_TOKEN lub CHAT_ID w Secrets!")
        return

    if photo_url:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
        payload = {
            "chat_id": CHAT_ID,
            "photo": photo_url,
            "caption": caption,
            "parse_mode": "HTML",
        }
    else:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": caption,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }

    try:
        r = requests.post(url, data=payload, timeout=10)
        print(f"   -> Wysłano na Telegram, status: {r.status_code}")
        if r.status_code != 200:
            print(f"   -> Odpowiedź Telegrama: {r.text[:200]}")
    except Exception as e:
        print(f"   -> Błąd wysyłki na Telegram: {e}")


def main():
    url = f"https://api.adsb.lol/v2/lat/{EPKK_LAT}/lon/{EPKK_LON}/dist/{RADIUS_NM}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if r.status_code != 200:
            print(f"Błąd api.adsb.lol: HTTP {r.status_code} | {r.text[:200]}")
            return
        aircraft_list = r.json().get("ac", [])
    except Exception as e:
        print(f"Błąd połączenia z api.adsb.lol: {e}")
        return

    print(f"Znaleziono samolotów w promieniu {RADIUS_NM} NM: {len(aircraft_list)}")

    for ac in aircraft_list:
        ac_type = (ac.get("t") or "").upper()
        alt = ac.get("alt_baro")
        baro_rate = ac.get("baro_rate")

        # Pomijamy wykluczone (CASA, Bryza) i wszystko spoza listy docelowej
        if ac_type in EXCLUDED_TYPES or ac_type not in TARGET_TYPES:
            continue

        if not isinstance(alt, (int, float)) or not isinstance(baro_rate, (int, float)):
            continue
        if alt >= MAX_ALT_FT or baro_rate >= MIN_DESCENT_RATE:
            continue

        callsign = (ac.get("flight") or "").strip()
        reg = ac.get("r", "")
        hex_code = ac.get("hex", "")
        lat = ac.get("lat")
        lon = ac.get("lon")
        gs = ac.get("gs", "?")

        dest = get_destination(callsign)
        print(
            f"TRAFIENIE: {callsign or hex_code} ({ac_type}) | {alt} ft | {baro_rate} ft/min | Cel: {dest}"
        )

        # Dla samolotów z listy nie odrzucamy UNKNOWN (wojskowe często nie mają trasy).
        # Odrzucamy tylko jeśli mamy 100% pewności, że leci na inne konkretne lotnisko niż EPKK.
        if dest not in ("EPKK", "UNKNOWN", "BRAK"):
            print(f"   -> Pomijam, bo cel to {dest}")
            continue

        dist_km = (
            f"{haversine_km(EPKK_LAT, EPKK_LON, lat, lon):.1f} km"
            if lat is not None and lon is not None
            else "?"
        )
        adsb_link = f"https://globe.adsbexchange.com/?icao={hex_code}"
        photo_url = get_photo(hex_code, reg)

        caption = (
            f"<b>ALERT EPKK: {ac_type}</b>\n"
            f"<b>Lot:</b> {callsign or 'Brak'}\n"
            f"<b>Reg:</b> {reg or 'Brak'}\n"
            f"<b>Wysokość:</b> {alt} ft | <b>Zniżanie:</b> {baro_rate} ft/min\n"
            f"<b>Prędkość:</b> {gs} kt | <b>Dystans:</b> {dist_km}\n"
            f"<b>Cel (adsbdb):</b> {dest}\n"
            f'<a href="{adsb_link}">Otwórz w ADS-B Exchange</a>'
        )
        send_telegram(caption, photo_url)


if __name__ == "__main__":
    main()
