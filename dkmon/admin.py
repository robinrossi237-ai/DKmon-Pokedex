"""Console d'administration : édition des personnages, tâches de synchronisation."""
import os
import re
import subprocess
import sys
import threading
import unicodedata
from datetime import datetime
from time import time
from database import (
    DB_ENGINE,
    get_conn,
    get_database_diagnostics,
)
from .core import (
    APP_DIR,
    humanize_resource_name,
    normalize_payload,
)
from .constants import (
    REGION_DETAIL_CONTENT,
    REGION_SHOWCASE,
)
from .characters import (
    build_character_theme,
    character_text_needs_fallback,
    localize_character_role,
    pick_character_image,
)
from .regions import (
    get_region_hero_image,
)

FR_COLLATION = " COLLATE FR" if DB_ENGINE == "sqlite" else ""


ADMIN_CONTENT_SYNC_TASKS = {}
ADMIN_CONTENT_SYNC_LOCK = threading.Lock()
ADMIN_CONTENT_SYNC_MAX_TASKS = 18

ADMIN_SYNC_ACTIONS = {
    'bulbapedia': {
        'label': 'Sync Bulbapedia',
        'description': 'Relance la collecte des personnages, equipes et sources Bulbapedia.',
        'script': 'sync_bulbapedia_characters.py',
        'args': ['--save-db', '--write-raw', '--crawl-delay', '5'],
    },
    'anime': {
        'label': 'Sync anime',
        'description': 'Resynchronise le catalogue Jikan et les posters Pokemon.',
        'script': 'sync_pokemon_anime_series.py',
        'args': [],
    },
    'character-images': {
        'label': 'Sync images personnages',
        'description': 'Telecharge les artworks et portraits locaux manquants des personnages.',
        'script': 'sync_character_images.py',
        'args': ['--only-missing'],
    },
}


