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
