"""Export the configured PostgreSQL database to data/dkmon.db."""

import json
import os
import sqlite3
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["DKMON_DB"] = "sqlite"
os.environ["DKMON_DB_PATH"] = str(ROOT / "data" / "dkmon.db")

import database


TABLES = (
    "regions",
    "source_providers",
    "character_roles",
    "pokemon",
    "pokemon_types",
    "pokemon_stats",
    "pokemon_abilities",
    "pokemon_images",
    "characters",
    "character_aliases",
    "character_quotes",
    "character_sources",
    "character_teams",
    "character_team_members",
    "character_team_member_moves",
    "raw_source_documents",
    "pokemon_anime_series",
    "pokemon_cache",
    "species_cache",
    "form_cache",
    "item_cache",
    "ability_cache",
    "move_cache",
    "type_cache",
    "evolution_cache",
)

CACHE_TABLES = (
    "pokemon_cache",
    "species_cache",
    "form_cache",
    "item_cache",
    "ability_cache",
    "move_cache",
    "type_cache",
)


def _sqlite_columns(connection, table):
    return [
        row["name"]
        for row in connection.execute(f'PRAGMA table_info("{table}")')
    ]


def _has_column_index(connection, table, column):
    for index in connection.execute(f'PRAGMA index_list("{table}")'):
        index_name = index["name"].replace('"', '""')
        indexed_columns = [
            row["name"]
            for row in connection.execute(f'PRAGMA index_info("{index_name}")')
        ]
        if indexed_columns == [column]:
            return True
    return False


def _ensure_indexes(connection):
    indexed_columns = [
        ("pokemon", "name"),
        ("characters", "slug"),
        *((table, "name") for table in CACHE_TABLES),
    ]
    for table, column in indexed_columns:
        if not _has_column_index(connection, table, column):
            connection.execute(
                f'CREATE INDEX IF NOT EXISTS "idx_{table}_{column}" '
                f'ON "{table}" ("{column}")'
            )


def _sqlite_value(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def export_database():
    database_path = Path(os.environ["DKMON_DB_PATH"])
    database_path.parent.mkdir(parents=True, exist_ok=True)
    if database_path.exists():
        raise FileExistsError(
            f"{database_path} already exists; move it before running the export."
        )

    database.DB_ENGINE = "postgres"
    source = database.get_conn()
    try:
        database.DB_ENGINE = "sqlite"
        database.init_db()

        target = sqlite3.connect(database_path)
        target.row_factory = sqlite3.Row
        target.execute("PRAGMA foreign_keys=OFF")
        results = []

        try:
            with target:
                for table in TABLES:
                    columns = _sqlite_columns(target, table)
                    column_sql = ", ".join(f'"{column}"' for column in columns)
                    placeholders = ", ".join("?" for _ in columns)
                    insert_sql = (
                        f'INSERT INTO "{table}" ({column_sql}) '
                        f"VALUES ({placeholders})"
                    )

                    with source.cursor() as source_cursor:
                        source_cursor.execute(f'SELECT COUNT(*) AS count FROM "{table}"')
                        source_count = source_cursor.fetchone()["count"]
                        source_cursor.execute(
                            f'SELECT {column_sql} FROM "{table}"'
                        )

                        while True:
                            rows = source_cursor.fetchmany(500)
                            if not rows:
                                break
                            target.executemany(
                                insert_sql,
                                (
                                    tuple(_sqlite_value(row[column]) for column in columns)
                                    for row in rows
                                ),
                            )

                    sqlite_count = target.execute(
                        f'SELECT COUNT(*) AS count FROM "{table}"'
                    ).fetchone()["count"]
                    results.append((table, source_count, sqlite_count))

                _ensure_indexes(target)
                foreign_key_errors = target.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
                if foreign_key_errors:
                    raise RuntimeError(
                        f"SQLite foreign-key check failed: {foreign_key_errors[0]}"
                    )

                print("table | lignes PG | lignes SQLite")
                for table, source_count, sqlite_count in results:
                    print(f"{table} | {source_count} | {sqlite_count}")

                mismatches = [
                    table
                    for table, source_count, sqlite_count in results
                    if source_count != sqlite_count
                ]
                if mismatches:
                    raise RuntimeError(
                        "Row counts differ for: " + ", ".join(mismatches)
                    )
            target.execute("PRAGMA foreign_keys=ON")
        finally:
            target.close()

        target = sqlite3.connect(database_path)
        try:
            target.execute("VACUUM")
            target.execute("ANALYZE")
        finally:
            target.close()
    finally:
        database.DB_ENGINE = "sqlite"
        source.close()


if __name__ == "__main__":
    export_database()