def fetch_character_admin_payload(slug):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        c.id,
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.role_id,
                        c.region_id,
                        c.gender,
                        c.age,
                        c.hometown,
                        c.description,
                        c.personality,
                        c.appearance,
                        c.biography,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.first_appearance,
                        c.signature_pokemon_id,
                        c.anime,
                        c.manga,
                        c.games,
                        c.updated_at,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        sp.name AS signature_pokemon_slug,
                        sp.display_name AS signature_pokemon_display_name,
                        COALESCE(sp.official_artwork_path, sp.default_sprite_path, '') AS signature_pokemon_image,
                        sp.primary_type AS signature_pokemon_type1,
                        sp.secondary_type AS signature_pokemon_type2,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        COALESCE(quote_counts.quote_count, 0) AS quote_count,
                        source.page_title AS source_page_title,
                        source.page_url AS source_page_url
                    FROM characters c
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN regions rg ON rg.id = c.region_id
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
                    LEFT JOIN character_sources source
                      ON source.id = (
                        SELECT cs.id
                        FROM character_sources cs
                        WHERE cs.character_id = c.id
                        ORDER BY (cs.updated_at IS NULL), cs.updated_at DESC, cs.id DESC
                        LIMIT 1
                    )
                    WHERE c.slug = %s
                    LIMIT 1
                    """,
                    (slug,),
                )
                row = cur.fetchone()
                if not row:
                    return None

                character_id = row['id']

                cur.execute(
                    f"""
                    SELECT alias, locale, alias_kind
                    FROM character_aliases
                    WHERE character_id = %s
                    ORDER BY alias{FR_COLLATION}
                    """,
                    (character_id,),
                )
                aliases = [dict(item) for item in cur.fetchall()]

                cur.execute(
                    """
                    SELECT quote_text, source_label
                    FROM character_quotes
                    WHERE character_id = %s
                    ORDER BY id
                    """,
                    (character_id,),
                )
                quotes = [dict(item) for item in cur.fetchall()]
    except Exception as exc:
        print(f"fetch_character_admin_payload error: {exc}")
        return None

    theme = build_character_theme(
        row.get('signature_pokemon_type1'),
        row.get('signature_pokemon_type2'),
    )
    signature = None
    if row.get('signature_pokemon_slug') or row.get('signature_pokemon_display_name'):
        signature = {
            'id': row.get('signature_pokemon_id'),
            'name': row.get('signature_pokemon_slug'),
            'display_name': row.get('signature_pokemon_display_name') or humanize_resource_name(row.get('signature_pokemon_slug') or ''),
            'image': row.get('signature_pokemon_image') or '',
            'link': f"/pokemon/{row['signature_pokemon_slug']}" if row.get('signature_pokemon_slug') else None,
            'types': theme['types'],
        }

    return normalize_payload({
        'id': row.get('id'),
        'slug': row.get('slug'),
        'name': row.get('name'),
        'display_name': row.get('display_name') or row.get('name'),
        'role_id': row.get('role_id'),
        'role': row.get('role_name') or 'Personnage',
        'role_slug': row.get('role_slug') or '',
        'region_id': row.get('region_id'),
        'region': row.get('region_name') or '',
        'region_slug': row.get('region_slug') or '',
        'gender': row.get('gender') or '',
        'age': row.get('age'),
        'hometown': row.get('hometown') or '',
        'description': row.get('description') or '',
        'personality': row.get('personality') or '',
        'appearance': row.get('appearance') or '',
        'biography': row.get('biography') or '',
        'image': pick_character_image(row, prefer_artwork=True),
        'portrait': pick_character_image(row, prefer_artwork=False),
        'image_url': row.get('image_url') or '',
        'official_artwork_url': row.get('official_artwork_url') or '',
        'image_local_path': row.get('image_local_path') or '',
        'official_artwork_local_path': row.get('official_artwork_local_path') or '',
        'first_appearance': row.get('first_appearance') or '',
        'signature_pokemon_id': row.get('signature_pokemon_id'),
        'signature_pokemon_slug': row.get('signature_pokemon_slug') or '',
        'signature_pokemon_display_name': row.get('signature_pokemon_display_name') or '',
        'signature_pokemon': signature,
        'anime': bool(row.get('anime')),
        'manga': bool(row.get('manga')),
        'games': bool(row.get('games')),
        'team_count': int(row.get('team_count') or 0),
        'quote_count': int(row.get('quote_count') or 0),
        'aliases': aliases,
        'quotes': quotes,
        'theme': theme,
        'source': {
            'page_title': row.get('source_page_title') or '',
            'page_url': row.get('source_page_url') or '',
        },
        'updated_at': row.get('updated_at').isoformat() if row.get('updated_at') else '',
    })


def resolve_character_role_id(cur, role_slug):
    slug = str(role_slug or '').strip().lower()
    if not slug:
        return None
    cur.execute("SELECT id FROM character_roles WHERE slug = %s LIMIT 1", (slug,))
    row = cur.fetchone()
    return row.get('id') if row else None


def resolve_character_region_id(cur, region_slug):
    slug = str(region_slug or '').strip().lower()
    if not slug:
        return None
    cur.execute("SELECT id FROM regions WHERE slug = %s LIMIT 1", (slug,))
    row = cur.fetchone()
    return row.get('id') if row else None


def resolve_signature_pokemon_id(cur, pokemon_value):
    token = str(pokemon_value or '').strip()
    if not token:
        return None
    if token.isdigit():
        cur.execute("SELECT pokemon_id FROM pokemon WHERE pokemon_id = %s LIMIT 1", (int(token),))
        row = cur.fetchone()
        return row.get('pokemon_id') if row else None

    slug = token.lower()
    cur.execute(
        """
        SELECT pokemon_id
        FROM pokemon
        WHERE name = %s OR LOWER(display_name) = %s
        ORDER BY pokemon_id
        LIMIT 1
        """,
        (slug, slug),
    )
    row = cur.fetchone()
    return row.get('pokemon_id') if row else None


def normalize_admin_text(value):
    cleaned = str(value or '').strip()
    return cleaned or None


def slugify_admin_character(value):
    normalized = unicodedata.normalize('NFKD', str(value or ''))
    ascii_value = normalized.encode('ascii', 'ignore').decode('ascii')
    slug = re.sub(r'[^a-z0-9]+', '-', ascii_value.lower()).strip('-')
    return slug


def normalize_admin_slug(value):
    slug = slugify_admin_character(value)
    return slug or None


def character_slug_exists(cur, slug, exclude_character_id=None):
    if exclude_character_id:
        cur.execute(
            "SELECT 1 FROM characters WHERE slug = %s AND id <> %s LIMIT 1",
            (slug, exclude_character_id),
        )
    else:
        cur.execute("SELECT 1 FROM characters WHERE slug = %s LIMIT 1", (slug,))
    return cur.fetchone() is not None


def parse_admin_age(value):
    raw = str(value or '').strip()
    if not raw:
        return None
    try:
        parsed = int(raw)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def normalize_admin_bool(value):
    if isinstance(value, bool):
        return value
    return str(value or '').strip().lower() in {'1', 'true', 'yes', 'on'}


def normalize_admin_aliases(value):
    items = value if isinstance(value, list) else []
    normalized = []
    seen = set()
    for item in items:
        alias = ''
        if isinstance(item, dict):
            alias = str(item.get('alias') or '').strip()
        else:
            alias = str(item or '').strip()
        if not alias:
            continue
        key = alias.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(alias)
    return normalized


def normalize_admin_quotes(value):
    items = value if isinstance(value, list) else []
    normalized = []
    for item in items:
        if isinstance(item, dict):
            quote_text = str(item.get('quote_text') or '').strip()
            source_label = str(item.get('source_label') or '').strip()
        else:
            raw = str(item or '').strip()
            if '::' in raw:
                source_label, quote_text = [part.strip() for part in raw.split('::', 1)]
            else:
                source_label, quote_text = '', raw
        if not quote_text:
            continue
        normalized.append({
            'quote_text': quote_text,
            'source_label': source_label or None,
        })
    return normalized


def update_character_admin_payload(slug, payload):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, slug, name FROM characters WHERE slug = %s LIMIT 1", (slug,))
                base_row = cur.fetchone()
                if not base_row:
                    return None, 'Personnage introuvable'

                character_id = base_row['id']
                current_slug = base_row.get('slug') or slug
                current_name = base_row.get('name') or ''
                role_id = resolve_character_role_id(cur, payload.get('role_slug'))
                region_id = resolve_character_region_id(cur, payload.get('region_slug'))
                signature_pokemon_id = resolve_signature_pokemon_id(cur, payload.get('signature_pokemon'))
                if normalize_admin_text(payload.get('signature_pokemon')) and signature_pokemon_id is None:
                    return None, 'Pokemon signature introuvable'

                display_name = normalize_admin_text(payload.get('display_name'))
                internal_name = normalize_admin_text(payload.get('name')) or display_name or current_name
                next_slug = normalize_admin_slug(payload.get('slug')) or normalize_admin_slug(display_name) or normalize_admin_slug(internal_name) or current_slug
                if not internal_name:
                    return None, 'Le nom du personnage est obligatoire'
                if not next_slug:
                    return None, 'Le slug du personnage est obligatoire'
                if character_slug_exists(cur, next_slug, exclude_character_id=character_id):
                    return None, 'Ce slug est deja utilise'

                age = parse_admin_age(payload.get('age'))

                cur.execute(
                    """
                    UPDATE characters
                    SET
                        slug = %s,
                        name = %s,
                        display_name = %s,
                        role_id = %s,
                        region_id = %s,
                        gender = %s,
                        age = %s,
                        hometown = %s,
                        description = %s,
                        personality = %s,
                        appearance = %s,
                        biography = %s,
                        image_url = %s,
                        official_artwork_url = %s,
                        first_appearance = %s,
                        signature_pokemon_id = %s,
                        anime = %s,
                        manga = %s,
                        games = %s,
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    (
                        next_slug,
                        internal_name,
                        display_name or internal_name,
                        role_id,
                        region_id,
                        normalize_admin_text(payload.get('gender')),
                        age,
                        normalize_admin_text(payload.get('hometown')),
                        normalize_admin_text(payload.get('description')),
                        normalize_admin_text(payload.get('personality')),
                        normalize_admin_text(payload.get('appearance')),
                        normalize_admin_text(payload.get('biography')),
                        normalize_admin_text(payload.get('image_url')),
                        normalize_admin_text(payload.get('official_artwork_url')),
                        normalize_admin_text(payload.get('first_appearance')),
                        signature_pokemon_id,
                        normalize_admin_bool(payload.get('anime')),
                        normalize_admin_bool(payload.get('manga')),
                        normalize_admin_bool(payload.get('games', True)),
                        character_id,
                    ),
                )

                aliases = normalize_admin_aliases(payload.get('aliases'))
                cur.execute("DELETE FROM character_aliases WHERE character_id = %s", (character_id,))
                for alias in aliases:
                    cur.execute(
                        """
                        INSERT INTO character_aliases (character_id, alias, locale, alias_kind)
                        VALUES (%s, %s, NULL, 'alternate-name')
                        """,
                        (character_id, alias),
                    )

                quotes = normalize_admin_quotes(payload.get('quotes'))
                cur.execute("DELETE FROM character_quotes WHERE character_id = %s", (character_id,))
                for quote in quotes:
                    cur.execute(
                        """
                        INSERT INTO character_quotes (character_id, quote_text, source_label)
                        VALUES (%s, %s, %s)
                        """,
                        (character_id, quote['quote_text'], quote['source_label']),
                    )

            conn.commit()
    except Exception as exc:
        print(f"update_character_admin_payload error: {exc}")
        return None, "Impossible d'enregistrer le personnage"

    return fetch_character_admin_payload(next_slug), None


