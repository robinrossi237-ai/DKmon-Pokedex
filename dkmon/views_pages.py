"""Routes des pages HTML."""
from flask import abort, redirect, render_template, request, send_from_directory
from .core import (
    ANIME_POSTER_DIR,
    app,
    humanize_resource_name,
)
from .constants import (
    ALL_TYPES,
    FR_TYPE_NAMES,
    POKEMON_ANIME_ERA_META,
    REGION_SHOWCASE,
    TYPE_COLORS,
    TYPE_EFFECTIVENESS,
)
from .pokemon import (
    build_pokedex_payload,
    build_type_showcase_cards,
    get_pokemon_card_catalog,
)
from .characters import (
    build_character_catalog_payload,
    get_character_filter_options,
    get_home_villains,
)
from .regions import (
    build_region_detail_payload,
    get_region_cards,
)
from .anime import (
    JIKAN_API_BASE,
    fetch_pokemon_anime_catalog,
    fetch_pokemon_anime_detail,
)
from .games import (
    build_games_by_console,
    game_pokemon_cards,
    load_games_catalog,
)
from .admin import (
    build_admin_content_dashboard_payload,
)
from .home import (
    build_homepage_features,
    get_guess_intro_images,
    get_guess_region_options,
    get_home_hero_background_images,
    get_home_hero_images,
    get_random_home_hero_background_image,
)


@app.route('/user-posters/<path:filename>')
def user_anime_poster(filename):
    return send_from_directory(ANIME_POSTER_DIR, filename)


@app.route('/')
def index():
    home_features = build_homepage_features()
    return render_template(
        'index.html',
        fr_types=FR_TYPE_NAMES,
        hero_images=get_home_hero_images(),
        hero_background_image=get_random_home_hero_background_image(),
        hero_slide_images=get_home_hero_background_images() + get_home_hero_images(),
        home_regions=get_region_cards(),
        home_villains=get_home_villains(limit=12),
        home_paldea_feature=home_features.get("paldea"),
        home_mega_feature=home_features.get("mega"),
        home_alola_feature=home_features.get("alola"),
        home_gmax_feature=home_features.get("gmax"),
        home_legendary_article=home_features.get("legendary_article"),
        home_master_article=home_features.get("master_article"),
    )

@app.route('/pokedex')
def pokedex():
    type_order = [
        'normal', 'fire', 'water', 'electric', 'grass', 'ice',
        'fighting', 'poison', 'ground', 'flying', 'psychic', 'bug',
        'rock', 'ghost', 'dragon', 'dark', 'steel', 'fairy',
    ]
    type_filters = [
        {'name': type_name, 'label': FR_TYPE_NAMES.get(type_name, humanize_resource_name(type_name))}
        for type_name in type_order
    ]
    initial_payload = build_pokedex_payload(request.args)
    return render_template(
        'pokedex.html',
        type_filters=type_filters,
        type_colors=TYPE_COLORS,
        fr_types=FR_TYPE_NAMES,
        region_filters=[
            {
                'generation': region['generation'],
                'name': region['name'],
            }
            for region in REGION_SHOWCASE
        ],
        initial_payload=initial_payload,
    )

@app.route('/personnages')
@app.route('/characters')
def characters():
    filter_options = get_character_filter_options()
    catalog_args = request.args.to_dict(flat=True)
    catalog_args['per_page'] = 1000
    catalog_args.pop('page', None)
    initial_payload = build_character_catalog_payload(catalog_args)
    return render_template(
        'characters.html',
        role_filters=filter_options.get('roles', []),
        region_filters=filter_options.get('regions', []),
        media_filters=filter_options.get('media', []),
        initial_payload=initial_payload,
    )

@app.route('/personnage/<slug>')
@app.route('/characters/<slug>')
def character_detail(slug):
    return render_template('character_detail.html', character_slug=slug)

@app.route('/admin/personnages')
def character_admin():
    filter_options = get_character_filter_options()
    initial_payload = build_character_catalog_payload(request.args)
    return render_template(
        'character_admin.html',
        role_filters=filter_options.get('roles', []),
        region_filters=filter_options.get('regions', []),
        initial_payload=initial_payload,
        initial_content_dashboard=build_admin_content_dashboard_payload(),
        initial_character_slug=request.args.get('slug', '').strip(),
    )

@app.route('/pokemon/<name>')
def pokemon_detail(name):
    return render_template('pokemon_detail.html', pokemon_name=name)

@app.route('/legendaires')
def legendaires():
    return render_template('legendaires.html', fr_types=FR_TYPE_NAMES)

