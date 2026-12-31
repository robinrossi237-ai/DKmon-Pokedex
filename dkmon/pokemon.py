"""Pokémon : lecture locale, formes, sprites, capacités, catalogue, Pokédex, recherche."""
import os
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
from config import get_region_metadata
from database import (
    get_basic_pokemon_index,
    get_cached_ability,
    get_cached_form,
    get_cached_item,
    get_cached_move,
    get_cached_pokemon,
    get_cached_species,
    get_cached_type,
    get_conn,
    search_pokemon_in_cache,
    set_cached_ability,
    set_cached_form,
    set_cached_item,
    set_cached_move,
    set_cached_pokemon,
    set_cached_species,
    set_cached_type,
    store_pokemon_bundle,
)
from .core import (
    ABILITY_CACHE,
    APP_DIR,
    FORM_CACHE,
    ITEM_CACHE,
    MOVE_CACHE,
    OFFLINE_MODE,
    OfflineModeError,
    POKEAPI,
    TOTAL_POKEMON,
    app,
    cache,
    cache_fetch,
    cache_store,
    fold_search_text,
    get_localized_text,
    get_localized_value,
    http_get,
    humanize_resource_name,
    localize_simple_slug,
    with_webp_fallback,
)
from .constants import (
    ALL_TYPES,
    DAMAGE_CLASS_LABELS_FR,
    FR_TYPE_NAMES,
    GENERATION_LABELS_FR,
    GENERATION_LOGO_FILENAMES,
    GENERATION_NUMBERS,
    GENERIC_Z_MOVE_BY_TYPE,
    MEGA_STONE_BY_FORM,
    OFFICIAL_MEGA_FORMS,
    SIGNATURE_Z_MOVES_BY_POKEMON,
    TYPE_EFFECTIVENESS,
    Z_CRYSTAL_BY_MOVE,
)

def warm_local_caches():
    """Charge en mémoire, en une requête par table, les données locales lues à chaque fiche
    (attaques, talents, formes, objets). Évite ~80 connexions à la base par fiche Pokémon."""
    from database import get_conn as _get_conn
    tables = (("move_cache", MOVE_CACHE), ("ability_cache", ABILITY_CACHE),
              ("form_cache", FORM_CACHE), ("item_cache", ITEM_CACHE))
    try:
        with _get_conn() as conn:
            with conn.cursor() as cur:
                for table, target in tables:
                    cur.execute(f"SELECT name, data FROM {table}")
                    for row in cur.fetchall():
                        key = str(row["name"]).lower()
                        if row.get("data") and target.get(key) is None:
                            target[key] = row["data"]
        print("Caches locaux chargés : " + ", ".join(f"{t}={len(c)}" for t, c in tables))
    except Exception as exc:
        print(f"warm_local_caches warning: {exc}")

# ─── HELPERS ────────────────────────────────────────────────────────────────

def fetch_pokemon(name_or_id):
    name = str(name_or_id).lower()
    cached = get_cached_pokemon(name)
    if cached:
        return cached

    try:
        r = http_get(f"{POKEAPI}/pokemon/{name}", timeout=8)
        if r.status_code != 200:
            return None
        data = r.json()

        species_name = data['species']['name']
        species = fetch_species(species_name)
        if species:
            data['species_data'] = species

        data['rarity_class'] = get_rarity_class(data)
        try:
            store_pokemon_bundle(data, species or {}, image_manifest=None)
        except Exception:
            set_cached_pokemon(name, data)
        return data
    except Exception as e:
        if not isinstance(e, OfflineModeError):
            print(f"fetch_pokemon error: {e}")
        return None

def fetch_species(name):
    cached = get_cached_species(name)
    if cached:
        return cached
    try:
        r = http_get(f"{POKEAPI}/pokemon-species/{name}", timeout=8)
        if r.status_code != 200:
            return None
        data = r.json()
        set_cached_species(name, data)
        return data
    except Exception:
        return None

def fetch_pokemon_form(name):
    key = str(name).lower()
    if key in FORM_CACHE:
        return FORM_CACHE[key]
    cached = get_cached_form(key)
    if cached:
        FORM_CACHE[key] = cached
        return cached
    try:
        r = http_get(f"{POKEAPI}/pokemon-form/{key}", timeout=8)
        if r.status_code != 200:
            FORM_CACHE[key] = None
            return None
        data = r.json()
        set_cached_form(key, data)
        FORM_CACHE[key] = data
        return data
    except Exception as e:
        if not isinstance(e, OfflineModeError):
            print(f"fetch_pokemon_form error: {e}")
        return None

def fetch_item(name):
    key = str(name or "").lower().strip()
    if not key:
        return None
    if key in ITEM_CACHE:
        return ITEM_CACHE[key]
    cached = get_cached_item(key)
    if cached:
        ITEM_CACHE[key] = cached
        return cached
    try:
        r = http_get(f"{POKEAPI}/item/{key}", timeout=8)
        if r.status_code != 200:
            ITEM_CACHE[key] = None
            return None
        data = r.json()
        set_cached_item(key, data)
        ITEM_CACHE[key] = data
        return data
    except Exception as e:
        if not isinstance(e, OfflineModeError):
            print(f"fetch_item error: {e}")
        return None

def fetch_ability(name):
    key = str(name or "").lower().strip()
    if not key:
        return None
    if key in ABILITY_CACHE:
        return ABILITY_CACHE[key]
    cached = get_cached_ability(key)
    if cached:
        ABILITY_CACHE[key] = cached
        return cached
    try:
        r = http_get(f"{POKEAPI}/ability/{key}", timeout=8)
        if r.status_code != 200:
            ABILITY_CACHE[key] = None
            return None
        data = r.json()
        set_cached_ability(key, data)
        ABILITY_CACHE[key] = data
        return data
    except Exception as e:
        if not isinstance(e, OfflineModeError):
            print(f"fetch_ability error: {e}")
        ABILITY_CACHE[key] = None
        return None

