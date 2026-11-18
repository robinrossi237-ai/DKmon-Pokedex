import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import os
from pathlib import Path
from urllib.parse import urlparse

import requests

from config import bootstrap_env
from database import get_conn, init_db

bootstrap_env()

APP_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = APP_DIR / "static"
CHARACTER_IMAGE_DIR = STATIC_DIR / "images" / "characters"
ARTWORK_DIR = CHARACTER_IMAGE_DIR / "artworks"
PORTRAIT_DIR = CHARACTER_IMAGE_DIR / "portraits"

SESSION = requests.Session()
SESSION.headers.update(
    {
        "User-Agent": "DKmon Character Image Sync/1.0 (+https://dkmon.local)",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    }
)


def ensure_dirs():
    ARTWORK_DIR.mkdir(parents=True, exist_ok=True)
    PORTRAIT_DIR.mkdir(parents=True, exist_ok=True)


def infer_extension(url: str, content_type: str = "") -> str:
    path = urlparse(url or "").path
    suffix = Path(path).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return ".jpg" if suffix == ".jpeg" else suffix

    content_type = (content_type or "").lower()
    if "webp" in content_type:
        return ".webp"
    if "jpeg" in content_type or "jpg" in content_type:
        return ".jpg"
    return ".png"


def download_file(url: str, destination_stem: Path, force: bool = False) -> str | None:
    if not url:
        return None

    if not force:
        for ext in (".png", ".jpg", ".webp"):
            candidate = destination_stem.with_suffix(ext)
            if candidate.exists():
                return candidate

    response = SESSION.get(url, timeout=25)
    response.raise_for_status()
    extension = infer_extension(url, response.headers.get("Content-Type", ""))
    final_path = destination_stem.with_suffix(extension)
    final_path.write_bytes(response.content)
    return final_path


def to_web_path(path: Path) -> str:
    relative = path.relative_to(STATIC_DIR).as_posix()
    return f"/static/{relative}"


def fetch_characters(slug: str | None = None, only_missing: bool = False):
    clauses = []
    params = []

    if slug:
        clauses.append("slug = %s")
        params.append(slug)

    if only_missing:
        clauses.append("(official_artwork_local_path IS NULL OR official_artwork_local_path = '' OR image_local_path IS NULL OR image_local_path = '')")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT slug, image_url, official_artwork_url, image_local_path, official_artwork_local_path
                FROM characters
                {where_sql}
                ORDER BY slug
                """,
                params,
            )
            return [dict(row) for row in cur.fetchall()]


def update_character_paths(slug: str, image_local_path: str | None, artwork_local_path: str | None) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE characters
                SET image_local_path = %s,
                    official_artwork_local_path = %s,
                    updated_at = NOW()
                WHERE slug = %s
                """,
                (image_local_path, artwork_local_path, slug),
            )
            conn.commit()


def sync_character_images(limit: int | None = None, slug: str | None = None, only_missing: bool = False, force: bool = False):
    ensure_dirs()
    init_db()

    rows = fetch_characters(slug=slug, only_missing=only_missing)
    if limit is not None:
        rows = rows[:limit]

    stats = {
        "processed": 0,
        "updated": 0,
        "failed": 0,
        "skipped": 0,
    }

    for row in rows:
        stats["processed"] += 1
        slug_value = row["slug"]
        artwork_url = row.get("official_artwork_url") or row.get("image_url") or ""
        portrait_url = row.get("image_url") or artwork_url

        try:
            artwork_file = download_file(artwork_url, ARTWORK_DIR / slug_value, force=force) if artwork_url else None
            if portrait_url and portrait_url == artwork_url and artwork_file is not None:
                portrait_file = artwork_file
            else:
                portrait_file = download_file(portrait_url, PORTRAIT_DIR / slug_value, force=force) if portrait_url else None

            artwork_web_path = to_web_path(artwork_file) if artwork_file else row.get("official_artwork_local_path")
            portrait_web_path = to_web_path(portrait_file) if portrait_file else row.get("image_local_path")

            if not artwork_web_path and not portrait_web_path:
                stats["skipped"] += 1
                continue

            update_character_paths(slug_value, portrait_web_path, artwork_web_path)
            stats["updated"] += 1
            print(f"[ok] {slug_value} -> artwork={artwork_web_path} portrait={portrait_web_path}")
        except Exception as exc:
            stats["failed"] += 1
            print(f"[fail] {slug_value}: {exc}")

    return stats


def parse_args():
    parser = argparse.ArgumentParser(description="Download and attach local artwork images for Bulbapedia characters.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of characters to process.")
    parser.add_argument("--slug", type=str, default=None, help="Only process one character slug.")
    parser.add_argument("--only-missing", action="store_true", help="Only process characters missing at least one local image path.")
    parser.add_argument("--force", action="store_true", help="Redownload even if a local file already exists.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    result = sync_character_images(
        limit=args.limit,
        slug=args.slug,
        only_missing=args.only_missing,
        force=args.force,
    )
    print(result)
