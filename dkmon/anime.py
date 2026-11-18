"""Séries animées : catalogue local, affiches, libellés, accès Jikan (hors-ligne par défaut)."""
import os
import requests
from datetime import datetime
from urllib.parse import quote, urlencode
from database import (
    get_pokemon_anime_series_catalog,
    get_pokemon_anime_series_detail,
    upsert_pokemon_anime_series,
)
from .core import (
    ANIME_POSTER_DIR,
    ANIME_POSTER_EXTENSIONS,
    PACKAGED_ANIME_POSTER_DIR,
    OfflineModeError,
    cache_fetch,
    cache_store,
    http_get,
    humanize_resource_name,
    normalize_lookup_text,
    normalize_payload,
    static_asset_exists,
    truncate_copy,
)
from .constants import (
    ANIME_SEASON_LABELS_FR,
    ANIME_SOURCE_LABELS_FR,
    ANIME_STATUS_LABELS_FR,
    ANIME_TYPE_LABELS_FR,
    POKEMON_ANIME_ERA_META,
    POKEMON_ANIME_SEARCH_TYPES,
    POKEMON_ANIME_SERIES_KEYWORDS,
)

JIKAN_API_BASE = os.environ.get("JIKAN_API_BASE_URL", "https://api.jikan.moe/v4").rstrip("/")
JIKAN_TIMEOUT = float(os.environ.get("JIKAN_TIMEOUT", "6"))


def infer_anime_image_extension(image_url='', content_type=''):
    cleaned_url = str(image_url or '').split('?', 1)[0].split('#', 1)[0]
    ext = os.path.splitext(cleaned_url)[1].lower()
    if ext in ANIME_POSTER_EXTENSIONS:
        return ext

    content_type = str(content_type or '').lower()
    if 'png' in content_type:
        return '.png'
    if 'webp' in content_type:
        return '.webp'
    if 'avif' in content_type:
        return '.avif'
    if 'gif' in content_type:
        return '.gif'
    return '.jpg'


def build_anime_poster_web_path(media_type, mal_id, slug, extension):
    media_slug = normalize_lookup_text(media_type or 'series').replace(' ', '-') or 'series'
    safe_slug = normalize_lookup_text(slug or f'pokemon-anime-{mal_id}').replace(' ', '-') or f'pokemon-anime-{mal_id}'
    file_name = f"{int(mal_id)}-{safe_slug}{extension}"
    web_path = f"/user-posters/{quote(media_slug)}/{quote(file_name)}"
    disk_dir = os.path.join(ANIME_POSTER_DIR, media_slug)
    disk_path = os.path.join(disk_dir, file_name)
    return web_path, disk_dir, disk_path


def find_existing_anime_poster(mal_id, slug, media_type):
    if not mal_id:
        return ''

    media_slug = normalize_lookup_text(media_type or 'series').replace(' ', '-') or 'series'
    safe_slug = normalize_lookup_text(slug or f'pokemon-anime-{mal_id}').replace(' ', '-') or f'pokemon-anime-{mal_id}'
    slug_prefix = f"{int(mal_id)}-{safe_slug}"
    generic_prefix = f"{int(mal_id)}-"
    poster_roots = (
        (ANIME_POSTER_DIR, "/user-posters"),
        (PACKAGED_ANIME_POSTER_DIR, "/static/images/anime/posters"),
    )
    for poster_root, web_root in poster_roots:
        disk_dir = os.path.join(poster_root, media_slug)
        if not os.path.isdir(disk_dir):
            continue

        candidates = []
        for entry in sorted(os.listdir(disk_dir)):
            full_path = os.path.join(disk_dir, entry)
            if not os.path.isfile(full_path):
                continue
            if os.path.splitext(entry)[1].lower() not in ANIME_POSTER_EXTENSIONS:
                continue
            if entry.startswith(slug_prefix):
                candidates.append(entry)
        if not candidates:
            for entry in sorted(os.listdir(disk_dir)):
                full_path = os.path.join(disk_dir, entry)
                if not os.path.isfile(full_path):
                    continue
                if os.path.splitext(entry)[1].lower() not in ANIME_POSTER_EXTENSIONS:
                    continue
                if entry.startswith(generic_prefix):
                    candidates.append(entry)
        if candidates:
            return f"{web_root}/{quote(media_slug)}/{quote(candidates[0])}"

    return ''