def fetch_move(name):
    key = str(name or "").lower().strip()
    if not key:
        return None
    if key in MOVE_CACHE:
        return MOVE_CACHE[key]
    cached = get_cached_move(key)
    if cached:
        MOVE_CACHE[key] = cached
        return cached
    try:
        r = http_get(f"{POKEAPI}/move/{key}", timeout=8)
        if r.status_code != 200:
            MOVE_CACHE[key] = None
            return None
        data = r.json()
        set_cached_move(key, data)
        MOVE_CACHE[key] = data
        return data
    except Exception as e:
        if not isinstance(e, OfflineModeError):
            print(f"fetch_move error: {e}")
        MOVE_CACHE[key] = None
        return None

CHARACTER_ROLE_DISCARD_VALUES = {'no', 'none', 'n/a', 'null', 'unknown', ''}

def format_generation_label(generation_name):
    return GENERATION_LABELS_FR.get(generation_name, localize_simple_slug(generation_name))

def format_damage_class_label(damage_class_name):
    return DAMAGE_CLASS_LABELS_FR.get(damage_class_name, localize_simple_slug(damage_class_name))

def get_species_display_name(species_data, default_name='pokemon'):
    fallback = humanize_resource_name(default_name)
    return get_localized_value((species_data or {}).get('names', []), fallback=fallback)

FORM_NAME_SUFFIX_FALLBACKS_FR = {
    'altered': 'Forme Alternative',
    'origin': 'Forme Originelle',
    'black': 'Noir',
    'white': 'Blanc',
    'complete': 'Forme Complete',
    'busted': 'Forme Demasquee',
    'dusk': 'Forme Crepusculaire',
    'school': 'Forme Banc',
    'blade': 'Forme Assaut',
    'shield': 'Forme Parade',
    'therian': 'Forme Totemique',
    'incarnate': 'Forme Avatar',
    'rapid-strike': 'Style Mille Poings',
    'single-strike': 'Style Poing Final',
    'low-key': 'Forme Grave',
    'amped': 'Forme Aigue',
    'hero': 'Forme Super',
    'ordinary': 'Forme Ordinaire',
    'resolute': 'Forme Resolution',
    'aria': 'Forme Chant',
    'pirouette': 'Forme Danse',
    'sunshine': 'Forme Soleil',
    'rainy': 'Forme Eau de Pluie',
    'snowy': 'Forme Blizzard',
    'ash': 'Forme Sacha',
    '10': 'Forme 10%',
    '50': 'Forme 50%',
    'dusk-mane': 'Criniere du Couchant',
    'dawn-wings': 'Ailes de l Aurore',
    'ultra': 'Ultra',
    'crowned-sword': 'Roi de l Epee',
    'crowned-shield': 'Roi du Bouclier',
}


def localize_form_name_fallback(base_name, slug, species_name):
    species_slug = str(species_name or '').lower()
    form_suffix = slug[len(species_slug):].lstrip('-') if slug.startswith(species_slug) else slug
    if not form_suffix:
        return base_name

    if form_suffix in FORM_NAME_SUFFIX_FALLBACKS_FR:
        return f"{base_name} {FORM_NAME_SUFFIX_FALLBACKS_FR[form_suffix]}".strip()

    parts = [part for part in form_suffix.split('-') if part]
    if not parts:
        return base_name

    localized_parts = [FORM_NAME_SUFFIX_FALLBACKS_FR.get(part, humanize_resource_name(part)) for part in parts]
    return f"{base_name} {' '.join(localized_parts)}".strip()


def get_form_display_name(pokemon_name, species_data=None, form_data=None):
    species_data = species_data or {}
    slug = str(pokemon_name or '').lower()
    species_name = species_data.get('name') or slug
    base_name = get_species_display_name(species_data, species_name)
    resolved_form_data = form_data or FORM_CACHE.get(slug)
    if resolved_form_data is None and slug != str(species_name).lower():
        resolved_form_data = get_cached_form(slug)
        if resolved_form_data:
            FORM_CACHE[slug] = resolved_form_data

    localized_form_name = get_localized_value((resolved_form_data or {}).get('names', []))

    if localized_form_name:
        return localized_form_name
    if slug == str(species_name).lower():
        return base_name
    if '-mega' in slug:
        suffix = slug.split('-mega', 1)[1].lstrip('-')
        return f"{base_name} Mega {suffix.upper()}".strip() if suffix else f"{base_name} Mega"
    if '-gmax' in slug:
        return f"{base_name} Gigamax"

    localized_form_suffix = get_localized_value((resolved_form_data or {}).get('form_names', []))
    if localized_form_suffix:
        return f"{base_name} {localized_form_suffix}".strip()
    return localize_form_name_fallback(base_name, slug, species_name)

def generation_number_from_name(generation_name):
    return GENERATION_NUMBERS.get(generation_name or '')


_GENERATION_LOGO_PATHS = {}


def get_generation_logo_path(generation_number):
    # Appelée pour chaque carte du catalogue (~2 000) : on ne vérifie le disque qu'une fois par génération.
    cached = _GENERATION_LOGO_PATHS.get(generation_number)
    if cached is not None:
        return cached

    file_name = GENERATION_LOGO_FILENAMES.get(generation_number)
    logo_path = ''
    if file_name and os.path.exists(with_webp_fallback(os.path.join(APP_DIR, "static", file_name))):
        logo_path = f"/static/{quote(file_name)}"
    _GENERATION_LOGO_PATHS[generation_number] = logo_path
    return logo_path


