import json
import os
import re
import sqlite3
import unicodedata


JSON_COLUMNS = {
    "categories",
    "data",
    "heading_path",
    "infobox",
    "metadata",
    "raw_data",
    "raw_payload",
    "raw_scraped",
    "sections",
    "source_payload",
    "species_data",
}

_PG_TO_SQLITE = (
    (re.compile(r"%s"), "?"),
    (re.compile(r"\bNOW\(\)", re.IGNORECASE), "CURRENT_TIMESTAMP"),
    (re.compile(r"'(\{\}|\[\])'::jsonb", re.IGNORECASE), r"'\1'"),
    (re.compile(r"\bILIKE\b", re.IGNORECASE), "LIKE"),
)


def _unaccent(value):
    if value is None:
        return None
    text = unicodedata.normalize("NFKD", str(value))
    return "".join(char for char in text if not unicodedata.combining(char)).lower()


def translate(sql):
    for pattern, replacement in _PG_TO_SQLITE:
        sql = pattern.sub(replacement, sql)
    return sql


def _decode(row):
    if row is None:
        return None

    decoded = dict(row)
    for key, value in decoded.items():
        if key not in JSON_COLUMNS or not isinstance(value, str):
            continue
        try:
            decoded[key] = json.loads(value)
        except ValueError:
            pass
    return decoded


def _encode(params):
    if params is None:
        return ()
    return tuple(
        json.dumps(value, ensure_ascii=False)
        if isinstance(value, (dict, list))
        else value
        for value in params
    )


class CompatCursor:
    def __init__(self, raw):
        self._raw = raw

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._raw.close()

    def execute(self, sql, params=None):
        sql = translate(sql)
        if params is None and ";" in sql.strip().rstrip(";"):
            self._raw.executescript(sql)
        else:
            self._raw.execute(sql, _encode(params))
        return self

    def executemany(self, sql, seq):
        self._raw.executemany(translate(sql), (_encode(row) for row in seq))
        return self

    def fetchone(self):
        return _decode(self._raw.fetchone())

    def fetchall(self):
        return [_decode(row) for row in self._raw.fetchall()]

    @property
    def rowcount(self):
        return self._raw.rowcount


class CompatConnection:
    def __init__(self, path):
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        self._conn = sqlite3.connect(
            path, timeout=30, check_same_thread=False
        )
        self._conn.row_factory = sqlite3.Row
        self._conn.create_function("unaccent", 1, _unaccent, deterministic=True)
        self._conn.create_collation(
            "FR",
            lambda a, b: (_unaccent(a) > _unaccent(b)) - (_unaccent(a) < _unaccent(b)),
        )
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

    def cursor(self):
        return CompatCursor(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