def download_anime_poster(image_url, mal_id, slug, media_type):
    remote_url = str(image_url or '').strip()
    if not remote_url or not mal_id:
        return ''

    try:
        response = http_get(
            remote_url,
            timeout=max(JIKAN_TIMEOUT + 4, 12),
            headers={
                'Accept': 'image/*,*/*;q=0.8',
                'User-Agent': 'DKmon/1.0 (+Pokemon anime poster sync)',
                'Referer': 'https://myanimelist.net/',
            },
        )
        if response.status_code != 200:
            print(f"download_anime_poster warning {response.status_code} for {remote_url}")
            return ''
    except requests.RequestException as exc:
        if not isinstance(exc, OfflineModeError):
            print(f"download_anime_poster error for {remote_url}: {exc}")
        return ''

    extension = infer_anime_image_extension(remote_url, response.headers.get('Content-Type'))
    web_path, disk_dir, disk_path = build_anime_poster_web_path(media_type, mal_id, slug, extension)
    if os.path.isfile(disk_path):
        return web_path

    try:
        os.makedirs(disk_dir, exist_ok=True)
        with open(disk_path, 'wb') as handle:
            handle.write(response.content)
    except OSError as exc:
        print(f"download_anime_poster write error for {disk_path}: {exc}")
        return ''

    return web_path


def resolve_pokemon_anime_images(payload, download_image=False):
    data = dict(payload or {})
    remote_image = (
        data.get('image_remote_url')
        or data.get('image_url')
        or data.get('image')
        or data.get('image_small')
        or ''
    )
    local_image = str(data.get('image_local_path') or '').strip()
    if not local_image:
        local_image = find_existing_anime_poster(
            data.get('mal_id'),
            data.get('slug') or data.get('display_title') or data.get('title'),
            data.get('type') or data.get('media_type') or 'series',
        )
        if local_image:
            data['image_local_path'] = local_image

    if local_image and not static_asset_exists(local_image):
        local_image = ''
        data['image_local_path'] = ''

    if not local_image and download_image and remote_image and data.get('mal_id'):
        local_image = download_anime_poster(
            remote_image,
            data.get('mal_id'),
            data.get('slug') or data.get('display_title') or data.get('title'),
            data.get('type') or data.get('media_type') or 'series',
        )
        if local_image:
            data['image_local_path'] = local_image

    preferred_image = local_image or remote_image
    if remote_image:
        data['image_remote_url'] = remote_image
        data['image_url'] = remote_image
    if preferred_image:
        data['image'] = preferred_image
        data['image_small'] = preferred_image

    return normalize_payload(data)


def format_iso_date_label(value):
    raw = str(value or '').strip()
    if not raw:
        return ''
    cleaned = raw.replace('Z', '+00:00')
    try:
        parsed = datetime.fromisoformat(cleaned)
        return parsed.strftime('%d/%m/%Y')
    except ValueError:
        pass
    try:
        parsed = datetime.strptime(raw[:10], '%Y-%m-%d')
        return parsed.strftime('%d/%m/%Y')
    except ValueError:
        return raw[:10]


def get_anime_year(entry):
    try:
        if entry.get('year'):
            return int(entry.get('year'))
    except (TypeError, ValueError, AttributeError):
        pass
    start_date = ((entry or {}).get('aired') or {}).get('from') or ''
    if len(str(start_date)) >= 4 and str(start_date)[:4].isdigit():
        return int(str(start_date)[:4])
    return None


def format_year_span(start_value, end_value, fallback_year=None):
    start_year = str(start_value or '')[:4] if start_value else ''
    end_year = str(end_value or '')[:4] if end_value else ''
    if start_year and end_year and start_year != end_year:
        return f"{start_year} - {end_year}"
    if start_year:
        return start_year
    if fallback_year:
        return str(fallback_year)
    return ''


def localize_anime_status(value):
    key = str(value or '').strip().lower()
    return ANIME_STATUS_LABELS_FR.get(key, str(value or '').strip() or 'Inconnu')


