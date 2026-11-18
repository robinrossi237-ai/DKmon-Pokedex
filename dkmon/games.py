"""Jeux vidéo : catalogue (une version = un jeu), jaquettes, liens remake/suite."""
import copy
import json
import os
from urllib.parse import quote
from .core import (
    APP_DIR,
    ROMAN_NUMERALS,
)
from .pokemon import (
    get_pokemon_card_catalog,
    pokemon_art,
)
from .regions import (
    get_region_cards,
)

GAME_CONSOLE_COLORS = {
    'gb': '#6d5bb3',
    'gbc': '#d460a7',
    'gba': '#4d7fdc',
    'nds': '#2a9d8f',
    '3ds': '#e76f51',
    'switch': '#e63946',
}

GAME_CONSOLE_LABELS = {
    'gb': 'Game Boy',
    'gbc': 'Game Boy Color',
    'gba': 'Game Boy Advance',
    'nds': 'Nintendo DS',
    '3ds': 'Nintendo 3DS',
    'switch': 'Nintendo Switch',
}


GAME_CONSOLE_ORDER = ['gb', 'gbc', 'gba', 'nds', '3ds', 'switch']
GAME_CONSOLE_ERAS = {
    'gb': '1996 – 1998',
    'gbc': '1999 – 2001',
    'gba': '2002 – 2005',
    'nds': '2006 – 2012',
    '3ds': '2013 – 2017',
    'switch': '2018 – aujourd\'hui',
}
GAME_RELATION_LABELS = {
    # type: (libellé côté jeu dérivé, libellé côté jeu d'origine)
    'remake': ('Remake de', 'Remake'),
    'enhanced': ('Version améliorée de', 'Version améliorée'),
    'sequel': ('Suite de', 'Suite'),
}
_GAMES_CATALOG_CACHE = {'mtime': None, 'games': []}


GAME_COVER_EXTENSIONS = ('.webp', '.jpg', '.jpeg', '.png', '.avif')


def find_game_cover(slug):
    """Jaquette propre à un jeu : static/images/games/<slug>.(webp|jpg|jpeg|png|avif)."""
    folder = os.path.join(APP_DIR, 'static', 'images', 'games')
    for ext in GAME_COVER_EXTENSIONS:
        if os.path.isfile(os.path.join(folder, f"{slug}{ext}")):
            return f"/static/images/games/{quote(slug + ext)}"
    return ''


def load_games_catalog():
    """Catalogue des jeux : chaque version (Noir, Blanc, HeartGold…) est un jeu à part entière.

    data/games.json décrit des éditions (infos communes) et leurs versions (titre, couleur, mascotte).
    Chaque version hérite des infos de son édition et connaît ses versions sœurs.
    """
    games_path = os.path.join(APP_DIR, 'data', 'games.json')
    covers_dir = os.path.join(APP_DIR, 'static', 'images', 'games')
    try:
        stamp = (os.path.getmtime(games_path), os.path.getmtime(covers_dir) if os.path.isdir(covers_dir) else 0)
    except OSError:
        return []
    if _GAMES_CATALOG_CACHE['mtime'] == stamp:
        return copy.deepcopy(_GAMES_CATALOG_CACHE['games'])

    with open(games_path, encoding='utf-8') as fh:
        editions = json.load(fh)

    region_names = {r.get('slug'): r.get('name') for r in get_region_cards()}
    games = []
    by_edition = {}
    for edition in editions:
        key = edition.get('console_key')
        versions = edition.get('versions') or []
        members = []
        for v_index, version in enumerate(versions):
            slug = version.get('slug') or edition.get('slug')
            own_cover = find_game_cover(slug)
            game = {k: val for k, val in edition.items() if k not in ('versions', 'slug', 'title', 'title_en', 'url_cover')}
            game.update({
                'slug': slug,
                'edition_slug': edition.get('slug'),
                'version_index': v_index,
                'title': version.get('title') or edition.get('title'),
                'title_en': version.get('title_en') or edition.get('title_en'),
                'versions': [version],
                'mascot': version.get('mascot'),
                'url_cover': own_cover or edition.get('url_cover') or '',
                'has_own_cover': bool(own_cover),
                'console': GAME_CONSOLE_LABELS.get(key, key),
                'color': GAME_CONSOLE_COLORS.get(key, '#3b4cca'),
                'accent': version.get('color') or GAME_CONSOLE_COLORS.get(key, '#3b4cca'),
                'generation': f"Génération {ROMAN_NUMERALS.get(int(edition.get('gen') or 0), edition.get('gen'))}",
                'region': region_names.get(edition.get('region_slug')) or (edition.get('region_slug') or '').capitalize(),
                'detail_link': f"/jeux/{slug}",
                'related': [],
                'siblings': [],
            })
            game['accent2'] = game['accent']
            game['short_title'] = (game['title'] or '').replace('Pokémon : ', '').replace('Pokémon ', '').replace('Légendes Pokémon : ', 'Légendes : ')
            game['index'] = len(games)
            games.append(game)
            members.append(game)
        by_edition[edition.get('slug')] = members

    def brief(g):
        return {'slug': g['slug'], 'title': g['short_title'], 'link': g['detail_link'], 'accent': g['accent'],
                'cover': g['url_cover'], 'has_own_cover': g['has_own_cover'], 'mascot': g['mascot'], 'year': g.get('release_fr')}

    # Versions sœurs (même édition)
    for members in by_edition.values():
        for game in members:
            game['siblings'] = [brief(other) for other in members if other is not game]

    # Remakes / versions améliorées / suites, version par version quand c'est possible
    for edition in editions:
        relation = edition.get('relation') or {}
        labels = GAME_RELATION_LABELS.get(relation.get('type'))
        sources = by_edition.get(edition.get('slug')) or []
        targets = by_edition.get(relation.get('slug')) or []
        if not labels or not sources or not targets:
            continue
        for game in sources:
            if len(sources) == len(targets):
                linked = [targets[game['version_index']]]
            else:
                linked = targets
            for target in linked:
                game['related'].append({**brief(target), 'label': labels[0]})
                target['related'].append({**brief(game), 'label': labels[1]})

    _GAMES_CATALOG_CACHE.update({'mtime': stamp, 'games': copy.deepcopy(games)})
    return games


def game_pokemon_cards(ids):
    """Cartes Pokémon (images locales) à partir de numéros du Pokédex, dans l'ordre demandé."""
    by_id = {int(card.get('id') or 0): card for card in get_pokemon_card_catalog(include_forms=False)}
    cards = []
    for pid in ids or []:
        card = by_id.get(int(pid))
        if not card:
            continue
        card = dict(card)
        card['image'] = card.get('artwork_url') or card.get('sprite_url') or card.get('sprite') or pokemon_art(pid)
        card['link'] = f"/pokemon/{card.get('name')}"
        cards.append(card)
    return cards


def build_games_by_console(games):
    groups = []
    for key in GAME_CONSOLE_ORDER:
        items = [g for g in games if g.get('console_key') == key]
        if items:
            groups.append({
                'key': key,
                'label': GAME_CONSOLE_LABELS.get(key, key),
                'color': GAME_CONSOLE_COLORS.get(key, '#3b4cca'),
                'era': GAME_CONSOLE_ERAS.get(key, ''),
                'games': items,
            })
    return groups
