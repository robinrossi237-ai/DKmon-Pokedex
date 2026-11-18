import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import sys
sys.argv = ["fill"]
import requests
from config import bootstrap_env, get_region_metadata
bootstrap_env()
import sync_pokedex as sp
from database import store_pokemon_bundle, get_cached_species

session = sp.build_session()
POKEAPI = sp.POKEAPI

missing = [144, 145, 467, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477, 478, 479, 480, 481, 482, 483, 484, 485, 486, 487, 488, 489, 490, 491, 492, 493, 494, 495, 496, 497, 498, 499, 500, 501, 502, 503, 504, 505, 506, 507, 508, 509, 598]

done = 0
for pid in missing:
    pokemon_data = sp.fetch_json(session, f"{POKEAPI}/pokemon/{pid}")
    if not pokemon_data:
        print("FAIL fetch pokemon", pid)
        continue
    name = pokemon_data["name"]
    species_data = sp.resolve_species_data(session, name, pokemon_data)
    if not species_data:
        print("FAIL species", pid)
        continue
    sp.cache_evolution_chain(session, species_data)
    image_manifest = sp.download_images(
        session=session,
        pokemon_data=pokemon_data,
        species_data=species_data,
        with_shiny=False,
        skip_images=False,
    )
    store_pokemon_bundle(
        pokemon_data=pokemon_data,
        species_data=species_data,
        image_manifest=image_manifest,
    )
    done += 1
    print("ok", pid, name)

print("done", done)