@app.route('/regions')
def regions():
    return render_template('regions.html', regions=get_region_cards())


@app.route('/jeux')
def jeux():
    games = load_games_catalog()
    mascot_cards = {card['id']: card for card in game_pokemon_cards({g.get('mascot') for g in games if g.get('mascot')})}
    for game in games:
        mascot = mascot_cards.get(game.get('mascot'))
        game['mascot_image'] = mascot['image'] if mascot else ''
        for version in game['versions']:
            version['mascot_image'] = game['mascot_image']
    groups = build_games_by_console(games)
    stats = {
        'games': len(games),
        'consoles': len(groups),
        'generations': len({g.get('gen') for g in games}),
        'editions': len({g.get('edition_slug') for g in games}),
        'years': (max(int(g.get('release_fr') or 0) for g in games) - 1996) if games else 0,
    }
    return render_template('jeux.html', games=games, groups=groups, stats=stats, fr_types=FR_TYPE_NAMES)


@app.route('/jeux/comparer')
def jeux_comparer():
    """Compare deux jeux côte à côte (?a=noir&b=blanc)."""
    games = load_games_catalog()
    by_slug = {g['slug']: g for g in games}
    slug_a = request.args.get('a', '').strip().lower()
    slug_b = request.args.get('b', '').strip().lower()
    game_a = by_slug.get(slug_a)
    game_b = by_slug.get(slug_b)
    # Valeurs par défaut : la version sœur, sinon le jeu suivant
    if game_a and not game_b:
        sibling = (game_a.get('siblings') or [None])[0]
        game_b = by_slug.get(sibling['slug']) if sibling else (games[game_a['index'] + 1] if game_a['index'] + 1 < len(games) else games[0])
    if not game_a:
        game_a, game_b = by_slug.get('noir'), by_slug.get('blanc')

    generation_counts = {}
    for card in get_pokemon_card_catalog(include_forms=False):
        gen = int(card.get('generation_number') or 0)
        generation_counts[gen] = generation_counts.get(gen, 0) + 1

    def enrich(game):
        mascot = game_pokemon_cards([game.get('mascot')])
        game['mascot_card'] = mascot[0] if mascot else None
        game['starter_cards'] = game_pokemon_cards(game.get('starters') or [])
        game['generation_count'] = generation_counts.get(int(game.get('gen') or 0), 0)
        return game

    game_a, game_b = enrich(game_a), enrich(game_b)
    mech_a = {m['title'] for m in game_a.get('mechanics') or []}
    mech_b = {m['title'] for m in game_b.get('mechanics') or []}
    rows = [
        ('bi-controller', 'Console', game_a['console'], game_b['console']),
        ('bi-calendar-event', 'Sortie en France', game_a.get('release_fr'), game_b.get('release_fr')),
        ('bi-flag', 'Sortie au Japon', game_a.get('release_jp'), game_b.get('release_jp')),
        ('bi-collection', 'Génération', game_a['generation'], game_b['generation']),
        ('bi-geo-alt', 'Région', game_a['region'], game_b['region']),
        ('bi-book', 'Pokémon de la génération', game_a['generation_count'], game_b['generation_count']),
    ]
    same_edition = game_a.get('edition_slug') == game_b.get('edition_slug')
    return render_template(
        'jeux_comparer.html',
        games=games,
        groups=build_games_by_console(games),
        game_a=game_a,
        game_b=game_b,
        rows=rows,
        same_edition=same_edition,
        shared_mechanics=sorted(mech_a & mech_b),
        only_a=[m for m in game_a.get('mechanics') or [] if m['title'] not in mech_b],
        only_b=[m for m in game_b.get('mechanics') or [] if m['title'] not in mech_a],
        fr_types=FR_TYPE_NAMES,
    )