def create_character_admin_payload(payload):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                display_name = normalize_admin_text(payload.get('display_name'))
                internal_name = normalize_admin_text(payload.get('name')) or display_name
                next_slug = normalize_admin_slug(payload.get('slug')) or normalize_admin_slug(display_name) or normalize_admin_slug(internal_name)

                if not internal_name:
                    return None, 'Le nom du personnage est obligatoire'
                if not next_slug:
                    return None, 'Le slug du personnage est obligatoire'
                if character_slug_exists(cur, next_slug):
                    return None, 'Ce slug est deja utilise'

                role_id = resolve_character_role_id(cur, payload.get('role_slug'))
                region_id = resolve_character_region_id(cur, payload.get('region_slug'))
                signature_pokemon_id = resolve_signature_pokemon_id(cur, payload.get('signature_pokemon'))
                if normalize_admin_text(payload.get('signature_pokemon')) and signature_pokemon_id is None:
                    return None, 'Pokemon signature introuvable'

                age = parse_admin_age(payload.get('age'))

                cur.execute(
                    """
                    INSERT INTO characters (
                        slug,
                        name,
                        display_name,
                        role_id,
                        region_id,
                        gender,
                        age,
                        hometown,
                        description,
                        personality,
                        appearance,
                        biography,
                        image_url,
                        official_artwork_url,
                        first_appearance,
                        signature_pokemon_id,
                        anime,
                        manga,
                        games,
                        categories,
                        sections,
                        infobox,
                        raw_scraped,
                        updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        '[]', '{}', '{}', '{}', NOW()
                    )
                    RETURNING id
                    """,
                    (
                        next_slug,
                        internal_name,
                        display_name or internal_name,
                        role_id,
                        region_id,
                        normalize_admin_text(payload.get('gender')),
                        age,
                        normalize_admin_text(payload.get('hometown')),
                        normalize_admin_text(payload.get('description')),
                        normalize_admin_text(payload.get('personality')),
                        normalize_admin_text(payload.get('appearance')),
                        normalize_admin_text(payload.get('biography')),
                        normalize_admin_text(payload.get('image_url')),
                        normalize_admin_text(payload.get('official_artwork_url')),
                        normalize_admin_text(payload.get('first_appearance')),
                        signature_pokemon_id,
                        normalize_admin_bool(payload.get('anime')),
                        normalize_admin_bool(payload.get('manga')),
                        normalize_admin_bool(payload.get('games', True)),
                    ),
                )
                inserted_row = cur.fetchone()
                character_id = inserted_row['id']

                aliases = normalize_admin_aliases(payload.get('aliases'))
                for alias in aliases:
                    cur.execute(
                        """
                        INSERT INTO character_aliases (character_id, alias, locale, alias_kind)
                        VALUES (%s, %s, NULL, 'alternate-name')
                        """,
                        (character_id, alias),
                    )

                quotes = normalize_admin_quotes(payload.get('quotes'))
                for quote in quotes:
                    cur.execute(
                        """
                        INSERT INTO character_quotes (character_id, quote_text, source_label)
                        VALUES (%s, %s, %s)
                        """,
                        (character_id, quote['quote_text'], quote['source_label']),
                    )

            conn.commit()
    except Exception as exc:
        print(f"create_character_admin_payload error: {exc}")
        return None, "Impossible de creer le personnage"

    return fetch_character_admin_payload(next_slug), None


