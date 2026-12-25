import math
import os
import requests

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["CHAT_ID"]

EPKK_LAT, EPKK_LON = 50.077, 19.784  # Kraków-Balice
URL = f"https://api.adsb.lol/v2/point/{EPKK_LAT}/{EPKK_LON}/100"


def odleglosc_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def pobierz_trase(callsign):
    if not callsign or callsign == "Brak":
        return None, None
    try:
        resp = requests.get(
            f"https://api.adsbdb.com/v0/callsign/{callsign}",
            timeout=5,
        )
        if resp.status_code == 200:
            route = resp.json().get("response", {}).get("flightroute", {})
            origin = route.get("origin", {}).get("icao_code")
            dest = route.get("destination", {}).get("icao_code")
            return origin, dest
    except Exception:
        pass
    return None, None


def pobierz_zdjecie(hex_code):
    try:
        resp = requests.get(
            f"https://api.planespotters.net/pub/photos/hex/{hex_code}",
            timeout=5,
        ).json()
        photos = resp.get("photos", [])
        if photos:
            return photos[0].get("thumbnail_large", {}).get("src")
    except Exception:
        pass
    return None


r = requests.get(URL, timeout=15).json()
wszystkie = r.get("ac", [])
print(f"Znaleziono samolotów w promieniu 100 NM: {len(wszystkie)}")

for ac in wszystkie:
    typ = str(ac.get("t", "Brak")).upper()
    alt_ft = ac.get("alt_baro")
    baro_rate = ac.get("baro_rate", 0)
    lat = ac.get("lat")
    lon = ac.get("lon")
    callsign = ac.get("flight", "Brak").strip() or "Brak"

    if not (isinstance(alt_ft, int) and alt_ft < 20000 and baro_rate < -100):
        continue
    if lat is None or lon is None:
        continue

    origin, dest = pobierz_trase(callsign)
    print(f"Zniża: {callsign} ({typ}) | {alt_ft} ft | {baro_rate} ft/min | Cel: {dest}")

    if dest is not None and dest != "EPKK":
        print(f"  -> Pomijam, bo cel to {dest}")
        continue

    dist_epkk = odleglosc_km(EPKK_LAT, EPKK_LON, lat, lon)
    reg = ac.get("r", "Brak")
    hex_code = ac.get("hex", "")
    gs_kt = ac.get("gs", 0)

    alt_m = int(alt_ft * 0.3048)
    gs_kmh = int(gs_kt * 1.852) if gs_kt else 0
    link = f"https://globe.adsbexchange.com/?icao={hex_code}"
    trasa_txt = f"{origin or '?'} → {dest}" if dest else "Nieznana"

    caption = (
        f"<b>ALERT EPKK: {typ}</b> ({callsign})\n"
        f"Rejestracja: <code>{reg}</code>\n"
        f"Trasa: <b>{trasa_txt}</b>\n"
        f"Odległość od EPKK: <b>{dist_epkk:.1f} km</b>\n"
        f"Wysokość: <b>{alt_m} m</b> ({alt_ft} ft)\n"
        f"Zniżanie: {baro_rate} ft/min\n"
        f"Prędkość: {gs_kmh} km/h ({int(gs_kt)} kt)\n"
        f"\n<a href='{link}'>Otwórz na radarze ADS-B</a>"
    )

    photo_url = pobierz_zdjecie(hex_code)
    if photo_url:
        res = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendPhoto",
            data={
                "chat_id": CHAT_ID,
                "photo": photo_url,
                "caption": caption,
                "parse_mode": "HTML",
            },
            timeout=10,
        )
    else:
        res = requests.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={
                "chat_id": CHAT_ID,
                "text": caption,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=10,
        )
    print(f"  -> Wysłano na Telegram, status: {res.status_code}")