@app.route('/jeux/<slug>')
def jeu_detail(slug):
    games = load_games_catalog()
    game = next((g for g in games if g.get('slug') == slug), None)
    if not game:
        # Ancienne adresse d'une édition (ex. /jeux/noir-blanc) : on redirige vers sa première version
        first = next((g for g in games if g.get('edition_slug') == slug), None)
        if first:
            return redirect(first['detail_link'], code=301)
        abort(404)

    position = games.index(game)
    prev_game = games[position - 1] if position > 0 else None
    next_game = games[position + 1] if position < len(games) - 1 else None

    mascots = {card['id']: card for card in game_pokemon_cards([game.get('mascot')] + [s.get('mascot') for s in game['siblings']])}
    game['mascot_card'] = mascots.get(game.get('mascot'))
    for version in game['versions']:
        version['mascot_card'] = game['mascot_card']
    for sibling in game['siblings']:
        sibling['mascot_card'] = mascots.get(sibling.get('mascot'))

    starters = game_pokemon_cards(game.get('starters') or [])
    generation_cards = [
        card for card in get_pokemon_card_catalog(include_forms=False)
        if int(card.get('generation_number') or 0) == int(game.get('gen') or 0)
    ]
    generation_cards.sort(key=lambda card: int(card.get('id') or 0))
    for card in generation_cards:
        card['image'] = card.get('artwork_url') or card.get('sprite_url') or card.get('sprite') or ''
        card['link'] = f"/pokemon/{card.get('name')}"

    region = build_region_detail_payload(game.get('region_slug')) if game.get('region_slug') else None
    sibling_slugs = {sib['slug'] for sib in game['siblings']}
    same_region = [g for g in games if g.get('region_slug') == game.get('region_slug')
                   and g['slug'] != game['slug'] and g['slug'] not in sibling_slugs]

    return render_template(
        'jeu_detail.html',
        game=game,
        prev_game=prev_game,
        next_game=next_game,
        starters=starters,
        generation_cards=generation_cards,
        generation_count=len(generation_cards),
        region=region,
        same_region=same_region,
        fr_types=FR_TYPE_NAMES,
    )

@app.route('/regions/<slug>')
def region_detail(slug):
    payload = build_region_detail_payload(slug)
    if not payload:
        abort(404)
    region_games = [g for g in load_games_catalog() if g.get('region_slug') == slug]
    return render_template('region_detail.html', region=payload, region_games=region_games, type_colors=TYPE_COLORS, fr_types=FR_TYPE_NAMES)

@app.route('/anime-pokemon')
@app.route('/series-pokemon')
def pokemon_anime():
    anime_series = fetch_pokemon_anime_catalog()
    hero_series = anime_series[-1] if anime_series else None
    legacy_series = anime_series[0] if len(anime_series) > 1 else None
    anime_era_filters = []
    _seen_eras = set()
    for anime in anime_series:
        era_key = anime.get('era_key')
        if era_key and era_key not in _seen_eras:
            _seen_eras.add(era_key)
            anime_era_filters.append({
                'key': era_key,
                'label': anime.get('era_label') or era_key,
                'color': (anime.get('theme') or {}).get('accent', '#e8541c'),
            })
    return render_template(
        'pokemon_anime.html',
        anime_series=anime_series,
        anime_era_filters=anime_era_filters,
        hero_series=hero_series,
        legacy_series=legacy_series,
        anime_era_meta=POKEMON_ANIME_ERA_META,
        jikan_api_base=JIKAN_API_BASE,
    )

@app.route('/anime-pokemon/<int:mal_id>')
@app.route('/series-pokemon/<int:mal_id>')
def pokemon_anime_detail(mal_id):
    return render_template(
        'pokemon_anime_detail.html',
        anime=fetch_pokemon_anime_detail(mal_id),
        jikan_api_base=JIKAN_API_BASE,
    )

@app.route('/team-builder')
def team_builder():
    return render_template('team_builder.html')

@app.route('/compare')
@app.route('/comparateur')
def comparateur():
    return render_template('comparateur.html', type_colors=TYPE_COLORS, fr_types=FR_TYPE_NAMES)

@app.route('/type-chart')
@app.route('/table-des-types')
def type_chart():
    return render_template(
        'type_chart.html',
        types=ALL_TYPES,
        effectiveness=TYPE_EFFECTIVENESS,
        type_colors=TYPE_COLORS,
        fr_types=FR_TYPE_NAMES,
        type_showcase=build_type_showcase_cards(),
    )

@app.route('/favoris')
def favoris():
    return render_template('favoris.html')

@app.route('/mini-jeux')
def mini_jeux():
    return render_template('mini_jeux.html')

@app.route('/guess')
def guess():
    guess_images = get_guess_intro_images()
    rule_image = guess_images[0] if guess_images else ''
    config_image = guess_images[1] if len(guess_images) > 1 else rule_image
    return render_template(
        'guess.html',
        guess_rule_image=rule_image,
        guess_config_image=config_image,
        guess_regions=get_guess_region_options(),
    )

@app.route('/quiz')
def quiz():
    return render_template('quiz.html')

@app.route('/battle')
def battle():
    return render_template('battle.html')

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404
