"""Socle : application Flask, configuration, mode hors-ligne, caches et petits utilitaires."""
import os
import random
import re
import requests
import sys
import threading
import unicodedata
from datetime import date
from time import time
from flask import Flask, abort, request
from flask_cors import CORS
from config import bootstrap_env
from database import (
    init_db,
)

bootstrap_env()

try:
    from flask_caching import Cache
except ImportError:
    from fallback_cache import Cache

# Racine des ressources de l'application (dossier PyInstaller en mode gelé).
if getattr(sys, "frozen", False):
    APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER_DATA_DIR = os.environ.get("DKMON_USER_DATA") or APP_DIR
HERO_IMAGE_DIR = os.path.join(APP_DIR, "static", "images", "Hero")
HERO_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
HERO_HOME_IMAGE_DIR = os.path.join(APP_DIR, "static", "images", "Hero-home")
REGION_HERO_DIR = os.path.join(APP_DIR, "static", "images", "regions", "Hero")
REGION_HERO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
ANIME_POSTER_DIR = os.path.join(USER_DATA_DIR, "posters")
PACKAGED_ANIME_POSTER_DIR = os.path.join(APP_DIR, "static", "images", "anime", "posters")
ANIME_POSTER_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
GUESS_INTRO_DIR = os.path.join(APP_DIR, "static", "images", "Quel est ce Pokemon")
GUESS_INTRO_WEB_DIR = "/static/images/Quel%20est%20ce%20Pokemon"

app = Flask(
    __name__,
    template_folder=os.path.join(APP_DIR, "templates"),
    static_folder=os.path.join(APP_DIR, "static"),
    static_url_path="/static",
)
CORS(app)

# Build de bureau : les images PNG/JPG sont converties en WebP (scripts/webp_for_build.py).
# Les chemins en base, dans le JS et les templates gardent leur extension d'origine :
# si le fichier demandé manque, on sert sa version .webp.
WEBP_FALLBACK_EXTENSIONS = (".png", ".jpg", ".jpeg")


def with_webp_fallback(disk_path):
    """Chemin disque existant : le fichier lui-même, sinon sa version .webp, sinon le chemin d'origine."""
    if not disk_path or os.path.isfile(disk_path):
        return disk_path
    stem, ext = os.path.splitext(disk_path)
    if ext.lower() in WEBP_FALLBACK_EXTENSIONS and os.path.isfile(stem + ".webp"):
        return stem + ".webp"
    return disk_path


_send_static_file = app.send_static_file


def _send_static_file_with_webp(filename):
    if app.static_folder and not os.path.isfile(os.path.join(app.static_folder, filename)):
        stem, ext = os.path.splitext(filename)
        if ext.lower() in WEBP_FALLBACK_EXTENSIONS and os.path.isfile(os.path.join(app.static_folder, stem + ".webp")):
            filename = stem + ".webp"
    return _send_static_file(filename)


app.send_static_file = _send_static_file_with_webp


@app.before_request
def block_desktop_admin_routes():
    desktop_mode = os.environ.get("DKMON_DESKTOP", "").strip().lower()
    if desktop_mode in {"1", "true", "yes", "on"} and (
        request.path == "/admin"
        or request.path.startswith("/admin/")
        or request.path == "/api/admin"
        or request.path.startswith("/api/admin/")
    ):
        abort(404)


# Signalé dès que la page d'accueil a été servie une fois : les préchauffages lourds
# (fiches région, learnsets, recherche) attendent ce signal pour ne pas ralentir le premier affichage.
first_home_served = threading.Event()


@app.after_request
def mark_first_home_served(response):
    if not first_home_served.is_set() and request.path == "/":
        first_home_served.set()
    return response


app.config['CACHE_TYPE'] = 'SimpleCache'
app.config['CACHE_DEFAULT_TIMEOUT'] = 3600
cache = Cache(app)

POKEAPI = os.environ.get("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2").rstrip("/")
TOTAL_POKEMON = int(os.environ.get("TOTAL_POKEMON", "1025"))

# Mode hors-ligne (par défaut) : le site ne lit QUE la base locale et les fichiers statiques.
# Pour re-synchroniser depuis internet : DKMON_OFFLINE=0 python scripts/sync_offline_data.py
OFFLINE_MODE = os.environ.get("DKMON_OFFLINE", "1").strip().lower() not in ("0", "false", "no", "off")


class OfflineModeError(requests.RequestException):
    """Levée quand un appel réseau est tenté alors que le site est en mode hors-ligne."""


def http_get(url, **kwargs):
    if OFFLINE_MODE:
        raise OfflineModeError(f"hors-ligne : {url}")
    return requests.get(url, **kwargs)


def fold_search_text(value):
    return (
        unicodedata.normalize("NFKD", str(value or ""))
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )

FORM_CACHE = {}
ITEM_CACHE = {}
ABILITY_CACHE = {}
MOVE_CACHE = {}
POKEMON_DETAIL_CACHE = {}
POKEMON_DETAIL_CACHE_LOCK = threading.Lock()
POKEMON_DETAIL_CACHE_LIMIT = 400

try:
    init_db()
except Exception as e:
    print(f"DB init warning: {e}")

