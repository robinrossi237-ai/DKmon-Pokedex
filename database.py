import logging
import os
import shutil
from datetime import datetime, timedelta

from config import PROJECT_ROOT, bootstrap_env, get_region_metadata

bootstrap_env()

DB_ENGINE = os.environ.get("DKMON_DB", "sqlite").lower()
if DB_ENGINE not in {"sqlite", "postgres"}:
    raise ValueError(f"Unsupported DKMON_DB engine: {DB_ENGINE}")

if DB_ENGINE == "postgres":
    from psycopg2.extras import Json
else:

    def Json(value):
        return value

TOTAL_POKEMON = int(os.environ.get("TOTAL_POKEMON", "1025"))


def get_database_url():
    return os.environ.get("DATABASE_URL")


def get_sqlite_path():
    user_data_dir = os.environ.get("DKMON_USER_DATA")
    if user_data_dir:
        database_path = os.environ.get("DKMON_DB_PATH") or os.path.join(
            user_data_dir, "dkmon.db"
        )
        if not os.path.exists(database_path):
            seed_path = os.path.join(str(PROJECT_ROOT), "data", "dkmon-seed.db")
            if not os.path.isfile(seed_path):
                raise FileNotFoundError(
                    f"SQLite seed database not found: {seed_path}"
                )
            os.makedirs(os.path.dirname(os.path.abspath(database_path)), exist_ok=True)
            shutil.copy2(seed_path, database_path)
        return database_path

    return os.environ.get("DKMON_DB_PATH") or os.path.join(
        str(PROJECT_ROOT), "data", "dkmon.db"
    )


def get_conn():
    if DB_ENGINE == "sqlite":
        from db_sqlite import CompatConnection

        return CompatConnection(get_sqlite_path())

    database_url = get_database_url()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is missing. Set PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE "
            "or define DATABASE_URL directly."
        )
    import psycopg2
    from psycopg2.extras import RealDictCursor

    return psycopg2.connect(database_url, cursor_factory=RealDictCursor)


def _log_sql_exception():
    if os.environ.get("DKMON_DEBUG_SQL", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }:
        logging.exception("Database operation failed")


def _derive_rarity_class(pokemon_data, species_data):
    species_data = species_data or {}
    if species_data.get("is_legendary"):
        return "legendary"
    if species_data.get("is_mythical"):
        return "mythical"
    base_experience = pokemon_data.get("base_experience")
    capture_rate = species_data.get("capture_rate", 255)
    if (
        base_experience is not None
        and base_experience >= 300
        and isinstance(capture_rate, int)
        and capture_rate <= 45
    ):
        return "ultra_rare"
    return "normal"


def _display_name_from_species(species_data, default_name):
    for language in ("fr", "en"):
        for item in species_data.get("names", []):
            if item.get("language", {}).get("name") == language:
                return item.get("name") or default_name.capitalize()
    return default_name.capitalize()


def _ensure_sprite_blocks(pokemon_data):
    sprites = pokemon_data.setdefault("sprites", {})
    sprites.setdefault("other", {})
    sprites["other"].setdefault("official-artwork", {})
    return sprites


def _apply_image_manifest(pokemon_data, image_manifest):
    if not image_manifest:
        return pokemon_data

    sprites = _ensure_sprite_blocks(pokemon_data)
    official = sprites["other"]["official-artwork"]

    if image_manifest.get("official_artwork", {}).get("web_path"):
        official["front_default"] = image_manifest["official_artwork"]["web_path"]
    if image_manifest.get("official_artwork_shiny", {}).get("web_path"):
        official["front_shiny"] = image_manifest["official_artwork_shiny"]["web_path"]
    if image_manifest.get("front_default", {}).get("web_path"):
        sprites["front_default"] = image_manifest["front_default"]["web_path"]
    if image_manifest.get("front_shiny", {}).get("web_path"):
        sprites["front_shiny"] = image_manifest["front_shiny"]["web_path"]

    return pokemon_data


def _build_pokemon_payload(
    pokemon_data,
    species_data,
    image_manifest=None,
    display_name_override=None,
):
    payload = dict(pokemon_data)
    payload["species_data"] = species_data
    if display_name_override:
        payload["display_name"] = display_name_override
    payload["rarity_class"] = payload.get("rarity_class") or _derive_rarity_class(
        payload, species_data
    )
    return _apply_image_manifest(payload, image_manifest)


def _hydrate_pokemon_row(row):
    if not row:
        return None

    payload = dict(row.get("raw_data") or {})
    species_data = row.get("species_data") or payload.get("species_data") or {}
    payload["species_data"] = species_data
    payload["rarity_class"] = payload.get("rarity_class") or row.get("rarity_class") or _derive_rarity_class(
        payload, species_data
    )

    image_manifest = {}
    if row.get("official_artwork_path"):
        image_manifest["official_artwork"] = {"web_path": row["official_artwork_path"]}
    if row.get("shiny_artwork_path"):
        image_manifest["official_artwork_shiny"] = {"web_path": row["shiny_artwork_path"]}
    if row.get("default_sprite_path"):
        image_manifest["front_default"] = {"web_path": row["default_sprite_path"]}

    return _apply_image_manifest(payload, image_manifest)


