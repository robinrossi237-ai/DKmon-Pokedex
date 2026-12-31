"""Routes de l'API JSON."""
import os
import random
import re
from datetime import date, timedelta
from flask import abort, jsonify, request, send_file
from config import get_region_metadata
from database import (
    get_all_cached_pokemon,
    get_cached_evolution_chain,
    DB_ENGINE,
    get_database_diagnostics,
    set_cached_evolution_chain,
)
from .core import (
    fold_search_text,
    static_web_path_to_disk_path,
    POKEAPI,
    POKEMON_DETAIL_CACHE,
    POKEMON_DETAIL_CACHE_LIMIT,
    POKEMON_DETAIL_CACHE_LOCK,
    app,
    cache,
    cache_fetch,
    cache_store,
    get_localized_value,
    http_get,
    humanize_resource_name,
    localize_simple_slug,
    normalize_payload,
)
from .constants import (
    ALL_TYPES,
    COLOR_NAMES_FR,
    FR_TYPE_NAMES,
    HABITAT_NAMES_FR,
    KNOWN_RARE_POKEMON_IDS,
    STAT_LABELS_FR,
    TYPE_COLORS,
    TYPE_EFFECTIVENESS,
)
from .pokemon import (
    get_search_options,
    build_ability_entries,
    build_level_up_moves,
    build_mega_context,
    build_pokedex_payload,
    build_pokemon_search_results,
    build_special_form_context,
    build_z_move_context,
    fetch_item,
    fetch_pokemon,
    fetch_pokemon_form,
    fetch_species,
    format_generation_label,
    format_pokemon_card,
    generation_number_from_name,
    get_basic_list,
    get_counter_recommendations,
    get_flavor_text,
    get_form_display_name,
    get_form_flags,
    get_generation_logo_path,
    get_pokemon_card_catalog,
    get_pokemon_sprites,
    get_species_display_name,
    get_type_effectiveness,
    local_cry_path,
    local_pokemon_image,
)
from .characters import (
    build_character_catalog_payload,
    build_character_compare_payload,
    build_character_search_results,
    fetch_character_detail_payload,
)
from .anime import (
    JIKAN_API_BASE,
    fetch_pokemon_anime_catalog,
    fetch_pokemon_anime_detail,
)
from .admin import (
    build_admin_content_dashboard_payload,
    create_character_admin_payload,
    delete_character_admin_payload,
    fetch_character_admin_payload,
    start_admin_sync_task,
    update_character_admin_payload,
)
from .home import (
    get_guess_region_options,
)
from .search import (
    build_global_search_results,
)

# ─── API ROUTES ─────────────────────────────────────────────────────────────

@app.route('/api/healthz')
def healthz():
    diagnostics = get_database_diagnostics()
    payload = {
        'status': 'ok' if diagnostics.get('ok') else 'degraded',
        'service': 'DKmon',
        'source': DB_ENGINE,
        'database': diagnostics,
        'pokemon_count': diagnostics.get('tables', {}).get('pokemon', 0),
    }
    return jsonify(payload), (200 if diagnostics.get('ok') else 503)

@app.route('/api/pokemon')
def api_pokemon_list():
    return jsonify(build_pokedex_payload(request.args))

@app.route('/api/characters')
def api_character_list():
    return jsonify(build_character_catalog_payload(request.args))

@app.route('/api/characters/<slug>')
def api_character_detail(slug):
    payload = fetch_character_detail_payload(slug)
    if not payload:
        return jsonify({'error': 'Personnage introuvable'}), 404
    return jsonify(payload)

@app.route('/api/admin/characters', methods=['GET', 'POST'])
def api_admin_character_list():
    if request.method == 'POST':
        payload, error_message = create_character_admin_payload(request.get_json(silent=True) or {})
        if error_message:
            return jsonify({'error': error_message}), 400
        return jsonify(payload), 201
    return jsonify(build_character_catalog_payload(request.args))

@app.route('/api/admin/characters/<slug>', methods=['GET', 'POST', 'DELETE'])
def api_admin_character_detail(slug):
    if request.method == 'POST':
        payload, error_message = update_character_admin_payload(slug, request.get_json(silent=True) or {})
        if error_message:
            return jsonify({'error': error_message}), 400
        return jsonify(payload)
    if request.method == 'DELETE':
        payload, error_message = delete_character_admin_payload(slug)
        if error_message:
            return jsonify({'error': error_message}), 400
        return jsonify(payload)

    payload = fetch_character_admin_payload(slug)
    if not payload:
        return jsonify({'error': 'Personnage introuvable'}), 404
    return jsonify(payload)

@app.route('/api/admin/content/overview')
def api_admin_content_overview():
    return jsonify(build_admin_content_dashboard_payload())