def delete_character_admin_payload(slug):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, slug, COALESCE(display_name, name) AS display_name FROM characters WHERE slug = %s LIMIT 1",
                    (slug,),
                )
                row = cur.fetchone()
                if not row:
                    return None, 'Personnage introuvable'

                character_id = row['id']
                deleted_slug = row.get('slug') or slug

                cur.execute(
                    "DELETE FROM raw_source_documents WHERE entity_type = 'character' AND entity_slug = %s",
                    (deleted_slug,),
                )
                cur.execute("DELETE FROM characters WHERE id = %s", (character_id,))

            conn.commit()
    except Exception as exc:
        print(f"delete_character_admin_payload error: {exc}")
        return None, "Impossible de supprimer le personnage"

    return {
        'slug': deleted_slug,
        'display_name': row.get('display_name') or deleted_slug,
        'deleted': True,
    }, None


def admin_sync_timestamp():
    return datetime.utcnow().replace(microsecond=0).isoformat() + 'Z'


def summarize_admin_sync_output(text, max_lines=14):
    lines = [line.strip() for line in str(text or '').splitlines() if line.strip()]
    return lines[-max_lines:]


def serialize_admin_sync_task(task):
    if not task:
        return None

    payload = {
        'id': task.get('id'),
        'action': task.get('action'),
        'label': task.get('label'),
        'description': task.get('description'),
        'status': task.get('status') or 'idle',
        'created_at': task.get('created_at') or '',
        'started_at': task.get('started_at') or '',
        'finished_at': task.get('finished_at') or '',
        'exit_code': task.get('exit_code'),
        'summary': task.get('summary') or '',
        'output_tail': list(task.get('output_tail') or []),
        'command': list(task.get('command') or []),
    }
    return normalize_payload(payload)


