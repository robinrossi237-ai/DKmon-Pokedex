"""PostgreSQL helper; install requirements-postgres.txt and set DKMON_DB=postgres."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import os

import psycopg2
from psycopg2 import sql

from config import bootstrap_env

bootstrap_env()


def create_database_if_missing() -> None:
    db_name = os.environ.get("PGDATABASE", "DKmon_Pokedex")
    admin_db = os.environ.get("PGADMIN_DATABASE", "postgres")

    conn = psycopg2.connect(
        dbname=admin_db,
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD"),
        host=os.environ.get("PGHOST", "localhost"),
        port=os.environ.get("PGPORT", "5432"),
    )
    conn.autocommit = True

    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            exists = cur.fetchone() is not None
            if exists:
                print(f"Database '{db_name}' already exists.")
                return

            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
            print(f"Database '{db_name}' created successfully.")
    finally:
        conn.close()


if __name__ == "__main__":
    create_database_if_missing()