def localize_anime_type(value):
    key = str(value or '').strip().lower()
    return ANIME_TYPE_LABELS_FR.get(key, str(value or '').strip() or 'Anime')


def localize_anime_source(value):
    key = str(value or '').strip().lower()
    return ANIME_SOURCE_LABELS_FR.get(key, humanize_resource_name(key) if key else '')


def localize_anime_rating(value):
    label = str(value or '').strip()
    lookup = label.lower()
    if lookup.startswith('g'):
        return 'Tous publics'
    if lookup.startswith('pg-13'):
        return '13 ans et +'
    if lookup.startswith('pg'):
        return 'Jeune public'
    if lookup.startswith('r+'):
        return 'Public averti'
    if lookup.startswith('rx'):
        return 'Adulte'
    if lookup.startswith('r'):
        return '17 ans et +'
    return label


def localize_anime_season(value):
    key = str(value or '').strip().lower()
    return ANIME_SEASON_LABELS_FR.get(key, humanize_resource_name(key) if key else '')


def build_jikan_cache_key(path, params=None):
    clean_path = str(path or '').lstrip('/')
    query = urlencode(sorted((params or {}).items()), doseq=True)
    return f"jikan:{clean_path}?{query}" if query else f"jikan:{clean_path}"


def fetch_jikan(path, params=None, ttl=60 * 60 * 12):
    clean_path = '/' + str(path or '').lstrip('/')
    cache_key = build_jikan_cache_key(clean_path, params)
    cached = cache_fetch(cache_key)
    if cached is not None:
        return cached

    try:
        response = http_get(
            f"{JIKAN_API_BASE}{clean_path}",
            params=params,
            timeout=JIKAN_TIMEOUT,
            headers={
                'Accept': 'application/json',
                'User-Agent': 'DKmon/1.0 (+Pokemon anime catalog)',
            },
        )
        if response.status_code != 200:
            print(f"fetch_jikan warning {response.status_code} for {clean_path}")
            return None
        payload = response.json()
        cache_store(cache_key, payload, timeout=ttl)
        return payload
    except requests.RequestException as exc:
        if not isinstance(exc, OfflineModeError):
            print(f"fetch_jikan error for {clean_path}: {exc}")
        return None


def collect_anime_titles(entry):
    values = []
    for candidate in [
        (entry or {}).get('title'),
        (entry or {}).get('title_english'),
        (entry or {}).get('title_japanese'),
    ] + list((entry or {}).get('title_synonyms') or []):
        text = str(candidate or '').strip()
        if text and text not in values:
            values.append(text)
    return values


def is_pokemon_anime_name(value):
    lookup = normalize_lookup_text(value)
    return 'pokemon' in lookup or 'pocket monsters' in lookup


def is_pokemon_anime_entry(entry):
    return any(is_pokemon_anime_name(title) for title in collect_anime_titles(entry))


def infer_pokemon_anime_era(entry):
    title_blob = " ".join(normalize_lookup_text(title) for title in collect_anime_titles(entry))
    for era_key, keywords in POKEMON_ANIME_SERIES_KEYWORDS:
        if any(normalize_lookup_text(keyword) in title_blob for keyword in keywords):
            return era_key

    year = get_anime_year(entry)
    if year:
        if year >= 2023:
            return "Horizons"
        if year >= 2019:
            return "Journeys"
        if year >= 2016:
            return "Sun & Moon"
        if year >= 2013:
            return "XY"
        if year >= 2010:
            return "Best Wishes"
        if year >= 2006:
            return "Diamond & Pearl"
        if year >= 2002:
            return "Advanced Generation"
        return "Original Series"
    return "Original Series"


def get_pokemon_anime_theme(era_key):
    theme = POKEMON_ANIME_ERA_META.get(era_key) or {}
    return {
        'era_key': era_key,
        'era_label': theme.get('label') or era_key,
        'accent': theme.get('accent') or '#e8541c',
        'surface': theme.get('surface') or 'rgba(232, 84, 28, 0.12)',
        'border': theme.get('border') or 'rgba(232, 84, 28, 0.24)',
        'region_label': theme.get('region_label') or '',
        'region_slug': theme.get('region_slug') or '',
        'highlight': theme.get('highlight') or '',
    }


