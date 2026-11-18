"""Régions : cartes, fiches détaillées (en cache) et précalcul."""
import copy
import os
from time import time
from urllib.parse import quote
from database import (
    DB_ENGINE,
    get_cached_pokemon,
    get_conn,
)
from .core import (
    REGION_HERO_DIR,
    REGION_HERO_EXTENSIONS,
    normalize_payload,
)
from .constants import (
    REGION_DETAIL_CONTENT,
    REGION_SHOWCASE,
)
from .pokemon import (
    format_pokemon_card,
    get_generation_logo_path,
    get_pokemon_card_catalog,
    get_species_display_name,
)
from .characters import (
    build_character_card_from_row,
)

FR_COLLATION = " COLLATE FR" if DB_ENGINE == "sqlite" else ""


# ─── PAGE ROUTES ────────────────────────────────────────────────────────────

def get_region_cards():
    card_lookup = {
        str(card.get('name') or '').strip().lower(): card
        for card in get_pokemon_card_catalog(include_forms=False)
        if card.get('name')
    }
    cards = []
    for region in REGION_SHOWCASE:
        detail = REGION_DETAIL_CONTENT.get(region['slug'], {})
        starters = []
        for starter in region.get('starters', []):
            starter_card = card_lookup.get(starter['slug'])
            starters.append({
                'id': starter['id'],
                'slug': starter['slug'],
                'name': (starter_card or {}).get('display_name') or starter['name'],
                'image': (starter_card or {}).get('artwork_url') or (starter_card or {}).get('sprite') or f"/static/images/pokemon/{region['slug']}/official/{starter['id']:04d}-{starter['slug']}.png",
                'link': f"/pokemon/{starter['slug']}",
            })
        cards.append({
            'slug': region['slug'],
            'name': region['name'],
            'generation': region['generation'],
            'color': region['color'],
            'generation_logo': get_generation_logo_path(region['generation']),
            'hero_image': get_region_hero_image(region['slug']),
            'description': region['description'],
            'headline': detail.get('headline') or region['description'],
            'summary': detail.get('summary') or region['description'],
            'history_notes': (detail.get('history_notes') or [])[:2],
            'games': (detail.get('games') or [])[:3],
            'pokedex_link': f"/pokedex?generation={region['generation']}",
            'detail_link': f"/regions/{region['slug']}",
            'characters_link': f"/personnages?region={region['slug']}",
            'starters': starters,
        })
    return cards


def get_region_showcase(slug):
    region_slug = str(slug or '').strip().lower()
    return next((region for region in REGION_SHOWCASE if region.get('slug') == region_slug), None)


def get_region_hero_image(slug):
    region_slug = str(slug or '').strip().lower()
    if not region_slug or not os.path.isdir(REGION_HERO_DIR):
        return ''

    candidates = []
    for entry in sorted(os.listdir(REGION_HERO_DIR)):
        full_path = os.path.join(REGION_HERO_DIR, entry)
        if not os.path.isfile(full_path):
            continue
        base_name, extension = os.path.splitext(entry)
        if extension.lower() not in REGION_HERO_EXTENSIONS:
            continue
        normalized_base = base_name.strip().lower()
        if normalized_base == region_slug or normalized_base.startswith(f"{region_slug}-"):
            candidates.append(entry)

    if not candidates:
        return ''
    return f"/static/images/regions/Hero/{quote(candidates[0])}"


def build_region_pokemon_cards(pokemon_slugs):
    entries = []
    seen = set()
    for pokemon_slug in pokemon_slugs or []:
        slug = str(pokemon_slug or '').strip().lower()
        if not slug or slug in seen:
            continue
        seen.add(slug)
        data = get_cached_pokemon(slug)
        if not data:
            continue
        card = format_pokemon_card(data)
        if not card:
            continue
        entries.append({
            'id': card.get('id'),
            'name': card.get('name'),
            'display_name': card.get('display_name') or card.get('name'),
            'image': card.get('artwork_url') or card.get('sprite_url') or card.get('sprite') or '',
            'types': card.get('types') or [],
            'link': f"/pokemon/{card.get('name')}",
            'is_mega': bool(card.get('is_mega')),
            'is_gmax': bool(card.get('is_gmax')),
            'is_alola': bool(card.get('is_alola')),
            'is_special_form': bool(card.get('is_special_form')),
        })
    return entries


