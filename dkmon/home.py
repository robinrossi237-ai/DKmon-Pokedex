"""Accueil : images du hero, articles éditoriaux du jour, mini-jeu « Quel est ce Pokémon »."""
import os
import random
import threading
import time
from urllib.parse import quote
from database import (
    get_cached_pokemon,
)
from .core import (
    GUESS_INTRO_DIR,
    GUESS_INTRO_WEB_DIR,
    HERO_HOME_IMAGE_DIR,
    HERO_IMAGE_DIR,
    HERO_IMAGE_EXTENSIONS,
    cache_fetch,
    cache_store,
    choose_seeded_value,
    humanize_resource_name,
    normalize_payload,
    truncate_copy,
)
from .constants import (
    FR_TYPE_NAMES,
    HOME_EDITORIAL_CONTENT,
    HOME_LEGENDARY_FEATURED_SLUGS,
    HOME_MASTER_FEATURED_SLUGS,
    HOME_MASTER_NAME_OVERRIDES,
    REGION_SHOWCASE,
)
from .pokemon import (
    get_flavor_text,
    get_pokemon_card_catalog,
)
from .characters import (
    fetch_character_detail_payload,
)

def get_home_hero_images():
    if not os.path.isdir(HERO_IMAGE_DIR):
        return []

    images = []
    for entry in sorted(os.listdir(HERO_IMAGE_DIR)):
        full_path = os.path.join(HERO_IMAGE_DIR, entry)
        if not os.path.isfile(full_path):
            continue
        if os.path.splitext(entry)[1].lower() not in HERO_IMAGE_EXTENSIONS:
            continue
        images.append(f"/static/images/Hero/{quote(entry)}")
    return images


def get_home_hero_background_images():
    if not os.path.isdir(HERO_HOME_IMAGE_DIR):
        return []

    images = []
    for entry in sorted(os.listdir(HERO_HOME_IMAGE_DIR)):
        full_path = os.path.join(HERO_HOME_IMAGE_DIR, entry)
        if not os.path.isfile(full_path):
            continue
        if os.path.splitext(entry)[1].lower() not in HERO_IMAGE_EXTENSIONS:
            continue
        images.append(f"/static/images/Hero-home/{quote(entry)}")
    return images


def get_random_home_hero_background_image():
    images = get_home_hero_background_images()
    if not images:
        return ''
    return random.choice(images)


def get_guess_intro_images():
    if not os.path.isdir(GUESS_INTRO_DIR):
        return []

    candidates = []
    for entry in sorted(os.listdir(GUESS_INTRO_DIR)):
        full_path = os.path.join(GUESS_INTRO_DIR, entry)
        if not os.path.isfile(full_path):
            continue
        if os.path.splitext(entry)[1].lower() not in HERO_IMAGE_EXTENSIONS:
            continue
        candidates.append(f"{GUESS_INTRO_WEB_DIR}/{quote(entry)}")

    return candidates


def get_guess_region_options():
    options = []
    for region in REGION_SHOWCASE:
        slug = str(region.get("slug") or "").strip().lower()
        if not slug:
            continue
        options.append(
            {
                "slug": slug,
                "name": region.get("name") or humanize_resource_name(slug),
                "generation": int(region.get("generation") or 0),
                "color": region.get("color") or "#3d7dca",
            }
        )
    return options


# Le catalogue (~2 000 cartes) est désérialisé du cache à chaque lecture, et l'accueil
# le consulte une dizaine de fois : on en garde une copie en lecture seule, indexée par nom.
HOME_CATALOG_TTL_SECONDS = 60 * 30
_HOME_CATALOG = {"expires": 0.0, "cards": [], "by_name": {}}
_HOME_CATALOG_LOCK = threading.Lock()


def _home_catalog_snapshot():
    with _HOME_CATALOG_LOCK:
        if _HOME_CATALOG["cards"] and time.monotonic() < _HOME_CATALOG["expires"]:
            return _HOME_CATALOG
        cards = get_pokemon_card_catalog(include_forms=True)
        _HOME_CATALOG["cards"] = cards
        _HOME_CATALOG["by_name"] = {
            str(card.get('name') or '').strip().lower(): card
            for card in cards
            if card.get('name')
        }
        # Catalogue vide (base indisponible) : on réessaiera à la prochaine requête.
        _HOME_CATALOG["expires"] = time.monotonic() + (HOME_CATALOG_TTL_SECONDS if cards else 0)
        return _HOME_CATALOG


