import os
import sys
from pathlib import Path
from urllib.parse import quote

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(
        getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    ).resolve()
else:
    PROJECT_ROOT = Path(__file__).resolve().parent
API_SERVER_DIR = PROJECT_ROOT  # ancien nom conservé pour les scripts
STATIC_DIR = API_SERVER_DIR / "static"
POKEMON_IMAGE_ROOT = STATIC_DIR / "images" / "pokemon"
ITEM_IMAGE_ROOT = STATIC_DIR / "images" / "items"

DEFAULT_PGHOST = "localhost"
DEFAULT_PGPORT = "5432"
DEFAULT_PGUSER = "postgres"
DEFAULT_PGDATABASE = "DKmon_Pokedex"
DEFAULT_PORT = "8080"
DEFAULT_POKEAPI_BASE_URL = "https://pokeapi.co/api/v2"
DEFAULT_TOTAL_POKEMON = 1025

REGION_BY_GENERATION = {
    "generation-i": {"slug": "kanto", "name": "Kanto", "order": 1},
    "generation-ii": {"slug": "johto", "name": "Johto", "order": 2},
    "generation-iii": {"slug": "hoenn", "name": "Hoenn", "order": 3},
    "generation-iv": {"slug": "sinnoh", "name": "Sinnoh", "order": 4},
    "generation-v": {"slug": "unova", "name": "Unova", "order": 5},
    "generation-vi": {"slug": "kalos", "name": "Kalos", "order": 6},
    "generation-vii": {"slug": "alola", "name": "Alola", "order": 7},
    "generation-viii": {"slug": "galar", "name": "Galar", "order": 8},
    "generation-ix": {"slug": "paldea", "name": "Paldea", "order": 9},
}

_BOOTSTRAPPED = False


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def build_database_url() -> str | None:
    password = os.environ.get("PGPASSWORD")
    if not password:
        return None

    user = quote(os.environ.get("PGUSER", DEFAULT_PGUSER), safe="")
    password = quote(password, safe="")
    host = os.environ.get("PGHOST", DEFAULT_PGHOST)
    port = os.environ.get("PGPORT", DEFAULT_PGPORT)
    database = os.environ.get("PGDATABASE", DEFAULT_PGDATABASE)
    return f"postgresql://{user}:{password}@{host}:{port}/{database}"


def bootstrap_env() -> None:
    global _BOOTSTRAPPED

    if _BOOTSTRAPPED:
        return

    candidates = [
        PROJECT_ROOT / ".env.local",
        API_SERVER_DIR / ".env.local",
        PROJECT_ROOT / ".env",
        API_SERVER_DIR / ".env",
    ]
    for candidate in candidates:
        _load_env_file(candidate)

    os.environ.setdefault("PGHOST", DEFAULT_PGHOST)
    os.environ.setdefault("PGPORT", DEFAULT_PGPORT)
    os.environ.setdefault("PGUSER", DEFAULT_PGUSER)
    os.environ.setdefault("PGDATABASE", DEFAULT_PGDATABASE)
    os.environ.setdefault("PORT", DEFAULT_PORT)
    os.environ.setdefault("POKEAPI_BASE_URL", DEFAULT_POKEAPI_BASE_URL)

    if not os.environ.get("DATABASE_URL"):
        database_url = build_database_url()
        if database_url:
            os.environ["DATABASE_URL"] = database_url

    _BOOTSTRAPPED = True


def get_region_metadata(generation_name: str | None) -> dict:
    metadata = REGION_BY_GENERATION.get(generation_name or "")
    if metadata:
        return {
            "slug": metadata["slug"],
            "name": metadata["name"],
            "order": metadata["order"],
            "generation_name": generation_name,
        }

    return {
        "slug": "unknown",
        "name": "Unknown",
        "order": 999,
        "generation_name": generation_name or "",
    }


def slugify_name(value: str) -> str:
    allowed = []
    for char in value.lower():
        if char.isalnum():
            allowed.append(char)
        elif char in {" ", "-", "_"}:
            allowed.append("-")
    slug = "".join(allowed).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "unknown"
