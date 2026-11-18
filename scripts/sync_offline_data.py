"""Synchronisation unique : télécharge depuis PokeAPI tout ce qui manque en base locale
pour que DKmon fonctionne 100 % hors-ligne.

Usage (depuis la racine du projet, connexion internet requise une seule fois) :
    python scripts/sync_offline_data.py            # tout
    python scripts/sync_offline_data.py --only moves forms
    python scripts/sync_offline_data.py --workers 12

Ensuite le site tourne en mode hors-ligne (DKMON_OFFLINE=1 par défaut).
Le script est relançable : il ne télécharge que ce qui manque encore.
"""
import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

# Le script doit pouvoir appeler internet : on désactive le mode hors-ligne AVANT d'importer l'app
os.environ["DKMON_OFFLINE"] = "0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import app as dk  # noqa: E402
import database as db  # noqa: E402


def existing_names(table):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT name FROM {table}")
        return {str(r["name"]).lower() for r in cur.fetchall()}


def existing_ids(table, column):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute(f"SELECT {column} AS v FROM {table}")
        return {str(r["v"]) for r in cur.fetchall()}


def all_pokemon_raw():
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT name, raw_data, species_data FROM pokemon")
        rows = cur.fetchall()
    out = []
    for r in rows:
        raw = r["raw_data"] or {}
        if isinstance(raw, str):
            raw = json.loads(raw)
        species = r["species_data"] or {}
        if isinstance(species, str):
            species = json.loads(species)
        out.append((str(r["name"]).lower(), raw, species))
    return out


def run_parallel(label, names, fn, workers):
    names = sorted(n for n in names if n)
    if not names:
        print(f"[{label}] rien à télécharger ✔")
        return 0
    print(f"[{label}] {len(names)} élément(s) à télécharger…")
    ok = fail = 0
    started = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fn, n): n for n in names}
        for i, fut in enumerate(as_completed(futures), 1):
            try:
                result = fut.result()
                ok += 1 if result else 0
                fail += 0 if result else 1
            except Exception as exc:  # noqa: BLE001
                fail += 1
                print(f"  ! {futures[fut]} : {exc}")
            if i % 50 == 0 or i == len(names):
                print(f"  {i}/{len(names)}  ({time.time() - started:.0f}s)")
    print(f"[{label}] ok={ok} échecs={fail}")
    return fail


def fetch_type(name):
    if db.get_cached_type(name):
        return True
    r = dk.http_get(f"{dk.POKEAPI}/type/{name}", timeout=15)
    if r.status_code != 200:
        return False
    db.set_cached_type(name, r.json())
    return True


def fetch_chain(chain_id):
    if db.get_cached_evolution_chain(int(chain_id)):
        return True
    r = dk.http_get(f"{dk.POKEAPI}/evolution-chain/{chain_id}", timeout=15)
    if r.status_code != 200:
        return False
    db.set_cached_evolution_chain(int(chain_id), r.json())
    return True


CRY_DIR = os.path.join(os.path.dirname(HERE), "static", "audio", "cries")
CRY_URL = "https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/latest/{id}.ogg"


def fetch_cry(pokemon_id):
    target = os.path.join(CRY_DIR, f"{pokemon_id}.ogg")
    if os.path.exists(target) and os.path.getsize(target) > 0:
        return True
    r = dk.http_get(CRY_URL.format(id=pokemon_id), timeout=20)
    if r.status_code != 200 or not r.content:
        return False
    with open(target, "wb") as fh:
        fh.write(r.content)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="*", default=None,
                        help="moves abilities forms types chains items cries (défaut : tout)")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    want = set(args.only or ["moves", "abilities", "forms", "types", "chains", "items", "cries"])

    pokemon = all_pokemon_raw()
    print(f"{len(pokemon)} Pokémon en base locale.")

    moves, abilities, forms, chains, evo_items, ids = set(), set(), set(), set(), set(), set()
    for name, raw, species in pokemon:
        if raw.get("id"):
            ids.add(str(raw["id"]))
        moves.update(m["move"]["name"] for m in raw.get("moves", []))
        abilities.update(a["ability"]["name"] for a in raw.get("abilities", []))
        species_name = (raw.get("species") or {}).get("name") or name
        # fetch_pokemon_form n'est appelé que pour les formes différentes de l'espèce
        if name != species_name:
            forms.add(name)
        for f in raw.get("forms", []):
            if f.get("name") and f["name"] != species_name:
                forms.add(f["name"])
        url = (species.get("evolution_chain") or {}).get("url", "")
        if url:
            chains.add(url.rstrip("/").split("/")[-1])

    # Capacités Z (avec variantes physique / spéciale des Z génériques)
    z_moves = set(dk.Z_CRYSTAL_BY_MOVE.keys())
    for generic in dk.GENERIC_Z_MOVE_BY_TYPE.values():
        z_moves.update({generic, f"{generic}--physical", f"{generic}--special"})
    moves.update(z_moves)

    failures = 0
    if "moves" in want:
        have = existing_names("move_cache")
        failures += run_parallel("attaques", moves - have, dk.fetch_move, args.workers)
    if "abilities" in want:
        have = existing_names("ability_cache")
        failures += run_parallel("talents", abilities - have, dk.fetch_ability, args.workers)
    if "forms" in want:
        have = existing_names("form_cache")
        failures += run_parallel("formes", forms - have, dk.fetch_pokemon_form, args.workers)
    if "types" in want:
        failures += run_parallel("types", set(dk.ALL_TYPES), fetch_type, args.workers)
    if "chains" in want:
        have = existing_ids("evolution_cache", "chain_id") if _table_exists("evolution_cache") else set()
        failures += run_parallel("chaînes d'évolution", chains - have, fetch_chain, args.workers)
    if "items" in want:
        # objets des évolutions (pierres, etc.) + pierres Méga + cristaux Z
        for cid in chains:
            data = db.get_cached_evolution_chain(int(cid))
            if data:
                _collect_items(data.get("chain") or {}, evo_items)
        items = evo_items | set(dk.MEGA_STONE_BY_FORM.values()) | set(dk.Z_CRYSTAL_BY_MOVE.values())
        have = existing_names("item_cache")
        failures += run_parallel("objets", {i for i in items if i} - have, dk.fetch_item, args.workers)

    if "cries" in want:
        os.makedirs(CRY_DIR, exist_ok=True)
        failures += run_parallel("cris", ids, fetch_cry, args.workers)

    print("\nTerminé." + (" Quelques éléments ont échoué : relance le script pour réessayer." if failures else " Tout est en local ✔"))


def _table_exists(name):
    with db.get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) AS t", (name,))
        return bool(cur.fetchone()["t"])


def _collect_items(node, bag):
    for detail in node.get("evolution_details") or []:
        for key in ("item", "held_item"):
            if detail.get(key):
                bag.add(detail[key]["name"])
    for child in node.get("evolves_to") or []:
        _collect_items(child, bag)


if __name__ == "__main__":
    main()