@app.route('/api/admin/content/sync', methods=['POST'])
def api_admin_content_sync():
    payload, error_message = start_admin_sync_task((request.get_json(silent=True) or {}).get('action'))
    if error_message:
        return jsonify({'error': error_message}), 400
    return jsonify(payload), 202

@app.route('/api/compare/characters/<slug>')
def api_compare_character_detail(slug):
    payload = build_character_compare_payload(slug)
    if not payload:
        return jsonify({'error': 'Personnage introuvable'}), 404
    return jsonify(payload)

@app.route('/api/pokemon/<name>')
def api_pokemon_detail(name):
    cache_key = str(name).strip().lower()
    with POKEMON_DETAIL_CACHE_LOCK:
        cached_payload = POKEMON_DETAIL_CACHE.get(cache_key)
    if cached_payload is not None:
        return jsonify(cached_payload)

    data = fetch_pokemon(cache_key)
    if data is None:
        return jsonify({'error': 'Pokemon introuvable'}), 404
    if not data:
        return jsonify({'error': 'Pokémon introuvable'}), 404

    sd = data.get('species_data', {})
    current_name = data.get('name', '')
    species_name = (data.get('species') or {}).get('name', current_name)
    form_data = fetch_pokemon_form(current_name) if current_name != species_name else None
    types = [t['type']['name'] for t in data.get('types', [])]
    sprite_main, sprite_shiny = get_pokemon_sprites(data)
    sprite_pixel = local_pokemon_image(current_name, 'front-default') or data.get('sprites', {}).get('front_default')
    sprite_pixel_shiny = local_pokemon_image(current_name, 'front-shiny') or data.get('sprites', {}).get('front_shiny') or sprite_pixel

    abilities = build_ability_entries(data.get('abilities', []))

    stats = [
        {
            'name': s['stat']['name'],
            'label': STAT_LABELS_FR.get(s['stat']['name'], humanize_resource_name(s['stat']['name'])),
            'value': s['base_stat'],
        }
        for s in data.get('stats', [])
    ]

    moves = build_level_up_moves(data)

    effectiveness = get_type_effectiveness(types)
    display_name = get_form_display_name(data.get('name', ''), sd, form_data)
    mega_context = build_mega_context(data, sd, form_data)
    special_form_context = build_special_form_context(data, sd)
    z_moves = build_z_move_context(data, sd)
    current_form_flags = get_form_flags(current_name, species_name)

    flavor_text = get_flavor_text(sd, 'fr')
    genera_list = sd.get('genera', [])
    genus_fr = next((g['genus'] for g in genera_list if g.get('language', {}).get('name') == 'fr'), '')
    genus_en = next((g['genus'] for g in genera_list if g.get('language', {}).get('name') == 'en'), '')
    genus = genus_fr or genus_en

    hab = sd.get('habitat') or {}
    gen = sd.get('generation') or {}
    color = sd.get('color') or {}
    evo_chain_url = (sd.get('evolution_chain') or {}).get('url', '')
    evo_chain_id = evo_chain_url.rstrip('/').split('/')[-1] if evo_chain_url else None
    generation_name = gen.get('name', '') if isinstance(gen, dict) else ''
    generation_number = generation_number_from_name(generation_name)
    region = get_region_metadata(generation_name)
    stats_total = sum(stat.get('value', 0) for stat in stats)
    adversaries = get_counter_recommendations(data)

    payload = normalize_payload({
        'id': data.get('id'),
        'name': data.get('name'),
        'name_en': humanize_resource_name(data.get('name')),
        'display_name': display_name,
        'types': types,
        'sprite': sprite_main,
        'sprite_shiny': sprite_shiny,
        'sprite_pixel': sprite_pixel,
        'sprite_pixel_shiny': sprite_pixel_shiny,
        'cry': local_cry_path(data.get('id')),
        'height': data.get('height'),
        'weight': data.get('weight'),
        'base_experience': data.get('base_experience'),
        'abilities': abilities,
        'stats': stats,
        'stats_total': stats_total,
        'moves': moves,
        'rarity_class': data.get('rarity_class', 'normal'),
        'is_legendary': sd.get('is_legendary', False),
        'is_mythical': sd.get('is_mythical', False),
        'is_mega': mega_context['is_mega_form'],
        'is_gmax': '-gmax' in current_name,
        'is_alola': current_form_flags['is_alola'],
        'is_alternate_form': current_form_flags['is_alternate'],
        'capture_rate': sd.get('capture_rate'),
        'base_happiness': sd.get('base_happiness'),
        'habitat': hab.get('name', '') if isinstance(hab, dict) else '',
        'habitat_label': localize_simple_slug(hab.get('name', '') if isinstance(hab, dict) else '', HABITAT_NAMES_FR, 'Inconnu'),
        'generation': generation_name,
        'generation_label': format_generation_label(generation_name),
        'generation_number': generation_number,
        'generation_logo': get_generation_logo_path(generation_number),
        'region': region['name'],
        'region_slug': region['slug'],
        'color': color.get('name', '') if isinstance(color, dict) else '',
        'color_label': localize_simple_slug(color.get('name', '') if isinstance(color, dict) else '', COLOR_NAMES_FR, 'Inconnue'),
        'flavor_text': flavor_text,
        'genus': genus,
        'evo_chain_id': evo_chain_id,
        'effectiveness': effectiveness,
        'has_mega_evolution': mega_context['has_mega_evolution'],
        'is_mega_form': mega_context['is_mega_form'],
        'mega_base_name': mega_context['base_name'],
        'mega_base_display_name': mega_context['base_display_name'],
        'current_mega_stone': mega_context['current_mega_stone'],
        'mega_evolutions': mega_context['mega_evolutions'],
        'alola_forms': special_form_context['alola_forms'],
        'gmax_forms': special_form_context['gmax_forms'],
        'alternate_forms': special_form_context['alternate_forms'],
        'z_moves': z_moves,
        'adversaries': adversaries,
    })

    with POKEMON_DETAIL_CACHE_LOCK:
        if len(POKEMON_DETAIL_CACHE) >= POKEMON_DETAIL_CACHE_LIMIT:
            POKEMON_DETAIL_CACHE.clear()
        POKEMON_DETAIL_CACHE[cache_key] = payload

    return jsonify(payload)

