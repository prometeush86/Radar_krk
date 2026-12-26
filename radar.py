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
    # 1. Próbujemy planespotters.net udając zwykłą przeglądarkę
    browser_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    urls = []
    if hex_code:
        urls.append(f"https://api.planespotters.net/pub/photos/hex/{hex_code}")
    if reg:
        urls.append(f"https://api.planespotters.net/pub/photos/reg/{reg}")

    for url in urls:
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
                print(f"   [Foto] HTTP {r.status_code} dla {url}")
        except Exception as e:
            print(f"   [Foto] Błąd dla {url}: {e}")

    # 2. Zapasowe źródło: airport-data.com (działa bez blokad z GitHuba)
    if hex_code:
        try:
            fallback_url = f"https://airport-data.com/api/ac_thumb.json?m={hex_code}&n=1"
            r = requests.get(fallback_url, headers=browser_headers, timeout=5)
            if r.status_code == 200:
                data = r.json().get("data", [])
                if data and data[0].get("image"):
                    return data[0]["image"]
        except Exception as e:
            print(f"   [Foto zapasowe] Błąd: {e}")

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
        alt = ac.get("alt_baro")
        baro_rate = ac.get("baro_rate")

        if not isinstance(alt, (int, float)) or not isinstance(baro_rate, (int, float)):
            continue
        if alt >= MAX_ALT_FT or baro_rate >= MIN_DESCENT_RATE:
            continue

        callsign = (ac.get("flight") or "").strip()
        ac_type = ac.get("t", "???")
        reg = ac.get("r", "")
        hex_code = ac.get("hex", "")
        lat = ac.get("lat")
        lon = ac.get("lon")
        gs = ac.get("gs", "?")

        dest = get_destination(callsign)
        print(
            f"Zniża: {callsign or hex_code} ({ac_type}) | {alt} ft | {baro_rate} ft/min | Cel: {dest}"
        )

        # Wysyłamy jeśli leci do EPKK albo cel jest nieznany
        if dest not in ("EPKK", "UNKNOWN"):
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
            f"<b>Zniżanie na Kraków (EPKK)</b>\n"
            f"<b>Lot:</b> {callsign or 'Brak'} ({ac_type})\n"
            f"<b>Reg:</b> {reg or 'Brak'}\n"
            f"<b>Wysokość:</b> {alt} ft | <b>Zniżanie:</b> {baro_rate} ft/min\n"
            f"<b>Prędkość:</b> {gs} kt | <b>Dystans:</b> {dist_km}\n"
            f"<b>Cel (adsbdb):</b> {dest}\n"
            f'<a href="{adsb_link}">Otwórz w ADS-B Exchange</a>'
        )
        send_telegram(caption, photo_url)


if __name__ == "__main__":
    main()
