"""Génère les images de l'app de bureau à partir de static/DKmon Logo.png.

Les images ne sont pas versionnées dans Git : ce script les recrée avant chaque build.
- desktop/build/icon.ico : icône Windows (16 à 256 px), logo sur carré navy arrondi
- desktop/assets/logo.png : logo pour la barre de titre et l'écran de chargement

Usage : python scripts/make_desktop_assets.py
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "static", "DKmon Logo.png")
NAVY = (10, 8, 56, 255)


def main():
    logo = Image.open(SOURCE).convert("RGBA")
    logo = logo.crop(logo.getbbox())

    size = 256
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(icon).rounded_rectangle([0, 0, size - 1, size - 1], radius=size // 5, fill=NAVY)
    width = int(size * 0.84)
    height = int(logo.height * width / logo.width)
    icon.alpha_composite(logo.resize((width, height), Image.LANCZOS), ((size - width) // 2, (size - height) // 2))

    build_dir = os.path.join(ROOT, "desktop", "build")
    assets_dir = os.path.join(ROOT, "desktop", "assets")
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(assets_dir, exist_ok=True)
    icon.save(os.path.join(build_dir, "icon.ico"), sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])

    # Logo réduit : 800 px de large suffisent pour la barre de titre et l'écran de chargement.
    small = logo.resize((800, int(logo.height * 800 / logo.width)), Image.LANCZOS)
    small.save(os.path.join(assets_dir, "logo.png"), optimize=True)
    print("Icône et logo générés dans desktop/build et desktop/assets")


if __name__ == "__main__":
    main()