@app.route('/api/pokemon-card/<name>')
def api_pokemon_card(name):
    key = str(name).strip().lower()
    if not key:
        return jsonify({}), 404
    cards = get_pokemon_card_catalog(include_forms=True)
    for card in cards:
        if (card.get('name') or '').lower() == key or str(card.get('id') or '') == key:
            return jsonify(card)
    return jsonify({}), 404

@app.route('/api/evolution-chain/<int:chain_id>')
def api_evolution_chain(chain_id):
    try:
        cached_chain = get_cached_evolution_chain(chain_id)
        if not cached_chain:
            r = http_get(f"{POKEAPI}/evolution-chain/{chain_id}", timeout=8)
            if r.status_code != 200:
                return jsonify([])
            cached_chain = r.json()
            set_cached_evolution_chain(chain_id, cached_chain)

        chain = cached_chain['chain']

        def parse_chain(node, evos=None, stage=1, parent=''):
            if evos is None:
                evos = []
            species_name = node['species']['name']
            p = fetch_pokemon(species_name)
            species = fetch_species(species_name)
            sprite = ''
            pid = 0
            if p:
                pid = p.get('id', 0)
                sprite = local_pokemon_image(p.get('name') or species_name) or (p.get('sprites', {}).get('other', {})
                            .get('official-artwork', {}).get('front_default')
                          or p.get('sprites', {}).get('front_default', ''))
            details = node.get('evolution_details', [{}])
            cond = ''
            if details:
                d = details[0]
                if d.get('min_level'):
                    cond = f"Niv. {d['min_level']}"
                elif d.get('item'):
                    item_name = d['item']['name']
                    item_data = fetch_item(item_name)
                    cond = get_localized_value(
                        (item_data or {}).get('names', []),
                        fallback=humanize_resource_name(item_name),
                    )
                elif d.get('trigger', {}).get('name') == 'trade':
                    cond = 'Echange'
                elif d.get('min_happiness'):
                    cond = f"Amitie {d['min_happiness']}"
                elif d.get('time_of_day'):
                    cond = localize_simple_slug(d['time_of_day'])

            evos.append({
                'name': species_name,
                'display_name': get_species_display_name(species or {}, species_name),
                'id': pid,
                'sprite': sprite,
                'condition': cond,
                'stage': stage,      # 1 = base, 2 = 1re évolution, 3 = 2e évolution
                'parent': parent,    # nom du Pokémon dont il évolue ('' pour la base)
                'types': [t['type']['name'] for t in (p or {}).get('types', [])],
            })
            for evolves_to in node.get('evolves_to', []):
                parse_chain(evolves_to, evos, stage + 1, species_name)
            return evos

        result = parse_chain(chain)
        return jsonify(result)
    except Exception as e:
        return jsonify([])

def pokemon_of_the_day_id(day):
    """Numéro du Pokémon du jour pour une date donnée (même tirage pour tout le monde)."""
    return random.Random(day.toordinal()).randint(1, 898)