def get_home_feature_catalog():
    """Cartes du catalogue, en lecture seule : copier une carte avant de la modifier."""
    return _home_catalog_snapshot()["cards"]


def build_home_spotlight_pokemon(slug):
    pokemon_slug = str(slug or "").strip().lower()
    if not pokemon_slug:
        return None

    card = _home_catalog_snapshot()["by_name"].get(pokemon_slug)
    if not card:
        return None
    card = dict(card)

    card["image"] = card.get("artwork_url") or card.get("sprite_url") or card.get("sprite") or ""
    card["link"] = f"/pokemon/{card.get('name')}"
    card["number_label"] = f"#{int(card.get('id') or 0):04d}" if card.get("id") else ""
    if not card.get("flavor_text"):
        data = get_cached_pokemon(pokemon_slug)
        species_data = data.get("species_data", {}) if data else {}
        card["flavor_text"] = get_flavor_text(species_data, "fr") if species_data else ""
    return card


def build_home_editorial_candidates(source_config):
    source = dict(source_config or {})
    mode = str(source.get("mode") or "").strip().lower()

    if mode == "slugs":
        raw_items = [str(item).strip().lower() for item in list(source.get("items") or []) if item]
        cache_key = "home_editorial_slugs:" + ",".join(raw_items)
        cached = cache_fetch(cache_key)
        if isinstance(cached, list) and cached:
            return cached
        catalog_names = _home_catalog_snapshot()["by_name"]
        filtered = [
            str(item).strip().lower()
            for item in raw_items
            if item in catalog_names
        ]
        cache_store(cache_key, filtered, timeout=60 * 30)
        return filtered

    if mode == "special":
        catalog = get_home_feature_catalog()
        special = str(source.get("special") or "").strip().lower()
        filtered = []
        for card in catalog:
            if special == "mega" and not card.get("is_mega"):
                continue
            if special == "alola" and not card.get("is_alola"):
                continue
            if special == "gmax" and not card.get("is_gmax"):
                continue
            if special == "legendary" and not card.get("is_legendary"):
                continue
            if not card.get("name"):
                continue
            filtered.append(str(card.get("name")).strip().lower())
        return filtered

    return []


def build_home_editorial_feature(section_key, daily_seed=False):
    config = dict(HOME_EDITORIAL_CONTENT.get(section_key) or {})
    if not config:
        return None

    candidates = build_home_editorial_candidates(config.get("pokemon_source"))
    if not candidates:
        return None

    chosen_slug = choose_seeded_value(candidates, f"home:{section_key}") if daily_seed else random.choice(candidates)
    pokemon = build_home_spotlight_pokemon(chosen_slug)
    if not pokemon:
        return None

    feature = dict(config)
    feature["pokemon"] = pokemon

    # Forme de base (ex. charizard-mega-x -> charizard) pour les comparaisons visuelles
    base_slug = derive_base_form_slug(chosen_slug)
    if base_slug and base_slug != chosen_slug:
        base = build_home_spotlight_pokemon(base_slug)
        if base and base.get("image"):
            feature["base"] = base
    return feature


def derive_base_form_slug(slug):
    value = str(slug or "").strip().lower()
    for marker in ("-mega", "-gmax", "-alola", "-galar", "-hisui", "-paldea"):
        index = value.find(marker)
        if index > 0:
            return value[:index]
    return ""