def get_localized_value(entries, key='name', languages=('fr', 'en'), fallback=''):
    for lang in languages:
        for entry in entries or []:
            if entry.get('language', {}).get('name') == lang:
                value = entry.get(key)
                if value:
                    return value
    return fallback

def get_localized_text(entries, keys=('short_effect', 'effect', 'text', 'flavor_text'), languages=('fr', 'en')):
    for lang in languages:
        for entry in entries or []:
            if entry.get('language', {}).get('name') != lang:
                continue
            for key in keys:
                value = str(entry.get(key, '') or '').replace('\n', ' ').replace('\f', ' ').strip()
                if value:
                    return value
    return ''

def humanize_resource_name(name):
    tokens = []
    for token in str(name or '').replace('_', '-').split('-'):
        if not token:
            continue
        if len(token) == 1 and token.isalpha():
            tokens.append(token.upper())
        else:
            tokens.append(token.capitalize())
    return ' '.join(tokens)

def localize_simple_slug(value, translations=None, fallback=''):
    slug = str(value or '').lower().strip()
    if not slug:
        return fallback
    if translations and slug in translations:
        return translations[slug]
    return humanize_resource_name(slug)


MOJIBAKE_REPLACEMENTS = {
    "PokÃ©mon": "Pokemon",
    "pokÃ©mon": "pokemon",
    "LÃ©gendaire": "Legendaire",
    "lÃ©gendaires": "legendaires",
    "LÃ©gendaires": "Legendaires",
    "Mythique": "Mythique",
    "Ã‰quipe": "Equipe",
    "TrÃ¨s": "Tres",
    "donnÃ©es": "donnees",
    "accidentÃ©": "accidente",
    "â€”": "-",
    "ðŸ‘‘": "",
}


def normalize_payload(value):
    if isinstance(value, dict):
        return {key: normalize_payload(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_payload(item) for item in value]
    if isinstance(value, str):
        cleaned = value
        for source, target in MOJIBAKE_REPLACEMENTS.items():
            cleaned = cleaned.replace(source, target)
        return cleaned
    return value


def truncate_copy(text, max_length=180):
    value = " ".join(str(text or "").split())
    if not value:
        return ""
    if len(value) <= max_length:
        return value
    return value[: max_length - 1].rstrip() + "…"


def hex_to_rgba(hex_color, alpha):
    value = str(hex_color or '').strip().lstrip('#')
    if len(value) != 6:
        return f"rgba(232, 84, 28, {alpha})"
    try:
        red = int(value[0:2], 16)
        green = int(value[2:4], 16)
        blue = int(value[4:6], 16)
    except ValueError:
        return f"rgba(232, 84, 28, {alpha})"
    return f"rgba({red}, {green}, {blue}, {alpha})"


def choose_seeded_value(items, seed_key):
    values = [item for item in list(items or []) if item]
    if not values:
        return None
    seeded_random = random.Random(f"{seed_key}:{date.today().isoformat()}")
    return values[seeded_random.randrange(len(values))]


def normalize_lookup_text(value):
    normalized = unicodedata.normalize('NFKD', str(value or ''))
    ascii_only = normalized.encode('ascii', 'ignore').decode('ascii')
    ascii_only = ascii_only.replace('&', ' and ')
    ascii_only = re.sub(r'[^a-zA-Z0-9]+', ' ', ascii_only.lower())
    return " ".join(ascii_only.split())


def static_web_path_to_disk_path(web_path):
    candidate = str(web_path or '').strip()
    if candidate.startswith('/user-posters/'):
        relative = candidate[len('/user-posters/'):].replace('/', os.sep)
        poster_root = os.path.abspath(ANIME_POSTER_DIR)
        disk_path = os.path.abspath(os.path.join(poster_root, relative))
        try:
            if os.path.commonpath((poster_root, disk_path)) != poster_root:
                return ''
        except ValueError:
            return ''
        return disk_path
    if not candidate.startswith('/static/'):
        return ''
    relative = candidate[len('/static/'):].replace('/', os.sep)
    return with_webp_fallback(os.path.join(APP_DIR, 'static', relative))


def static_asset_exists(web_path):
    disk_path = static_web_path_to_disk_path(web_path)
    return bool(disk_path and os.path.isfile(disk_path))


def cache_fetch(key):
    getter = getattr(cache, 'get', None)
    if callable(getter):
        return getter(key)

    store = getattr(cache, '_store', None)
    if not isinstance(store, dict):
        return None

    entry = store.get(key)
    if not entry:
        return None

    expires_at = entry.get('expires_at')
    if expires_at and expires_at <= time():
        store.pop(key, None)
        return None
    return entry.get('value')


def cache_store(key, value, timeout=60 * 60):
    setter = getattr(cache, 'set', None)
    if callable(setter):
        setter(key, value, timeout=timeout)
        return value

    store = getattr(cache, '_store', None)
    if isinstance(store, dict):
        store[key] = {
            'value': value,
            'expires_at': time() + timeout,
        }
    return value
ROMAN_NUMERALS = {1: 'I', 2: 'II', 3: 'III', 4: 'IV', 5: 'V', 6: 'VI', 7: 'VII', 8: 'VIII', 9: 'IX'}