@app.route('/api/pokemon-of-the-day')
def api_pokemon_of_the_day():
    # offset=-1 : celui d'hier. Demain reste une surprise, donc pas d'offset positif.
    try:
        offset = int(request.args.get('offset', 0))
    except (TypeError, ValueError):
        offset = 0
    offset = max(-7, min(0, offset))
    pid = pokemon_of_the_day_id(date.today() + timedelta(days=offset))
    data = fetch_pokemon(pid)
    if not data:
        data = fetch_pokemon(25)
    card = format_pokemon_card(data)
    sd = data.get('species_data', {}) if data else {}
    if card and data:
        card['flavor_text'] = get_flavor_text(sd, 'fr')
        card['cry'] = local_cry_path(data.get('id'))
    return jsonify(card or {})


@app.route('/api/legendary-of-the-day')
def api_legendary_of_the_day():
    seed = date.today().toordinal()
    random.seed(seed)
    pid = KNOWN_RARE_POKEMON_IDS[seed % len(KNOWN_RARE_POKEMON_IDS)]
    data = fetch_pokemon(pid)

    if not data:
        for fallback_id in KNOWN_RARE_POKEMON_IDS:
            data = fetch_pokemon(fallback_id)
            if data:
                break

    card = format_pokemon_card(data)
    sd = data.get('species_data', {}) if data else {}
    if card and data:
        card['flavor_text'] = get_flavor_text(sd, 'fr')
    return jsonify(card or {})

@app.route('/api/search')
def api_search():
    scope = request.args.get('scope', 'pokemon').strip().lower()
    q = request.args.get('q', '').strip().lower()
    if len(q) < 2 and not q.isdigit():
        return jsonify([])

    cache_key = f"api_search_v1:{scope}:{q}"
    cached = cache_fetch(cache_key)
    if cached is not None:
        return jsonify(cached)

    if scope in {'all', 'global'}:
        payload = build_global_search_results(q, limit=10)
        cache_store(cache_key, payload, timeout=60 * 10)
        return jsonify(payload)
    if scope == 'characters':
        payload = build_character_search_results(q, limit=8)
        cache_store(cache_key, payload, timeout=60 * 10)
        return jsonify(payload)

    payload = build_pokemon_search_results(q, limit=8)
    cache_store(cache_key, payload, timeout=60 * 10)
    return jsonify(payload)

@app.route('/api/random-team')
def api_random_team():
    include_legendary = request.args.get('legendary', '0') == '1'
    only_legendary = request.args.get('only_legendary', '0') == '1'
    no_legendary = request.args.get('no_legendary', '0') == '1'
    gen = request.args.get('generation', '')

    gen_ranges = {
        '1': (1, 151), '2': (152, 251), '3': (252, 386),
        '4': (387, 493), '5': (494, 649), '6': (650, 721),
        '7': (722, 809), '8': (810, 905), '9': (906, 1025)
    }
    start, end = gen_ranges.get(gen, (1, 898))

    team = []
    attempts = 0
    used_ids = set()

    while len(team) < 6 and attempts < 50:
        attempts += 1
        pid = random.randint(start, end)
        if pid in used_ids:
            continue
        data = fetch_pokemon(pid)
        if not data:
            continue
        sd = data.get('species_data', {})
        is_leg = sd.get('is_legendary', False)
        is_myth = sd.get('is_mythical', False)

        if only_legendary and not (is_leg or is_myth):
            continue
        if no_legendary and (is_leg or is_myth):
            continue
        if not include_legendary and not only_legendary and (is_leg or is_myth):
            continue

        card = format_pokemon_card(data)
        if card:
            used_ids.add(pid)
            team.append(card)

    return jsonify(team)

