def get_photo(hex_code, reg=None):
  headers = {"User-Agent": "RadarEPKK/1.0"}
  urls = []
  if hex_code:
    urls.append(f"https://api.planespotters.net/pub/photos/hex/{hex_code}")
  if reg:
    urls.append(f"https://api.planespotters.net/pub/photos/reg/{reg}")

  for url in urls:
    try:
      r = requests.get(url, headers=headers, timeout=5)
      if r.status_code == 200:
        photos = r.json().get("photos", [])
        if photos:
          return photos[0].get("thumbnail_large", {}).get("src") or photos[
              0
          ].get("thumbnail", {}).get("src")
      else:
        print(f"   [Foto] HTTP {r.status_code} dla {url}")
    except Exception as e:
      print(f"   [Foto] Błąd dla {url}: {e}")
  return None
