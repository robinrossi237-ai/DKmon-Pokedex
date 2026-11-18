import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import os
from collections import Counter
import time

import requests

from config import bootstrap_env
from database import get_cached_ability, get_cached_move, get_conn, init_db, set_cached_ability, set_cached_move

bootstrap_env()

POKEAPI = os.environ.get("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2").rstrip("/")
REQUEST_TIMEOUT = 20
MAX_RETRIES = 5


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": "DKmon-Pokedex/1.0"})
    return session


def fetch_json(session: requests.Session, url: str) -> dict | None:
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_error = exc
            if attempt < MAX_RETRIES:
                time.sleep(min(2 * attempt, 8))
    print(f"[warn] fetch failed for {url}: {last_error}")
    return None


def get_unique_metadata_names(include_all_moves: bool) -> tuple[list[str], list[str]]:
    abilities: set[str] = set()
    moves: set[str] = set()

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT raw_data FROM pokemon ORDER BY pokemon_id")
            for row in cur.fetchall():
                data = row.get("raw_data") or {}

                for ability in data.get("abilities", []):
                    ability_name = ((ability or {}).get("ability") or {}).get("name")
                    if ability_name:
                        abilities.add(str(ability_name).lower())

                for move in data.get("moves", []):
                    move_name = ((move or {}).get("move") or {}).get("name")
                    if not move_name:
                        continue

                    if include_all_moves:
                        moves.add(str(move_name).lower())
                        continue

                    for detail in move.get("version_group_details", []):
                        if ((detail or {}).get("move_learn_method") or {}).get("name") == "level-up":
                            moves.add(str(move_name).lower())
                            break

    return sorted(abilities), sorted(moves)


def sync_abilities(session: requests.Session, ability_names: list[str], force_refresh: bool) -> Counter:
    stats = Counter(total=len(ability_names))
    for ability_name in ability_names:
        if not force_refresh and get_cached_ability(ability_name):
            stats["skipped"] += 1
            continue

        data = fetch_json(session, f"{POKEAPI}/ability/{ability_name}")
        if not data:
            stats["failed"] += 1
            continue

        set_cached_ability(ability_name, data)
        stats["synced"] += 1
        print(f"ability synced {ability_name}")

    return stats


def sync_moves(session: requests.Session, move_names: list[str], force_refresh: bool) -> Counter:
    stats = Counter(total=len(move_names))
    for move_name in move_names:
        if not force_refresh and get_cached_move(move_name):
            stats["skipped"] += 1
            continue

        data = fetch_json(session, f"{POKEAPI}/move/{move_name}")
        if not data:
            stats["failed"] += 1
            continue

        set_cached_move(move_name, data)
        stats["synced"] += 1
        print(f"move synced {move_name}")

    return stats


def sync_french_metadata(force_refresh: bool, include_all_moves: bool) -> None:
    init_db()
    session = build_session()
    ability_names, move_names = get_unique_metadata_names(include_all_moves=include_all_moves)

    move_scope = "all moves" if include_all_moves else "level-up moves"
    print(
        f"Sync start: {len(ability_names)} abilities and {len(move_names)} {move_scope}."
    )

    ability_stats = sync_abilities(session, ability_names, force_refresh)
    move_stats = sync_moves(session, move_names, force_refresh)

    print(
        "Sync complete. "
        f"Abilities synced: {ability_stats['synced']}, skipped: {ability_stats['skipped']}, failed: {ability_stats['failed']}. "
        f"Moves synced: {move_stats['synced']}, skipped: {move_stats['skipped']}, failed: {move_stats['failed']}."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Precharge en francais les talents et capacites utilises par les Pokemon importes."
    )
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument(
        "--all-moves",
        action="store_true",
        help="Importe toutes les capacites referencees en base, pas seulement celles apprises par niveau.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sync_french_metadata(
        force_refresh=args.force_refresh,
        include_all_moves=args.all_moves,
    )