@app.route('/api/team/analyze', methods=['POST'])
def api_team_analyze():
    body = request.json or {}
    pokemon_names = body.get('pokemon', [])

    team_data = []
    for name in pokemon_names[:6]:
        data = fetch_pokemon(name)
        if data:
            card = format_pokemon_card(data)
            if card:
                team_data.append(card)

    if not team_data:
        return jsonify({'error': 'Équipe vide'}), 400

    if len(team_data) == 0:
        return jsonify({'error': 'Equipe vide'}), 400

    weaknesses = {}
    resistances = {}
    all_types_covered = set()

    for p in team_data:
        for t in p.get('types', []):
            all_types_covered.add(t)
        eff = get_type_effectiveness(p.get('types', []))
        for t, mult in eff.items():
            if mult >= 2:
                weaknesses[t] = weaknesses.get(t, 0) + 1
            elif mult <= 0.5:
                resistances[t] = resistances.get(t, 0) + 1

    legendary_count = sum(1 for p in team_data if p.get('is_legendary') or p.get('is_mythical'))
    warnings = []
    if legendary_count > 2:
        warnings.append({'level': 'warning', 'message': f'Équipe Dieu 👑 — {legendary_count} légendaires/mythiques !'})
    if legendary_count == 6:
        warnings.append({'level': 'danger', 'message': 'Mode God — Équipe non canonique !'})

    big_weaknesses = {t: c for t, c in weaknesses.items() if c >= 3}
    for t, c in big_weaknesses.items():
        warnings.append({'level': 'info', 'message': f'Très vulnérable au type {t.capitalize()} ({c} Pokémon touchés)'})

    total_stats = {}
    for p in team_data:
        for stat, val in p.get('stats', {}).items():
            total_stats[stat] = total_stats.get(stat, 0) + val

    avg_stats = {k: round(v / len(team_data)) for k, v in total_stats.items()}
    types_covered = sorted(list(all_types_covered))

    synergy = min(100, max(0, 60 + len(types_covered) * 2 - len(big_weaknesses) * 5))

    return jsonify(normalize_payload({
        'team': team_data,
        'weaknesses': weaknesses,
        'resistances': resistances,
        'types_covered': types_covered,
        'avg_stats': avg_stats,
        'legendary_count': legendary_count,
        'synergy_score': synergy,
        'warnings': warnings,
    }))

@app.route('/api/quiz/questions')
def api_quiz_questions():
    category = request.args.get('category', 'general')
    count = min(int(request.args.get('count', 10)), 20)

    basic = get_basic_list()
    if not basic:
        return jsonify([])

    sample = random.sample(basic, min(count * 4, len(basic)))
    questions = []
    catalog = get_pokemon_card_catalog(include_forms=False)
    # Noms français pour les réponses (le catalogue est en cache)
    fr_names = {
        card.get('name'): card.get('display_name') or card.get('name', '').capitalize()
        for card in catalog
        if card.get('name')
    }
    if category == 'legendary':
        # Moitié de légendaires/mythiques, sinon la réponse serait presque toujours « non »
        rare = [{'name': c['name']} for c in catalog if c.get('name') and (c.get('is_legendary') or c.get('is_mythical'))]
        if rare:
            rare_names = {c['name'] for c in rare}
            half = count // 2
            picked = random.sample(rare, min(half, len(rare)))
            regular = [b for b in sample if b['name'] not in rare_names]
            head = picked + regular[:count - len(picked)]
            random.shuffle(head)
            sample = head + regular[count - len(picked):]

    def fr_name(slug):
        return fr_names.get(slug) or str(slug or '').replace('-', ' ').capitalize()

    def type_label(slug):
        return FR_TYPE_NAMES.get(slug, str(slug).capitalize())

    for item in sample:
        if len(questions) >= count:
            break
        data = fetch_pokemon(item['name'])
        if not data:
            continue
        sd = data.get('species_data', {})
        types = [t['type']['name'] for t in data.get('types', [])]
        stats = {s['stat']['name']: s['base_stat'] for s in data.get('stats', [])}
        sprite = (data.get('sprites', {}).get('other', {})
                      .get('official-artwork', {}).get('front_default')
                  or data.get('sprites', {}).get('front_default'))
        name = fr_name(data.get('name', ''))
        before = len(questions)

        if category == 'types' and types:
            wrong_types = [t for t in TYPE_COLORS.keys() if t not in types]
            wrong = random.sample(wrong_types, min(3, len(wrong_types)))
            answers = [types[0]] + wrong
            random.shuffle(answers)
            questions.append({
                'question': f'Quel est le type principal de {name} ?',
                'sprite': sprite,
                'answers': [type_label(a) for a in answers],
                'correct': type_label(types[0]),
                'hint': name
            })

        elif category == 'stats':
            hp = stats.get('hp', 0)
            distractors = set()
            while len(distractors) < 3:
                value = max(1, hp + random.choice([-1, 1]) * random.randint(5, 40))
                if value != hp:
                    distractors.add(value)
            answers = [str(hp)] + [str(d) for d in distractors]
            random.shuffle(answers)
            questions.append({
                'question': f'Combien de PV de base a {name} ?',
                'sprite': sprite,
                'answers': answers,
                'correct': str(hp),
                'hint': name
            })

        elif category == 'legendary':
            is_rare = sd.get('is_legendary', False) or sd.get('is_mythical', False)
            label = 'Oui, légendaire ou mythique' if is_rare else 'Non, Pokémon classique'
            answers = ['Oui, légendaire ou mythique', 'Non, Pokémon classique']
            questions.append({
                'question': f'{name} est-il légendaire ou mythique ?',
                'sprite': sprite,
                'answers': answers,
                'correct': label,
                'hint': name
            })

        else:
            others = [b['name'] for b in random.sample(basic, 4) if b['name'] != data['name']]
            answers = [name] + [fr_name(o) for o in others[:3]]
            random.shuffle(answers)
            questions.append({
                'question': f'Quel est ce Pokémon ?',
                'sprite': sprite,
                'answers': answers,
                'correct': name,
                'hint': None
            })

        if len(questions) > before:
            questions[-1]['cry'] = local_cry_path(data.get('id'))

    return jsonify(normalize_payload(questions))