def build_region_character_spotlights(region_slug, limit=6):
    region_key = str(region_slug or '').strip().lower()
    if not region_key:
        return []

    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.description,
                        c.biography,
                        c.first_appearance,
                        c.categories,
                        c.infobox,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.anime,
                        c.manga,
                        c.games,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        COALESCE(rg.sort_order, 999) AS region_order,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        COALESCE(quote_counts.quote_count, 0) AS quote_count,
                        sp.pokemon_id AS signature_pokemon_id,
                        sp.name AS signature_pokemon_slug,
                        sp.display_name AS signature_pokemon_display_name,
                        COALESCE(sp.official_artwork_path, sp.default_sprite_path, '') AS signature_pokemon_image,
                        sp.primary_type AS signature_pokemon_type1,
                        sp.secondary_type AS signature_pokemon_type2
                    FROM characters c
                    JOIN regions rg ON rg.id = c.region_id
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN pokemon sp ON sp.pokemon_id = c.signature_pokemon_id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS team_count
                        FROM character_teams
                        GROUP BY character_id
                    ) team_counts ON team_counts.character_id = c.id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS quote_count
                        FROM character_quotes
                        GROUP BY character_id
                    ) quote_counts ON quote_counts.character_id = c.id
                    WHERE rg.slug = %s
                    ORDER BY
                        CASE COALESCE(cr.slug, '')
                            WHEN 'champion' THEN 0
                            WHEN 'league-champion' THEN 0
                            WHEN 'elite-four' THEN 1
                            WHEN 'gym-leader' THEN 2
                            WHEN 'trial-captain' THEN 2
                            WHEN 'kahuna' THEN 2
                            WHEN 'professor' THEN 3
                            WHEN 'rival' THEN 4
                            WHEN 'frontier-brain' THEN 5
                            WHEN 'villain' THEN 6
                            ELSE 7
                        END,
                        COALESCE(team_counts.team_count, 0) DESC,
                        COALESCE(c.display_name, c.name){FR_COLLATION},
                        c.slug{FR_COLLATION}
                    LIMIT %s
                    """,
                    (region_key, limit),
                )
                rows = cur.fetchall()
    except Exception as exc:
        print(f"build_region_character_spotlights error: {exc}")
        return []

    return [build_character_card_from_row(row) for row in rows]


_REGION_PAYLOAD_CACHE = {}
_REGION_PAYLOAD_TTL = 600


def build_region_detail_payload(slug):
    """Fiche région (mise en cache 10 min : les données locales ne changent pas en cours de route)."""
    key = str(slug or '').strip().lower()
    cached = _REGION_PAYLOAD_CACHE.get(key)
    if cached and time() - cached[0] < _REGION_PAYLOAD_TTL:
        return copy.deepcopy(cached[1])
    payload = _build_region_detail_payload(key)
    if payload:
        _REGION_PAYLOAD_CACHE[key] = (time(), copy.deepcopy(payload))
    return payload


def _build_region_detail_payload(slug):
    region = get_region_showcase(slug)
    if not region:
        return None

    detail = REGION_DETAIL_CONTENT.get(region['slug'], {})
    starters = []
    for starter in region.get('starters', []):
        starter_data = get_cached_pokemon(starter['slug'])
        starter_species = (starter_data or {}).get('species_data', {}) if starter_data else {}
        starters.append({
            'id': starter['id'],
            'slug': starter['slug'],
            'name': get_species_display_name(starter_species, starter['name']) if starter_species else starter['name'],
            'image': f"/static/images/pokemon/{region['slug']}/official/{starter['id']:04d}-{starter['slug']}.png",
            'link': f"/pokemon/{starter['slug']}",
        })

    featured_pokemon = build_region_pokemon_cards(detail.get('featured_pokemon') or [])
    mechanics = []
    for section in detail.get('mechanics') or []:
        mechanics.append({
            'eyebrow': section.get('eyebrow') or '',
            'title': section.get('title') or '',
            'emblem': section.get('emblem') or '',
            'description': section.get('description') or '',
            'pokemon': build_region_pokemon_cards(section.get('pokemon') or []),
        })

    return normalize_payload({
        'slug': region['slug'],
        'name': region['name'],
        'generation': region['generation'],
        'color': region['color'],
        'generation_logo': get_generation_logo_path(region['generation']),
        'hero_image': get_region_hero_image(region['slug']),
        'headline': detail.get('headline') or region.get('description'),
        'summary': detail.get('summary') or region.get('description'),
        'history_notes': detail.get('history_notes') or [],
        'games': detail.get('games') or [],
        'description': region.get('description') or '',
        'pokedex_link': f"/pokedex?generation={region['generation']}",
        'characters_link': f"/personnages?region={region['slug']}",
        'starters': starters,
        'featured_pokemon': featured_pokemon,
        'mechanics': mechanics,
        'characters': build_region_character_spotlights(region['slug'], limit=6),
    })


def warm_region_payloads():
    """Précalcule les fiches région (utilisées par /regions/<slug> et les fiches de jeux)."""
    try:
        for region in get_region_cards():
            build_region_detail_payload(region.get('slug'))
    except Exception as exc:
        print(f"warm_region_payloads warning: {exc}")