def list_admin_sync_tasks(limit=8):
    with ADMIN_CONTENT_SYNC_LOCK:
        tasks = [serialize_admin_sync_task(task) for task in ADMIN_CONTENT_SYNC_TASKS.values()]
    tasks = [task for task in tasks if task]
    tasks.sort(key=lambda item: item.get('created_at') or '', reverse=True)
    return tasks[:limit]


def trim_admin_sync_tasks():
    with ADMIN_CONTENT_SYNC_LOCK:
        if len(ADMIN_CONTENT_SYNC_TASKS) <= ADMIN_CONTENT_SYNC_MAX_TASKS:
            return

        sorted_items = sorted(
            ADMIN_CONTENT_SYNC_TASKS.items(),
            key=lambda item: item[1].get('created_at') or '',
        )
        removable = max(0, len(sorted_items) - ADMIN_CONTENT_SYNC_MAX_TASKS)
        for task_id, task in sorted_items:
            if removable <= 0:
                break
            if task.get('status') == 'running':
                continue
            ADMIN_CONTENT_SYNC_TASKS.pop(task_id, None)
            removable -= 1


def run_admin_sync_task(task_id):
    with ADMIN_CONTENT_SYNC_LOCK:
        task = ADMIN_CONTENT_SYNC_TASKS.get(task_id)
        if not task:
            return
        command = list(task.get('command') or [])

    if not command:
        with ADMIN_CONTENT_SYNC_LOCK:
            task = ADMIN_CONTENT_SYNC_TASKS.get(task_id)
            if task:
                task['status'] = 'error'
                task['finished_at'] = admin_sync_timestamp()
                task['summary'] = 'Commande de sync introuvable.'
                task['output_tail'] = ['Commande de sync introuvable.']
        return

    try:
        creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        completed = subprocess.run(
            command,
            cwd=APP_DIR,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=os.environ.copy(),
            creationflags=creationflags,
            check=False,
        )
        output_text = '\n'.join(
            part for part in (completed.stdout, completed.stderr) if str(part or '').strip()
        )
        output_tail = summarize_admin_sync_output(output_text)
        status = 'success' if completed.returncode == 0 else 'error'
        summary = output_tail[-1] if output_tail else (
            'Synchronisation terminee avec succes.' if status == 'success' else 'Synchronisation terminee avec erreur.'
        )

        with ADMIN_CONTENT_SYNC_LOCK:
            task = ADMIN_CONTENT_SYNC_TASKS.get(task_id)
            if task:
                task['status'] = status
                task['exit_code'] = completed.returncode
                task['finished_at'] = admin_sync_timestamp()
                task['summary'] = summary
                task['output_tail'] = output_tail
    except Exception as exc:
        with ADMIN_CONTENT_SYNC_LOCK:
            task = ADMIN_CONTENT_SYNC_TASKS.get(task_id)
            if task:
                task['status'] = 'error'
                task['exit_code'] = -1
                task['finished_at'] = admin_sync_timestamp()
                task['summary'] = f'Erreur de lancement: {exc}'
                task['output_tail'] = [f'Erreur de lancement: {exc}']
    finally:
        trim_admin_sync_tasks()