@app.route('/api/guess/pokemon')
def api_guess_pokemon():
    allowed_regions = {option['slug'] for option in get_guess_region_options()}
    difficulty = 'normal'
    requested_regions = [
        str(value or '').strip().lower()
        for value in request.args.get('regions', '').split(',')
        if str(value or '').strip()
    ]
    selected_regions = [slug for slug in requested_regions if slug in allowed_regions]
    excluded_names = {
        str(value or '').strip().lower()
        for value in request.args.get('exclude', '').split(',')
        if str(value or '').strip()
    }

    catalog = [
        dict(card)
        for card in get_pokemon_card_catalog(include_forms=False)
        if card.get('name') and card.get('sprite')
    ]
    if catalog:
        candidates = [
            card
            for card in catalog
            if not selected_regions or str(card.get('region_slug') or '').strip().lower() in selected_regions
        ]
        if not candidates:
            candidates = list(catalog)

        if excluded_names:
            filtered_candidates = [
                card
                for card in candidates
                if str(card.get('name') or '').strip().lower() not in excluded_names
            ]
            if filtered_candidates:
                candidates = filtered_candidates

        sample_size = min(len(candidates), 36)
        if sample_size > 0:
            for candidate in random.sample(candidates, sample_size):
                data = fetch_pokemon(candidate['name'])
                if data:
                    return _build_guess_response(data, catalog_card=candidate)

    basic = get_basic_list()
    if not basic:
        return jsonify({'error': 'Pas de données'}), 500

    if difficulty == 'legendary':
        candidates = [p for p in basic]
        subset = random.sample(candidates, min(50, len(candidates)))
        for c in subset:
            d = fetch_pokemon(c['name'])
            if d and d.get('species_data', {}).get('is_legendary'):
                return _build_guess_response(d, difficulty='hard')
        p = random.choice(candidates)
    else:
        p = random.choice(basic)

    data = fetch_pokemon(p['name'])
    if not data:
        return jsonify({'error': 'Erreur'}), 500
    return _build_guess_response(data, difficulty)

def _build_guess_response(data, difficulty='normal', catalog_card=None):
    sd = data.get('species_data', {})
    types = [t['type']['name'] for t in data.get('types', [])]
    current_name = str(data.get('name', '')).lower()
    display_name = get_form_display_name(data.get('name', ''), sd, None)
    visible_name = " ".join(str(display_name or data.get('name') or '').split())
    letters_only_name = re.sub(r"[\W_]+", "", visible_name, flags=re.UNICODE)
    first_letter = next((char.upper() for char in visible_name if char.isalnum()), '?')
    sprite = (data.get('sprites', {}).get('other', {})
                  .get('official-artwork', {}).get('front_default')
              or data.get('sprites', {}).get('front_default'))
    hab = sd.get('habitat') or {}
    gen = sd.get('generation') or {}
    generation_name = gen.get('name', '') if isinstance(gen, dict) else ''
    generation_number = generation_number_from_name(generation_name)
    species_name = (data.get('species') or {}).get('name') or current_name
    form_data = fetch_pokemon_form(current_name) if current_name != species_name else None
    mega_context = build_mega_context(data, sd, form_data)
    stats = {s['stat']['name']: s['base_stat'] for s in data.get('stats', [])}
    region_meta = dict(catalog_card or {})
    if not region_meta:
        region_meta = next(
            (
                dict(card)
                for card in get_pokemon_card_catalog(include_forms=False)
                if str(card.get('name') or '').strip().lower() == current_name
            ),
            {},
        )
    return jsonify({
        'id': data.get('id'),
        'name': data['name'],
        'display_name': visible_name or humanize_resource_name(data.get('name') or ''),
        'sprite': sprite,
        'types': types,
        'type_labels': [FR_TYPE_NAMES.get(type_name, humanize_resource_name(type_name)) for type_name in types],
        'height': data.get('height', 0),
        'weight': data.get('weight', 0),
        'habitat': hab.get('name', 'inconnu') if isinstance(hab, dict) else 'inconnu',
        'generation': format_generation_label(generation_name),
        'generation_logo': get_generation_logo_path(generation_number),
        'generation_number': generation_number,
        'region': region_meta.get('region') or '',
        'region_slug': region_meta.get('region_slug') or '',
        'stats': stats,
        'is_legendary': sd.get('is_legendary', False),
        'is_mythical': sd.get('is_mythical', False),
        'has_mega_evolution': mega_context.get('has_mega_evolution', False),
        'mega_evolutions': [
            {
                'id': entry.get('id'),
                'name': entry.get('name'),
                'display_name': entry.get('display_name') or humanize_resource_name(entry.get('name') or ''),
                'types': list(entry.get('types') or []),
                'type_labels': [FR_TYPE_NAMES.get(type_name, humanize_resource_name(type_name)) for type_name in list(entry.get('types') or [])],
                'sprite': entry.get('sprite') or '',
                'is_current': bool(entry.get('is_current')),
                'is_mega': bool(entry.get('is_mega')),
                'mega_stone': entry.get('mega_stone') or None,
            }
            for entry in list(mega_context.get('mega_evolutions') or [])
        ],
        'first_letter': first_letter,
        'name_length': len(letters_only_name) if letters_only_name else len(visible_name),
        'accepted_answers': [visible_name] if visible_name else [],
    })