def _hydrate_pokemon_anime_series_row(row):
    if not row:
        return None

    payload = dict(row.get("data") or {})
    remote_image = row.get("image_url") or payload.get("image_remote_url") or payload.get("image_url") or payload.get("image") or ""
    local_image = row.get("image_local_path") or payload.get("image_local_path") or ""

    if remote_image:
        payload["image_remote_url"] = remote_image
    if local_image:
        payload["image_local_path"] = local_image

    preferred_image = local_image or remote_image
    if preferred_image:
        payload["image"] = preferred_image
        payload["image_small"] = payload.get("image_small") or preferred_image

    return payload


def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            schema_sql = """
                CREATE TABLE IF NOT EXISTS regions (
                    id SERIAL PRIMARY KEY,
                    slug VARCHAR(50) UNIQUE NOT NULL,
                    name VARCHAR(100) NOT NULL,
                    generation_key VARCHAR(50) UNIQUE,
                    sort_order INTEGER NOT NULL DEFAULT 999,
                    image_root TEXT,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS pokemon (
                    pokemon_id INTEGER PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    display_name VARCHAR(150) NOT NULL,
                    species_name VARCHAR(100) NOT NULL,
                    generation_key VARCHAR(50),
                    region_id INTEGER REFERENCES regions(id),
                    rarity_class VARCHAR(30) NOT NULL DEFAULT 'normal',
                    is_legendary BOOLEAN NOT NULL DEFAULT FALSE,
                    is_mythical BOOLEAN NOT NULL DEFAULT FALSE,
                    primary_type VARCHAR(50),
                    secondary_type VARCHAR(50),
                    height INTEGER,
                    weight INTEGER,
                    base_experience INTEGER,
                    capture_rate INTEGER,
                    base_happiness INTEGER,
                    habitat VARCHAR(100),
                    color VARCHAR(50),
                    evolution_chain_id INTEGER,
                    official_artwork_path TEXT,
                    shiny_artwork_path TEXT,
                    default_sprite_path TEXT,
                    raw_data JSONB NOT NULL,
                    species_data JSONB NOT NULL,
                    imported_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS pokemon_types (
                    pokemon_id INTEGER NOT NULL REFERENCES pokemon(pokemon_id) ON DELETE CASCADE,
                    slot INTEGER NOT NULL,
                    type_name VARCHAR(50) NOT NULL,
                    PRIMARY KEY (pokemon_id, slot)
                );

                CREATE TABLE IF NOT EXISTS pokemon_stats (
                    pokemon_id INTEGER NOT NULL REFERENCES pokemon(pokemon_id) ON DELETE CASCADE,
                    stat_name VARCHAR(50) NOT NULL,
                    base_stat INTEGER NOT NULL,
                    effort INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (pokemon_id, stat_name)
                );

                CREATE TABLE IF NOT EXISTS pokemon_abilities (
                    pokemon_id INTEGER NOT NULL REFERENCES pokemon(pokemon_id) ON DELETE CASCADE,
                    ability_name VARCHAR(100) NOT NULL,
                    slot INTEGER NOT NULL,
                    is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
                    PRIMARY KEY (pokemon_id, ability_name)
                );

                CREATE TABLE IF NOT EXISTS pokemon_images (
                    pokemon_id INTEGER NOT NULL REFERENCES pokemon(pokemon_id) ON DELETE CASCADE,
                    image_kind VARCHAR(50) NOT NULL,
                    local_path TEXT NOT NULL,
                    web_path TEXT NOT NULL,
                    source_url TEXT,
                    is_downloaded BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW(),
                    PRIMARY KEY (pokemon_id, image_kind)
                );

                CREATE TABLE IF NOT EXISTS source_providers (
                    id SERIAL PRIMARY KEY,
                    slug VARCHAR(100) UNIQUE NOT NULL,
                    name VARCHAR(150) NOT NULL,
                    provider_kind VARCHAR(50) NOT NULL DEFAULT 'wiki',
                    base_url TEXT,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS character_roles (
                    id SERIAL PRIMARY KEY,
                    slug VARCHAR(100) UNIQUE NOT NULL,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    description TEXT
                );

                CREATE TABLE IF NOT EXISTS characters (
                    id SERIAL PRIMARY KEY,
                    slug VARCHAR(150) UNIQUE NOT NULL,
                    name VARCHAR(150) NOT NULL,
                    display_name VARCHAR(150),
                    role_id INTEGER REFERENCES character_roles(id),
                    region_id INTEGER REFERENCES regions(id),
                    gender VARCHAR(30),
                    age INTEGER,
                    hometown VARCHAR(150),
                    description TEXT,
                    personality TEXT,
                    appearance TEXT,
                    biography TEXT,
                    image_url TEXT,
                    official_artwork_url TEXT,
                    image_local_path TEXT,
                    official_artwork_local_path TEXT,
                    first_appearance TEXT,
                    signature_pokemon_id INTEGER REFERENCES pokemon(pokemon_id),
                    anime BOOLEAN NOT NULL DEFAULT FALSE,
                    manga BOOLEAN NOT NULL DEFAULT FALSE,
                    games BOOLEAN NOT NULL DEFAULT TRUE,
                    categories JSONB NOT NULL DEFAULT '[]'::jsonb,
                    sections JSONB NOT NULL DEFAULT '{}'::jsonb,
                    infobox JSONB NOT NULL DEFAULT '{}'::jsonb,
                    raw_scraped JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                ALTER TABLE characters
                ADD COLUMN IF NOT EXISTS image_local_path TEXT;

                ALTER TABLE characters
                ADD COLUMN IF NOT EXISTS official_artwork_local_path TEXT;

                CREATE TABLE IF NOT EXISTS character_aliases (
                    id SERIAL PRIMARY KEY,
                    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
                    alias VARCHAR(150) NOT NULL,
                    locale VARCHAR(10),
                    alias_kind VARCHAR(50) NOT NULL DEFAULT 'alternate-name',
                    UNIQUE (character_id, alias, locale, alias_kind)
                );

                CREATE TABLE IF NOT EXISTS character_quotes (
                    id SERIAL PRIMARY KEY,
                    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
                    quote_text TEXT NOT NULL,
                    source_label VARCHAR(150),
                    created_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS character_sources (
                    id SERIAL PRIMARY KEY,
                    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
                    source_provider_id INTEGER REFERENCES source_providers(id),
                    page_title VARCHAR(255),
                    page_url TEXT NOT NULL,
                    fetched_at TIMESTAMP,
                    source_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    raw_wikitext TEXT,
                    raw_html TEXT,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW(),
                    UNIQUE (character_id, page_url)
                );

                CREATE TABLE IF NOT EXISTS character_teams (
                    id SERIAL PRIMARY KEY,
                    character_id INTEGER NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
                    source_provider_id INTEGER REFERENCES source_providers(id),
                    team_key VARCHAR(255) UNIQUE NOT NULL,
                    game_label VARCHAR(150),
                    battle_label VARCHAR(150),
                    location_label VARCHAR(255),
                    heading_path JSONB NOT NULL DEFAULT '[]'::jsonb,
                    prize_text VARCHAR(150),
                    team_size INTEGER,
                    notes TEXT,
                    raw_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS character_team_members (
                    id SERIAL PRIMARY KEY,
                    team_id INTEGER NOT NULL REFERENCES character_teams(id) ON DELETE CASCADE,
                    slot INTEGER NOT NULL,
                    pokemon_id INTEGER REFERENCES pokemon(pokemon_id),
                    pokemon_name VARCHAR(150) NOT NULL,
                    pokemon_form_label VARCHAR(150),
                    gender VARCHAR(30),
                    level_text VARCHAR(100),
                    level_value INTEGER,
                    held_item_name VARCHAR(150),
                    ability_name VARCHAR(150),
                    type1 VARCHAR(50),
                    type2 VARCHAR(50),
                    pokedex_number INTEGER,
                    raw_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    UNIQUE (team_id, slot)
                );

                CREATE TABLE IF NOT EXISTS character_team_member_moves (
                    id SERIAL PRIMARY KEY,
                    team_member_id INTEGER NOT NULL REFERENCES character_team_members(id) ON DELETE CASCADE,
                    slot INTEGER NOT NULL,
                    move_name VARCHAR(150) NOT NULL,
                    move_type VARCHAR(50),
                    move_category VARCHAR(50),
                    raw_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    UNIQUE (team_member_id, slot)
                );

                CREATE TABLE IF NOT EXISTS raw_source_documents (
                    id SERIAL PRIMARY KEY,
                    source_provider_id INTEGER REFERENCES source_providers(id),
                    entity_type VARCHAR(50),
                    entity_slug VARCHAR(150),
                    source_url TEXT NOT NULL,
                    content_hash TEXT,
                    content_html TEXT,
                    content_text TEXT,
                    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                    fetched_at TIMESTAMP,
                    parsed_at TIMESTAMP DEFAULT NOW(),
                    created_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS pokemon_anime_series (
                    mal_id INTEGER PRIMARY KEY,
                    slug VARCHAR(200) UNIQUE NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    display_title VARCHAR(255) NOT NULL,
                    media_type VARCHAR(50),
                    era_key VARCHAR(80),
                    region_slug VARCHAR(80),
                    year INTEGER,
                    year_sort INTEGER,
                    status_label VARCHAR(120),
                    episodes INTEGER,
                    score NUMERIC(4,2),
                    image_url TEXT,
                    image_local_path TEXT,
                    mal_url TEXT,
                    data JSONB NOT NULL DEFAULT '{}'::jsonb,
                    source_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    fetched_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                );

                ALTER TABLE pokemon_anime_series
                ADD COLUMN IF NOT EXISTS image_local_path TEXT;

                CREATE TABLE IF NOT EXISTS pokemon_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS species_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS form_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS item_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS ability_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS move_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS type_cache (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) UNIQUE NOT NULL,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS evolution_cache (
                    chain_id INTEGER PRIMARY KEY,
                    data JSONB NOT NULL,
                    fetched_at TIMESTAMP DEFAULT NOW()
                );

                CREATE INDEX IF NOT EXISTS idx_regions_generation_key ON regions(generation_key);
                CREATE INDEX IF NOT EXISTS idx_pokemon_name ON pokemon(name);
                CREATE INDEX IF NOT EXISTS idx_pokemon_display_name ON pokemon(display_name);
                CREATE INDEX IF NOT EXISTS idx_pokemon_generation ON pokemon(generation_key);
                CREATE INDEX IF NOT EXISTS idx_pokemon_region ON pokemon(region_id);
                CREATE INDEX IF NOT EXISTS idx_pokemon_primary_type ON pokemon(primary_type);
                CREATE INDEX IF NOT EXISTS idx_pokemon_rarity ON pokemon(rarity_class);
                CREATE INDEX IF NOT EXISTS idx_source_providers_slug ON source_providers(slug);
                CREATE INDEX IF NOT EXISTS idx_characters_name ON characters(name);
                CREATE INDEX IF NOT EXISTS idx_characters_role ON characters(role_id);
                CREATE INDEX IF NOT EXISTS idx_characters_region ON characters(region_id);
                CREATE INDEX IF NOT EXISTS idx_character_sources_character ON character_sources(character_id);
                CREATE INDEX IF NOT EXISTS idx_character_teams_character ON character_teams(character_id);
                CREATE INDEX IF NOT EXISTS idx_character_team_members_team ON character_team_members(team_id);
                CREATE INDEX IF NOT EXISTS idx_character_quotes_character ON character_quotes(character_id);
                CREATE INDEX IF NOT EXISTS idx_raw_source_documents_entity ON raw_source_documents(entity_type, entity_slug);
                CREATE INDEX IF NOT EXISTS idx_pokemon_anime_series_year_sort ON pokemon_anime_series(year_sort, display_title);
                CREATE INDEX IF NOT EXISTS idx_pokemon_anime_series_era_key ON pokemon_anime_series(era_key);
                CREATE INDEX IF NOT EXISTS idx_pokemon_anime_series_region_slug ON pokemon_anime_series(region_slug);
                CREATE INDEX IF NOT EXISTS idx_pokemon_cache_name ON pokemon_cache(name);
                CREATE INDEX IF NOT EXISTS idx_species_cache_name ON species_cache(name);
                CREATE INDEX IF NOT EXISTS idx_form_cache_name ON form_cache(name);
                CREATE INDEX IF NOT EXISTS idx_item_cache_name ON item_cache(name);
                CREATE INDEX IF NOT EXISTS idx_ability_cache_name ON ability_cache(name);
                CREATE INDEX IF NOT EXISTS idx_move_cache_name ON move_cache(name);
                CREATE INDEX IF NOT EXISTS idx_type_cache_name ON type_cache(name);
                """
            if DB_ENGINE == "sqlite":
                schema_sql = schema_sql.replace(
                    "SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT"
                )
                schema_sql = schema_sql.replace("JSONB", "TEXT")
                schema_sql = schema_sql.replace("'[]'::jsonb", "'[]'")
                schema_sql = schema_sql.replace("'{}'::jsonb", "'{}'")
                schema_sql = schema_sql.replace(
                    "ALTER TABLE characters\n"
                    "                ADD COLUMN IF NOT EXISTS image_local_path TEXT;",
                    "",
                )
                schema_sql = schema_sql.replace(
                    "ALTER TABLE characters\n"
                    "                ADD COLUMN IF NOT EXISTS official_artwork_local_path TEXT;",
                    "",
                )
                schema_sql = schema_sql.replace(
                    "ALTER TABLE pokemon_anime_series\n"
                    "                ADD COLUMN IF NOT EXISTS image_local_path TEXT;",
                    "",
                )
            cur.execute(schema_sql)
            conn.commit()


