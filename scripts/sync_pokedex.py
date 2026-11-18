import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import os
from pathlib import Path

import requests

from config import (
    ITEM_IMAGE_ROOT,
    POKEMON_IMAGE_ROOT,
    bootstrap_env,
    get_region_metadata,
    slugify_name,
)
from database import (
    get_basic_pokemon_index,
    get_cached_evolution_chain,
    get_cached_form,
    get_cached_item,
    get_cached_species,
    get_cached_type,
    init_db,
    pokemon_exists,
    set_cached_form,
    set_cached_item,
    set_cached_evolution_chain,
    set_cached_type,
    store_pokemon_bundle,
)

bootstrap_env()

POKEAPI = os.environ.get("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2").rstrip("/")
TOTAL_POKEMON = int(os.environ.get("TOTAL_POKEMON", "1025"))
REQUEST_TIMEOUT = 20
IMAGE_SUBFOLDERS = {
    "official_artwork": "official",
    "official_artwork_shiny": "official-shiny",
    "front_default": "front-default",
    "front_shiny": "front-shiny",
}
TYPE_NAMES = (
    "normal", "fire", "water", "electric", "grass", "ice", "fighting",
    "poison", "ground", "flying", "psychic", "bug", "rock", "ghost",
    "dragon", "dark", "steel", "fairy",
)

MEGA_STONE_BY_FORM = {
    "venusaur-mega": "venusaurite",
    "charizard-mega-x": "charizardite-x",
    "charizard-mega-y": "charizardite-y",
    "blastoise-mega": "blastoisinite",
    "beedrill-mega": "beedrillite",
    "pidgeot-mega": "pidgeotite",
    "alakazam-mega": "alakazite",
    "slowbro-mega": "slowbronite",
    "gengar-mega": "gengarite",
    "kangaskhan-mega": "kangaskhanite",
    "pinsir-mega": "pinsirite",
    "gyarados-mega": "gyaradosite",
    "aerodactyl-mega": "aerodactylite",
    "mewtwo-mega-x": "mewtwonite-x",
    "mewtwo-mega-y": "mewtwonite-y",
    "ampharos-mega": "ampharosite",
    "scizor-mega": "scizorite",
    "heracross-mega": "heracronite",
    "houndoom-mega": "houndoominite",
    "tyranitar-mega": "tyranitarite",
    "sceptile-mega": "sceptilite",
    "blaziken-mega": "blazikenite",
    "swampert-mega": "swampertite",
    "gardevoir-mega": "gardevoirite",
    "sableye-mega": "sablenite",
    "mawile-mega": "mawilite",
    "aggron-mega": "aggronite",
    "medicham-mega": "medichamite",
    "manectric-mega": "manectite",
    "sharpedo-mega": "sharpedonite",
    "camerupt-mega": "cameruptite",
    "steelix-mega": "steelixite",
    "altaria-mega": "altarianite",
    "banette-mega": "banettite",
    "absol-mega": "absolite",
    "glalie-mega": "glalitite",
    "salamence-mega": "salamencite",
    "metagross-mega": "metagrossite",
    "latias-mega": "latiasite",
    "latios-mega": "latiosite",
    "rayquaza-mega": None,
    "lopunny-mega": "lopunnite",
    "garchomp-mega": "garchompite",
    "lucario-mega": "lucarionite",
    "abomasnow-mega": "abomasite",
    "gallade-mega": "galladite",
    "audino-mega": "audinite",
    "diancie-mega": "diancite",
}

OFFICIAL_MEGA_FORMS = set(MEGA_STONE_BY_FORM.keys())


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


def get_localized_value(entries, key="name", languages=("fr", "en"), fallback="") -> str:
    for lang in languages:
        for entry in entries or []:
            if entry.get("language", {}).get("name") != lang:
                continue
            value = entry.get(key)
            if value:
                return value
    return fallback


def humanize_resource_name(name: str) -> str:
    tokens = []
    for token in str(name or "").replace("_", "-").split("-"):
        if not token:
            continue
        if len(token) == 1 and token.isalpha():
            tokens.append(token.upper())
        else:
            tokens.append(token.capitalize())
    return " ".join(tokens)


def get_species_display_name(species_data: dict, default_name: str = "pokemon") -> str:
    fallback = humanize_resource_name(default_name)
    return get_localized_value((species_data or {}).get("names", []), fallback=fallback)


def get_form_display_name(
    pokemon_name: str,
    species_data: dict | None = None,
    form_data: dict | None = None,
) -> str:
    species_data = species_data or {}
    slug = str(pokemon_name or "").lower()
    species_name = species_data.get("name") or slug
    base_name = get_species_display_name(species_data, species_name)
    localized_form_name = get_localized_value((form_data or {}).get("names", []))

    if localized_form_name:
        return localized_form_name
    if slug == str(species_name).lower():
        return base_name
    if "-mega" in slug:
        suffix = slug.split("-mega", 1)[1].lstrip("-")
        if suffix:
            return f"{base_name} Mega {suffix.upper()}".strip()
        return f"{base_name} Mega"

    localized_form_suffix = get_localized_value((form_data or {}).get("form_names", []))
    if localized_form_suffix:
        return f"{base_name} {localized_form_suffix}".strip()
    return humanize_resource_name(slug)


