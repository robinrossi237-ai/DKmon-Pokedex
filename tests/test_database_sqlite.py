import sqlite3

from db_sqlite import CompatConnection


def test_sqlite_compatibility_serializes_json_and_searches_without_accents(tmp_path):
    database_path = tmp_path / "compat.sqlite"
    with CompatConnection(str(database_path)) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE records (name TEXT, data TEXT)"
            )
            cur.execute(
                "INSERT INTO records (name, data) VALUES (%s, %s)",
                ("Évoli", {"id": 133, "name": "Évoli"}),
            )
            cur.execute(
                """
                SELECT data, CAST(data->>'id' AS INTEGER) AS pokemon_id
                FROM records
                WHERE unaccent(name) ILIKE unaccent(%s)
                """,
                ("%evoli%",),
            )
            row = cur.fetchone()

    assert row["data"] == {"id": 133, "name": "Évoli"}
    assert row["pokemon_id"] == 133


def test_sqlite_fr_collation_sorts_names_without_case_or_accents(tmp_path):
    database_path = tmp_path / "collation.sqlite"
    with CompatConnection(str(database_path)) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE TABLE characters (name TEXT)")
            cur.executemany(
                "INSERT INTO characters (name) VALUES (%s)",
                [
                    ("Giovanni (Pocket Monsters)",),
                    ("Giovanni (anime)",),
                    ("Zulu",),
                    ("Éclair",),
                ],
            )
            cur.execute("SELECT name FROM characters ORDER BY name COLLATE FR")
            names = [row["name"] for row in cur.fetchall()]

    assert names == [
        "Éclair",
        "Giovanni (anime)",
        "Giovanni (Pocket Monsters)",
        "Zulu",
    ]


def test_sqlite_user_database_is_seeded_once(tmp_path, monkeypatch):
    import database

    app_root = tmp_path / "app"
    seed_directory = app_root / "data"
    seed_directory.mkdir(parents=True)
    seed_path = seed_directory / "dkmon-seed.db"
    with sqlite3.connect(seed_path) as seed:
        seed.execute("CREATE TABLE seed_data (value TEXT)")
        seed.execute("INSERT INTO seed_data VALUES ('seed')")

    user_data = tmp_path / "user-data"
    monkeypatch.setattr(database, "PROJECT_ROOT", app_root)
    monkeypatch.setenv("DKMON_USER_DATA", str(user_data))
    monkeypatch.delenv("DKMON_DB_PATH", raising=False)

    database_path = database.get_sqlite_path()
    with sqlite3.connect(database_path) as user_database:
        value = user_database.execute("SELECT value FROM seed_data").fetchone()[0]
        user_database.execute("CREATE TABLE user_data (value TEXT)")

    assert value == "seed"
    assert database.get_sqlite_path() == database_path
    with sqlite3.connect(database_path) as user_database:
        assert user_database.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'user_data'"
        ).fetchone()