def build_pokemon_anime_slug(entry):
    mal_id = (entry or {}).get('mal_id')
    seed = (
        (entry or {}).get('title_english')
        or (entry or {}).get('display_title')
        or (entry or {}).get('title')
        or f"pokemon anime {mal_id or ''}"
    )
    slug = normalize_lookup_text(seed).replace(' ', '-').strip('-')
    return slug or f"pokemon-anime-{mal_id or 'series'}"


def score_anime_entry(entry):
    return (
        int(entry.get('episodes') or 0),
        int(entry.get('scored_by') or 0),
        -(int(entry.get('popularity') or 999999)),
        -(int(entry.get('rank') or 999999)),
    )


def build_pokemon_anime_card(entry, download_image=False):
    era_key = infer_pokemon_anime_era(entry)
    theme = get_pokemon_anime_theme(era_key)
    titles = collect_anime_titles(entry)
    synopsis = truncate_copy((entry or {}).get('synopsis') or '', 220)
    image_block = (entry or {}).get('images') or {}
    jpg = image_block.get('jpg') or {}
    webp = image_block.get('webp') or {}
    year = get_anime_year(entry)
    aired = (entry or {}).get('aired') or {}
    start_date = aired.get('from') or ''
    end_date = aired.get('to') or ''
    fallback_title = entry.get('title') or (titles[0] if titles else 'Pokemon')
    display_title = entry.get('title_english') or entry.get('title') or (titles[0] if titles else 'Pokemon')
    slug = build_pokemon_anime_slug({
        'mal_id': entry.get('mal_id'),
        'title': fallback_title,
        'title_english': display_title,
        'display_title': display_title,
    })

    return resolve_pokemon_anime_images({
        'mal_id': entry.get('mal_id'),
        'slug': slug,
        'title': fallback_title,
        'title_english': entry.get('title_english') or '',
        'title_japanese': entry.get('title_japanese') or '',
        'title_synonyms': titles[1:] if len(titles) > 1 else [],
        'display_title': display_title,
        'year': year,
        'year_span': format_year_span(start_date, end_date, year),
        'start_date': start_date,
        'end_date': end_date,
        'start_date_label': format_iso_date_label(start_date),
        'end_date_label': format_iso_date_label(end_date),
        'type': entry.get('type') or '',
        'type_label': localize_anime_type(entry.get('type')),
        'status': entry.get('status') or '',
        'status_label': localize_anime_status(entry.get('status')),
        'source': entry.get('source') or '',
        'source_label': localize_anime_source(entry.get('source')),
        'rating': entry.get('rating') or '',
        'rating_label': localize_anime_rating(entry.get('rating')),
        'score': entry.get('score'),
        'scored_by': entry.get('scored_by'),
        'rank': entry.get('rank'),
        'popularity': entry.get('popularity'),
        'episodes': entry.get('episodes'),
        'duration': entry.get('duration') or '',
        'season': entry.get('season') or '',
        'season_label': localize_anime_season(entry.get('season')),
        'genres': [genre.get('name') for genre in (entry.get('genres') or []) if genre.get('name')],
        'themes': [theme_item.get('name') for theme_item in (entry.get('themes') or []) if theme_item.get('name')],
        'studios': [studio.get('name') for studio in (entry.get('studios') or []) if studio.get('name')],
        'producers': [producer.get('name') for producer in (entry.get('producers') or []) if producer.get('name')],
        'image': webp.get('large_image_url') or jpg.get('large_image_url') or webp.get('image_url') or jpg.get('image_url') or '',
        'image_small': webp.get('image_url') or jpg.get('image_url') or '',
        'image_remote_url': webp.get('large_image_url') or jpg.get('large_image_url') or webp.get('image_url') or jpg.get('image_url') or '',
        'image_local_path': entry.get('image_local_path') or '',
        'synopsis': (entry.get('synopsis') or '').strip(),
        'synopsis_excerpt': synopsis,
        'catalog_summary': theme.get('highlight') or synopsis,
        'era_key': era_key,
        'era_label': theme.get('era_label'),
        'region_slug': theme.get('region_slug'),
        'region_label': theme.get('region_label'),
        'theme': theme,
        'detail_link': f"/series-pokemon/{entry.get('mal_id')}",
        'mal_link': entry.get('url') or '',
        'trailer_url': ((entry.get('trailer') or {}).get('url') or ''),
        'trailer_embed_url': ((entry.get('trailer') or {}).get('embed_url') or ''),
    }, download_image=download_image)