def get_type_attack_multiplier(attack_type, defense_types):
    multiplier = 1
    relations = TYPE_EFFECTIVENESS.get(attack_type, {})
    for defense_type in defense_types or []:
        multiplier *= relations.get(defense_type, 1)
    return multiplier

_LOCAL_POKEMON_IMAGE_INDEX = {}
_LOCAL_POKEMON_IMAGE_LOCK = threading.Lock()


def get_local_pokemon_image_index():
    """Index {bucket: {nom|id: chemin web}} des images de static/images/pokemon/<region>/<bucket>/."""
    with _LOCAL_POKEMON_IMAGE_LOCK:
        if _LOCAL_POKEMON_IMAGE_INDEX:
            return _LOCAL_POKEMON_IMAGE_INDEX
        root = os.path.join(app.static_folder, "images", "pokemon")
        index = {}
        if os.path.isdir(root):
            for region in sorted(os.listdir(root)):
                region_dir = os.path.join(root, region)
                if not os.path.isdir(region_dir):
                    continue
                for bucket in os.listdir(region_dir):
                    bucket_dir = os.path.join(region_dir, bucket)
                    if not os.path.isdir(bucket_dir):
                        continue
                    target = index.setdefault(bucket, {})
                    for entry in os.listdir(bucket_dir):
                        stem, ext = os.path.splitext(entry)
                        if ext.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                            continue
                        number, _, slug = stem.partition("-")
                        web = f"/static/images/pokemon/{quote(region)}/{quote(bucket)}/{quote(entry)}"
                        if slug:
                            target.setdefault(slug.lower(), web)
                        if number.isdigit():
                            target.setdefault(f"#{int(number)}", web)
        _LOCAL_POKEMON_IMAGE_INDEX.update(index)
        return _LOCAL_POKEMON_IMAGE_INDEX


def local_pokemon_image(name_or_id, bucket="official"):
    index = get_local_pokemon_image_index().get(bucket, {})
    key = str(name_or_id or "").strip().lower()
    if not key:
        return ""
    if key.isdigit():
        return index.get(f"#{int(key)}", "")
    return index.get(key, "")


def pokemon_art(name_or_id, bucket="official"):
    """Helper de template : illustration locale d'un Pokémon (id ou nom)."""
    return local_pokemon_image(name_or_id, bucket) or local_pokemon_image(name_or_id, "official") or ""


app.jinja_env.globals["pokemon_art"] = pokemon_art


def local_cry_path(pokemon_id):
    """Cri local (static/audio/cries/<id>.ogg) s'il a été téléchargé par la synchro."""
    try:
        pid = int(pokemon_id)
    except (TypeError, ValueError):
        return ""
    if os.path.exists(os.path.join(app.static_folder, "audio", "cries", f"{pid}.ogg")):
        return f"/static/audio/cries/{pid}.ogg"
    return ""


def get_pokemon_sprites(data):
    sprite = (data.get('sprites', {}).get('other', {})
                  .get('official-artwork', {}).get('front_default'))
    if not sprite:
        sprite = data.get('sprites', {}).get('front_default')

    name = str(data.get('name') or '').lower()
    local_main = local_pokemon_image(name, 'official')
    if local_main and not str(sprite or '').startswith('/static/'):
        sprite = local_main
    shiny = local_pokemon_image(name, 'official-shiny')
    if not shiny:
        shiny = (data.get('sprites', {}).get('other', {})
                     .get('official-artwork', {}).get('front_shiny'))
    if not shiny or (OFFLINE_MODE and not str(shiny).startswith('/static/')):
        shiny = local_pokemon_image(name, 'front-shiny') or sprite
    return sprite, shiny

def get_form_flags(form_name, species_name=''):
    slug = str(form_name or '').lower()
    species_slug = str(species_name or slug).lower()
    is_default = slug == species_slug
    is_mega = slug in OFFICIAL_MEGA_FORMS or '-mega' in slug
    is_gmax = '-gmax' in slug
    is_alola = '-alola' in slug
    is_form_variant = not is_default
    is_alternate = is_form_variant and not is_mega and not is_gmax and not is_alola

    if is_mega:
        bucket = 'mega'
    elif is_gmax:
        bucket = 'gmax'
    elif is_alola:
        bucket = 'alola'
    elif is_alternate:
        bucket = 'alternate'
    else:
        bucket = ''

    return {
        'is_default': is_default,
        'is_form_variant': is_form_variant,
        'is_mega': is_mega,
        'is_gmax': is_gmax,
        'is_alola': is_alola,
        'is_alternate': is_alternate,
        'bucket': bucket,
    }


def build_form_showcase_entry(form_name, species_data, current_name=''):
    species_data = species_data or {}
    form_name = str(form_name or '').lower()
    species_name = str(species_data.get('name') or form_name).lower()
    form_flags = get_form_flags(form_name, species_name)
    form_pokemon = fetch_pokemon(form_name)
    if not form_pokemon:
        return None

    form_data = fetch_pokemon_form(form_name) if form_name != species_name else None
    form_sprite, form_shiny = get_pokemon_sprites(form_pokemon)

    return {
        'id': form_pokemon.get('id'),
        'name': form_name,
        'display_name': get_form_display_name(form_name, species_data, form_data),
        'types': [t['type']['name'] for t in form_pokemon.get('types', [])],
        'sprite': form_sprite,
        'sprite_shiny': form_shiny,
        'is_current': form_name == str(current_name or '').lower(),
        'is_battle_only': bool((form_data or {}).get('is_battle_only', False)),
        'is_mega': form_flags['is_mega'],
        'is_gmax': form_flags['is_gmax'],
        'is_alola': form_flags['is_alola'],
        'is_alternate_form': form_flags['is_alternate'],
        'form_bucket': form_flags['bucket'],
        'form_label': get_localized_value((form_data or {}).get('form_names', [])),
    }