@app.route('/api/battle/legendary-team')
def api_legendary_team():
    legendary_ids = [144, 145, 146, 150, 151, 243, 244, 245, 249, 250,
                     380, 381, 382, 383, 384, 483, 484, 487, 716, 717, 718]
    selected = random.sample(legendary_ids, 3)
    team = []
    for pid in selected:
        data = fetch_pokemon(pid)
        if data:
            card = format_pokemon_card(data)
            if card:
                card['hp'] = next((s['base_stat'] for s in data.get('stats', [])
                                   if s['stat']['name'] == 'hp'), 100)
                card['attack'] = next((s['base_stat'] for s in data.get('stats', [])
                                       if s['stat']['name'] == 'attack'), 80)
                card['defense'] = next((s['base_stat'] for s in data.get('stats', [])
                                        if s['stat']['name'] == 'defense'), 80)
                team.append(card)
    return jsonify(team)

@app.route('/api/types/chart')
@cache.cached(timeout=86400)
def api_type_chart():
    return jsonify({
        'types': ALL_TYPES,
        'colors': TYPE_COLORS,
        'fr_types': FR_TYPE_NAMES,
        'effectiveness': TYPE_EFFECTIVENESS,
    })

@app.route('/api/legendaires')
def api_legendaires():
    all_requested = request.args.get('all', '0') == '1'
    limit = min(int(request.args.get('limit', 20)), 200)
    offset = int(request.args.get('offset', 0))
    type_filter = request.args.get('type', '')
    filter_type = request.args.get('filter', 'all')

    if all_requested:
        limit = 200
        offset = 0

    filters = {}
    if filter_type == 'legendary':
        filters['legendary'] = True
    elif filter_type == 'mythical':
        filters['mythical'] = True
    else:
        filters['legendary'] = True
        filters['mythical'] = True

    if type_filter:
        filters['type'] = type_filter

    pokes = get_all_cached_pokemon(filters, limit, offset)
    cards = [format_pokemon_card(p) for p in pokes if p]
    cards = [c for c in cards if c]

    if not cards:
        subset = KNOWN_RARE_POKEMON_IDS[offset:offset + limit]
        for pid in subset:
            data = fetch_pokemon(pid)
            if data:
                sd = data.get('species_data', {})
                if sd.get('is_legendary') or sd.get('is_mythical'):
                    card = format_pokemon_card(data)
                    if card:
                        if filter_type == 'legendary' and not sd.get('is_legendary'):
                            continue
                        if filter_type == 'mythical' and not sd.get('is_mythical'):
                            continue
                        if type_filter and type_filter not in (card.get('types') or []):
                            continue
                        cards.append(card)

    cards.sort(key=lambda c: ((c.get('region_order') or 999), (c.get('id') or 9999)))

    return jsonify({'results': cards, 'count': len(cards)})

@app.route('/api/legendary-random')
def api_legendary_random():
    cards = get_pokemon_card_catalog(include_forms=False)
    candidates = [
        card for card in cards
        if (card.get('is_legendary') or card.get('is_mythical')) and card.get('sprite')
    ]
    if not candidates:
        return jsonify({})
    pick = random.choice(candidates)
    return jsonify({
        'id': pick.get('id'),
        'name': pick.get('name'),
        'display_name': pick.get('display_name'),
        'sprite': pick.get('sprite'),
    })