def fetch_pokemon_anime_search_entries(force_refresh=False):
    cache_key = 'pokemon_anime_search_entries_v2'
    if not force_refresh:
        cached = cache_fetch(cache_key)
        if cached is not None:
            return cached

    raw_entries = []
    seen_ids = set()
    for query in ('pokemon', 'pocket monsters'):
        for media_type in POKEMON_ANIME_SEARCH_TYPES:
            page = 1
            while page <= 8:
                payload = fetch_jikan(
                    '/anime',
                    params={
                        'q': query,
                        'type': media_type,
                        'sfw': 'true',
                        'limit': 25,
                        'page': page,
                        'order_by': 'start_date',
                        'sort': 'asc',
                    },
                )
                entries = (payload or {}).get('data') or []
                for entry in entries:
                    mal_id = entry.get('mal_id')
                    if not mal_id or mal_id in seen_ids:
                        continue
                    if not is_pokemon_anime_entry(entry):
                        continue
                    seen_ids.add(mal_id)
                    raw_entries.append(entry)

                pagination = (payload or {}).get('pagination') or {}
                if not entries or not pagination.get('has_next_page'):
                    break
                page += 1

    raw_entries = sorted(
        raw_entries,
        key=lambda item: (
            get_anime_year(item) or 9999,
            str(item.get('title_english') or item.get('title') or ''),
            int(item.get('mal_id') or 0),
        ),
    )
    cache_store(cache_key, raw_entries, timeout=(60 * 60 * 12 if raw_entries else 60 * 5))
    return raw_entries


def fetch_pokemon_anime_catalog(force_refresh=False):
    cache_key = 'pokemon_anime_catalog_v2'
    if not force_refresh:
        cached = cache_fetch(cache_key)
        if cached is not None:
            return [resolve_pokemon_anime_images(item, download_image=False) for item in cached]

        db_catalog = get_pokemon_anime_series_catalog()
        if db_catalog:
            hydrated_catalog = [resolve_pokemon_anime_images(item, download_image=False) for item in db_catalog]
            cache_store(cache_key, hydrated_catalog, timeout=60 * 60 * 12)
            return hydrated_catalog

    raw_entries = fetch_pokemon_anime_search_entries(force_refresh=force_refresh)
    cards = [build_pokemon_anime_card(entry, download_image=force_refresh) for entry in raw_entries]
    cache_store(cache_key, cards, timeout=(60 * 60 * 12 if cards else 60 * 5))
    return cards


