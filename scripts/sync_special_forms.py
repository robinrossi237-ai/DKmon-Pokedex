import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
from collections import defaultdict

from config import bootstrap_env
from database import init_db, pokemon_exists, set_cached_species, store_pokemon_bundle
from sync_pokedex import (
    POKEAPI,
    build_session,
    cache_evolution_chain,
    download_images,
    fetch_form_data,
    fetch_json,
    get_form_display_name,
    resolve_species_data,
)
from sync_z_moves import sync_z_moves

bootstrap_env()

FORM_SUFFIXES = {
    "alola": "-alola",
    "gmax": "-gmax",
}


def list_target_forms(session, include_alola: bool, include_gmax: bool) -> dict[str, list[str]]:
    if not include_alola and not include_gmax:
        return {"alola": [], "gmax": []}

    listing = fetch_json(session, f"{POKEAPI}/pokemon?limit=1&offset=0")
    if not listing:
        raise SystemExit("Unable to fetch the Pokemon listing from PokeAPI.")

    total = int(listing.get("count") or 0)
    if total <= 0:
        raise SystemExit("PokeAPI returned an empty Pokemon listing.")

    full_listing = fetch_json(session, f"{POKEAPI}/pokemon?limit={total}&offset=0")
    if not full_listing:
        raise SystemExit("Unable to fetch the complete Pokemon listing from PokeAPI.")

    grouped = defaultdict(list)
    for result in full_listing.get("results", []):
        name = str(result.get("name") or "").lower()
        if include_alola and name.endswith(FORM_SUFFIXES["alola"]):
            grouped["alola"].append(name)
        elif include_gmax and name.endswith(FORM_SUFFIXES["gmax"]):
            grouped["gmax"].append(name)

    return {
        "alola": sorted(grouped.get("alola", [])),
        "gmax": sorted(grouped.get("gmax", [])),
    }


def sync_form(session, form_name: str, force_refresh: bool, with_shiny: bool, skip_images: bool) -> bool:
    if not force_refresh and pokemon_exists(form_name):
        print(f"form skip {form_name}")
        return False

    pokemon_data = fetch_json(session, f"{POKEAPI}/pokemon/{form_name}")
    if not pokemon_data:
        print(f"[warn] pokemon fetch failed for {form_name}")
        return False

    species_data = resolve_species_data(session, form_name, pokemon_data)
    if not species_data:
        print(f"[warn] species fetch failed for {form_name}")
        return False

    species_name = (pokemon_data.get("species") or {}).get("name", form_name)
    set_cached_species(species_name, species_data)
    cache_evolution_chain(session, species_data)

    form_data = fetch_form_data(session, form_name, force_refresh)
    image_manifest = download_images(
        session=session,
        pokemon_data=pokemon_data,
        species_data=species_data,
        with_shiny=with_shiny,
        skip_images=skip_images,
    )

    store_pokemon_bundle(
        pokemon_data=pokemon_data,
        species_data=species_data,
        image_manifest=image_manifest,
        display_name_override=get_form_display_name(form_name, species_data, form_data),
    )
    print(f"form synced {form_name}")
    return True


def sync_special_forms(
    force_refresh: bool,
    with_shiny: bool,
    skip_images: bool,
    include_alola: bool,
    include_gmax: bool,
    include_z_moves: bool,
) -> None:
    init_db()
    session = build_session()

    grouped_forms = list_target_forms(session, include_alola=include_alola, include_gmax=include_gmax)
    total_forms = sum(len(names) for names in grouped_forms.values())

    print(
        "Sync start: "
        f"forms={total_forms} "
        f"(alola={len(grouped_forms['alola'])}, gmax={len(grouped_forms['gmax'])}), "
        f"z-moves={'on' if include_z_moves else 'off'}, "
        f"images={'off' if skip_images else 'on'}"
    )

    synced_counts = {"alola": 0, "gmax": 0}
    for category in ("alola", "gmax"):
        for form_name in grouped_forms[category]:
            if sync_form(
                session=session,
                form_name=form_name,
                force_refresh=force_refresh,
                with_shiny=with_shiny,
                skip_images=skip_images,
            ):
                synced_counts[category] += 1

    if include_z_moves:
        sync_z_moves(force_refresh=force_refresh, skip_images=skip_images)

    print(
        "Sync complete. "
        f"Forms synced: {synced_counts['alola'] + synced_counts['gmax']} "
        f"(alola={synced_counts['alola']}, gmax={synced_counts['gmax']})."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Importe uniquement les formes Alola, Gigamax et les Capacites Z "
            "depuis PokeAPI."
        )
    )
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--with-shiny", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--skip-alola", action="store_true")
    parser.add_argument("--skip-gmax", action="store_true")
    parser.add_argument("--skip-z-moves", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sync_special_forms(
        force_refresh=args.force_refresh,
        with_shiny=args.with_shiny,
        skip_images=args.skip_images,
        include_alola=not args.skip_alola,
        include_gmax=not args.skip_gmax,
        include_z_moves=not args.skip_z_moves,
    )