def store_pokemon_bundle(
    pokemon_data,
    species_data,
    image_manifest=None,
    display_name_override=None,
):
    payload = _build_pokemon_payload(
        pokemon_data,
        species_data,
        image_manifest,
        display_name_override=display_name_override,
    )
    generation_name = (species_data.get("generation") or {}).get("name", "")
    region = get_region_metadata(generation_name)
    types = pokemon_data.get("types", [])
    abilities = pokemon_data.get("abilities", [])
    stats = pokemon_data.get("stats", [])
    evolution_chain_url = (species_data.get("evolution_chain") or {}).get("url", "")
    evolution_chain_id = None
    if evolution_chain_url:
        try:
            evolution_chain_id = int(evolution_chain_url.rstrip("/").split("/")[-1])
        except ValueError:
            evolution_chain_id = None

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO regions (slug, name, generation_key, sort_order, image_root, updated_at)
                VALUES (%s, %s, %s, %s, %s, NOW())
                ON CONFLICT (slug) DO UPDATE
                SET name = EXCLUDED.name,
                    generation_key = EXCLUDED.generation_key,
                    sort_order = EXCLUDED.sort_order,
                    image_root = EXCLUDED.image_root,
                    updated_at = NOW()
                RETURNING id
                """,
                (
                    region["slug"],
                    region["name"],
                    generation_name or None,
                    region["order"],
                    f"/static/images/pokemon/{region['slug']}",
                ),
            )
            region_row = cur.fetchone()
            region_id = region_row["id"] if region_row else None

            cur.execute(
                """
                INSERT INTO pokemon (
                    pokemon_id, name, display_name, species_name, generation_key, region_id,
                    rarity_class, is_legendary, is_mythical, primary_type, secondary_type,
                    height, weight, base_experience, capture_rate, base_happiness, habitat,
                    color, evolution_chain_id, official_artwork_path, shiny_artwork_path,
                    default_sprite_path, raw_data, species_data, updated_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s, NOW()
                )
                ON CONFLICT (pokemon_id) DO UPDATE
                SET name = EXCLUDED.name,
                    display_name = EXCLUDED.display_name,
                    species_name = EXCLUDED.species_name,
                    generation_key = EXCLUDED.generation_key,
                    region_id = EXCLUDED.region_id,
                    rarity_class = EXCLUDED.rarity_class,
                    is_legendary = EXCLUDED.is_legendary,
                    is_mythical = EXCLUDED.is_mythical,
                    primary_type = EXCLUDED.primary_type,
                    secondary_type = EXCLUDED.secondary_type,
                    height = EXCLUDED.height,
                    weight = EXCLUDED.weight,
                    base_experience = EXCLUDED.base_experience,
                    capture_rate = EXCLUDED.capture_rate,
                    base_happiness = EXCLUDED.base_happiness,
                    habitat = EXCLUDED.habitat,
                    color = EXCLUDED.color,
                    evolution_chain_id = EXCLUDED.evolution_chain_id,
                    official_artwork_path = COALESCE(
                        EXCLUDED.official_artwork_path,
                        pokemon.official_artwork_path
                    ),
                    shiny_artwork_path = COALESCE(
                        EXCLUDED.shiny_artwork_path,
                        pokemon.shiny_artwork_path
                    ),
                    default_sprite_path = COALESCE(
                        EXCLUDED.default_sprite_path,
                        pokemon.default_sprite_path
                    ),
                    raw_data = EXCLUDED.raw_data,
                    species_data = EXCLUDED.species_data,
                    updated_at = NOW()
                """,
                (
                    pokemon_data.get("id"),
                    pokemon_data.get("name", "").lower(),
                    display_name_override
                    or _display_name_from_species(
                        species_data, pokemon_data.get("name", "pokemon")
                    ),
                    (pokemon_data.get("species") or {}).get(
                        "name", pokemon_data.get("name", "")
                    ),
                    generation_name or None,
                    region_id,
                    payload.get("rarity_class", "normal"),
                    bool(species_data.get("is_legendary", False)),
                    bool(species_data.get("is_mythical", False)),
                    types[0]["type"]["name"] if len(types) >= 1 else None,
                    types[1]["type"]["name"] if len(types) >= 2 else None,
                    pokemon_data.get("height"),
                    pokemon_data.get("weight"),
                    pokemon_data.get("base_experience"),
                    species_data.get("capture_rate"),
                    species_data.get("base_happiness"),
                    (species_data.get("habitat") or {}).get("name"),
                    (species_data.get("color") or {}).get("name"),
                    evolution_chain_id,
                    image_manifest.get("official_artwork", {}).get("web_path")
                    if image_manifest
                    else None,
                    image_manifest.get("official_artwork_shiny", {}).get("web_path")
                    if image_manifest
                    else None,
                    image_manifest.get("front_default", {}).get("web_path")
                    if image_manifest
                    else None,
                    Json(payload),
                    Json(species_data),
                ),
            )

            cur.execute("DELETE FROM pokemon_types WHERE pokemon_id = %s", (pokemon_data["id"],))
            for type_item in types:
                cur.execute(
                    """
                    INSERT INTO pokemon_types (pokemon_id, slot, type_name)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        pokemon_data["id"],
                        type_item.get("slot"),
                        type_item.get("type", {}).get("name"),
                    ),
                )

            cur.execute("DELETE FROM pokemon_stats WHERE pokemon_id = %s", (pokemon_data["id"],))
            for stat_item in stats:
                cur.execute(
                    """
                    INSERT INTO pokemon_stats (pokemon_id, stat_name, base_stat, effort)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        pokemon_data["id"],
                        stat_item.get("stat", {}).get("name"),
                        stat_item.get("base_stat", 0),
                        stat_item.get("effort", 0),
                    ),
                )

            cur.execute(
                "DELETE FROM pokemon_abilities WHERE pokemon_id = %s", (pokemon_data["id"],)
            )
            for ability_item in abilities:
                cur.execute(
                    """
                    INSERT INTO pokemon_abilities (pokemon_id, ability_name, slot, is_hidden)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        pokemon_data["id"],
                        ability_item.get("ability", {}).get("name"),
                        ability_item.get("slot", 0),
                        bool(ability_item.get("is_hidden", False)),
                    ),
                )

            if image_manifest:
                for image_kind, image_data in image_manifest.items():
                    cur.execute(
                        """
                        INSERT INTO pokemon_images (
                            pokemon_id, image_kind, local_path, web_path, source_url,
                            is_downloaded, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, NOW())
                        ON CONFLICT (pokemon_id, image_kind) DO UPDATE
                        SET local_path = EXCLUDED.local_path,
                            web_path = EXCLUDED.web_path,
                            source_url = EXCLUDED.source_url,
                            is_downloaded = EXCLUDED.is_downloaded,
                            updated_at = NOW()
                        """,
                        (
                            pokemon_data["id"],
                            image_kind,
                            image_data.get("local_path", ""),
                            image_data.get("web_path", ""),
                            image_data.get("source_url"),
                            bool(image_data.get("downloaded", False)),
                        ),
                    )

            cur.execute(
                """
                INSERT INTO pokemon_cache (name, data, fetched_at)
                VALUES (%s, %s, NOW())
                ON CONFLICT (name) DO UPDATE
                SET data = EXCLUDED.data, fetched_at = NOW()
                """,
                (pokemon_data.get("name", "").lower(), Json(payload)),
            )
            cur.execute(
                """
                INSERT INTO species_cache (name, data, fetched_at)
                VALUES (%s, %s, NOW())
                ON CONFLICT (name) DO UPDATE
                SET data = EXCLUDED.data, fetched_at = NOW()
                """,
                (
                    (pokemon_data.get("species") or {}).get(
                        "name", pokemon_data.get("name", "")
                    ).lower(),
                    Json(species_data),
                ),
            )
            conn.commit()