@app.route('/api/anime/pokemon')
def api_pokemon_anime():
    limit = min(max(int(request.args.get('limit', 12)), 1), 24)
    series = fetch_pokemon_anime_catalog()
    return jsonify({
        'results': series[:limit],
        'count': len(series),
        'source': 'jikan',
        'source_url': JIKAN_API_BASE,
    })

@app.route('/api/anime/pokemon/<int:mal_id>')
def api_pokemon_anime_detail(mal_id):
    payload = fetch_pokemon_anime_detail(mal_id)
    if not payload:
        return jsonify({'error': 'Serie Pokemon introuvable'}), 404
    return jsonify(payload)


@app.route('/api/search-options')
def api_search_options():
    """Capacités et talents (noms français) pour la recherche avancée du Pokédex."""
    return jsonify(get_search_options())


# ─── Défi du jour : la même silhouette pour tout le monde, chaque jour ───
DAILY_MAX_ATTEMPTS = 4


def _daily_pokemon(day=None):
    """Pokémon du défi du jour (tirage déterministe sur la date, Pokémon de base uniquement)."""
    from datetime import date as _date
    import random as _random
    day = day or _date.today()
    cards = [c for c in get_pokemon_card_catalog(include_forms=False) if 1 <= int(c.get('id') or 0) <= 1025 and c.get('artwork_url')]
    cards.sort(key=lambda c: int(c.get('id') or 0))
    if not cards:
        return None, day
    return _random.Random(f"dkmon-daily:{day.isoformat()}").choice(cards), day


def _daily_hints(card, attempts_used):
    """Indices débloqués au fil des essais ratés."""
    hints = []
    if attempts_used >= 1:
        hints.append({'icon': 'bi-palette', 'label': 'Type', 'value': ' / '.join(FR_TYPE_NAMES.get(t, t) for t in card.get('types') or [])})
    if attempts_used >= 2:
        hints.append({'icon': 'bi-collection', 'label': 'Génération', 'value': card.get('generation_label') or ''})
    if attempts_used >= 3:
        name = card.get('display_name') or card.get('name') or ''
        hints.append({'icon': 'bi-fonts', 'label': 'Nom', 'value': f"Commence par « {name[:1]} », {len(name)} lettres"})
    return hints


def _daily_reveal(card):
    return {
        'id': card.get('id'), 'name': card.get('name'), 'display_name': card.get('display_name'),
        'types': card.get('types') or [], 'image': card.get('artwork_url'), 'link': f"/pokemon/{card.get('name')}",
    }


@app.route('/api/daily-challenge')
def api_daily_challenge():
    card, day = _daily_pokemon()
    if not card:
        return jsonify({'error': 'Aucun Pokémon disponible'}), 503
    used = max(0, min(DAILY_MAX_ATTEMPTS, int(request.args.get('attempts', 0) or 0)))
    return jsonify({
        'date': day.isoformat(),
        'max_attempts': DAILY_MAX_ATTEMPTS,
        'image': f"/api/daily-challenge/image?d={day.isoformat()}",
        'hints': _daily_hints(card, used),
    })


@app.route('/api/daily-challenge/image')
def api_daily_challenge_image():
    """Image servie sans son nom de fichier (qui donnerait la réponse)."""
    from urllib.parse import unquote
    card, _ = _daily_pokemon()
    if not card:
        abort(404)
    path = static_web_path_to_disk_path(unquote(card.get('artwork_url') or ''))
    if not path or not os.path.isfile(path):
        abort(404)
    response = send_file(path, mimetype='image/png' if path.lower().endswith('.png') else None, max_age=3600, etag=False)
    response.headers['Cache-Control'] = 'private, max-age=3600'
    response.headers['Content-Disposition'] = 'inline; filename="pokemon-mystere.png"'  # le vrai nom donnerait la réponse
    return response


@app.route('/api/daily-challenge/guess', methods=['POST'])
def api_daily_challenge_guess():
    card, day = _daily_pokemon()
    if not card:
        return jsonify({'error': 'Aucun Pokémon disponible'}), 503
    payload = request.get_json(silent=True) or {}
    guess = fold_search_text(payload.get('guess', '')).strip()
    attempt = max(1, min(DAILY_MAX_ATTEMPTS, int(payload.get('attempt', 1) or 1)))
    answers = {fold_search_text(card.get(k, '')) for k in ('name', 'display_name', 'name_en') if card.get(k)}
    correct = bool(guess) and guess in answers
    finished = correct or attempt >= DAILY_MAX_ATTEMPTS
    return jsonify({
        'date': day.isoformat(),
        'correct': correct,
        'finished': finished,
        'attempt': attempt,
        'hints': _daily_hints(card, attempt),
        'answer': _daily_reveal(card) if finished else None,
    })