def build_ability_entries(abilities):
    entries = []
    for ability in abilities or []:
        ability_name = ability.get('ability', {}).get('name')
        if not ability_name:
            continue
        ability_data = fetch_ability(ability_name)
        entries.append({
            'name': ability_name,
            'display_name': get_localized_value(
                (ability_data or {}).get('names', []),
                fallback=humanize_resource_name(ability_name),
            ),
            'effect': get_localized_text((ability_data or {}).get('effect_entries', [])),
            'hidden': bool(ability.get('is_hidden')),
        })
    return entries

def build_level_up_moves(data):
    move_levels = {}
    for move in data.get('moves', []):
        move_name = move.get('move', {}).get('name')
        levels = [
            vgd.get('level_learned_at', 0)
            for vgd in move.get('version_group_details', [])
            if vgd.get('move_learn_method', {}).get('name') == 'level-up'
            and vgd.get('level_learned_at', 0) > 0
        ]
        if not move_name or not levels:
            continue
        level = min(levels)
        if move_name not in move_levels or level < move_levels[move_name]:
            move_levels[move_name] = level

    ordered = sorted(move_levels.items(), key=lambda item: (item[1], item[0]))[:30]
    move_payloads = {}
    if ordered:
        move_names = [move_name for move_name, _ in ordered]
        with ThreadPoolExecutor(max_workers=min(12, len(move_names))) as pool:
            for move_name, payload in zip(move_names, pool.map(fetch_move, move_names)):
                move_payloads[move_name] = payload

    entries = []
    for move_name, level in ordered:
        move_data = move_payloads.get(move_name) or {}
        move_type = (move_data.get('type') or {}).get('name', '')
        damage_class = (move_data.get('damage_class') or {}).get('name', '')
        entries.append({
            'name': move_name,
            'display_name': get_localized_value(
                move_data.get('names', []),
                fallback=humanize_resource_name(move_name),
            ),
            'level': level,
            'type': move_type,
            'type_label': FR_TYPE_NAMES.get(move_type, humanize_resource_name(move_type)),
            'damage_class': damage_class,
            'damage_class_label': format_damage_class_label(damage_class),
            'power': move_data.get('power'),
            'accuracy': move_data.get('accuracy'),
            'pp': move_data.get('pp'),
            'effect': get_localized_text(move_data.get('effect_entries', [])),
        })
    return entries

def build_z_move_context(data, species_data):
    current_name = str(data.get('name', '')).lower()
    species_name = str((data.get('species') or {}).get('name', current_name)).lower()
    current_types = [t['type']['name'] for t in data.get('types', [])]
    stats_map = {s['stat']['name']: s.get('base_stat', 0) for s in data.get('stats', [])}
    z_move_names = []

    for move_name in [GENERIC_Z_MOVE_BY_TYPE.get(t) for t in current_types]:
        if move_name and move_name not in z_move_names:
            z_move_names.append(move_name)

    for key in (current_name, species_name):
        for move_name in SIGNATURE_Z_MOVES_BY_POKEMON.get(key, []):
            if move_name not in z_move_names:
                z_move_names.append(move_name)

    z_moves = []
    for move_name in z_move_names:
        resolved_move_name = move_name
        if move_name in GENERIC_Z_MOVE_BY_TYPE.values():
            offense_suffix = 'special' if stats_map.get('special-attack', 0) > stats_map.get('attack', 0) else 'physical'
            resolved_move_name = f"{move_name}--{offense_suffix}"

        move_data = fetch_move(resolved_move_name)
        if not move_data:
            continue

        type_name = ((move_data or {}).get('type') or {}).get('name', '')
        crystal_name = Z_CRYSTAL_BY_MOVE.get(move_name, '')
        crystal_data = fetch_item(crystal_name) if crystal_name else None
        species_keys = {current_name, species_name}
        category = 'signature' if any(move_name in SIGNATURE_Z_MOVES_BY_POKEMON.get(key, []) for key in species_keys) else 'type'

        z_moves.append({
            'name': move_name,
            'resource_name': resolved_move_name,
            'display_name': get_localized_value(
                (move_data or {}).get('names', []),
                fallback=humanize_resource_name(move_name),
            ),
            'category': category,
            'type': type_name,
            'type_label': FR_TYPE_NAMES.get(type_name, humanize_resource_name(type_name)),
            'power': (move_data or {}).get('power'),
            'accuracy': (move_data or {}).get('accuracy'),
            'damage_class': ((move_data or {}).get('damage_class') or {}).get('name', ''),
            'damage_class_label': format_damage_class_label(((move_data or {}).get('damage_class') or {}).get('name', '')),
            'effect': get_localized_text((move_data or {}).get('effect_entries', [])),
            'z_crystal': {
                'name': crystal_name,
                'display_name': get_localized_value(
                    (crystal_data or {}).get('names', []),
                    fallback=humanize_resource_name(crystal_name) if crystal_name else '',
                ),
                'sprite': (crystal_data or {}).get('sprites', {}).get('default', ''),
                'effect': get_localized_text((crystal_data or {}).get('effect_entries', [])),
            } if crystal_name else None,
        })

    z_moves.sort(key=lambda item: (0 if item.get('category') == 'signature' else 1, item.get('display_name') or item.get('name') or ''))
    return z_moves

