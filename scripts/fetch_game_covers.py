import json
import os
import requests

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data", "games.json")
OUT = os.path.join(BASE, "static", "images", "games")
os.makedirs(OUT, exist_ok=True)

WIKI_TITLES = {
    "rouge-bleu": "Pokémon Red and Blue",
    "or-argent": "Pokémon Gold and Silver",
    "cristal": "Pokémon Crystal",
    "rubis-saphir": "Pokémon Ruby and Sapphire",
    "emeraude": "Pokémon Emerald",
    "rouge-feu-vert-feuille": "Pokémon FireRed and LeafGreen",
    "diamant-perle": "Pokémon Diamond and Pearl",
    "platine": "Pokémon Platinum",
    "noir-blanc": "Pokémon Black and White",
    "noir-blanc-2": "Pokémon Black 2 and White 2",
    "x-y": "Pokémon X and Y",
    "oras": "Pokémon Omega Ruby and Alpha Sapphire",
    "soleil-lune": "Pokémon Sun and Moon",
    "ultra-soleil-lune": "Pokémon Ultra Sun and Ultra Moon",
    "epee-bouclier": "Pokémon Sword and Shield",
    "diamant-perle-res": "Pokémon Brilliant Diamond and Shining Pearl",
    "ecarlate-violet": "Pokémon Scarlet and Violet",
    "legends-arceus": "Pokémon Legends: Arceus",
}

s = requests.Session()
s.headers["User-Agent"] = "Mozilla/5.0"

with open(DATA, encoding="utf-8") as fh:
    games = json.load(fh)

for g in games:
    slug = g["slug"]
    wiki = WIKI_TITLES.get(slug)
    if not wiki:
        continue
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + requests.utils.quote(wiki, safe="")
    try:
        r = s.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
        src = (data.get("thumbnail") or {}).get("source")
        if not src:
            print("no thumb:", slug)
            continue
        img = s.get(src, timeout=20)
        img.raise_for_status()
        ext = ".webp" if "webp" in src else (".jpg" if ".jpg" in src else ".png")
        fname = slug + ext
        with open(os.path.join(OUT, fname), "wb") as out:
            out.write(img.content)
        g["url_cover"] = "/static/images/games/" + fname
        print("ok:", slug, len(img.content))
    except Exception as e:
        print("fail:", slug, type(e).__name__, e)

with open(DATA, "w", encoding="utf-8") as fh:
    json.dump(games, fh, ensure_ascii=False, indent=2)
print("done")
