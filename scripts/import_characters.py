import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import json
from pathlib import Path

from config import bootstrap_env
bootstrap_env()

import sync_bulbapedia_characters as sync
from database import init_db

NORM_DIR = Path(__file__).resolve().parents[1] / "data" / "bulbapedia" / "characters" / "normalized"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "bulbapedia" / "characters" / "raw"

init_db()

ok = 0
fail = 0
for norm_path in sorted(NORM_DIR.glob("*.json")):
    slug = norm_path.stem
    raw_path = RAW_DIR / f"{slug}.raw.json"
    try:
        normalized = json.loads(norm_path.read_text(encoding="utf-8"))
        if raw_path.exists():
            raw = json.loads(raw_path.read_text(encoding="utf-8"))
            page = sync.BulbapediaPage(
                title=raw.get("title", slug),
                slug=slug,
                display_title=raw.get("display_title", raw.get("title", slug)),
                page_url=raw.get("page_url", ""),
                html=raw.get("html", ""),
                wikitext=raw.get("wikitext", ""),
                categories=raw.get("categories", []),
                sections=raw.get("sections", []),
                fetched_at=raw.get("fetched_at", ""),
            )
        else:
            page = sync.BulbapediaPage(
                title=slug, slug=slug, display_title=slug,
                page_url="", html="", wikitext="",
                categories=[], sections=[], fetched_at="",
            )
        if sync.upsert_character_to_db(normalized, page):
            ok += 1
            if ok % 50 == 0:
                print("upserted", ok)
        else:
            fail += 1
            print("rejected", slug)
    except Exception as exc:
        fail += 1
        print("ERR", slug, exc)

print("done ok=", ok, "fail=", fail)