def build_mega_context(data, species_data, form_data=None):
    species_data = species_data or {}
    current_name = str(data.get('name', '')).lower()
    species_name = (data.get('species') or {}).get('name') or current_name
    mega_evolutions = []

    for variety in species_data.get('varieties', []):
        form_name = (variety.get('pokemon') or {}).get('name', '').lower()
        if not form_name or form_name not in OFFICIAL_MEGA_FORMS:
            continue

        mega_data = fetch_pokemon(form_name)
        if not mega_data:
            continue

        mega_form = fetch_pokemon_form(form_name)
        mega_sprite, mega_shiny = get_pokemon_sprites(mega_data)
        mega_types = [t['type']['name'] for t in mega_data.get('types', [])]
        stone_name = MEGA_STONE_BY_FORM.get(form_name, '')
        stone_data = fetch_item(stone_name) if stone_name else None

        mega_evolutions.append({
            'id': mega_data.get('id'),
            'name': form_name,
            'display_name': get_form_display_name(form_name, species_data, mega_form),
            'types': mega_types,
            'sprite': mega_sprite,
            'sprite_shiny': mega_shiny,
            'is_current': form_name == current_name,
            'is_mega': bool((mega_form or {}).get('is_mega', False) or '-mega' in form_name),
            'is_battle_only': bool((mega_form or {}).get('is_battle_only', False)),
            'mega_stone': {
                'name': stone_name,
                'display_name': get_localized_value(
                    (stone_data or {}).get('names', []),
                    fallback=humanize_resource_name(stone_name) if stone_name else 'Mega'
                ),
                'sprite': (stone_data or {}).get('sprites', {}).get('default', ''),
                'effect': get_localized_text((stone_data or {}).get('effect_entries', [])),
            } if stone_name or stone_data else None,
        })

    mega_evolutions.sort(key=lambda item: ((item.get('id') or 99999), item.get('name') or ''))
    current_mega = next((entry for entry in mega_evolutions if entry.get('name') == current_name), None)

    return {
        'has_mega_evolution': bool(mega_evolutions),
        'is_mega_form': bool((form_data or {}).get('is_mega', False) or '-mega' in current_name),
        'base_name': species_name,
        'base_display_name': get_species_display_name(species_data, species_name),
        'current_mega_stone': current_mega.get('mega_stone') if current_mega else None,
        'mega_evolutions': mega_evolutions,
    }


def build_special_form_context(data, species_data):
    species_data = species_data or {}
    current_name = str(data.get('name', '')).lower()
    species_name = str((data.get('species') or {}).get('name', current_name)).lower()
    buckets = {
        'alola_forms': [],
        'gmax_forms': [],
        'alternate_forms': [],
    }

    for variety in species_data.get('varieties', []):
        form_name = str((variety.get('pokemon') or {}).get('name', '')).lower()
        if not form_name or form_name == species_name:
            continue

        form_flags = get_form_flags(form_name, species_name)
        if form_flags['is_mega']:
            continue

        if form_flags['is_alola']:
            bucket_name = 'alola_forms'
        elif form_flags['is_gmax']:
            bucket_name = 'gmax_forms'
        elif form_flags['is_alternate']:
            bucket_name = 'alternate_forms'
        else:
            continue

        entry = build_form_showcase_entry(form_name, species_data, current_name=current_name)
        if not entry:
            continue
        buckets[bucket_name].append(entry)

    for bucket_name in buckets:
        buckets[bucket_name].sort(
            key=lambda item: (
                0 if item.get('is_current') else 1,
                int(item.get('id') or 99999),
                str(item.get('name') or ''),
            )
        )

    return buckets


def get_rarity_class(data):
    sd = data.get('species_data', {})
    if sd.get('is_legendary'):
        return 'legendary'
    if sd.get('is_mythical'):
        return 'mythical'
    if data.get('base_experience', 999) >= 300 and data.get('base_experience') is not None:
        cr = sd.get('capture_rate', 255)
        if isinstance(cr, int) and cr <= 45:
            return 'ultra_rare'
    return 'normal'

def format_pokemon_card(data):
    if not data:
        return None
    current_name = str(data.get('name', '')).lower()
    types = [t['type']['name'] for t in data.get('types', [])]
    sd = data.get('species_data', {})
    species_name = str((data.get('species') or {}).get('name', current_name)).lower()
    form_flags = get_form_flags(current_name, species_name)
    sprite, shiny_sprite = get_pokemon_sprites(data)
    stats = {s['stat']['name']: s['base_stat'] for s in data.get('stats', [])}
    gen_name = (sd.get('generation') or {}).get('name', '') if isinstance(sd.get('generation'), dict) else ''
    generation_number = generation_number_from_name(gen_name)
    region = get_region_metadata(gen_name)
    total = sum(stats.values())
    return {
        'id': data.get('id'),
        'name': current_name,
        'name_en': humanize_resource_name(current_name),
        'display_name': get_form_display_name(data.get('name', ''), sd, None),
        'types': types,
        'sprite': sprite,
        'sprite_url': sprite,
        'sprite_shiny_url': shiny_sprite,
        'artwork_url': sprite,
        'rarity_class': data.get('rarity_class', 'normal'),
        'is_legendary': sd.get('is_legendary', False),
        'is_mythical': sd.get('is_mythical', False),
        'is_mega': form_flags['is_mega'],
        'is_gmax': form_flags['is_gmax'],
        'is_alola': form_flags['is_alola'],
        'is_alternate_form': form_flags['is_alternate'],
        'is_special_form': form_flags['is_form_variant'],
        'form_bucket': form_flags['bucket'],
        'capture_rate': sd.get('capture_rate'),
        'generation': gen_name,
        'generation_number': generation_number,
        'generation_label': format_generation_label(gen_name),
        'generation_logo': get_generation_logo_path(generation_number),
        'stats': stats,
        'total': total,
        'height': data.get('height'),
        'weight': data.get('weight'),
        'region': region['name'],
        'region_slug': region['slug'],
        'region_order': region['order'],
        'primary_type': types[0] if types else 'normal',
    }