def build_legendary_article_of_the_day():
    candidates = build_home_editorial_candidates({"mode": "slugs", "items": HOME_LEGENDARY_FEATURED_SLUGS})
    chosen_slug = choose_seeded_value(candidates, "home:legendary-article")
    pokemon = build_home_spotlight_pokemon(chosen_slug)
    if not pokemon:
        return None

    types = [FR_TYPE_NAMES.get(type_name, humanize_resource_name(type_name)) for type_name in list(pokemon.get("types") or [])]
    type_label = " / ".join(types) if types else "mysterieuse"
    region_label = pokemon.get("region") or "sa generation"
    generation_label = pokemon.get("generation_label") or "Generation inconnue"
    total_stats = int(pokemon.get("total") or 0)
    height_value = f"{(pokemon.get('height') or 0) / 10:.1f} m" if pokemon.get("height") else "—"
    weight_value = f"{(pokemon.get('weight') or 0) / 10:.1f} kg" if pokemon.get("weight") else "—"
    flavor_text = str(pokemon.get("flavor_text") or "").strip()

    opening = (
        f"<span class=\"home-editorial-inline-tag\">{pokemon.get('display_name')}</span> fait partie des grandes figures "
        f"legendaires rattachees a {region_label}. Son double typage {type_label} et son statut de Pokemon rare lui donnent "
        f"une place a part dans l'imaginaire de {generation_label}."
    )
    detail = (
        f"Avec un total de stats de <strong>{total_stats}</strong>, une taille de <strong>{height_value}</strong> "
        f"et un poids de <strong>{weight_value}</strong>, ce Pokemon concentre tout ce que la saga utilise pour marquer "
        f"une creature d'exception: rarete, puissance et silhouette memorable."
    )
    quote = flavor_text or "Chaque generation Pokemon s'appuie sur ses creatures les plus rares pour installer ses grands mythes et ses recits de fin d'aventure."

    return {
        "slug": "legendary-article",
        "icon": "fa fa-feather-pointed",
        "title": "Article du jour",
        "eyebrow": "Legendaire du jour",
        "accent": "#d97706",
        "summary_html": opening,
        "body_html": detail,
        "quote_html": quote,
        "action_url": pokemon.get("link"),
        "action_label": "Plus de details",
        "pokemon": pokemon,
    }


def build_master_article_of_the_day():
    chosen_slug = choose_seeded_value(HOME_MASTER_FEATURED_SLUGS, "home:master-article")
    if not chosen_slug:
        return None

    character = fetch_character_detail_payload(chosen_slug)
    if not character:
        return None

    display_name = HOME_MASTER_NAME_OVERRIDES.get(chosen_slug) or character.get("display_name") or character.get("name") or "Maitre"
    region_label = character.get("region") or "sa region"
    role_label = character.get("role") or "Maitre de Ligue"
    signature = character.get("signature_pokemon") or {}
    signature_name = signature.get("display_name") or "son Pokemon signature"
    signature_types = list(signature.get("types") or [])
    type_labels = [item.get("label") or humanize_resource_name(item.get("name") or "") for item in signature_types if isinstance(item, dict)]
    type_label = " / ".join([label for label in type_labels if label]) or "signature"
    team_count = int(character.get("team_count") or 0)
    quote_count = int(character.get("quote_count") or 0)
    first_appearance = truncate_copy(character.get("first_appearance") or "", 90)
    accent = ((character.get("theme") or {}).get("accent_color")) or "#4f46e5"

    summary_html = (
        f"<span class=\"home-editorial-inline-tag\">{display_name}</span> incarne le sommet competitif de "
        f"<strong>{region_label}</strong>, avec <strong>{signature_name}</strong> comme Pokemon signature "
        f"et une identite de combat tres marquee autour du type <strong>{type_label}</strong>."
    )

    detail_bits = [
        f"Sur DKmon, cette fiche relie deja <strong>{team_count}</strong> equipe(s) Pokemon"
    ]
    if quote_count:
        detail_bits.append(f"<strong>{quote_count}</strong> citation(s)")
    if first_appearance:
        detail_bits.append(f"une premiere apparition repertoriee en <strong>{first_appearance}</strong>")
    body_html = ", ".join(detail_bits) + "."

    return normalize_payload({
        "slug": chosen_slug,
        "icon": "fa fa-trophy",
        "title": f"{display_name}, maitre du jour",
        "eyebrow": "Article quotidien",
        "accent": accent,
        "summary_html": summary_html,
        "body_html": body_html,
        "action_url": f"/personnage/{chosen_slug}",
        "action_label": "Voir la fiche",
        "source_url": ((character.get("source") or {}).get("page_url") or ""),
        "source_label": "Voir la source",
        "display_name": display_name,
        "role": role_label,
        "region_label": region_label,
        "character_image": character.get("image") or character.get("portrait") or "",
        "signature_pokemon": signature,
    })


def build_homepage_features():
    return {
        "paldea": build_home_editorial_feature("paldea"),
        "mega": build_home_editorial_feature("mega"),
        "alola": build_home_editorial_feature("alola"),
        "gmax": build_home_editorial_feature("gmax"),
        "legendary_article": build_legendary_article_of_the_day(),
        "master_article": build_master_article_of_the_day(),
    }