def build_pokemon_anime_detail_payload(entry, catalog_cards=None, download_image=False):
    card = build_pokemon_anime_card(entry, download_image=download_image)
    theme = card.get('theme') or {}

    episodes_payload = fetch_jikan(f"/anime/{int(entry.get('mal_id'))}/episodes", params={'page': 1})
    episode_items = []
    for episode in ((episodes_payload or {}).get('data') or [])[:12]:
        episode_items.append({
            'number': episode.get('mal_id'),
            'title': episode.get('title') or episode.get('title_romanji') or 'Episode',
            'title_japanese': episode.get('title_japanese') or '',
            'aired_label': format_iso_date_label(episode.get('aired')),
            'score': episode.get('score'),
            'filler': bool(episode.get('filler')),
            'recap': bool(episode.get('recap')),
            'url': episode.get('url') or '',
        })

    relations = []
    for relation in entry.get('relations') or []:
        relation_name = str(relation.get('relation') or '').strip()
        for related_entry in relation.get('entry') or []:
            if str(related_entry.get('type') or '').lower() != 'anime':
                continue
            if not is_pokemon_anime_name(related_entry.get('name')):
                continue
            relations.append({
                'relation': relation_name or 'Serie liee',
                'name': related_entry.get('name') or 'Pokemon',
                'mal_id': related_entry.get('mal_id'),
                'url': related_entry.get('url') or '',
            })

    catalog_source = [
        resolve_pokemon_anime_images(series, download_image=False)
        for series in list(catalog_cards or fetch_pokemon_anime_catalog())
    ]
    other_series = [
        series for series in catalog_source
        if series.get('mal_id') != card.get('mal_id')
    ][:5]

    return normalize_payload({
        **card,
        'background': (entry.get('background') or '').strip(),
        'broadcast': ((entry.get('broadcast') or {}).get('string') or ''),
        'favorites': entry.get('favorites'),
        'members': entry.get('members'),
        'approved': bool(entry.get('approved')),
        'rating_label': localize_anime_rating(entry.get('rating')),
        'demographics': [demo.get('name') for demo in (entry.get('demographics') or []) if demo.get('name')],
        'explicit_genres': [genre.get('name') for genre in (entry.get('explicit_genres') or []) if genre.get('name')],
        'opening_themes': list(((entry.get('theme') or {}).get('openings') or []))[:6],
        'ending_themes': list(((entry.get('theme') or {}).get('endings') or []))[:6],
        'external_links': [
            {'name': item.get('name') or 'Lien', 'url': item.get('url') or ''}
            for item in (entry.get('external') or [])[:6]
            if item.get('url')
        ],
        'streaming_links': [
            {'name': item.get('name') or 'Streaming', 'url': item.get('url') or ''}
            for item in (entry.get('streaming') or [])[:6]
            if item.get('url')
        ],
        'episodes_preview': episode_items,
        'relations': relations[:8],
        'other_series': other_series,
        'source_links': {
            'jikan_api': f"{JIKAN_API_BASE}/anime/{int(entry.get('mal_id'))}/full",
            'myanimelist': card.get('mal_link') or '',
        },
        'region_link': f"/regions/{theme.get('region_slug')}" if theme.get('region_slug') else '',
    })


def sync_pokemon_anime_series_catalog():
    search_entries = fetch_pokemon_anime_search_entries(force_refresh=True)
    if not search_entries:
        return {'total_found': 0, 'written': 0, 'downloaded_images': 0}

    catalog_cards = [build_pokemon_anime_card(entry, download_image=True) for entry in search_entries]
    records = []
    for search_entry in search_entries:
        mal_id = search_entry.get('mal_id')
        if not mal_id:
            continue
        full_payload = fetch_jikan(f"/anime/{int(mal_id)}/full")
        full_entry = (full_payload or {}).get('data') or search_entry
        if not is_pokemon_anime_entry(full_entry):
            continue
        detail_payload = build_pokemon_anime_detail_payload(
            full_entry,
            catalog_cards=catalog_cards,
            download_image=True,
        )
        records.append({
            'data': detail_payload,
            'source_payload': full_entry,
        })

    written = upsert_pokemon_anime_series(records)
    cache_store('pokemon_anime_catalog_v2', [record['data'] for record in records], timeout=60 * 60 * 12)
    for record in records:
        cache_store(f"pokemon_anime_detail_v2:{int(record['data']['mal_id'])}", record['data'], timeout=60 * 60 * 12)
    downloaded_images = sum(1 for record in records if record['data'].get('image_local_path'))
    return {'total_found': len(search_entries), 'written': written, 'downloaded_images': downloaded_images}


def fetch_pokemon_anime_detail(mal_id, force_refresh=False):
    cache_key = f"pokemon_anime_detail_v2:{int(mal_id)}"
    if not force_refresh:
        cached = cache_fetch(cache_key)
        if cached is not None:
            return resolve_pokemon_anime_images(cached, download_image=False)

        db_detail = get_pokemon_anime_series_detail(mal_id)
        if db_detail:
            hydrated_detail = resolve_pokemon_anime_images(db_detail, download_image=False)
            cache_store(cache_key, hydrated_detail, timeout=60 * 60 * 12)
            return hydrated_detail

    full_payload = fetch_jikan(f"/anime/{int(mal_id)}/full")
    entry = (full_payload or {}).get('data')
    if not entry or not is_pokemon_anime_entry(entry):
        return None

    payload = build_pokemon_anime_detail_payload(entry, download_image=True)
    upsert_pokemon_anime_series([{'data': payload, 'source_payload': entry}])
    cache_store(cache_key, payload, timeout=60 * 60 * 12)
    return payload
