import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from pathlib import Path
import threading

from database import get_conn, init_db, store_pokemon_bundle
from sync_pokedex import (
    MEGA_STONE_BY_FORM,
    build_session,
    download_images,
    fetch_form_data,
    fetch_item_data,
    fetch_json,
    get_form_display_name,
)

API_SERVER_DIR = Path(__file__).resolve().parents[1]
THREAD_STATE = threading.local()


def get_thread_session():
    session = getattr(THREAD_STATE, "session", None)
    if session is None:
        session = build_session()
        THREAD_STATE.session = session
    return session


def web_path_to_disk(web_path: str | None) -> Path | None:
    if not web_path:
        return None
    return API_SERVER_DIR / Path(*str(web_path).lstrip("/").split("/"))


def path_exists(local_path: str | None = None, web_path: str | None = None) -> bool:
    if local_path and Path(local_path).exists():
        return True

    disk_path = web_path_to_disk(web_path)
    return bool(disk_path and disk_path.exists())


def load_db_state():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT pokemon_id, name, species_name, raw_data, species_data,
                       official_artwork_path, shiny_artwork_path, default_sprite_path
                FROM pokemon
                ORDER BY pokemon_id, name
                """
            )
            pokemon_rows = cur.fetchall()

            cur.execute(
                """
                SELECT pokemon_id, image_kind, local_path, web_path, source_url, is_downloaded
                FROM pokemon_images
                """
            )
            image_rows = cur.fetchall()

            cur.execute("SELECT name, data FROM species_cache")
            species_rows = cur.fetchall()

    image_index = defaultdict(dict)
    for row in image_rows:
        image_index[row["pokemon_id"]][row["image_kind"]] = row

    species_index = {row["name"]: row["data"] for row in species_rows}
    return pokemon_rows, image_index, species_index


def collect_missing_varieties(species_index, imported_names):
    missing = []
    for species_name, species_data in species_index.items():
        for variety in species_data.get("varieties", []) or []:
            if variety.get("is_default"):
                continue

            pokemon_ref = variety.get("pokemon") or {}
            variety_name = (pokemon_ref.get("name") or "").lower()
            if not variety_name or variety_name in imported_names:
                continue

            missing.append(
                {
                    "species_name": species_name,
                    "variety_name": variety_name,
                    "url": pokemon_ref.get("url"),
                    "species_data": species_data,
                }
            )
    return sorted(missing, key=lambda item: item["variety_name"])


def find_existing_asset_gaps(pokemon_rows, image_index, with_shiny):
    gaps = []

    for row in pokemon_rows:
        row_images = image_index.get(row["pokemon_id"], {})
        missing_kinds = []

        for image_kind, db_path in (
            ("official_artwork", row.get("official_artwork_path")),
            ("front_default", row.get("default_sprite_path")),
        ):
            image_row = row_images.get(image_kind)
            if not db_path or not path_exists(web_path=db_path):
                missing_kinds.append(image_kind)
                continue
            if not image_row or not image_row.get("is_downloaded"):
                missing_kinds.append(image_kind)
                continue
            if not path_exists(
                local_path=image_row.get("local_path"),
                web_path=image_row.get("web_path"),
            ):
                missing_kinds.append(image_kind)

        if with_shiny:
            shiny_checks = (
                ("official_artwork_shiny", row.get("shiny_artwork_path")),
                ("front_shiny", None),
            )
            for image_kind, db_path in shiny_checks:
                image_row = row_images.get(image_kind)
                if image_kind == "official_artwork_shiny":
                    if not db_path or not path_exists(web_path=db_path):
                        missing_kinds.append(image_kind)
                        continue
                if not image_row or not image_row.get("is_downloaded"):
                    missing_kinds.append(image_kind)
                    continue
                if not path_exists(
                    local_path=image_row.get("local_path"),
                    web_path=image_row.get("web_path"),
                ):
                    missing_kinds.append(image_kind)

        if missing_kinds:
            gaps.append(
                {
                    "pokemon_id": row["pokemon_id"],
                    "name": row["name"],
                    "species_name": row["species_name"],
                    "missing_kinds": missing_kinds,
                    "raw_data": row.get("raw_data") or {},
                    "species_data": row.get("species_data") or {},
                }
            )

    return gaps


def build_download_payload(raw_data, image_rows):
    payload = deepcopy(raw_data or {})
    sprites = payload.setdefault("sprites", {})
    other = sprites.setdefault("other", {})
    official = other.setdefault("official-artwork", {})

    for image_kind, sprite_path in (
        ("official_artwork", ("official", "front_default")),
        ("official_artwork_shiny", ("official", "front_shiny")),
        ("front_default", ("root", "front_default")),
        ("front_shiny", ("root", "front_shiny")),
    ):
        image_row = image_rows.get(image_kind)
        if not image_row or not image_row.get("source_url"):
            continue

        _, target_key = sprite_path
        if sprite_path[0] == "official":
            official[target_key] = image_row["source_url"]
        else:
            sprites[target_key] = image_row["source_url"]

    return payload


def sync_existing_gap(session, gap, image_rows, with_shiny):
    pokemon_name = gap["name"]
    species_data = gap["species_data"] or {}
    species_name = (species_data.get("name") or pokemon_name).lower()
    form_data = None
    payload = fetch_json(session, f"https://pokeapi.co/api/v2/pokemon/{pokemon_name}")
    if not payload:
        # Fall back to the stored payload when PokeAPI cannot be reached or no
        # fresh resource is available; this preserves the previous repair path.
        payload = build_download_payload(gap.get("raw_data"), image_rows)

    if pokemon_name != species_name:
        form_data = fetch_form_data(session, pokemon_name, force_refresh=True)

    stone_name = MEGA_STONE_BY_FORM.get(pokemon_name)
    if stone_name:
        fetch_item_data(
            session,
            stone_name,
            force_refresh=True,
            skip_item_images=False,
        )

    image_manifest = download_images(
        session=session,
        pokemon_data=payload,
        species_data=species_data,
        with_shiny=with_shiny,
        skip_images=False,
    )

    store_pokemon_bundle(
        pokemon_data=payload,
        species_data=species_data,
        image_manifest=image_manifest,
        display_name_override=(
            get_form_display_name(pokemon_name, species_data, form_data)
            if pokemon_name != species_name
            else None
        ),
    )


def sync_missing_variety(session, missing_entry, with_shiny):
    variety_name = missing_entry["variety_name"]
    species_data = missing_entry["species_data"] or {}
    source_url = missing_entry.get("url")
    endpoint = source_url or f"https://pokeapi.co/api/v2/pokemon/{variety_name}"
    pokemon_data = fetch_json(session, endpoint)
    if not pokemon_data:
        return False

    form_data = fetch_form_data(session, variety_name, force_refresh=True)
    stone_name = MEGA_STONE_BY_FORM.get(variety_name)
    if stone_name:
        fetch_item_data(
            session,
            stone_name,
            force_refresh=True,
            skip_item_images=False,
        )

    image_manifest = download_images(
        session=session,
        pokemon_data=pokemon_data,
        species_data=species_data,
        with_shiny=with_shiny,
        skip_images=False,
    )

    store_pokemon_bundle(
        pokemon_data=pokemon_data,
        species_data=species_data,
        image_manifest=image_manifest,
        display_name_override=get_form_display_name(variety_name, species_data, form_data),
    )
    return True


def repair_existing_worker(gap, image_rows, with_shiny):
    session = get_thread_session()
    sync_existing_gap(
        session=session,
        gap=gap,
        image_rows=image_rows,
        with_shiny=with_shiny,
    )
    return gap["name"], gap["missing_kinds"]


def import_variety_worker(missing_entry, with_shiny):
    session = get_thread_session()
    synced = sync_missing_variety(
        session=session,
        missing_entry=missing_entry,
        with_shiny=with_shiny,
    )
    return missing_entry["variety_name"], synced


def build_report(with_shiny):
    pokemon_rows, image_index, species_index = load_db_state()
    imported_names = {row["name"] for row in pokemon_rows}
    missing_varieties = collect_missing_varieties(species_index, imported_names)
    existing_gaps = find_existing_asset_gaps(pokemon_rows, image_index, with_shiny)

    report = {
        "pokemon_rows": len(pokemon_rows),
        "species_cache_rows": len(species_index),
        "distinct_pokemon_with_image_rows": len(image_index),
        "existing_entries_needing_assets": len(existing_gaps),
        "missing_varieties": len(missing_varieties),
        "existing_gap_sample": [
            {
                "name": item["name"],
                "pokemon_id": item["pokemon_id"],
                "missing_kinds": item["missing_kinds"],
            }
            for item in existing_gaps[:25]
        ],
        "missing_variety_sample": [
            item["variety_name"] for item in missing_varieties[:50]
        ],
    }
    return report, existing_gaps, missing_varieties, image_index


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Audite les sprites/artworks Pokemon stockes localement et repare "
            "les entrees manquantes dans la base et sur disque."
        )
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--with-shiny", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()

    init_db()
    report, existing_gaps, missing_varieties, image_index = build_report(
        with_shiny=args.with_shiny
    )
    print(json.dumps({"phase": "before", **report}, indent=2, ensure_ascii=False))

    if not args.apply:
        return

    repaired_existing = 0
    repaired_varieties = 0
    failed_existing = []
    failed_varieties = []

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        repair_futures = {
            executor.submit(
                repair_existing_worker,
                gap,
                image_index.get(gap["pokemon_id"], {}),
                args.with_shiny,
            ): gap
            for gap in existing_gaps
        }
        for future in as_completed(repair_futures):
            gap = repair_futures[future]
            try:
                name, missing_kinds = future.result()
                repaired_existing += 1
                print(f"[repair] {name} -> {', '.join(missing_kinds)}")
            except Exception as exc:
                failed_existing.append({"name": gap["name"], "error": str(exc)})
                print(f"[repair-failed] {gap['name']}: {exc}")

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
        variety_futures = {
            executor.submit(
                import_variety_worker,
                missing_entry,
                args.with_shiny,
            ): missing_entry
            for missing_entry in missing_varieties
        }
        for future in as_completed(variety_futures):
            missing_entry = variety_futures[future]
            try:
                variety_name, synced = future.result()
                if synced:
                    repaired_varieties += 1
                    print(f"[import] {variety_name}")
                else:
                    failed_varieties.append(
                        {
                            "name": variety_name,
                            "error": "pokemon fetch failed",
                        }
                    )
                    print(f"[import-failed] {variety_name}: pokemon fetch failed")
            except Exception as exc:
                failed_varieties.append(
                    {"name": missing_entry["variety_name"], "error": str(exc)}
                )
                print(f"[import-failed] {missing_entry['variety_name']}: {exc}")

    after_report, _, _, _ = build_report(with_shiny=args.with_shiny)
    print(
        json.dumps(
            {
                "phase": "after",
                **after_report,
                "repaired_existing": repaired_existing,
                "repaired_varieties": repaired_varieties,
                "failed_existing": failed_existing[:50],
                "failed_varieties": failed_varieties[:50],
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
