-- Pokemon complete schema v2
-- Target: PostgreSQL 15+
-- Goal: full-featured Pokemon site with official data, lore, characters,
-- teams, provenance, scraping, caching, and AI search.
--
-- This file is a reference schema. It is intentionally broader than the
-- current `artifacts/api-server/database.py` tables and is meant to serve as
-- the long-term normalized data model for the project.

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
-- Optional but recommended for semantic search / RAG.
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------------
-- Core reference data
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS generations (
    id SMALLINT PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    release_year SMALLINT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS regions (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    generation_id SMALLINT REFERENCES generations(id),
    description TEXT,
    map_image_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS source_providers (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    provider_kind TEXT NOT NULL CHECK (
        provider_kind IN ('api', 'wiki', 'manual', 'scraper', 'ai', 'import')
    ),
    base_url TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS media_entries (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT UNIQUE,
    media_type TEXT NOT NULL CHECK (
        media_type IN ('game', 'anime', 'manga', 'movie', 'special', 'web', 'other')
    ),
    title TEXT NOT NULL,
    subtitle TEXT,
    season_label TEXT,
    episode_code TEXT,
    generation_id SMALLINT REFERENCES generations(id),
    region_id BIGINT REFERENCES regions(id),
    release_date DATE,
    source_provider_id BIGINT REFERENCES source_providers(id),
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS games (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    short_name TEXT,
    generation_id SMALLINT REFERENCES generations(id),
    region_id BIGINT REFERENCES regions(id),
    platform TEXT,
    release_date DATE,
    cover_image_url TEXT,
    game_group TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS organizations (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    region_id BIGINT REFERENCES regions(id),
    organization_kind TEXT NOT NULL CHECK (
        organization_kind IN ('villain-team', 'league', 'academy', 'research', 'other')
    ),
    description TEXT,
    logo_url TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS relationship_types (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    is_directional BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS character_roles (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS types (
    id SMALLSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    icon_url TEXT,
    color_hex VARCHAR(7),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS type_matchups (
    attacking_type_id SMALLINT NOT NULL REFERENCES types(id) ON DELETE CASCADE,
    defending_type_id SMALLINT NOT NULL REFERENCES types(id) ON DELETE CASCADE,
    damage_multiplier NUMERIC(4,2) NOT NULL,
    PRIMARY KEY (attacking_type_id, defending_type_id)
);

-- ---------------------------------------------------------------------------
-- Pokemon: species, forms, battle data
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS items (
    id BIGSERIAL PRIMARY KEY,
    pokeapi_item_id INTEGER UNIQUE,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT,
    fling_power INTEGER,
    sprite_url TEXT,
    effect_text TEXT,
    short_effect_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_api JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS abilities (
    id BIGSERIAL PRIMARY KEY,
    pokeapi_ability_id INTEGER UNIQUE,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    short_effect_text TEXT,
    effect_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_api JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS moves (
    id BIGSERIAL PRIMARY KEY,
    pokeapi_move_id INTEGER UNIQUE,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    move_kind TEXT NOT NULL DEFAULT 'regular' CHECK (
        move_kind IN ('regular', 'signature', 'z', 'max', 'gmax')
    ),
    type_id SMALLINT REFERENCES types(id),
    damage_class TEXT CHECK (
        damage_class IN ('physical', 'special', 'status')
    ),
    power INTEGER,
    accuracy INTEGER,
    pp INTEGER,
    priority INTEGER NOT NULL DEFAULT 0,
    target TEXT,
    effect_text TEXT,
    short_effect_text TEXT,
    required_item_id BIGINT REFERENCES items(id),
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_api JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pokemon_species (
    id BIGSERIAL PRIMARY KEY,
    pokeapi_species_id INTEGER UNIQUE,
    national_dex_number INTEGER NOT NULL UNIQUE,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    default_form_slug CITEXT,
    generation_id SMALLINT REFERENCES generations(id),
    region_id BIGINT REFERENCES regions(id),
    category TEXT,
    color TEXT,
    shape TEXT,
    habitat TEXT,
    growth_rate TEXT,
    capture_rate INTEGER,
    base_happiness INTEGER,
    gender_rate INTEGER,
    hatch_counter INTEGER,
    has_gender_differences BOOLEAN NOT NULL DEFAULT FALSE,
    forms_switchable BOOLEAN NOT NULL DEFAULT FALSE,
    is_baby BOOLEAN NOT NULL DEFAULT FALSE,
    is_legendary BOOLEAN NOT NULL DEFAULT FALSE,
    is_mythical BOOLEAN NOT NULL DEFAULT FALSE,
    evolves_from_species_id BIGINT REFERENCES pokemon_species(id),
    evolution_chain_key TEXT,
    default_flavor_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_api JSONB,
    raw_lore JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pokemon_forms (
    id BIGSERIAL PRIMARY KEY,
    species_id BIGINT NOT NULL REFERENCES pokemon_species(id) ON DELETE CASCADE,
    pokeapi_pokemon_id INTEGER UNIQUE,
    pokeapi_form_id INTEGER UNIQUE,
    slug CITEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    form_key TEXT,
    introduced_generation_id SMALLINT REFERENCES generations(id),
    introduced_region_id BIGINT REFERENCES regions(id),
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    is_battle_only BOOLEAN NOT NULL DEFAULT FALSE,
    is_mega BOOLEAN NOT NULL DEFAULT FALSE,
    is_primal BOOLEAN NOT NULL DEFAULT FALSE,
    is_totem BOOLEAN NOT NULL DEFAULT FALSE,
    is_regional_variant BOOLEAN NOT NULL DEFAULT FALSE,
    regional_variant_family TEXT,
    is_alolan BOOLEAN NOT NULL DEFAULT FALSE,
    is_galarian BOOLEAN NOT NULL DEFAULT FALSE,
    is_hisuian BOOLEAN NOT NULL DEFAULT FALSE,
    is_paldean BOOLEAN NOT NULL DEFAULT FALSE,
    is_gigantamax BOOLEAN NOT NULL DEFAULT FALSE,
    is_dynamax BOOLEAN NOT NULL DEFAULT FALSE,
    is_terastal BOOLEAN NOT NULL DEFAULT FALSE,
    height_decimetres INTEGER,
    weight_hectograms INTEGER,
    base_experience INTEGER,
    capture_rate_override INTEGER,
    order_index INTEGER,
    default_sprite_url TEXT,
    shiny_sprite_url TEXT,
    official_artwork_url TEXT,
    shiny_official_artwork_url TEXT,
    home_sprite_url TEXT,
    showdown_sprite_url TEXT,
    cry_url TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_api JSONB,
    raw_form_api JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (species_id, slug)
);

CREATE TABLE IF NOT EXISTS pokemon_form_types (
    form_id BIGINT NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    type_id SMALLINT NOT NULL REFERENCES types(id),
    slot SMALLINT NOT NULL CHECK (slot IN (1, 2)),
    PRIMARY KEY (form_id, slot),
    UNIQUE (form_id, type_id)
);

CREATE TABLE IF NOT EXISTS pokemon_form_stats (
    form_id BIGINT NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    stat_key TEXT NOT NULL CHECK (
        stat_key IN (
            'hp',
            'attack',
            'defense',
            'special-attack',
            'special-defense',
            'speed'
        )
    ),
    base_stat INTEGER NOT NULL,
    effort INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (form_id, stat_key)
);

CREATE TABLE IF NOT EXISTS pokemon_form_abilities (
    form_id BIGINT NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    ability_id BIGINT NOT NULL REFERENCES abilities(id),
    slot SMALLINT NOT NULL,
    is_hidden BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (form_id, ability_id),
    UNIQUE (form_id, slot)
);

CREATE TABLE IF NOT EXISTS pokemon_form_moves (
    id BIGSERIAL PRIMARY KEY,
    form_id BIGINT NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    move_id BIGINT NOT NULL REFERENCES moves(id),
    learn_method TEXT NOT NULL,
    version_group TEXT,
    level_learned_at INTEGER,
    source_note TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB
);

CREATE TABLE IF NOT EXISTS pokemon_form_special_moves (
    id BIGSERIAL PRIMARY KEY,
    form_id BIGINT NOT NULL REFERENCES pokemon_forms(id) ON DELETE CASCADE,
    move_id BIGINT NOT NULL REFERENCES moves(id),
    special_move_kind TEXT NOT NULL CHECK (
        special_move_kind IN ('signature', 'z', 'max', 'gmax')
    ),
    required_item_id BIGINT REFERENCES items(id),
    notes TEXT,
    UNIQUE (form_id, move_id, special_move_kind)
);

CREATE TABLE IF NOT EXISTS evolution_chains (
    id BIGSERIAL PRIMARY KEY,
    pokeapi_chain_id INTEGER UNIQUE,
    chain_key TEXT UNIQUE,
    baby_trigger_item_id BIGINT REFERENCES items(id),
    raw_api JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS evolution_chain_nodes (
    id BIGSERIAL PRIMARY KEY,
    chain_id BIGINT NOT NULL REFERENCES evolution_chains(id) ON DELETE CASCADE,
    species_id BIGINT NOT NULL REFERENCES pokemon_species(id) ON DELETE CASCADE,
    parent_node_id BIGINT REFERENCES evolution_chain_nodes(id) ON DELETE CASCADE,
    stage_index SMALLINT,
    is_root BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS evolution_chain_edges (
    id BIGSERIAL PRIMARY KEY,
    chain_id BIGINT NOT NULL REFERENCES evolution_chains(id) ON DELETE CASCADE,
    from_node_id BIGINT NOT NULL REFERENCES evolution_chain_nodes(id) ON DELETE CASCADE,
    to_node_id BIGINT NOT NULL REFERENCES evolution_chain_nodes(id) ON DELETE CASCADE,
    trigger_name TEXT,
    min_level INTEGER,
    min_happiness INTEGER,
    min_beauty INTEGER,
    min_affection INTEGER,
    time_of_day TEXT,
    gender TEXT,
    turn_upside_down BOOLEAN,
    needs_overworld_rain BOOLEAN,
    known_move_id BIGINT REFERENCES moves(id),
    known_move_type_id SMALLINT REFERENCES types(id),
    held_item_id BIGINT REFERENCES items(id),
    item_id BIGINT REFERENCES items(id),
    trade_species_id BIGINT REFERENCES pokemon_species(id),
    location_name TEXT,
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB
);

-- ---------------------------------------------------------------------------
-- Characters, lore, appearances, teams
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS characters (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    display_name TEXT,
    origin_region_id BIGINT REFERENCES regions(id),
    primary_role_id BIGINT REFERENCES character_roles(id),
    gender TEXT CHECK (gender IN ('male', 'female', 'non-binary', 'unknown')),
    age INTEGER,
    height_cm INTEGER,
    weight_kg NUMERIC(6,2),
    hometown TEXT,
    description TEXT,
    personality TEXT,
    appearance TEXT,
    biography TEXT,
    signature_pokemon_form_id BIGINT REFERENCES pokemon_forms(id),
    preferred_type_id SMALLINT REFERENCES types(id),
    battle_theme_url TEXT,
    image_url TEXT,
    official_artwork_url TEXT,
    first_game_id BIGINT REFERENCES games(id),
    anime BOOLEAN NOT NULL DEFAULT FALSE,
    manga BOOLEAN NOT NULL DEFAULT FALSE,
    games BOOLEAN NOT NULL DEFAULT TRUE,
    is_playable BOOLEAN NOT NULL DEFAULT FALSE,
    is_deceased BOOLEAN NOT NULL DEFAULT FALSE,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    raw_scraped JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS character_role_assignments (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    role_id BIGINT NOT NULL REFERENCES character_roles(id),
    region_id BIGINT REFERENCES regions(id),
    game_id BIGINT REFERENCES games(id),
    media_entry_id BIGINT REFERENCES media_entries(id),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS character_aliases (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    locale VARCHAR(10),
    alias_kind TEXT NOT NULL DEFAULT 'alternate-name'
);

CREATE TABLE IF NOT EXISTS character_organizations (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    organization_id BIGINT NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    role_name TEXT,
    is_leader BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS character_relationships (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    related_character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    relationship_type_id BIGINT NOT NULL REFERENCES relationship_types(id),
    description TEXT,
    source_confidence NUMERIC(4,3),
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (character_id, related_character_id, relationship_type_id),
    CHECK (character_id <> related_character_id)
);

CREATE TABLE IF NOT EXISTS character_quotes (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    quote_text TEXT NOT NULL,
    locale VARCHAR(10) DEFAULT 'en',
    source_game_id BIGINT REFERENCES games(id),
    source_media_entry_id BIGINT REFERENCES media_entries(id),
    context_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS character_appearances (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    media_entry_id BIGINT REFERENCES media_entries(id),
    game_id BIGINT REFERENCES games(id),
    media_type TEXT NOT NULL CHECK (
        media_type IN ('game', 'anime', 'manga', 'movie', 'special', 'web', 'other')
    ),
    media_name TEXT NOT NULL,
    episode_label TEXT,
    appearance_order INTEGER,
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB
);

CREATE TABLE IF NOT EXISTS badges (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    region_id BIGINT REFERENCES regions(id),
    image_url TEXT,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS gyms (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    region_id BIGINT NOT NULL REFERENCES regions(id),
    leader_character_id BIGINT REFERENCES characters(id),
    badge_id BIGINT REFERENCES badges(id),
    specialty_type_id SMALLINT REFERENCES types(id),
    city TEXT,
    description TEXT,
    image_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS leagues (
    id BIGSERIAL PRIMARY KEY,
    slug CITEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    region_id BIGINT REFERENCES regions(id),
    champion_character_id BIGINT REFERENCES characters(id),
    description TEXT,
    image_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS elite_four_members (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    league_id BIGINT REFERENCES leagues(id),
    region_id BIGINT REFERENCES regions(id),
    specialty_type_id SMALLINT REFERENCES types(id),
    member_order SMALLINT,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS character_teams (
    id BIGSERIAL PRIMARY KEY,
    character_id BIGINT NOT NULL REFERENCES characters(id) ON DELETE CASCADE,
    game_id BIGINT REFERENCES games(id),
    media_entry_id BIGINT REFERENCES media_entries(id),
    battle_type TEXT NOT NULL,
    difficulty TEXT,
    title TEXT,
    notes TEXT,
    source_provider_id BIGINT REFERENCES source_providers(id),
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS character_team_members (
    id BIGSERIAL PRIMARY KEY,
    team_id BIGINT NOT NULL REFERENCES character_teams(id) ON DELETE CASCADE,
    slot SMALLINT NOT NULL,
    pokemon_form_id BIGINT NOT NULL REFERENCES pokemon_forms(id),
    level INTEGER,
    gender TEXT CHECK (gender IN ('male', 'female', 'genderless', 'unknown')),
    held_item_id BIGINT REFERENCES items(id),
    ability_id BIGINT REFERENCES abilities(id),
    nature TEXT,
    tera_type_id SMALLINT REFERENCES types(id),
    is_shiny BOOLEAN NOT NULL DEFAULT FALSE,
    nickname TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    UNIQUE (team_id, slot)
);

CREATE TABLE IF NOT EXISTS character_team_member_moves (
    team_member_id BIGINT NOT NULL REFERENCES character_team_members(id) ON DELETE CASCADE,
    slot SMALLINT NOT NULL CHECK (slot BETWEEN 1 AND 4),
    move_id BIGINT NOT NULL REFERENCES moves(id),
    PRIMARY KEY (team_member_id, slot),
    UNIQUE (team_member_id, move_id)
);

-- ---------------------------------------------------------------------------
-- Shared text, assets, provenance
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS localized_entries (
    id BIGSERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id BIGINT NOT NULL,
    field_name TEXT NOT NULL,
    locale VARCHAR(10) NOT NULL,
    value_text TEXT NOT NULL,
    source_provider_id BIGINT REFERENCES source_providers(id),
    source_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS media_assets (
    id BIGSERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id BIGINT NOT NULL,
    asset_kind TEXT NOT NULL,
    source_provider_id BIGINT REFERENCES source_providers(id),
    source_url TEXT,
    local_path TEXT,
    cdn_url TEXT,
    mime_type TEXT,
    width INTEGER,
    height INTEGER,
    is_official BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 0,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_name TEXT NOT NULL,
    source_provider_id BIGINT REFERENCES source_providers(id),
    status TEXT NOT NULL CHECK (
        status IN ('queued', 'running', 'completed', 'failed', 'cancelled')
    ),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    initiated_by TEXT DEFAULT 'system',
    stats JSONB NOT NULL DEFAULT '{}'::JSONB,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS raw_source_documents (
    id BIGSERIAL PRIMARY KEY,
    source_provider_id BIGINT REFERENCES source_providers(id),
    source_url TEXT NOT NULL,
    entity_type TEXT,
    entity_slug CITEXT,
    http_status INTEGER,
    content_hash TEXT,
    content_html TEXT,
    content_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    fetched_at TIMESTAMPTZ,
    parsed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS entity_sources (
    id BIGSERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id BIGINT NOT NULL,
    source_provider_id BIGINT REFERENCES source_providers(id),
    raw_source_document_id BIGINT REFERENCES raw_source_documents(id) ON DELETE SET NULL,
    source_url TEXT,
    source_label TEXT,
    confidence NUMERIC(4,3),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scrape_queue (
    id BIGSERIAL PRIMARY KEY,
    source_provider_id BIGINT REFERENCES source_providers(id),
    source_url TEXT NOT NULL UNIQUE,
    entity_type TEXT,
    entity_slug CITEXT,
    priority INTEGER NOT NULL DEFAULT 100,
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'running', 'completed', 'failed', 'blocked', 'cancelled')
    ) DEFAULT 'pending',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_error TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS api_cache_entries (
    id BIGSERIAL PRIMARY KEY,
    provider_key TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_key TEXT NOT NULL,
    response_status INTEGER,
    payload JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    UNIQUE (provider_key, resource_type, resource_key)
);

-- ---------------------------------------------------------------------------
-- AI / RAG
-- ---------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id BIGSERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id BIGINT NOT NULL,
    raw_source_document_id BIGINT REFERENCES raw_source_documents(id) ON DELETE SET NULL,
    locale VARCHAR(10) DEFAULT 'fr',
    chunk_index INTEGER NOT NULL,
    title TEXT,
    content TEXT NOT NULL,
    token_estimate INTEGER,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (entity_type, entity_id, locale, chunk_index)
);

CREATE TABLE IF NOT EXISTS ai_embeddings (
    id BIGSERIAL PRIMARY KEY,
    knowledge_chunk_id BIGINT NOT NULL REFERENCES knowledge_chunks(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    content_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (knowledge_chunk_id, model_name)
);

-- ---------------------------------------------------------------------------
-- Indexes
-- ---------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_regions_generation_id ON regions(generation_id);
CREATE INDEX IF NOT EXISTS idx_media_entries_type ON media_entries(media_type);
CREATE INDEX IF NOT EXISTS idx_games_generation_id ON games(generation_id);
CREATE INDEX IF NOT EXISTS idx_games_region_id ON games(region_id);

CREATE INDEX IF NOT EXISTS idx_pokemon_species_generation_id ON pokemon_species(generation_id);
CREATE INDEX IF NOT EXISTS idx_pokemon_species_region_id ON pokemon_species(region_id);
CREATE INDEX IF NOT EXISTS idx_pokemon_species_name_trgm
    ON pokemon_species USING GIN (name gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_pokemon_forms_species_id ON pokemon_forms(species_id);
CREATE INDEX IF NOT EXISTS idx_pokemon_forms_generation_id ON pokemon_forms(introduced_generation_id);
CREATE INDEX IF NOT EXISTS idx_pokemon_forms_region_id ON pokemon_forms(introduced_region_id);
CREATE INDEX IF NOT EXISTS idx_pokemon_forms_flags
    ON pokemon_forms(is_default, is_mega, is_gigantamax, is_regional_variant);
CREATE INDEX IF NOT EXISTS idx_pokemon_forms_name_trgm
    ON pokemon_forms USING GIN (display_name gin_trgm_ops);
CREATE UNIQUE INDEX IF NOT EXISTS uq_pokemon_form_moves_dedup
    ON pokemon_form_moves (
        form_id,
        move_id,
        learn_method,
        COALESCE(version_group, ''),
        COALESCE(level_learned_at, -1)
    );
CREATE UNIQUE INDEX IF NOT EXISTS uq_evolution_chain_nodes_parent
    ON evolution_chain_nodes (
        chain_id,
        species_id,
        COALESCE(parent_node_id, 0)
    );
CREATE INDEX IF NOT EXISTS idx_moves_type_id ON moves(type_id);
CREATE INDEX IF NOT EXISTS idx_moves_kind ON moves(move_kind);
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);

CREATE INDEX IF NOT EXISTS idx_characters_region_id ON characters(origin_region_id);
CREATE INDEX IF NOT EXISTS idx_characters_role_id ON characters(primary_role_id);
CREATE INDEX IF NOT EXISTS idx_characters_name_trgm
    ON characters USING GIN (name gin_trgm_ops);
CREATE UNIQUE INDEX IF NOT EXISTS uq_character_role_assignments_scope
    ON character_role_assignments (
        character_id,
        role_id,
        COALESCE(region_id, 0),
        COALESCE(game_id, 0),
        COALESCE(media_entry_id, 0)
    );
CREATE UNIQUE INDEX IF NOT EXISTS uq_character_aliases_locale
    ON character_aliases (
        character_id,
        alias,
        COALESCE(locale, '')
    );
CREATE UNIQUE INDEX IF NOT EXISTS uq_character_organizations_role
    ON character_organizations (
        character_id,
        organization_id,
        COALESCE(role_name, '')
    );
CREATE UNIQUE INDEX IF NOT EXISTS uq_elite_four_members_scope
    ON elite_four_members (
        character_id,
        COALESCE(league_id, 0),
        COALESCE(region_id, 0)
    );
CREATE INDEX IF NOT EXISTS idx_character_teams_character_id ON character_teams(character_id);
CREATE INDEX IF NOT EXISTS idx_character_appearances_character_id ON character_appearances(character_id);
CREATE INDEX IF NOT EXISTS idx_character_relationships_character_id ON character_relationships(character_id);
CREATE INDEX IF NOT EXISTS idx_gyms_region_id ON gyms(region_id);
CREATE INDEX IF NOT EXISTS idx_leagues_region_id ON leagues(region_id);

CREATE INDEX IF NOT EXISTS idx_localized_entries_lookup
    ON localized_entries(entity_type, entity_id, field_name, locale);
CREATE UNIQUE INDEX IF NOT EXISTS uq_localized_entries_provider
    ON localized_entries (
        entity_type,
        entity_id,
        field_name,
        locale,
        COALESCE(source_provider_id, 0)
    );
CREATE INDEX IF NOT EXISTS idx_media_assets_lookup
    ON media_assets(entity_type, entity_id, asset_kind);
CREATE INDEX IF NOT EXISTS idx_entity_sources_lookup
    ON entity_sources(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_raw_source_documents_url
    ON raw_source_documents(source_url);
CREATE UNIQUE INDEX IF NOT EXISTS uq_raw_source_documents_snapshot
    ON raw_source_documents (
        COALESCE(source_provider_id, 0),
        source_url,
        COALESCE(content_hash, '')
    );
CREATE INDEX IF NOT EXISTS idx_scrape_queue_status_priority
    ON scrape_queue(status, priority, next_attempt_at);
CREATE INDEX IF NOT EXISTS idx_api_cache_entries_lookup
    ON api_cache_entries(provider_key, resource_type, resource_key);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_lookup
    ON knowledge_chunks(entity_type, entity_id, locale);

COMMIT;