def get_image_sources(pokemon_data: dict, with_shiny: bool) -> dict[str, str]:
    sprites = pokemon_data.get("sprites", {})
    official = sprites.get("other", {}).get("official-artwork", {})

    images = {}
    if official.get("front_default"):
        images["official_artwork"] = official["front_default"]
    if sprites.get("front_default"):
        images["front_default"] = sprites["front_default"]
    if with_shiny and official.get("front_shiny"):
        images["official_artwork_shiny"] = official["front_shiny"]
    if with_shiny and sprites.get("front_shiny"):
        images["front_shiny"] = sprites["front_shiny"]
    return images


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


def download_images(
    session: requests.Session,
    pokemon_data: dict,
    species_data: dict,
    with_shiny: bool,
    skip_images: bool,
) -> dict[str, dict]:
    if skip_images:
        return {}

    generation_name = (species_data.get("generation") or {}).get("name", "")
    region = get_region_metadata(generation_name)
    pokemon_id = pokemon_data.get("id")
    pokemon_name = slugify_name(pokemon_data.get("name", "pokemon"))
    sources = get_image_sources(pokemon_data, with_shiny)

    manifest = {}
    for image_kind, image_url in sources.items():
        subfolder = IMAGE_SUBFOLDERS.get(image_kind, image_kind.replace("_", "-"))
        filename = f"{int(pokemon_id):04d}-{pokemon_name}.png"
        local_path = POKEMON_IMAGE_ROOT / region["slug"] / subfolder / filename
        downloaded = download_image(session, image_url, local_path)
        manifest[image_kind] = {
            "local_path": str(local_path),
            "web_path": "/" + local_path.relative_to(Path(__file__).resolve().parents[1]).as_posix(),
            "source_url": image_url,
            "downloaded": downloaded,
        }
    return manifest


def download_item_sprite(
    session: requests.Session,
    item_data: dict,
    skip_item_images: bool,
) -> dict:
    if skip_item_images:
        return item_data

    sprite_url = (item_data.get("sprites") or {}).get("default")
    if not sprite_url:
        return item_data

    item_name = slugify_name(item_data.get("name", "item"))
    local_path = ITEM_IMAGE_ROOT / "mega-stones" / f"{item_name}.png"
    downloaded = download_image(session, sprite_url, local_path)
    if not downloaded:
        return item_data

    payload = dict(item_data)
    sprites = dict(payload.get("sprites") or {})
    sprites["default"] = "/" + local_path.relative_to(Path(__file__).resolve().parents[1]).as_posix()
    payload["sprites"] = sprites
    return payload


def fetch_form_data(
    session: requests.Session,
    form_name: str,
    force_refresh: bool,
) -> dict | None:
    if not force_refresh:
        cached = get_cached_form(form_name)
        if cached:
            return cached

    data = fetch_json(session, f"{POKEAPI}/pokemon-form/{form_name}")
    if data:
        set_cached_form(form_name, data)
    return data


def fetch_item_data(
    session: requests.Session,
    item_name: str,
    force_refresh: bool,
    skip_item_images: bool,
) -> dict | None:
    if not force_refresh:
        cached = get_cached_item(item_name)
        if cached:
            return cached

    data = fetch_json(session, f"{POKEAPI}/item/{item_name}")
    if not data:
        return None

    prepared = download_item_sprite(session, data, skip_item_images)
    set_cached_item(item_name, prepared)
    return prepared


def get_base_results(session: requests.Session) -> list[dict]:
    listing = fetch_json(session, f"{POKEAPI}/pokemon?limit={TOTAL_POKEMON}&offset=0")
    if listing:
        return listing.get("results", [])

    local_results = get_basic_pokemon_index()
    if local_results:
        print("[warn] base list fetched from local database fallback.")
        return local_results

    raise SystemExit("Unable to fetch the base pokemon list from PokeAPI.")


def resolve_species_data(
    session: requests.Session,
    base_name: str,
    pokemon_data: dict | None = None,
) -> dict | None:
    species_name = (pokemon_data.get("species") or {}).get("name", base_name) if pokemon_data else base_name
    cached = get_cached_species(species_name) or get_cached_species(base_name)
    if cached:
        return cached
    return fetch_json(session, f"{POKEAPI}/pokemon-species/{species_name}")


