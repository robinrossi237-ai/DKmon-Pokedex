"""Fabrique data/dkmon-seed.db (base de départ de l'exe) à partir de data/dkmon.db.

La base de travail n'est jamais modifiée : on travaille sur une copie, puis on retire
ce que l'application de bureau ne lit jamais.

- character_sources.raw_html et raw_source_documents.content_html : HTML Bulbapedia
  brut, lu uniquement par l'admin et les scripts de synchronisation (admin bloquée en
  mode bureau).
- pokemon_cache : copie exacte de la table pokemon (vérifié par ce script avant de la
  vider). get_cached_pokemon() se rabat sur la table pokemon, avec un résultat identique.

Usage : python scripts/build_seed_db.py [--source data/dkmon.db] [--output data/dkmon-seed.db]
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mb(path):
    return os.path.getsize(path) / 1048576


def check_pokemon_cache_is_duplicate(seed_path):
    """Refuse de vider pokemon_cache si une ligne diffère de la table pokemon."""
    os.environ["DKMON_DB"] = "sqlite"
    os.environ["DKMON_DB_PATH"] = seed_path
    sys.path.insert(0, ROOT)
    import database as db

    with db.get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT name, data FROM pokemon_cache")
            cache = {row["name"]: row["data"] for row in cur.fetchall()}
            cur.execute(
                "SELECT name, raw_data, species_data, rarity_class, official_artwork_path, "
                "shiny_artwork_path, default_sprite_path FROM pokemon"
            )
            rows = {row["name"]: row for row in cur.fetchall()}

    for name, data in cache.items():
        row = rows.get(name)
        if row is None:
            return f"{name} est dans pokemon_cache mais pas dans pokemon"
        hydrated = db._hydrate_pokemon_row(row)
        if json.dumps(hydrated, sort_keys=True) != json.dumps(data, sort_keys=True):
            return f"{name} diffère entre pokemon_cache et pokemon"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default=os.path.join(ROOT, "data", "dkmon.db"))
    parser.add_argument("--output", default=os.path.join(ROOT, "data", "dkmon-seed.db"))
    args = parser.parse_args()

    if not os.path.isfile(args.source):
        raise SystemExit(f"Base source introuvable : {args.source}")
    if os.path.abspath(args.source) == os.path.abspath(args.output):
        raise SystemExit("La sortie doit être différente de la source.")

    tmp_path = args.output + ".tmp"
    for leftover in (tmp_path, tmp_path + "-wal", tmp_path + "-shm"):
        if os.path.exists(leftover):
            os.remove(leftover)

    # Copie cohérente même si la base source est ouverte (API de sauvegarde SQLite).
    src = sqlite3.connect(f"file:{args.source}?mode=ro", uri=True)
    dst = sqlite3.connect(tmp_path)
    src.backup(dst)
    src.close()
    dst.execute("PRAGMA journal_mode=DELETE")
    dst.close()
    print(f"Source : {mb(args.source):.0f} Mo")

    problem = check_pokemon_cache_is_duplicate(tmp_path)

    conn = sqlite3.connect(tmp_path)
    conn.execute("UPDATE character_sources SET raw_html = NULL")
    conn.execute("UPDATE raw_source_documents SET content_html = NULL")
    if problem:
        print(f"pokemon_cache conservé : {problem}")
    else:
        conn.execute("DELETE FROM pokemon_cache")
        print("pokemon_cache vidé (copie exacte de la table pokemon).")
    conn.commit()
    conn.execute("VACUUM")
    conn.execute("ANALYZE")
    conn.close()

    os.replace(tmp_path, args.output)
    print(f"Seed : {mb(args.output):.0f} Mo -> {args.output}")


if __name__ == "__main__":
    main()
