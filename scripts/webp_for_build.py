"""Convertit en WebP les images PNG/JPG du serveur empaqueté (build de bureau uniquement).

Usage : python scripts/webp_for_build.py dist/dkmon-server/_internal/static

- Ne travaille QUE dans un dossier « dist » : les images d'origine de static/ ne sont jamais touchées.
- Remplace chaque image par sa version .webp si elle est plus légère ; le serveur sert la
  version .webp quand le .png/.jpg demandé n'existe plus (dkmon/core.py, with_webp_fallback).
- Petites images (sprites pixel art) : WebP sans perte. Grandes images : WebP qualité 82.
- Cache des conversions dans %LOCALAPPDATA%/dkmon-build/webp-cache pour les builds suivants.
"""

import hashlib
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

EXTENSIONS = (".png", ".jpg", ".jpeg")
LOSSY_QUALITY = 82
LOSSLESS_MAX_SIDE = 160  # sprites : sans perte, sinon le pixel art bave
SETTINGS_VERSION = "v1"
CACHE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "dkmon-build", "webp-cache")


def cache_key(path, rel):
    st = os.stat(path)
    raw = f"{SETTINGS_VERSION}|{rel}|{st.st_size}|{st.st_mtime_ns}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def convert(job):
    path, rel = job
    original_size = os.path.getsize(path)
    key = cache_key(path, rel)
    cached = os.path.join(CACHE_DIR, key[:2], key + ".webp")
    skip_marker = cached + ".skip"
    target = os.path.splitext(path)[0] + ".webp"

    if os.path.exists(skip_marker):
        return rel, original_size, original_size, "gardé"
    if not os.path.exists(cached):
        try:
            with Image.open(path) as img:
                img.load()
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGBA" if ("transparency" in img.info or img.mode in ("LA", "P")) else "RGB")
                os.makedirs(os.path.dirname(cached), exist_ok=True)
                tmp = cached + ".tmp"
                if max(img.size) <= LOSSLESS_MAX_SIDE:
                    img.save(tmp, "WEBP", lossless=True, method=6)
                else:
                    img.save(tmp, "WEBP", quality=LOSSY_QUALITY, method=5)
                os.replace(tmp, cached)
        except Exception as exc:  # image illisible : on garde l'original
            return rel, original_size, original_size, f"erreur {exc}"

    webp_size = os.path.getsize(cached)
    if webp_size >= original_size:
        open(skip_marker, "w").close()
        return rel, original_size, original_size, "gardé"
    if os.path.exists(target):  # un .webp du même nom existe déjà : ne rien écraser
        return rel, original_size, original_size, "gardé (webp existant)"
    shutil.copyfile(cached, target)
    os.remove(path)
    return rel, original_size, webp_size, "converti"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[1])
    parts = [p.lower() for p in root.replace("\\", "/").split("/")]
    if "dist" not in parts:
        sys.exit(f"Refus : {root} n'est pas dans un dossier « dist ». Ce script ne touche jamais les images d'origine.")
    if not os.path.isdir(root):
        sys.exit(f"Dossier introuvable : {root}")

    jobs = []
    for folder, _dirs, files in os.walk(root):
        for name in files:
            if os.path.splitext(name)[1].lower() in EXTENSIONS:
                path = os.path.join(folder, name)
                jobs.append((path, os.path.relpath(path, root).replace("\\", "/")))
    print(f"{len(jobs)} images à traiter dans {root}")

    before = after = converted = 0
    errors = []
    with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as pool:
        for i, (rel, size_before, size_after, status) in enumerate(pool.map(convert, jobs, chunksize=16), 1):
            before += size_before
            after += size_after
            if status == "converti":
                converted += 1
            elif status.startswith("erreur"):
                errors.append(f"{rel} : {status}")
            if i % 500 == 0:
                print(f"  {i}/{len(jobs)}…", flush=True)

    mb = lambda n: n / 1024 / 1024
    print(f"{converted} images converties : {mb(before):.0f} Mo -> {mb(after):.0f} Mo (-{mb(before - after):.0f} Mo)")
    for line in errors[:20]:
        print("  " + line)


if __name__ == "__main__":
    main()
