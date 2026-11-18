import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import importlib.util
import re
import sys
from pathlib import Path

from config import bootstrap_env
bootstrap_env()

APP = Path(__file__).resolve().parents[1] / "app.py"
spec = importlib.util.spec_from_file_location("dkmon_app", APP)
app = importlib.util.module_from_spec(spec)
sys.modules["dkmon_app"] = app
spec.loader.exec_module(app)
import dkmon.anime as _anime
_anime.JIKAN_TIMEOUT = 1.0  # le délai Jikan vit désormais dans dkmon/anime.py

from database import upsert_pokemon_anime_series, init_db

init_db()

POSTER_ROOT = Path(__file__).resolve().parents[1] / "static" / "images" / "anime" / "posters"
records = []

for media_dir in sorted(POSTER_ROOT.iterdir()):
    if not media_dir.is_dir():
        continue
    media_type = media_dir.name.lower()
    for poster in sorted(media_dir.iterdir()):
        if not poster.is_file():
            continue
        stem = poster.stem
        m = re.match(r"^(\d+)-(.+)$", stem)
        if not m:
            continue
        mal_id = int(m.group(1))
        title_slug = m.group(2).replace("-", " ").strip()
        title = title_slug.title()
        local_web_path = f"/static/images/anime/posters/{media_type}/{poster.name}"
        entry = {
            "mal_id": mal_id,
            "title": title,
            "title_english": title,
            "title_japanese": "",
            "title_synonyms": [],
            "type": media_type,
            "status": "",
            "source": "",
            "rating": "",
            "score": None,
            "scored_by": None,
            "rank": None,
            "popularity": None,
            "episodes": None,
            "duration": "",
            "season": "",
            "year": None,
            "aired": {},
            "genres": [],
            "themes": [],
            "studios": [],
            "producers": [],
            "synopsis": "",
            "url": f"https://myanimelist.net/anime/{mal_id}",
            "images": {
                "jpg": {"large_image_url": local_web_path, "image_url": local_web_path},
                "webp": {"large_image_url": local_web_path, "image_url": local_web_path},
            },
            "image_local_path": local_web_path,
        }
        detail = app.build_pokemon_anime_detail_payload(
            entry, catalog_cards=[], download_image=False
        )
        records.append({"data": detail, "source_payload": entry})
        print("ok", mal_id, title)

written = upsert_pokemon_anime_series(records)
print("written:", written)