def get_flavor_text(species_data, lang='fr'):
    if not species_data:
        return ''
    texts = species_data.get('flavor_text_entries', [])
    fr_texts = [t['flavor_text'] for t in texts if t.get('language', {}).get('name') == lang]
    en_texts = [t['flavor_text'] for t in texts if t.get('language', {}).get('name') == 'en']
    all_texts = fr_texts or en_texts
    if all_texts:
        return all_texts[-1].replace('\n', ' ').replace('\f', ' ')
    return ''

def get_type_effectiveness(types):
    effectiveness = {}
    for t in types:
        try:
            cached_type = get_cached_type(t)
            if not cached_type:
                r = http_get(f"{POKEAPI}/type/{t}", timeout=6)
                if r.status_code == 200:
                    cached_type = r.json()
                    set_cached_type(t, cached_type)
            if cached_type:
                td = cached_type.get('damage_relations', {})
                for dmg_type in td.get('double_damage_from', []):
                    effectiveness[dmg_type['name']] = effectiveness.get(dmg_type['name'], 1) * 2
                for dmg_type in td.get('half_damage_from', []):
                    effectiveness[dmg_type['name']] = effectiveness.get(dmg_type['name'], 1) * 0.5
                for dmg_type in td.get('no_damage_from', []):
                    effectiveness[dmg_type['name']] = 0
        except Exception:
            pass
    return effectiveness


def get_counter_recommendations(target_data, limit=18):
    target_types = [t['type']['name'] for t in target_data.get('types', [])]
    target_id = target_data.get('id')
    target_name = str(target_data.get('name', '')).lower()

    if not target_types:
        return []

    counters = []

    # Catalogue de cartes déjà calculé et mis en cache (0,5 s une fois, puis instantané)
    for card in get_pokemon_card_catalog(include_forms=False):
        if not card:
            continue
        if card.get('id') == target_id or card.get('name') == target_name:
            continue

        best_attack_type = ''
        best_multiplier = 1
        for attack_type in card.get('types') or []:
            multiplier = get_type_attack_multiplier(attack_type, target_types)
            if multiplier > best_multiplier:
                best_multiplier = multiplier
                best_attack_type = attack_type

        if best_multiplier <= 1:
            continue

        counters.append({
            **card,
            'best_attack_type': best_attack_type,
            'best_attack_type_label': FR_TYPE_NAMES.get(best_attack_type, humanize_resource_name(best_attack_type)) if best_attack_type else '',
            'best_multiplier': best_multiplier,
        })

    counters.sort(
        key=lambda item: (
            -(item.get('best_multiplier') or 0),
            -(item.get('total') or 0),
            int(item.get('id') or 0),
        )
    )
    return counters[:limit]


def build_type_showcase_cards():
    pools = {type_name: [] for type_name in ALL_TYPES}

    for card in get_pokemon_card_catalog(include_forms=False):
        if not card or card.get('is_mega') or card.get('is_gmax'):
            continue
        for type_name in card.get('types') or []:
            if type_name in pools:
                pools[type_name].append(card)

    showcase = {}
    for type_name, cards in pools.items():
        if not cards:
            showcase[type_name] = None
            continue
        showcase[type_name] = random.choice(cards)
    return showcase


def get_pokemon_card_catalog(include_forms=True):
    cache_key = f"pokemon_card_catalog_v1:{'forms' if include_forms else 'base'}"
    cached = cache_fetch(cache_key)
    if isinstance(cached, list) and cached:
        return [dict(item) for item in cached]

    rows = []
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                where_sql = ""
                params = []
                if not include_forms:
                    where_sql = "WHERE p.pokemon_id <= %s"
                    params.append(TOTAL_POKEMON)

                cur.execute(
                    f"""
                    SELECT
                        p.pokemon_id,
                        p.name,
                        p.display_name,
                        p.species_name,
                        p.generation_key,
                        p.rarity_class,
                        p.is_legendary,
                        p.is_mythical,
                        p.primary_type,
                        p.secondary_type,
                        p.height,
                        p.weight,
                        p.base_experience,
                        p.capture_rate,
                        p.official_artwork_path,
                        p.shiny_artwork_path,
                        p.default_sprite_path,
                        COALESCE(r.name, '') AS region_name,
                        COALESCE(r.slug, '') AS region_slug,
                        COALESCE(r.sort_order, 999) AS region_order,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'hp' THEN ps.base_stat END), 0) AS stat_hp,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'attack' THEN ps.base_stat END), 0) AS stat_attack,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'defense' THEN ps.base_stat END), 0) AS stat_defense,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'special-attack' THEN ps.base_stat END), 0) AS stat_special_attack,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'special-defense' THEN ps.base_stat END), 0) AS stat_special_defense,
                        COALESCE(MAX(CASE WHEN ps.stat_name = 'speed' THEN ps.base_stat END), 0) AS stat_speed
                    FROM pokemon p
                    LEFT JOIN regions r ON r.id = p.region_id
                    LEFT JOIN pokemon_stats ps ON ps.pokemon_id = p.pokemon_id
                    {where_sql}
                    GROUP BY
                        p.pokemon_id, p.name, p.display_name, p.species_name, p.generation_key,
                        p.rarity_class, p.is_legendary, p.is_mythical, p.primary_type, p.secondary_type,
                        p.height, p.weight, p.base_experience, p.capture_rate, p.official_artwork_path,
                        p.shiny_artwork_path, p.default_sprite_path, r.name, r.slug, r.sort_order
                    ORDER BY p.pokemon_id
                    """,
                    params,
                )
                rows = cur.fetchall()
    except Exception as exc:
        print(f"get_pokemon_card_catalog error: {exc}")
        rows = []

    cards = []
    for row in rows:
        generation_key = row.get('generation_key') or ''
        region_meta = get_region_metadata(generation_key)
        generation_number = generation_number_from_name(generation_key)
        primary_type = row.get('primary_type') or 'normal'
        secondary_type = row.get('secondary_type')
        types = [primary_type] + ([secondary_type] if secondary_type else [])
        stats = {
            'hp': int(row.get('stat_hp') or 0),
            'attack': int(row.get('stat_attack') or 0),
            'defense': int(row.get('stat_defense') or 0),
            'special-attack': int(row.get('stat_special_attack') or 0),
            'special-defense': int(row.get('stat_special_defense') or 0),
            'speed': int(row.get('stat_speed') or 0),
        }
        total = sum(stats.values())
        form_flags = get_form_flags(row.get('name') or '', row.get('species_name') or '')
        sprite = row.get('official_artwork_path') or row.get('default_sprite_path') or ''
        cards.append({
            'id': int(row.get('pokemon_id') or 0),
            'name': row.get('name') or '',
            'name_en': humanize_resource_name(row.get('name') or ''),
            'display_name': row.get('display_name') or humanize_resource_name(row.get('name') or ''),
            'types': types,
            'sprite': sprite,
            'sprite_url': sprite,
            'sprite_shiny_url': row.get('shiny_artwork_path') or sprite,
            'artwork_url': sprite,
            'rarity_class': row.get('rarity_class') or 'normal',
            'is_legendary': bool(row.get('is_legendary')),
            'is_mythical': bool(row.get('is_mythical')),
            'is_mega': form_flags['is_mega'],
            'is_gmax': form_flags['is_gmax'],
            'is_alola': form_flags['is_alola'],
            'is_alternate_form': form_flags['is_alternate'],
            'is_special_form': form_flags['is_form_variant'],
            'form_bucket': form_flags['bucket'],
            'capture_rate': row.get('capture_rate'),
            'generation': generation_key,
            'generation_number': generation_number,
            'generation_label': format_generation_label(generation_key),
            'generation_logo': get_generation_logo_path(generation_number),
            'stats': stats,
            'total': total,
            'height': row.get('height'),
            'weight': row.get('weight'),
            'base_experience': row.get('base_experience'),
            'region': row.get('region_name') or region_meta.get('name'),
            'region_slug': row.get('region_slug') or region_meta.get('slug'),
            'region_order': int(row.get('region_order') or region_meta.get('order') or 999),
            'primary_type': primary_type,
        })

    cache_store(cache_key, cards, timeout=60 * 30)
    return [dict(item) for item in cards]