def sync_mega_forms_for_species(
    session: requests.Session,
    species_data: dict,
    force_refresh: bool,
    with_shiny: bool,
    skip_images: bool,
    skip_item_images: bool,
) -> int:
    imported = 0

    for variety in species_data.get("varieties", []):
        form_name = ((variety.get("pokemon") or {}).get("name") or "").lower()
        if form_name not in OFFICIAL_MEGA_FORMS:
            continue

        form_data = fetch_form_data(session, form_name, force_refresh)
        stone_name = MEGA_STONE_BY_FORM.get(form_name, "")
        if stone_name:
            fetch_item_data(session, stone_name, force_refresh, skip_item_images)

        if not force_refresh and pokemon_exists(form_name):
            print(f"     mega skip {form_name} (already imported)")
            continue

        mega_data = fetch_json(session, f"{POKEAPI}/pokemon/{form_name}")
        if not mega_data:
            continue

        image_manifest = download_images(
            session=session,
            pokemon_data=mega_data,
            species_data=species_data,
            with_shiny=with_shiny,
            skip_images=skip_images,
        )
        store_pokemon_bundle(
            pokemon_data=mega_data,
            species_data=species_data,
            image_manifest=image_manifest,
            display_name_override=get_form_display_name(form_name, species_data, form_data),
        )
        imported += 1
        print(f"     mega synced {form_name}")

    return imported


def precache_types(session: requests.Session) -> None:
    for type_name in TYPE_NAMES:
        if get_cached_type(type_name):
            continue
        type_data = fetch_json(session, f"{POKEAPI}/type/{type_name}")
        if type_data:
            set_cached_type(type_name, type_data)


def cache_evolution_chain(session: requests.Session, species_data: dict) -> None:
    evolution_chain_url = (species_data.get("evolution_chain") or {}).get("url")
    if not evolution_chain_url:
        return

    try:
        chain_id = int(evolution_chain_url.rstrip("/").split("/")[-1])
    except ValueError:
        return

    if get_cached_evolution_chain(chain_id):
        return

    chain_data = fetch_json(session, evolution_chain_url)
    if chain_data:
        set_cached_evolution_chain(chain_id, chain_data)


def sync_pokemon(
    limit: int,
    offset: int,
    force_refresh: bool,
    with_shiny: bool,
    skip_images: bool,
    include_mega: bool,
    mega_only: bool,
    skip_item_images: bool,
) -> None:
    init_db()
    session = build_session()
    include_mega = include_mega or mega_only

    precache_types(session)
    results = get_base_results(session)[offset : offset + limit]
    if not results:
        print("No pokemon found for this range.")
        return

    print(
        f"Sync start: {len(results)} pokemon(s), offset={offset}, "
        f"images={'off' if skip_images else 'on'}, "
        f"mega={'on' if include_mega else 'off'}, "
        f"mode={'mega-only' if mega_only else 'standard'}"
    )

    base_synced = 0
    mega_synced = 0

    for index, item in enumerate(results, start=1):
        name = item["name"]
        pokemon_data = None
        species_data = resolve_species_data(session, name)

        if not mega_only:
            if not force_refresh and pokemon_exists(name):
                print(f"[{index}/{len(results)}] skip {name} (already imported)")
            else:
                pokemon_data = fetch_json(session, f"{POKEAPI}/pokemon/{name}")
                if not pokemon_data:
                    continue

                species_data = resolve_species_data(session, name, pokemon_data)
                if not species_data:
                    continue

                cache_evolution_chain(session, species_data)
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
                )
                base_synced += 1
                region = get_region_metadata((species_data.get("generation") or {}).get("name"))
                print(f"[{index}/{len(results)}] synced {name} -> {region['name']}")
        else:
            print(f"[{index}/{len(results)}] mega scan {name}")

        if not include_mega:
            continue

        if not species_data:
            pokemon_data = pokemon_data or fetch_json(session, f"{POKEAPI}/pokemon/{name}")
            if not pokemon_data:
                continue
            species_data = resolve_species_data(session, name, pokemon_data)
            if not species_data:
                continue

        cache_evolution_chain(session, species_data)
        mega_synced += sync_mega_forms_for_species(
            session=session,
            species_data=species_data,
            force_refresh=force_refresh,
            with_shiny=with_shiny,
            skip_images=skip_images,
            skip_item_images=skip_item_images or skip_images,
        )

    print(
        f"Sync complete. Base synced: {base_synced}. "
        f"Mega synced: {mega_synced}."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Importe les pokemon dans PostgreSQL et télécharge les images par région."
    )
    parser.add_argument("--limit", type=int, default=TOTAL_POKEMON)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--with-shiny", action="store_true")
    parser.add_argument("--skip-images", action="store_true")
    parser.add_argument("--include-mega", action="store_true")
    parser.add_argument("--mega-only", action="store_true")
    parser.add_argument("--skip-item-images", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sync_pokemon(
        limit=args.limit,
        offset=args.offset,
        force_refresh=args.force_refresh,
        with_shiny=args.with_shiny,
        skip_images=args.skip_images,
        include_mega=args.include_mega,
        mega_only=args.mega_only,
        skip_item_images=args.skip_item_images,
    )
