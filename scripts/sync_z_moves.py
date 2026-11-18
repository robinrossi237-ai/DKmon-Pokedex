import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import os
from pathlib import Path

import requests

from config import ITEM_IMAGE_ROOT, bootstrap_env, slugify_name
from database import get_cached_item, get_cached_move, init_db, set_cached_item, set_cached_move

bootstrap_env()

POKEAPI = os.environ.get("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2").rstrip("/")
REQUEST_TIMEOUT = 20

GENERIC_Z_MOVE_BY_TYPE = {
    "normal": "breakneck-blitz",
    "fire": "inferno-overdrive",
    "water": "hydro-vortex",
    "electric": "gigavolt-havoc",
    "grass": "bloom-doom",
    "ice": "subzero-slammer",
    "fighting": "all-out-pummeling",
    "poison": "acid-downpour",
    "ground": "tectonic-rage",
    "flying": "supersonic-skystrike",
    "psychic": "shattered-psyche",
    "bug": "savage-spin-out",
    "rock": "continental-crush",
    "ghost": "never-ending-nightmare",
    "dragon": "devastating-drake",
    "dark": "black-hole-eclipse",
    "steel": "corkscrew-crash",
    "fairy": "twinkle-tackle",
}

SIGNATURE_Z_MOVES = {
    "catastropika": "pikanium-z--held",
    "10-000-000-volt-thunderbolt": "pikashunium-z--held",
    "extreme-evoboost": "eevium-z--held",
    "pulverizing-pancake": "snorlium-z--held",
    "lets-snuggle-forever": "mimikium-z--held",
    "sinister-arrow-raid": "decidium-z--held",
    "malicious-moonsault": "incinium-z--held",
    "oceanic-operetta": "primarium-z--held",
    "splintered-stormshards": "lycanium-z--held",
    "clangorous-soulblaze": "kommonium-z--held",
    "guardian-of-alola": "tapunium-z--held",
    "stoked-sparksurfer": "aloraichium-z--held",
    "searing-sunraze-smash": "solganium-z--held",
    "menacing-moonraze-maelstrom": "lunalium-z--held",
    "light-that-burns-the-sky": "ultranecrozium-z--held",
    "soul-stealing-7-star-strike": "marshadium-z--held",
}

TYPE_Z_CRYSTALS = {
    "normal": "normalium-z--held",
    "fire": "firium-z--held",
    "water": "waterium-z--held",
    "electric": "electrium-z--held",
    "grass": "grassium-z--held",
    "ice": "icium-z--held",
    "fighting": "fightinium-z--held",
    "poison": "poisonium-z--held",
    "ground": "groundium-z--held",
    "flying": "flyinium-z--held",
    "psychic": "psychium-z--held",
    "bug": "buginium-z--held",
    "rock": "rockium-z--held",
    "ghost": "ghostium-z--held",
    "dragon": "dragonium-z--held",
    "dark": "darkinium-z--held",
    "steel": "steelium-z--held",
    "fairy": "fairium-z--held",
}


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": "DKmon-Pokedex/1.0"})
    return session


def fetch_json(session: requests.Session, url: str) -> dict | None:
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        print(f"[warn] fetch failed for {url}: {exc}")
        return None


def download_image(session: requests.Session, url: str, destination: Path) -> bool:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return True

    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT, stream=True)
        response.raise_for_status()
        with destination.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if chunk:
                    handle.write(chunk)
        return True
    except requests.RequestException as exc:
        print(f"[warn] image download failed for {url}: {exc}")
        return False


def cache_move(session: requests.Session, move_name: str, force_refresh: bool) -> bool:
    if not force_refresh and get_cached_move(move_name):
        print(f"move skip {move_name}")
        return False

    data = fetch_json(session, f"{POKEAPI}/move/{move_name}")
    if not data:
        return False

    set_cached_move(move_name, data)
    print(f"move synced {move_name}")
    return True


def cache_item(session: requests.Session, item_name: str, force_refresh: bool, skip_images: bool) -> bool:
    cached = None if force_refresh else get_cached_item(item_name)
    if cached and (skip_images or (cached.get("sprites") or {}).get("default", "").startswith("/static/")):
        print(f"item skip {item_name}")
        return False

    data = fetch_json(session, f"{POKEAPI}/item/{item_name}")
    if not data:
        return False

    sprite_url = (data.get("sprites") or {}).get("default")
    if sprite_url and not skip_images:
        item_slug = slugify_name(item_name)
        local_path = ITEM_IMAGE_ROOT / "z-crystals" / f"{item_slug}.png"
        if download_image(session, sprite_url, local_path):
            sprites = dict(data.get("sprites") or {})
            sprites["default"] = "/" + local_path.relative_to(Path(__file__).resolve().parents[1]).as_posix()
            data["sprites"] = sprites

    set_cached_item(item_name, data)
    print(f"item synced {item_name}")
    return True


def sync_z_moves(force_refresh: bool, skip_images: bool) -> None:
    init_db()
    session = build_session()

    generic_variants = {
        f"{move_name}--physical"
        for move_name in GENERIC_Z_MOVE_BY_TYPE.values()
    } | {
        f"{move_name}--special"
        for move_name in GENERIC_Z_MOVE_BY_TYPE.values()
    }
    all_z_moves = sorted(generic_variants | set(SIGNATURE_Z_MOVES.keys()))
    all_crystals = sorted(set(TYPE_Z_CRYSTALS.values()) | set(SIGNATURE_Z_MOVES.values()))

    print(f"Sync start: {len(all_z_moves)} Z-Moves, {len(all_crystals)} cristaux Z")

    synced_moves = 0
    synced_items = 0

    for move_name in all_z_moves:
        if cache_move(session, move_name, force_refresh):
            synced_moves += 1

    for item_name in all_crystals:
        if cache_item(session, item_name, force_refresh, skip_images):
            synced_items += 1

    print(f"Sync complete. Moves synced: {synced_moves}. Cristaux synced: {synced_items}.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cache les capacites Z et leurs cristaux dans la base locale."
    )
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sync_z_moves(
        force_refresh=args.force_refresh,
        skip_images=args.skip_images,
    )