@cache.cached(timeout=86400, key_prefix='pokemon_list_basic')
def get_basic_list():
    local_list = get_basic_pokemon_index()
    if len(local_list) >= TOTAL_POKEMON:
        return local_list
    try:
        r = http_get(f"{POKEAPI}/pokemon?limit={TOTAL_POKEMON}&offset=0", timeout=10)
        if r.status_code == 200:
            return r.json()['results']
    except Exception:
        pass
    return local_list


def build_pokedex_payload(args):
    q = args.get('q', '').strip().lower()
    type_filter = args.get('type', '').strip().lower()
    gen_filter = args.get('generation', '').strip() or args.get('gen', '').strip()
    if gen_filter in ('0', 'all', 'toutes'):
        gen_filter = ''  # « 0 » = toutes les générations (valeur envoyée par la page Pokédex sans filtre)
    special = args.get('special', '').strip().lower()
    sort = args.get('sort', 'id').strip().lower()

    is_legendary = args.get('legendary') == '1'
    is_mythical = args.get('mythical') == '1'
    exclude_rare = args.get('exclude_rare') == '1'
    include_forms = args.get('include_forms') == '1' or bool(q) or special in {'mega', 'gmax', 'alola', 'alternate', 'forms'}

    cards = get_pokemon_card_catalog(include_forms=include_forms)

    if q:
        is_numeric_query = q.isdigit()
        folded_q = fold_search_text(q)
        cards = [
            card for card in cards
            if folded_q in fold_search_text(card.get('name', ''))
            or folded_q in fold_search_text(card.get('display_name', ''))
            or folded_q in fold_search_text(card.get('name_en', ''))
            or (is_numeric_query and folded_q in str(card.get('id', '')))
        ]

    if type_filter:
        cards = [card for card in cards if type_filter in (card.get('types') or [])]

    move_filter = resolve_learnset_slug(args.get('move', ''), 'move') if args.get('move') else ''
    if args.get('move'):
        learners = get_learnset_index()['moves'].get(move_filter, set())
        cards = [card for card in cards if str(card.get('name') or '').lower() in learners]

    ability_filter = resolve_learnset_slug(args.get('ability', ''), 'ability') if args.get('ability') else ''
    if args.get('ability'):
        holders = get_learnset_index()['abilities'].get(ability_filter, set())
        cards = [card for card in cards if str(card.get('name') or '').lower() in holders]

    if gen_filter:
        cards = [card for card in cards if str(card.get('generation_number') or '') == gen_filter]

    if exclude_rare:
        cards = [card for card in cards if not card.get('is_legendary') and not card.get('is_mythical')]
    elif is_legendary or is_mythical:
        cards = [
            card for card in cards
            if (is_legendary and card.get('is_legendary'))
            or (is_mythical and card.get('is_mythical'))
        ]

    if special == 'legendary':
        cards = [card for card in cards if card.get('is_legendary')]
    elif special == 'mythical':
        cards = [card for card in cards if card.get('is_mythical')]
    elif special == 'mega':
        cards = [card for card in cards if card.get('is_mega')]
    elif special == 'gmax':
        cards = [card for card in cards if card.get('is_gmax')]
    elif special == 'alola':
        cards = [card for card in cards if card.get('is_alola')]
    elif special == 'alternate':
        cards = [card for card in cards if card.get('is_alternate_form')]
    elif special == 'forms':
        cards = [card for card in cards if card.get('is_special_form')]

    if sort == 'name':
        cards.sort(key=lambda card: (
            str(card.get('display_name') or '').lower(),
            int(card.get('id') or 0),
        ))
    elif sort in {'hp', 'attack', 'defense', 'speed'}:
        cards.sort(
            key=lambda card: (
                -(card.get('stats') or {}).get(sort, 0),
                int(card.get('id') or 0),
            )
        )
    elif sort == 'total':
        cards.sort(key=lambda card: (-(card.get('total') or 0), int(card.get('id') or 0)))
    else:
        cards.sort(key=lambda card: (int(card.get('id') or 0), str(card.get('name') or '')))

    total = len(cards)
    uses_offset_paging = 'offset' in args and 'page' not in args and 'per_page' not in args

    if uses_offset_paging:
        limit = min(max(int(args.get('limit', 24)), 1), 96)
        offset = max(int(args.get('offset', 0)), 0)
        results = cards[offset:offset + limit]
        return {
            'results': results,
            'pokemon': results,
            'count': len(results),
            'total': total,
            'offset': offset,
            'limit': limit,
            'has_more': (offset + limit) < total,
        }

    per_page = min(max(int(args.get('per_page', 24)), 1), 96)
    page = max(int(args.get('page', 1)), 1)
    start = (page - 1) * per_page
    end = start + per_page
    results = cards[start:end]
    pages = max(1, (total + per_page - 1) // per_page) if per_page else 1

    return {
        'results': results,
        'pokemon': results,
        'count': len(results),
        'total': total,
        'page': page,
        'pages': pages,
        'per_page': per_page,
        'has_next': page < pages,
        'has_prev': page > 1,
    }


def build_pokemon_search_results(query, limit=8):
    q = str(query or '').strip().lower()
    if not q:
        return []

    results = search_pokemon_in_cache(q, limit=limit)
    if results:
        return [dict(r) for r in results]

    catalog = get_pokemon_card_catalog(include_forms=False)
    matches = []
    is_numeric_query = q.isdigit()
    folded_q = fold_search_text(q)
    for candidate in catalog:
        pokemon_id = str(candidate.get('id', '')).strip()
        if (
            folded_q in fold_search_text(candidate.get('name', ''))
            or folded_q in fold_search_text(candidate.get('display_name', ''))
            or folded_q in fold_search_text(candidate.get('name_en', ''))
            or (is_numeric_query and pokemon_id.startswith(q))
        ):
            matches.append({
                'name': candidate.get('name', ''),
                'display_name': candidate.get('display_name') or candidate.get('name', ''),
                'pokedex_id': pokemon_id,
                'sprite': candidate.get('sprite') or candidate.get('artwork_url') or '',
            })
            if len(matches) >= limit:
                break
    return matches


# ─── Recherche avancée : « qui apprend Séisme ? », « qui a le talent Lévitation ? » ───
_LEARNSET_INDEX = {"built": False, "moves": {}, "abilities": {}, "move_names": {}, "ability_names": {}}
_LEARNSET_LOCK = threading.Lock()


def _french_name(data, fallback):
    for entry in (data or {}).get("names") or []:
        if (entry.get("language") or {}).get("name") == "fr" and entry.get("name"):
            return entry["name"]
    return humanize_resource_name(fallback)


def get_learnset_index():
    """Index local {capacité: {Pokémon}} et {talent: {Pokémon}}, avec les noms français (construit une fois)."""
    with _LEARNSET_LOCK:
        if _LEARNSET_INDEX["built"]:
            return _LEARNSET_INDEX
        moves, abilities = {}, {}
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT name, raw_data FROM pokemon")
                for row in cur.fetchall():
                    raw = row.get("raw_data") or {}
                    name = str(row.get("name") or "").lower()
                    for entry in raw.get("moves") or []:
                        moves.setdefault(entry["move"]["name"], set()).add(name)
                    for entry in raw.get("abilities") or []:
                        abilities.setdefault(entry["ability"]["name"], set()).add(name)
                cur.execute("SELECT name, data FROM move_cache")
                move_names = {r["name"]: _french_name(r.get("data"), r["name"]) for r in cur.fetchall()}
                cur.execute("SELECT name, data FROM ability_cache")
                ability_names = {r["name"]: _french_name(r.get("data"), r["name"]) for r in cur.fetchall()}
        _LEARNSET_INDEX.update({
            "built": True,
            "moves": moves,
            "abilities": abilities,
            "move_names": {slug: move_names.get(slug) or humanize_resource_name(slug) for slug in moves},
            "ability_names": {slug: ability_names.get(slug) or humanize_resource_name(slug) for slug in abilities},
        })
        return _LEARNSET_INDEX


def resolve_learnset_slug(value, kind):
    """Accepte un identifiant (earthquake) ou un nom français (Séisme) et renvoie l'identifiant."""
    index = get_learnset_index()
    names = index["move_names"] if kind == "move" else index["ability_names"]
    key = str(value or "").strip().lower()
    if not key:
        return ""
    if key in names:
        return key
    folded = fold_search_text(key)
    for slug, label in names.items():
        if fold_search_text(label) == folded:
            return slug
    return ""


def get_search_options():
    """Listes (nom français + identifiant + nombre de Pokémon) pour l'autocomplétion de la recherche avancée."""
    index = get_learnset_index()
    def listing(names, members):
        return sorted(
            ({"slug": slug, "name": label, "count": len(members.get(slug, ()))} for slug, label in names.items()),
            key=lambda item: fold_search_text(item["name"]),
        )
    return {
        "moves": listing(index["move_names"], index["moves"]),
        "abilities": listing(index["ability_names"], index["abilities"]),
    }