def start_admin_sync_task(action):
    action_key = str(action or '').strip().lower()
    config = ADMIN_SYNC_ACTIONS.get(action_key)
    if not config:
        return None, 'Action de synchronisation inconnue'

    with ADMIN_CONTENT_SYNC_LOCK:
        for task in ADMIN_CONTENT_SYNC_TASKS.values():
            if task.get('action') == action_key and task.get('status') == 'running':
                return None, 'Une synchronisation de ce type est deja en cours'

        task_id = f"{action_key}-{int(time() * 1000)}"
        command = [sys.executable, os.path.join(APP_DIR, 'scripts', config['script']), *list(config.get('args') or [])]
        task = {
            'id': task_id,
            'action': action_key,
            'label': config.get('label') or action_key,
            'description': config.get('description') or '',
            'status': 'running',
            'created_at': admin_sync_timestamp(),
            'started_at': admin_sync_timestamp(),
            'finished_at': '',
            'exit_code': None,
            'summary': 'Synchronisation en cours...',
            'output_tail': [],
            'command': command,
        }
        ADMIN_CONTENT_SYNC_TASKS[task_id] = task

    worker = threading.Thread(target=run_admin_sync_task, args=(task_id,), daemon=True)
    worker.start()
    trim_admin_sync_tasks()
    return serialize_admin_sync_task(task), None