def pokemon_exists(name_or_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                if str(name_or_id).isdigit():
                    cur.execute(
                        "SELECT 1 FROM pokemon WHERE pokemon_id = %s",
                        (int(name_or_id),),
                    )
                else:
                    cur.execute(
                        "SELECT 1 FROM pokemon WHERE name = %s",
                        (str(name_or_id).lower(),),
                    )
                return cur.fetchone() is not None
    except Exception:
        _log_sql_exception()
        return False


def get_cached_pokemon(name_or_id):
    key = str(name_or_id).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                if key.isdigit():
                    cur.execute(
                        """
                        SELECT raw_data, species_data, rarity_class, official_artwork_path,
                               shiny_artwork_path, default_sprite_path
                        FROM pokemon
                        WHERE pokemon_id = %s
                        """,
                        (int(key),),
                    )
                    row = cur.fetchone()
                    if row:
                        return _hydrate_pokemon_row(row)

                cur.execute(
                    "SELECT data, fetched_at FROM pokemon_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]

                cur.execute(
                    """
                    SELECT raw_data, species_data, rarity_class, official_artwork_path,
                           shiny_artwork_path, default_sprite_path
                    FROM pokemon
                    WHERE name = %s
                    """,
                    (key,),
                )
                row = cur.fetchone()
                if row:
                    return _hydrate_pokemon_row(row)
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_pokemon(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO pokemon_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (name.lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_species(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM species_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]

                cur.execute(
                    "SELECT species_data FROM pokemon WHERE species_name = %s OR name = %s",
                    (key, key),
                )
                row = cur.fetchone()
                if row:
                    return row["species_data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_species(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO species_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (name.lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_form(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM form_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_form(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO form_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (str(name).lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_item(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM item_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def get_cached_ability(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM ability_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_ability(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO ability_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (str(name).lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_move(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM move_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_move(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO move_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (str(name).lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def set_cached_item(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO item_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (str(name).lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_type(name):
    key = str(name).lower()
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data, fetched_at FROM type_cache WHERE name = %s",
                    (key,),
                )
                row = cur.fetchone()
                if row:  # données locales permanentes (mode hors-ligne)
                    return row["data"]
    except Exception:
        _log_sql_exception()
        pass
    return None


def set_cached_type(name, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO type_cache (name, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (name) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (str(name).lower(), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_cached_evolution_chain(chain_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT data FROM evolution_cache WHERE chain_id = %s",
                    (int(chain_id),),
                )
                row = cur.fetchone()
                return row["data"] if row else None
    except Exception:
        _log_sql_exception()
        return None


def set_cached_evolution_chain(chain_id, data):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO evolution_cache (chain_id, data, fetched_at)
                    VALUES (%s, %s, NOW())
                    ON CONFLICT (chain_id) DO UPDATE
                    SET data = EXCLUDED.data, fetched_at = NOW()
                    """,
                    (int(chain_id), Json(data)),
                )
                conn.commit()
    except Exception:
        _log_sql_exception()
        pass


def get_basic_pokemon_index():
    try:
        base_url = os.environ.get("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2").rstrip("/")
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT pokemon_id, name
                    FROM pokemon
                    WHERE pokemon_id <= %s
                    ORDER BY pokemon_id
                    """,
                    (TOTAL_POKEMON,),
                )
                rows = cur.fetchall()
                return [
                    {
                        "name": row["name"],
                        "url": f"{base_url}/pokemon/{row['pokemon_id']}/",
                    }
                    for row in rows
                ]
    except Exception:
        _log_sql_exception()
        return []


def search_pokemon_in_cache(query, limit=10):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT name, display_name, CAST(pokemon_id AS TEXT) AS pokedex_id,
                           COALESCE(official_artwork_path, default_sprite_path, '') AS sprite
                    FROM pokemon
                    WHERE unaccent(name) ILIKE unaccent(%s) OR unaccent(display_name) ILIKE unaccent(%s)
                    ORDER BY pokemon_id
                    LIMIT %s
                    """,
                    (f"%{query}%", f"%{query}%", limit),
                )
                rows = cur.fetchall()
                if rows:
                    return rows

                cur.execute(
                    """
                    SELECT name, COALESCE(data->>'display_name', name) AS display_name,
                           data->>'id' AS pokedex_id,
                           data->'sprites'->'other'->'official-artwork'->>'front_default' AS sprite
                    FROM pokemon_cache
                    WHERE unaccent(name) ILIKE unaccent(%s)
                    ORDER BY CAST(data->>'id' AS INTEGER)
                    LIMIT %s
                    """,
                    (f"%{query}%", limit),
                )
                return cur.fetchall()
    except Exception:
        _log_sql_exception()
        return []


def get_all_cached_pokemon(filters=None, limit=20, offset=0, include_forms=False):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                where_clauses = []
                params = []

                if not include_forms:
                    where_clauses.append("pokemon_id <= %s")
                    params.append(TOTAL_POKEMON)

                if filters:
                    if filters.get("legendary") and not filters.get("mythical"):
                        where_clauses.append("is_legendary = true")
                    elif filters.get("mythical") and not filters.get("legendary"):
                        where_clauses.append("is_mythical = true")
                    elif filters.get("legendary") and filters.get("mythical"):
                        where_clauses.append("(is_legendary = true OR is_mythical = true)")
                    elif filters.get("exclude_rare"):
                        where_clauses.append("is_legendary = false")
                        where_clauses.append("is_mythical = false")

                    if filters.get("type"):
                        where_clauses.append(
                            "(primary_type = %s OR secondary_type = %s)"
                        )
                        params.extend([filters["type"], filters["type"]])

                    if filters.get("generation"):
                        gen_map = {
                            "1": "generation-i",
                            "2": "generation-ii",
                            "3": "generation-iii",
                            "4": "generation-iv",
                            "5": "generation-v",
                            "6": "generation-vi",
                            "7": "generation-vii",
                            "8": "generation-viii",
                            "9": "generation-ix",
                        }
                        generation_key = gen_map.get(filters["generation"])
                        if generation_key:
                            where_clauses.append("generation_key = %s")
                            params.append(generation_key)

                where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
                params.extend([limit, offset])

                cur.execute(
                    f"""
                    SELECT raw_data, species_data, rarity_class, official_artwork_path,
                           shiny_artwork_path, default_sprite_path
                    FROM pokemon
                    {where_sql}
                    ORDER BY pokemon_id
                    LIMIT %s OFFSET %s
                    """,
                    params,
                )
                rows = cur.fetchall()
                if rows:
                    return [_hydrate_pokemon_row(row) for row in rows]

                cur.execute(
                    """
                    SELECT data
                    FROM pokemon_cache
                    ORDER BY CAST(data->>'id' AS INTEGER)
                    LIMIT %s OFFSET %s
                    """,
                    (limit, offset),
                )
                rows = cur.fetchall()
                return [row["data"] for row in rows]
    except Exception:
        _log_sql_exception()
        return []


def count_cached_pokemon():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM pokemon")
                row = cur.fetchone()
                if row and row["cnt"]:
                    return row["cnt"]

                cur.execute("SELECT COUNT(*) AS cnt FROM pokemon_cache")
                row = cur.fetchone()
                return row["cnt"] if row else 0
    except Exception:
        _log_sql_exception()
        return 0


def get_database_diagnostics():
    diagnostics = {
        "configured": DB_ENGINE == "sqlite" or bool(get_database_url()),
        "ok": False,
        "tables": {},
    }

    if DB_ENGINE == "sqlite":
        diagnostics["database_path"] = get_sqlite_path()
        try:
            with get_conn() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) AS cnt FROM pokemon")
                    pokemon_count = cur.fetchone()["cnt"]
            diagnostics["pokemon_count"] = pokemon_count
            diagnostics["tables"]["pokemon"] = pokemon_count
            diagnostics["ok"] = True
        except Exception as exc:
            diagnostics["error"] = str(exc)
        return diagnostics

    if not diagnostics["configured"]:
        diagnostics["error"] = "DATABASE_URL missing"
        return diagnostics

    table_names = [
        "pokemon",
        "pokemon_anime_series",
        "pokemon_cache",
        "species_cache",
        "form_cache",
        "item_cache",
        "ability_cache",
        "move_cache",
        "evolution_cache",
    ]

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                diagnostics["ok"] = bool(cur.fetchone()["ok"])

                for table_name in table_names:
                    cur.execute(f"SELECT COUNT(*) AS cnt FROM {table_name}")
                    diagnostics["tables"][table_name] = cur.fetchone()["cnt"]
    except Exception as exc:
        diagnostics["error"] = str(exc)

    return diagnostics


def get_pokemon_anime_series_catalog(limit=None):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                sql = """
                    SELECT data, image_url, image_local_path
                    FROM pokemon_anime_series
                    ORDER BY
                        COALESCE(year_sort, 9999),
                        COALESCE(display_title, title),
                        mal_id
                """
                params = []
                if limit:
                    sql += " LIMIT %s"
                    params.append(int(limit))
                cur.execute(sql, tuple(params))
                return [
                    _hydrate_pokemon_anime_series_row(row)
                    for row in cur.fetchall()
                    if row.get("data")
                ]
    except Exception:
        _log_sql_exception()
        return []


def get_pokemon_anime_series_detail(mal_id):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT data, image_url, image_local_path
                    FROM pokemon_anime_series
                    WHERE mal_id = %s
                    """,
                    (int(mal_id),),
                )
                row = cur.fetchone()
                return _hydrate_pokemon_anime_series_row(row) if row and row.get("data") else None
    except Exception:
        _log_sql_exception()
        return None


def upsert_pokemon_anime_series(records):
    items = list(records or [])
    if not items:
        return 0

    written = 0
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                for item in items:
                    payload = dict(item.get("data") or {})
                    source_payload = item.get("source_payload") or {}
                    mal_id = payload.get("mal_id")
                    if not mal_id:
                        continue

                    cur.execute(
                        """
                        INSERT INTO pokemon_anime_series (
                            mal_id,
                            slug,
                            title,
                            display_title,
                            media_type,
                            era_key,
                            region_slug,
                            year,
                            year_sort,
                            status_label,
                            episodes,
                            score,
                            image_url,
                            image_local_path,
                            mal_url,
                            data,
                            source_payload,
                            fetched_at,
                            updated_at
                        )
                        VALUES (
                            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s, %s, NOW(), NOW()
                        )
                        ON CONFLICT (mal_id) DO UPDATE
                        SET slug = EXCLUDED.slug,
                            title = EXCLUDED.title,
                            display_title = EXCLUDED.display_title,
                            media_type = EXCLUDED.media_type,
                            era_key = EXCLUDED.era_key,
                            region_slug = EXCLUDED.region_slug,
                            year = EXCLUDED.year,
                            year_sort = EXCLUDED.year_sort,
                            status_label = EXCLUDED.status_label,
                            episodes = EXCLUDED.episodes,
                            score = EXCLUDED.score,
                            image_url = EXCLUDED.image_url,
                            image_local_path = EXCLUDED.image_local_path,
                            mal_url = EXCLUDED.mal_url,
                            data = EXCLUDED.data,
                            source_payload = EXCLUDED.source_payload,
                            fetched_at = NOW(),
                            updated_at = NOW()
                        """,
                        (
                            int(mal_id),
                            str(payload.get("slug") or f"pokemon-anime-{mal_id}"),
                            str(payload.get("title") or payload.get("display_title") or "Pokemon"),
                            str(payload.get("display_title") or payload.get("title") or "Pokemon"),
                            payload.get("type"),
                            payload.get("era_key"),
                            ((payload.get("theme") or {}).get("region_slug") or payload.get("region_slug")),
                            payload.get("year"),
                            payload.get("year") or 9999,
                            payload.get("status_label"),
                            payload.get("episodes"),
                            payload.get("score"),
                            payload.get("image_remote_url") or payload.get("image_url") or payload.get("image"),
                            payload.get("image_local_path"),
                            payload.get("mal_link"),
                            Json(payload),
                            Json(source_payload),
                        ),
                    )
                    written += 1
            conn.commit()
    except Exception:
        _log_sql_exception()
        return written

    return written