def build_admin_content_dashboard_payload(limit=8):
    diagnostics = get_database_diagnostics()
    character_rows = []
    anime_rows = []
    region_stats = {}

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
                        c.personality,
                        c.appearance,
                        c.biography,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.signature_pokemon_id,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        COALESCE(rg.sort_order, 999) AS region_order,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        source.page_title AS source_page_title,
                        source.page_url AS source_page_url
                    FROM characters c
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN regions rg ON rg.id = c.region_id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS team_count
                        FROM character_teams
                        GROUP BY character_id
                    ) team_counts ON team_counts.character_id = c.id
                    LEFT JOIN character_sources source
                      ON source.id = (
                        SELECT cs.id
                        FROM character_sources cs
                        WHERE cs.character_id = c.id
                        ORDER BY (cs.updated_at IS NULL), cs.updated_at DESC, cs.id DESC
                        LIMIT 1
                    )
                    ORDER BY COALESCE(c.display_name, c.name){FR_COLLATION}, c.slug{FR_COLLATION}
                    """
                )
                character_rows = [dict(row) for row in cur.fetchall()]

                cur.execute(
                    f"""
                    SELECT
                        mal_id,
                        COALESCE(display_title, title) AS display_title,
                        media_type,
                        year,
                        image_url,
                        image_local_path
                    FROM pokemon_anime_series
                    ORDER BY COALESCE(year_sort, 9999), COALESCE(display_title, title){FR_COLLATION}, mal_id
                    """
                )
                anime_rows = [dict(row) for row in cur.fetchall()]

                cur.execute(
                    """
                    SELECT
                        rg.slug,
                        COUNT(c.id) AS character_count,
                        SUM(CASE WHEN c.signature_pokemon_id IS NOT NULL THEN 1 ELSE 0 END) AS signature_count
                    FROM regions rg
                    LEFT JOIN characters c ON c.region_id = rg.id
                    GROUP BY rg.slug
                    """
                )
                region_stats = {
                    str(row.get('slug') or '').strip().lower(): {
                        'character_count': int(row.get('character_count') or 0),
                        'signature_count': int(row.get('signature_count') or 0),
                    }
                    for row in cur.fetchall()
                    if row.get('slug')
                }
    except Exception as exc:
        print(f"build_admin_content_dashboard_payload error: {exc}")

    character_image_rows = []
    translation_rows = []
    incomplete_character_rows = []
    team_required_roles = {'champion', 'league-champion', 'elite-four', 'gym-leader', 'rival', 'kahuna', 'trial-captain', 'frontier-brain'}

    for row in character_rows:
        display_name = row.get('display_name') or row.get('name') or row.get('slug') or 'Personnage'
        role_label = localize_character_role(row.get('role_name'), row.get('role_slug'))
        region_label = row.get('region_name') or ''

        missing_image_parts = []
        has_any_remote_image = bool(row.get('official_artwork_url') or row.get('image_url'))
        if not row.get('official_artwork_local_path'):
            missing_image_parts.append('artwork local' if has_any_remote_image else 'artwork')
        if not row.get('image_local_path'):
            missing_image_parts.append('portrait local' if has_any_remote_image else 'portrait')
        if missing_image_parts:
            character_image_rows.append({
                'slug': row.get('slug'),
                'display_name': display_name,
                'role': role_label,
                'region': region_label,
                'missing_parts': missing_image_parts,
                'missing_count': len(missing_image_parts),
            })

        translation_fields = []
        for field_key, label in (
            ('description', 'Description'),
            ('personality', 'Personnalite'),
            ('appearance', 'Apparence'),
            ('biography', 'Biographie'),
        ):
            if character_text_needs_fallback(row.get(field_key) or ''):
                translation_fields.append(label)
        if translation_fields:
            translation_rows.append({
                'slug': row.get('slug'),
                'display_name': display_name,
                'role': role_label,
                'region': region_label,
                'fields': translation_fields,
                'issue_count': len(translation_fields),
            })

        issues = []
        if not row.get('role_slug'):
            issues.append('role')
        if not row.get('region_slug'):
            issues.append('region')
        if not normalize_admin_text(row.get('description')):
            issues.append('description')
        if not row.get('signature_pokemon_id'):
            issues.append('signature')
        if str(row.get('role_slug') or '').strip().lower() in team_required_roles and not int(row.get('team_count') or 0):
            issues.append('equipe')
        if not row.get('source_page_url'):
            issues.append('source')
        if not any((row.get('official_artwork_local_path'), row.get('image_local_path'), row.get('official_artwork_url'), row.get('image_url'))):
            issues.append('image')
        if issues:
            incomplete_character_rows.append({
                'slug': row.get('slug'),
                'display_name': display_name,
                'role': role_label,
                'region': region_label,
                'issues': issues,
                'issue_count': len(issues),
                'team_count': int(row.get('team_count') or 0),
            })

    character_image_rows.sort(key=lambda item: (-item['missing_count'], item['display_name']))
    translation_rows.sort(key=lambda item: (-item['issue_count'], item['display_name']))
    incomplete_character_rows.sort(key=lambda item: (-item['issue_count'], item['display_name']))

    anime_image_rows = []
    for row in anime_rows:
        if row.get('image_local_path'):
            continue
        anime_image_rows.append({
            'mal_id': row.get('mal_id'),
            'display_title': row.get('display_title') or f"Serie {row.get('mal_id')}",
            'media_type': row.get('media_type') or '',
            'year': row.get('year'),
            'has_remote_image': bool(row.get('image_url')),
        })
    anime_image_rows.sort(key=lambda item: (item.get('year') or 9999, item['display_title']))

    region_issue_rows = []
    for region in REGION_SHOWCASE:
        slug = region.get('slug')
        detail = REGION_DETAIL_CONTENT.get(slug, {})
        stats = region_stats.get(slug, {})
        issues = []
        hero_image = get_region_hero_image(slug)
        if not hero_image:
            issues.append('hero')
        if not detail.get('headline'):
            issues.append('headline')
        if not detail.get('summary'):
            issues.append('resume')
        if not detail.get('featured_pokemon'):
            issues.append('pokemon')
        if not detail.get('mechanics'):
            issues.append('evenements')
        if int(stats.get('character_count') or 0) < 4:
            issues.append('figures')
        if issues:
            region_issue_rows.append({
                'slug': slug,
                'name': region.get('name'),
                'generation': region.get('generation'),
                'hero_image': hero_image,
                'detail_link': f"/regions/{slug}",
                'issues': issues,
                'issue_count': len(issues),
                'character_count': int(stats.get('character_count') or 0),
                'signature_count': int(stats.get('signature_count') or 0),
            })
    region_issue_rows.sort(key=lambda item: (-item['issue_count'], item['generation'], item['name']))

    sync_tasks = list_admin_sync_tasks()
    running_actions = {
        str(task.get('action') or '').strip().lower()
        for task in sync_tasks
        if task.get('status') == 'running'
    }

    sync_actions = []
    for action_key, config in ADMIN_SYNC_ACTIONS.items():
        sync_actions.append({
            'key': action_key,
            'label': config.get('label') or action_key,
            'description': config.get('description') or '',
            'is_running': action_key in running_actions,
        })

    return normalize_payload({
        'generated_at': admin_sync_timestamp(),
        'database': diagnostics,
        'metrics': {
            'characters_total': len(character_rows),
            'character_images_missing': len(character_image_rows),
            'translations_remaining': len(translation_rows),
            'characters_incomplete': len(incomplete_character_rows),
            'regions_incomplete': len(region_issue_rows),
            'anime_posters_missing': len(anime_image_rows),
            'running_syncs': len(running_actions),
        },
        'images': {
            'characters_total': len(character_image_rows),
            'characters': character_image_rows[:limit],
            'anime_total': len(anime_image_rows),
            'anime': anime_image_rows[:limit],
        },
        'translations': {
            'total': len(translation_rows),
            'characters': translation_rows[:limit],
        },
        'completeness': {
            'characters_total': len(incomplete_character_rows),
            'characters': incomplete_character_rows[:limit],
            'regions_total': len(region_issue_rows),
            'regions': region_issue_rows[:limit],
        },
        'syncs': {
            'actions': sync_actions,
            'tasks': sync_tasks,
        },
    })
