"""Personnages : traduction, catalogue, fiches, vilains, comparaison, recherche."""
import os
import re
from time import time
from urllib.parse import quote
from database import (
    DB_ENGINE,
    get_conn,
)
from .core import (
    app,
    fold_search_text,
    hex_to_rgba,
    humanize_resource_name,
    normalize_payload,
    truncate_copy,
)
from .constants import (
    CHARACTER_NAME_FR_EXCLUDED_SLUGS,
    CHARACTER_NAMES_FR,
    CHARACTER_QUALIFIERS_FR,
    FR_TYPE_NAMES,
    TYPE_COLORS,
)
from .pokemon import (
    CHARACTER_ROLE_DISCARD_VALUES,
    generation_number_from_name,
    get_generation_logo_path,
)

FR_COLLATION = " COLLATE FR" if DB_ENGINE == "sqlite" else ""


def _placeholders(count):
    marker = "?" if DB_ENGINE == "sqlite" else "%s"
    return ", ".join(marker for _ in range(count))


CHARACTER_ROLE_SLUG_LABELS_FR = {
    'champion': 'Maitre de Ligue',
    'gym-leader': "Champion d'Arene",
    'elite-four': 'Conseil 4',
    'trial-captain': "Capitaine d'Epreuve",
    'frontier-brain': 'Cerveau Frontiere',
    'professor': 'Professeur',
    'villain': 'Antagoniste',
    'rival': 'Rival',
    'captain': 'Capitaine',
    'black-belt': 'Ceinture Noire',
    'trainer': 'Dresseur',
}

CHARACTER_ROLE_CANONICAL_KEYS = {
    'Maitre de Ligue': 'champion',
    "Champion d'Arene": 'gym-leader',
    'Conseil 4': 'elite-four',
    'Cerveau Frontiere': 'frontier-brain',
    "Capitaine d'Epreuve": 'trial-captain',
    'Professeur': 'professor',
    'Capitaine': 'captain',
    'Antagoniste': 'villain',
    'Rival': 'rival',
    'Ceinture Noire': 'black-belt',
    'Dresseur': 'trainer',
}

CHARACTER_ROLE_CANONICAL_LABELS = {
    canonical: label for label, canonical in CHARACTER_ROLE_CANONICAL_KEYS.items()
}

CHARACTER_ROLE_CANONICAL_ORDER = [
    'champion',
    'gym-leader',
    'elite-four',
    'frontier-brain',
    'trial-captain',
    'professor',
    'captain',
    'villain',
    'rival',
    'black-belt',
    'trainer',
]


def canonical_character_role_key(name='', slug=''):
    slug_value = str(slug or '').strip().lower()
    name_value = str(name or '').strip().lower()
    if slug_value in CHARACTER_ROLE_DISCARD_VALUES or name_value in CHARACTER_ROLE_DISCARD_VALUES:
        return None
    label = localize_character_role(name, slug)
    if not label:
        return None
    return CHARACTER_ROLE_CANONICAL_KEYS.get(label, 'trainer')


def get_canonical_role_slug_map():
    mapping = {}
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT slug, name FROM character_roles")
                for row in cur.fetchall():
                    key = canonical_character_role_key(row.get('name'), row.get('slug'))
                    if not key:
                        continue
                    mapping.setdefault(key, []).append(row.get('slug'))
    except Exception as exc:
        print(f"get_canonical_role_slug_map error: {exc}")
    return mapping

CHARACTER_GAME_LABELS_FR = {
    'Black and White': 'Noir et Blanc',
    'Pokémon Black and White': 'Pokemon Noir et Blanc',
    'Pokemon Black and White': 'Pokemon Noir et Blanc',
    'Pokémon Black 2 and White 2': 'Pokemon Noir 2 et Blanc 2',
    'Pokemon Black 2 and White 2': 'Pokemon Noir 2 et Blanc 2',
    'Pokémon Brilliant Diamond and Shining Pearl': 'Pokemon Diamant Etincelant et Perle Scintillante',
    'Pokemon Brilliant Diamond and Shining Pearl': 'Pokemon Diamant Etincelant et Perle Scintillante',
    'Pokémon Diamond and Pearl': 'Pokemon Diamant et Perle',
    'Pokemon Diamond and Pearl': 'Pokemon Diamant et Perle',
    'Pokémon HeartGold and SoulSilver': 'Pokemon HeartGold et SoulSilver',
    'Pokemon HeartGold and SoulSilver': 'Pokemon HeartGold et SoulSilver',
    'Pokémon Omega Ruby and Alpha Sapphire': 'Pokemon Rubis Omega et Saphir Alpha',
    'Pokemon Omega Ruby and Alpha Sapphire': 'Pokemon Rubis Omega et Saphir Alpha',
    'Pokémon Platinum': 'Pokemon Platine',
    'Pokemon Platinum': 'Pokemon Platine',
    'Pokémon Scarlet and Violet': 'Pokemon Ecarlate et Violet',
    'Pokemon Scarlet and Violet': 'Pokemon Ecarlate et Violet',
    'Pokémon Sun and Moon': 'Pokemon Soleil et Lune',
    'Pokemon Sun and Moon': 'Pokemon Soleil et Lune',
    'Pokémon Sun, Moon, Ultra Sun and Ultra Moon': 'Pokemon Soleil, Lune, Ultra-Soleil et Ultra-Lune',
    'Pokemon Sun, Moon, Ultra Sun and Ultra Moon': 'Pokemon Soleil, Lune, Ultra-Soleil et Ultra-Lune',
    'Pokémon Ultra Sun and Ultra Moon': 'Pokemon Ultra-Soleil et Ultra-Lune',
    'Pokemon Ultra Sun and Ultra Moon': 'Pokemon Ultra-Soleil et Ultra-Lune',
    'Pokémon X and Y': 'Pokemon X et Y',
    'Pokemon X and Y': 'Pokemon X et Y',
    'Pokémon Sword and Shield': 'Pokemon Epee et Bouclier',
    'Pokemon Sword and Shield': 'Pokemon Epee et Bouclier',
    'X and Y': 'X et Y',
    'Yellow': 'Jaune',
    'LGP': "Let's Go Pikachu",
    'LGE': "Let's Go Evoli",
    'SwSh': 'Epée et Bouclier',
    'Sc': 'Ecarlate',
    'V': 'Violet',
    'Su': 'Soleil',
    'M': 'Lune',
    'US': 'Ultra-Soleil',
    'UM': 'Ultra-Lune',
    'Sw': 'Epée',
    'Sh': 'Bouclier',
}

CHARACTER_BATTLE_LABELS_FR = {
    'Trainer': 'Dresseur',
    'Pokemon Trainer': 'Dresseur Pokemon',
    'Pokémon Trainer': 'Dresseur Pokemon',
    'Champion': 'Maitre de Ligue',
    'Top Champion': 'Maitre de Ligue suprême',
    'Gym Leader': "Champion d'Arene",
    'Leader': "Champion d'Arene",
    'Leaders': "Champions d'Arene",
    'Elite Four': 'Conseil 4',
    'Captain': 'Capitaine',
    'Dojo Master': 'Maitre du Dojo',
    'Karate Master': 'Maitre de Karate',
    'Boss': 'Boss',
    'Rocket Boss': 'Boss Rocket',
    'Team Rocket Boss': 'Boss Team Rocket',
    'Pokémon Professor': 'Professeur Pokemon',
    'Black Belt': 'Ceinture Noire',
    'Blackbelt': 'Ceinture Noire',
}

CHARACTER_NOTE_LABELS_FR = {
    'Gym Leader': "Champion d'Arene",
    'Pokémon Champion': 'Maitre de Ligue Pokemon',
    'Pokémon Trainer': 'Dresseur Pokemon',
    'Professor Kukui': 'Professeur Kukui',
    'Professor Sada': 'Professeure Olim',
    'Professor Turo': 'Professeur Turum',
    'Trial Captain': "Capitaine d'Epreuve",
}

CHARACTER_LOCATION_REPLACEMENTS = [
    (' Gym', ' Arene'),
    (' Stadium', ' Stade'),
    (' City', ' Ville'),
    (' Town', ' Ville'),
    (' Laboratory', ' Laboratoire'),
    (' Observatory', ' Observatoire'),
    (' Cemetery', ' Cimetiere'),
    ('Pokémon World Tournament', 'Tournoi Mondial Pokemon'),
    ('Pokémon League', 'Ligue Pokemon'),
    ('Poké Ball Factory', 'Usine de Poké Balls'),
    ("Professor Oak's Laboratory", "Laboratoire du Professeur Chen"),
]

CHARACTER_TEXT_REPLACEMENTS = [
    (' (Japanese:', ' (japonais :'),
    ('Japanese:', 'Japonais :'),
    ('Main article:', 'Article principal :'),
    ('Animated series', 'serie animee'),
    ('Pokémon the Series', 'serie Pokemon'),
    ('Twilight Wings', 'Ailes du Crepuscule'),
    ('Generations', 'Generations'),
    ('Evolutions', 'Evolutions'),
    ('Brilliant Diamond', 'Diamant Etincelant'),
    ('Shining Pearl', 'Perle Scintillante'),
    ('HeartGold', 'HeartGold'),
    ('SoulSilver', 'SoulSilver'),
    ('Omega Ruby', 'Rubis Omega'),
    ('Alpha Sapphire', 'Saphir Alpha'),
    ('Scarlet', 'Ecarlate'),
    ('Violet', 'Violet'),
    ('Pokémon League', 'Ligue Pokemon'),
    ('Pokemon League', 'Ligue Pokemon'),
    ('Pokémon Trainer', 'Dresseur Pokemon'),
    ('Pokemon Trainer', 'Dresseur Pokemon'),
    ('Gym Leader', "Champion d'Arene"),
    ('Elite Four', 'Conseil 4'),
    ('Professor', 'Professeur'),
    (' known officially as the ', ' connu officiellement comme le '),
    (' known officially as ', ' connu officiellement comme '),
    (' first appearance ', ' premiere apparition '),
    (' makes her first appearance in ', ' fait sa premiere apparition dans '),
    (' makes his first appearance in ', ' fait sa premiere apparition dans '),
    (' adult woman', ' femme adulte'),
    (' adult man', ' homme adulte'),
    (' young girl', ' jeune fille'),
    (' young boy', ' jeune garcon'),
    (' young woman', ' jeune femme'),
    (' young man', ' jeune homme'),
    (' fair complexion', ' teint clair'),
]


def localize_character_role(role_name='', role_slug='', categories=None, infobox=None):
    slug = str(role_slug or '').strip().lower()
    role = str(role_name or '').strip()
    categories_blob = ' '.join(str(item or '') for item in (categories or [])).lower()
    infobox = infobox or {}
    trainerclass = str(infobox.get('trainerclass') or '').lower()
    if categories_blob or trainerclass:
        if 'elite_four' in categories_blob or 'elite four' in trainerclass or str(infobox.get('elite') or '').lower() == 'yes':
            return 'Conseil 4'
        if 'champion' in categories_blob or str(infobox.get('champion') or '').lower() == 'yes':
            return 'Maitre de Ligue'
        if 'trial_captain' in categories_blob:
            return "Capitaine d'Epreuve"
        if 'frontier_brain' in categories_blob or 'frontier brain' in trainerclass or str(infobox.get('brain') or '').lower() == 'yes':
            return 'Cerveau Frontiere'
        if 'gym_leaders' in categories_blob or 'gym leader' in trainerclass or str(infobox.get('leader') or '').lower() == 'yes':
            return "Champion d'Arene"

    if slug:
        role_priority = [
            'elite-four',
            'champion',
            'professor',
            'frontier-brain',
            'trial-captain',
            'gym-leader',
            'villain',
            'rival',
            'captain',
            'black-belt',
            'trainer',
        ]
        for key in role_priority:
            label = CHARACTER_ROLE_SLUG_LABELS_FR.get(key)
            if key in slug:
                return label

    lowered = role.lower()
    if 'gym leader' in lowered:
        return "Champion d'Arene"
    if 'elite four' in lowered:
        return 'Conseil 4'
    if 'champion' in lowered:
        return 'Maitre de Ligue'
    if 'frontier brain' in lowered:
        return 'Cerveau Frontiere'
    if 'trial captain' in lowered:
        return "Capitaine d'Epreuve"
    if 'professor' in lowered:
        return 'Professeur'
    if 'villain' in lowered:
        return 'Antagoniste'
    if 'captain' in lowered:
        return 'Capitaine'
    if 'trainer' in lowered:
        return 'Dresseur'
    if 'black belt' in lowered:
        return 'Ceinture Noire'
    return role or 'Personnage'


def localize_character_game_label(value):
    text = str(value or '').strip()
    if not text:
        return ''
    return CHARACTER_GAME_LABELS_FR.get(text, text)


def localize_character_battle_label(value):
    text = str(value or '').strip()
    if not text:
        return ''
    if text in CHARACTER_BATTLE_LABELS_FR:
        return CHARACTER_BATTLE_LABELS_FR[text]
    lowered = text.lower()
    if 'gym leader' in lowered or lowered == 'leader':
        return "Champion d'Arene"
    if 'elite four' in lowered:
        return 'Conseil 4'
    if 'champion' in lowered:
        return 'Maitre de Ligue'
    if 'trainer' in lowered:
        return 'Dresseur'
    if 'professor' in lowered:
        return 'Professeur Pokemon'
    return localize_character_text(text)


def localize_character_note(value):
    text = str(value or '').strip()
    if not text:
        return ''
    if text in CHARACTER_NOTE_LABELS_FR:
        return CHARACTER_NOTE_LABELS_FR[text]
    return localize_character_text(text)


def localize_character_location(value):
    text = str(value or '').strip()
    if not text:
        return ''
    localized = localize_character_text(text)
    for source, target in CHARACTER_LOCATION_REPLACEMENTS:
        localized = localized.replace(source, target)
    return localized


_CHARACTER_NAME_QUALIFIER = re.compile(r"^(.*?)\s*\(([^)]*)\)$")


def localize_character_name(name, slug=''):
    """Nom français officiel s'il est connu : « Misty (anime) » -> « Ondine (anime) »."""
    text = str(name or '').strip()
    if not text or str(slug or '').strip().lower() in CHARACTER_NAME_FR_EXCLUDED_SLUGS:
        return text
    match = _CHARACTER_NAME_QUALIFIER.match(text)
    base, qualifier = (match.group(1), match.group(2)) if match else (text, '')
    localized = CHARACTER_NAMES_FR.get(base, base)
    if qualifier:
        localized = f"{localized} ({CHARACTER_QUALIFIERS_FR.get(qualifier, qualifier)})"
    return localized


def localize_character_gender(value):
    lowered = str(value or '').strip().lower()
    if lowered in {'male', 'm'}:
        return 'Masculin'
    if lowered in {'female', 'f'}:
        return 'Feminin'
    if lowered in {'unknown', 'genderless', 'none'}:
        return 'Inconnu'
    return str(value or '').strip()


def localize_character_text(value):
    text = normalize_payload(str(value or '').strip())
    if not text:
        return ''

    safe_game_keys = [
        key for key in CHARACTER_GAME_LABELS_FR.keys()
        if len(key) > 4 or 'Pokemon' in key or 'Pokémon' in key or ' and ' in key or ',' in key
    ]
    for source in sorted(safe_game_keys, key=len, reverse=True):
        text = text.replace(source, CHARACTER_GAME_LABELS_FR[source])

    for source, target in CHARACTER_TEXT_REPLACEMENTS:
        text = text.replace(source, target)

    text = re.sub(
        r"\bis an archeologist who is also the Champion of the ([A-Za-z' -]+) region's (?:Ligue Pokemon|Pokémon League)\b",
        r"est une archeologue qui est aussi la Maitre de Ligue de la region de \1",
        text,
    )
    text = re.sub(
        r"\bis the Champion of the ([A-Za-z' -]+) region's (?:Ligue Pokemon|Pokémon League)\b",
        r"est le Maitre de Ligue de la region de \1",
        text,
    )
    text = re.sub(
        r"\bis the Champion of the ([A-Za-z' -]+) region\b",
        r"est le Maitre de Ligue de la region de \1",
        text,
    )
    text = re.sub(
        r"\bis the Gym Leader of ([^,\.]+)",
        r"est le Champion d'Arene de \1",
        text,
    )
    text = re.sub(
        r"\bShe gives the ([^\.]+) to Trainers who defeat her in battle\s*\.",
        r"Elle remet \1 aux Dresseurs qui la battent en combat.",
        text,
    )
    text = re.sub(
        r"\bHe gives the ([^\.]+) to Trainers who defeat him in battle\s*\.",
        r"Il remet \1 aux Dresseurs qui le battent en combat.",
        text,
    )
    text = re.sub(r"\bShe specializes in ([^\.]+)\.", r"Elle se specialise dans \1.", text)
    text = re.sub(r"\bHe specializes in ([^\.]+)\.", r"Il se specialise dans \1.", text)

    for type_slug, type_label in FR_TYPE_NAMES.items():
        english_type = humanize_resource_name(type_slug)
        text = re.sub(
            rf"\b{re.escape(english_type)}-type Pokémon\b",
            f"Pokemon de type {type_label}",
            text,
        )
        text = re.sub(
            rf"\b{re.escape(english_type)}-type Pokemon\b",
            f"Pokemon de type {type_label}",
            text,
        )
        text = re.sub(
            rf"\b{re.escape(english_type)}-type\b",
            f"type {type_label}",
            text,
        )

    generic_replacements = [
        (' is ', ' est '),
        (' are ', ' sont '),
        (' also ', ' aussi '),
        (' who ', ' qui '),
        (' and ', ' et '),
        (' in ', ' dans '),
        (' with ', ' avec '),
        (' without ', ' sans '),
    ]
    for source, target in generic_replacements:
        text = text.replace(source, target)

    secondary_replacements = [
        ('She also est', 'Elle est aussi'),
        ('He also est', 'Il est aussi'),
        ('She gives the', 'Elle remet le'),
        ('He gives the', 'Il remet le'),
        ('qui makes her premiere apparition dans', 'qui fait sa premiere apparition dans'),
        ('qui makes his premiere apparition dans', 'qui fait sa premiere apparition dans'),
        ("est the Champion d'Arene of", "est le Champion d'Arene de"),
        ('the first female, non-playable character Champion introduced dans the core series', 'la premiere Championne non jouable introduite dans la serie principale'),
        ('defeat her dans battle', 'la battent en combat'),
        ('defeat him dans battle', 'le battent en combat'),
    ]
    for source, target in secondary_replacements:
        text = text.replace(source, target)

    text = re.sub(r"\s+", " ", text).strip()
    return text


def character_text_needs_fallback(text):
    lowered = str(text or '').lower()
    if not lowered:
        return False
    english_markers = [
        ' the ',
        ' she ',
        ' he ',
        ' her ',
        ' his ',
        ' with ',
        ' known officially ',
        ' introduced ',
        ' appearance ',
        ' battle ',
        ' archeologist ',
        ' champion of the ',
        ' gym leader of ',
        " city's ",
        ' gym ',
        ' badge ',
        ' diamond',
        ' pearl',
        ' platinum',
        ' sword',
        ' shield',
    ]
    return sum(marker in lowered for marker in english_markers) >= 2


def build_character_french_fallback(field_name, display_name, role, region='', signature_name='', first_appearance='', team_count=0):
    role_label = str(role or 'personnage marquant').strip().lower()
    region_label = f" de la region de {region}" if region else ''
    signature_label = f" Son Pokemon signature est {signature_name}." if signature_name else ''
    first_app_label = f" Premiere apparition repertoriee : {first_appearance}." if first_appearance else ''
    team_label = f" {team_count} equipe(s) Pokemon sont deja reliee(s) a cette fiche dans la base." if team_count else ''

    if field_name == 'description':
        return f"{display_name} est {role_label}{region_label}.{signature_label}{first_app_label}".strip()
    if field_name == 'personality':
        return f"{display_name} fait partie des figures marquantes de l'univers Pokemon.{signature_label}{team_label}".strip()
    if field_name == 'appearance':
        return f"Cette fiche met en avant l'artwork officiel de {display_name} ainsi que ses visuels Pokemon associes.{signature_label}".strip()
    if field_name == 'biography':
        return f"{display_name} est reference comme {role_label}{region_label}.{team_label}{first_app_label}".strip()
    return f"{display_name} est {role_label}{region_label}."


_LOCAL_CHARACTER_IMAGE_INDEX = {"built_at": 0.0, "artworks": {}, "portraits": {}}
_LOCAL_CHARACTER_IMAGE_TTL = 300


def get_local_character_image_index():
    """Index slug -> chemin web des images de personnages présentes dans static/images/characters.

    Bulbagarden bloque le hotlink (403) : les fichiers locaux doivent toujours passer en premier.
    """
    now = time()
    if now - _LOCAL_CHARACTER_IMAGE_INDEX["built_at"] < _LOCAL_CHARACTER_IMAGE_TTL:
        return _LOCAL_CHARACTER_IMAGE_INDEX
    base_dir = os.path.join(app.static_folder, "images", "characters")
    for bucket in ("artworks", "portraits"):
        folder = os.path.join(base_dir, bucket)
        mapping = {}
        if os.path.isdir(folder):
            for entry in os.listdir(folder):
                stem, ext = os.path.splitext(entry)
                if ext.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                    mapping[stem.lower()] = f"/static/images/characters/{bucket}/{quote(entry)}"
        _LOCAL_CHARACTER_IMAGE_INDEX[bucket] = mapping
    _LOCAL_CHARACTER_IMAGE_INDEX["built_at"] = now
    return _LOCAL_CHARACTER_IMAGE_INDEX


# Le scraping a parfois retenu la première icône de la page (un Pokémon, un livre, le logo
# d'une série) au lieu du portrait. Pour ces fiches, les images en base et sur disque sont
# ignorées : on reprend celle d'une autre version du même personnage, sinon aucune image.
CHARACTER_IMAGE_OVERRIDES = {
    "ash-ketchum": "ash-masters",
    "satoshi-zensho": "ash-masters",
    "shigeru-zensho": "blue-masters",
    "avery": "avery-masters",
    "blaine-masters": "blaine",
    "brassius-masters": "brassius",
    "burgh-masters": "burgh",
    "chili-masters": "chili",
    "cilan-masters": "cilan",
    "clay-masters": "clay",
    "drayton-masters": "drayton",
    "ilima-masters": "ilima",
    "iono": "iono-anime",
    "janine-masters": "janine",
    "juliana-masters": "juliana-game",
    "kabu-masters": "kabu",
    "kiawe-masters": "kiawe",
    "korrina": "korrina-anime",
    "lance": "lance-anime",
    "mina-masters": "mina",
    "olympia-masters": "olympia",
    **dict.fromkeys((
        "ava", "belmondo", "boy-pt10", "celestine", "daisy-anime", "dora", "dr-akihabara",
        "dr-ferrara", "dr-hawthorn", "dr-kaminko", "edgar-troy", "gym-leader-ep253", "kaz",
        "lily-kanto", "mint-tcg-gb", "professor-alden", "professor-brown", "professor-carolina",
        "professor-hastings", "professor-icarus", "professor-jacuzzi", "professor-kodama",
        "professor-krane", "professor-malveaux", "professor-mirror", "professor-telesu",
        "tate-masters", "temacus-father", "violet-anime", "yas",
    ), ""),
}


def pick_character_image(row, prefer_artwork=True):
    row = row or {}
    slug = str(row.get('slug') or '').strip().lower()
    index = get_local_character_image_index() if slug else {"artworks": {}, "portraits": {}}
    if slug in CHARACTER_IMAGE_OVERRIDES:
        replacement = CHARACTER_IMAGE_OVERRIDES[slug]
        return index["artworks"].get(replacement, '') or index["portraits"].get(replacement, '')
    local_artwork = index["artworks"].get(slug, '')
    local_portrait = index["portraits"].get(slug, '')
    ordered = (
        [
            row.get('official_artwork_local_path'),
            local_artwork,
            row.get('image_local_path'),
            local_portrait,
            row.get('official_artwork_url'),
            row.get('image_url'),
        ]
        if prefer_artwork
        else [
            row.get('image_local_path'),
            local_portrait,
            row.get('official_artwork_local_path'),
            local_artwork,
            row.get('image_url'),
            row.get('official_artwork_url'),
        ]
    )
    for candidate in ordered:
        if candidate:
            return candidate
    return ''


def normalize_character_type(type_name):
    slug = str(type_name or '').strip().lower()
    if not slug:
        return None
    return {
        'name': slug,
        'label': FR_TYPE_NAMES.get(slug, humanize_resource_name(slug)),
        'color': TYPE_COLORS.get(slug, '#94a3b8'),
    }


def build_character_theme(primary_type=None, secondary_type=None):
    types = [
        payload
        for payload in (
            normalize_character_type(primary_type),
            normalize_character_type(secondary_type),
        )
        if payload
    ]
    primary_theme = types[0] if types else None
    secondary_theme = types[1] if len(types) > 1 else primary_theme
    accent = (primary_theme or {}).get('color') or '#e8541c'
    accent_secondary = (secondary_theme or {}).get('color') or accent
    return {
        'types': types,
        'accent_color': accent,
        'accent_secondary': accent_secondary,
        'accent_soft': hex_to_rgba(accent, 0.14),
        'accent_surface': hex_to_rgba(accent, 0.08),
        'accent_shadow': hex_to_rgba(accent, 0.22),
        'accent_border': hex_to_rgba(accent, 0.26),
    }


def build_character_card_from_row(row):
    theme = build_character_theme(
        row.get('signature_pokemon_type1'),
        row.get('signature_pokemon_type2'),
    )
    signature_name = row.get('signature_pokemon_display_name') or row.get('signature_pokemon_name')
    signature_slug = row.get('signature_pokemon_slug')
    signature = None
    if signature_name or signature_slug:
        signature = {
            'id': row.get('signature_pokemon_id'),
            'name': signature_slug,
            'display_name': signature_name or humanize_resource_name(signature_slug),
            'image': row.get('signature_pokemon_image') or '',
            'link': f"/pokemon/{signature_slug}" if signature_slug else None,
            'types': theme['types'],
        }

    localized_role = localize_character_role(
        row.get('role_name'),
        row.get('role_slug'),
        row.get('categories') or [],
        row.get('infobox') or {},
    )
    localized_description = localize_character_text(row.get('description') or row.get('biography') or '')
    localized_first_appearance = localize_character_text(row.get('first_appearance') or '')
    if character_text_needs_fallback(localized_description):
        localized_description = build_character_french_fallback(
            'description',
            localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            localized_role,
            row.get('region_name') or '',
            (signature or {}).get('display_name') or '',
            localized_first_appearance,
            int(row.get('team_count') or 0),
        )

    return normalize_payload({
        'slug': row.get('slug'),
        'name': row.get('name'),
        'display_name': localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
        'role': localized_role,
        'role_slug': row.get('role_slug') or '',
        'region': row.get('region_name') or '',
        'region_slug': row.get('region_slug') or '',
        'region_order': int(row.get('region_order') or 999),
        'image': pick_character_image(row, prefer_artwork=True),
        'portrait': pick_character_image(row, prefer_artwork=False),
        'description': localized_description,
        'description_excerpt': truncate_copy(localized_description, 170),
        'first_appearance': localized_first_appearance,
        'team_count': int(row.get('team_count') or 0),
        'quote_count': int(row.get('quote_count') or 0),
        'anime': bool(row.get('anime')),
        'manga': bool(row.get('manga')),
        'games': bool(row.get('games')),
        'signature_pokemon': signature,
        'theme': theme,
    })


def get_character_filter_options():
    role_filters = []
    region_filters = []
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT cr.slug, cr.name, COUNT(*) AS total
                    FROM characters c
                    JOIN character_roles cr ON cr.id = c.role_id
                    GROUP BY cr.slug, cr.name
                    ORDER BY COUNT(*) DESC, cr.name{FR_COLLATION}
                    """
                )
                role_totals = {}
                for row in cur.fetchall():
                    key = canonical_character_role_key(row.get('name'), row.get('slug'))
                    if not key:
                        continue
                    bucket = role_totals.setdefault(key, {
                        'slug': key,
                        'name': CHARACTER_ROLE_CANONICAL_LABELS.get(key, key),
                        'total': 0,
                    })
                    bucket['total'] += int(row.get('total') or 0)

                cur.execute(
                    f"SELECT COUNT(*) AS total FROM characters c WHERE {_villain_category_filter_sql()}",
                    VILLAIN_CATEGORY_KEYWORDS,
                )
                villain_total = int((cur.fetchone() or {}).get('total') or 0)
                if villain_total:
                    role_totals['villain'] = {
                        'slug': 'villain',
                        'name': CHARACTER_ROLE_CANONICAL_LABELS.get('villain', 'Antagoniste'),
                        'total': villain_total,
                    }

                order_index = {key: index for index, key in enumerate(CHARACTER_ROLE_CANONICAL_ORDER)}
                role_filters = sorted(
                    role_totals.values(),
                    key=lambda item: (-item['total'], order_index.get(item['slug'], 99)),
                )

                cur.execute(
                    f"""
                    SELECT rg.slug, rg.name, COUNT(*) AS total, COALESCE(rg.sort_order, 999) AS sort_order
                    FROM characters c
                    JOIN regions rg ON rg.id = c.region_id
                    GROUP BY rg.slug, rg.name, rg.sort_order
                    ORDER BY COALESCE(rg.sort_order, 999), rg.name{FR_COLLATION}
                    """
                )
                region_filters = [dict(row) for row in cur.fetchall()]
    except Exception as exc:
        print(f"get_character_filter_options error: {exc}")

    return {
        'roles': role_filters,
        'regions': region_filters,
        'media': [
            {'slug': 'games', 'name': 'Jeux'},
            {'slug': 'anime', 'name': 'Anime'},
            {'slug': 'manga', 'name': 'Manga'},
        ],
    }


def build_character_catalog_payload(args):
    q = args.get('q', '').strip()
    role = args.get('role', '').strip().lower()
    region = args.get('region', '').strip().lower()
    media = args.get('media', '').strip().lower()
    sort = args.get('sort', 'name').strip().lower()
    has_team = args.get('has_team', '').strip() in {'1', 'true', 'yes'}
    has_signature = args.get('has_signature', '').strip() in {'1', 'true', 'yes'}
    per_page = min(max(int(args.get('per_page', 24) or 24), 1), 1000)
    page = max(int(args.get('page', 1) or 1), 1)
    offset = (page - 1) * per_page

    where_clauses = []
    params = []

    if q:
        like = f"%{q}%"
        where_clauses.append(
            """
            (
                unaccent(c.name) ILIKE unaccent(%s)
                OR unaccent(COALESCE(c.display_name, c.name)) ILIKE unaccent(%s)
                OR EXISTS (
                    SELECT 1
                    FROM character_aliases ca
                    WHERE ca.character_id = c.id
                      AND unaccent(ca.alias) ILIKE unaccent(%s)
                )
            )
            """
        )
        params.extend([like, like, like])

    if role == 'villain':
        where_clauses.append(_villain_category_filter_sql())
        params.extend(VILLAIN_CATEGORY_KEYWORDS)
    elif role:
        canonical_role_map = get_canonical_role_slug_map()
        if role in canonical_role_map:
            role_slugs = canonical_role_map[role]
            if role_slugs:
                where_clauses.append(
                    f"cr.slug IN ({_placeholders(len(role_slugs))})"
                )
                params.extend(role_slugs)
            else:
                where_clauses.append("1 = 0")
        else:
            where_clauses.append("cr.slug = %s")
            params.append(role)

    if region:
        where_clauses.append("rg.slug = %s")
        params.append(region)

    if media == 'anime':
        where_clauses.append("c.anime = TRUE")
    elif media == 'manga':
        where_clauses.append("c.manga = TRUE")
    elif media == 'games':
        where_clauses.append("c.games = TRUE")

    if has_team:
        where_clauses.append("COALESCE(team_counts.team_count, 0) > 0")

    if has_signature:
        where_clauses.append("c.signature_pokemon_id IS NOT NULL")

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    display_name_order = f"COALESCE(c.display_name, c.name){FR_COLLATION}"
    order_sql_map = {
        'name': f"{display_name_order}, c.slug{FR_COLLATION}",
        'role': f"COALESCE(cr.name, ''){FR_COLLATION}, {display_name_order}, c.slug{FR_COLLATION}",
        'region': f"COALESCE(rg.sort_order, 999), {display_name_order}, c.slug{FR_COLLATION}",
        'teams': f"COALESCE(team_counts.team_count, 0) DESC, {display_name_order}, c.slug{FR_COLLATION}",
    }
    order_sql = order_sql_map.get(sort, order_sql_map['name'])

    base_sql = """
        FROM characters c
        LEFT JOIN character_roles cr ON cr.id = c.role_id
        LEFT JOIN regions rg ON rg.id = c.region_id
        LEFT JOIN pokemon sp ON sp.pokemon_id = c.signature_pokemon_id
        LEFT JOIN (
            SELECT character_id, COUNT(*) AS team_count
            FROM character_teams
            GROUP BY character_id
        ) team_counts ON team_counts.character_id = c.id
        LEFT JOIN (
            SELECT character_id, COUNT(*) AS quote_count
            FROM character_quotes
            GROUP BY character_id
        ) quote_counts ON quote_counts.character_id = c.id
    """

    results = []
    total = 0
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT COUNT(*) AS total {base_sql} {where_sql}",
                    params,
                )
                total = int((cur.fetchone() or {}).get('total') or 0)

                cur.execute(
                    f"""
                    SELECT
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.description,
                        c.biography,
                        c.first_appearance,
                        c.categories,
                        c.infobox,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.anime,
                        c.manga,
                        c.games,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        COALESCE(rg.sort_order, 999) AS region_order,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        COALESCE(quote_counts.quote_count, 0) AS quote_count,
                        sp.pokemon_id AS signature_pokemon_id,
                        sp.name AS signature_pokemon_slug,
                        sp.display_name AS signature_pokemon_display_name,
                        COALESCE(sp.official_artwork_path, sp.default_sprite_path, '') AS signature_pokemon_image,
                        sp.primary_type AS signature_pokemon_type1,
                        sp.secondary_type AS signature_pokemon_type2
                    {base_sql}
                    {where_sql}
                    ORDER BY {order_sql}
                    LIMIT %s OFFSET %s
                    """,
                    [*params, per_page, offset],
                )
                results = [build_character_card_from_row(row) for row in cur.fetchall()]
    except Exception as exc:
        print(f"build_character_catalog_payload error: {exc}")

    pages = max(1, (total + per_page - 1) // per_page) if per_page else 1
    return normalize_payload({
        'results': results,
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': pages,
        'filters': {
            'q': q,
            'role': role,
            'region': region,
            'media': media,
            'sort': sort,
            'has_team': has_team,
            'has_signature': has_signature,
        },
    })


HOMEPAGE_VILLAINS = [
    {'slug': 'giovanni-anime', 'team': 'Team Rocket', 'role': 'Boss de la Team Rocket'},
    {'slug': 'james', 'team': 'Team Rocket', 'role': 'Agent de la Team Rocket'},
    {'slug': 'meowth-team-rocket', 'team': 'Team Rocket', 'role': 'Agent de la Team Rocket'},
    {'slug': 'dr-zager', 'team': 'Team Rocket', 'role': 'Scientifique de la Team Rocket'},
    {'slug': 'professor-sebastian', 'team': 'Team Rocket', 'role': 'Scientifique de la Team Rocket'},
    {'slug': 'dr-fuji-anime', 'team': 'Recherche', 'role': 'Savant'},
    {'slug': 'koga', 'team': 'Team Rocket (manga)', 'role': 'Agent de la Team Rocket'},
    {'slug': 'sabrina', 'team': 'Team Rocket (manga)', 'role': 'Agent de la Team Rocket'},
    {'slug': 'lt-surge', 'team': 'Team Rocket (manga)', 'role': 'Agent de la Team Rocket'},
    {'slug': 'blaine-adventures', 'team': 'Team Rocket (manga)', 'role': 'Agent de la Team Rocket'},
    {'slug': 'pryce', 'team': 'Team Rocket (manga)', 'role': 'Boss de la Team Rocket (manga)'},
]

VILLAIN_CATEGORY_KEYWORDS = (
    '%villain%', '%antagonist%', '%criminal%',
    '%team_rocket%', '%team_galactic%', '%team_magma%', '%team_aqua%',
    '%team_plasma%', '%team_flare%', '%team_skull%', '%team_yell%',
)


def _villain_category_filter_sql():
    column = "c.categories" if DB_ENGINE == "sqlite" else "c.categories::text"
    operator = "LIKE" if DB_ENGINE == "sqlite" else "ILIKE"
    marker = "?" if DB_ENGINE == "sqlite" else "%s"
    return "(" + " OR ".join(
        f"{column} {operator} {marker}" for _ in VILLAIN_CATEGORY_KEYWORDS
    ) + ")"


# Couleur signature de chaque equipe vilain (uniformes / logos officiels).
VILLAIN_TEAM_COLORS = {
    'Team Rocket': '#16171b',
    'Team Rocket (manga)': '#16171b',
    'Team GO Rocket': '#16171b',
    'Team Magma': '#d32f2f',
    'Team Aqua': '#1565c0',
    'Team Galactic': '#00acc1',
    'Team Plasma': '#37474f',
    'Team Flare': '#e64a19',
    'Team Skull': '#6a1b9a',
    'Team Yell': '#f9a825',
    'Aether Foundation': '#00897b',
    'Macro Cosmos': '#2e7d32',
    'Team Star': '#5c6bc0',
    'Team Rainbow Rocket': '#7b1fa2',
    'Cipher': '#455a64',
    'Recherche': '#607d8b',
}
VILLAIN_TEAM_FALLBACK_COLOR = '#16171b'


def get_home_villains(limit=12):
    curated = HOMEPAGE_VILLAINS[: max(int(limit or 12), 1)]
    slugs = [item['slug'] for item in curated]
    if not slugs:
        return []
    rows_by_slug = {}
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f'''
                    SELECT
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.description,
                        c.biography,
                        c.first_appearance,
                        c.categories,
                        c.infobox,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.anime,
                        c.manga,
                        c.games,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        COALESCE(rg.sort_order, 999) AS region_order,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        COALESCE(quote_counts.quote_count, 0) AS quote_count,
                        sp.pokemon_id AS signature_pokemon_id,
                        sp.name AS signature_pokemon_slug,
                        sp.display_name AS signature_pokemon_display_name,
                        COALESCE(sp.official_artwork_path, sp.default_sprite_path, '') AS signature_pokemon_image,
                        sp.primary_type AS signature_pokemon_type1,
                        sp.secondary_type AS signature_pokemon_type2
                    FROM characters c
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN regions rg ON rg.id = c.region_id
                    LEFT JOIN pokemon sp ON sp.pokemon_id = c.signature_pokemon_id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS team_count
                        FROM character_teams
                        GROUP BY character_id
                    ) team_counts ON team_counts.character_id = c.id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS quote_count
                        FROM character_quotes
                        GROUP BY character_id
                    ) quote_counts ON quote_counts.character_id = c.id
                    WHERE c.slug IN ({_placeholders(len(slugs))})
                    ''',
                    slugs,
                )
                for row in cur.fetchall():
                    rows_by_slug[row.get('slug')] = row
    except Exception as exc:
        print(f'get_home_villains error: {exc}')
        return []
    cards = []
    for meta in curated:
        row = rows_by_slug.get(meta['slug'])
        if not row:
            continue
        card = build_character_card_from_row(row)
        team_label = meta.get('team', '')
        card['villain_team'] = team_label
        card['villain_role'] = meta.get('role', '')
        card['villain_color'] = VILLAIN_TEAM_COLORS.get(team_label, VILLAIN_TEAM_FALLBACK_COLOR)
        cards.append(card)
    return cards


def fetch_character_detail_payload(slug):
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        c.id,
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.gender,
                        c.age,
                        c.hometown,
                        c.description,
                        c.personality,
                        c.appearance,
                        c.biography,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        c.first_appearance,
                        c.anime,
                        c.manga,
                        c.games,
                        c.categories,
                        c.sections,
                        c.infobox,
                        c.raw_scraped,
                        cr.name AS role_name,
                        cr.slug AS role_slug,
                        rg.name AS region_name,
                        rg.slug AS region_slug,
                        rg.generation_key AS region_generation_key,
                        sp.pokemon_id AS signature_pokemon_id,
                        sp.name AS signature_pokemon_slug,
                        sp.display_name AS signature_pokemon_display_name,
                        COALESCE(sp.official_artwork_path, sp.default_sprite_path, '') AS signature_pokemon_image,
                        sp.primary_type AS signature_pokemon_type1,
                        sp.secondary_type AS signature_pokemon_type2,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        COALESCE(quote_counts.quote_count, 0) AS quote_count,
                        source.page_title AS source_page_title,
                        source.page_url AS source_page_url
                    FROM characters c
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN regions rg ON rg.id = c.region_id
                    LEFT JOIN pokemon sp ON sp.pokemon_id = c.signature_pokemon_id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS team_count
                        FROM character_teams
                        GROUP BY character_id
                    ) team_counts ON team_counts.character_id = c.id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS quote_count
                        FROM character_quotes
                        GROUP BY character_id
                    ) quote_counts ON quote_counts.character_id = c.id
                    LEFT JOIN character_sources source
                      ON source.id = (
                        SELECT cs.id
                        FROM character_sources cs
                        WHERE cs.character_id = c.id
                        ORDER BY (cs.updated_at IS NULL), cs.updated_at DESC, cs.id DESC
                        LIMIT 1
                    )
                    WHERE c.slug = %s
                    LIMIT 1
                    """,
                    (slug,),
                )
                row = cur.fetchone()
                if not row:
                    return None

                character_id = row['id']

                cur.execute(
                    f"""
                    SELECT alias, locale, alias_kind
                    FROM character_aliases
                    WHERE character_id = %s
                    ORDER BY alias{FR_COLLATION}
                    """,
                    (character_id,),
                )
                aliases = [dict(item) for item in cur.fetchall()]

                cur.execute(
                    """
                    SELECT quote_text, source_label
                    FROM character_quotes
                    WHERE character_id = %s
                    ORDER BY id
                    """,
                    (character_id,),
                )
                quotes = [dict(item) for item in cur.fetchall()]

                cur.execute(
                    f"""
                    SELECT
                        id,
                        team_key,
                        game_label,
                        battle_label,
                        location_label,
                        heading_path,
                        prize_text,
                        team_size,
                        notes
                    FROM character_teams
                    WHERE character_id = %s
                    ORDER BY
                        COALESCE(game_label, ''){FR_COLLATION},
                        COALESCE(battle_label, ''){FR_COLLATION},
                        COALESCE(location_label, ''){FR_COLLATION},
                        id
                    """,
                    (character_id,),
                )
                team_rows = [dict(item) for item in cur.fetchall()]

                cur.execute(
                    """
                    SELECT
                        m.id,
                        m.team_id,
                        m.slot,
                        m.pokemon_id,
                        m.pokemon_name,
                        m.pokemon_form_label,
                        m.gender,
                        m.level_text,
                        m.level_value,
                        m.held_item_name,
                        m.ability_name,
                        m.type1,
                        m.type2,
                        m.pokedex_number,
                        COALESCE(p.display_name, m.pokemon_name) AS pokemon_display_name,
                        p.name AS pokemon_slug,
                        COALESCE(p.official_artwork_path, p.default_sprite_path, '') AS pokemon_image
                    FROM character_team_members m
                    JOIN character_teams t ON t.id = m.team_id
                    LEFT JOIN pokemon p ON p.pokemon_id = m.pokemon_id
                    WHERE t.character_id = %s
                    ORDER BY t.id, m.slot, m.id
                    """,
                    (character_id,),
                )
                member_rows = [dict(item) for item in cur.fetchall()]

                cur.execute(
                    """
                    SELECT
                        mm.team_member_id,
                        mm.slot,
                        mm.move_name,
                        mm.move_type,
                        mm.move_category
                    FROM character_team_member_moves mm
                    JOIN character_team_members m ON m.id = mm.team_member_id
                    JOIN character_teams t ON t.id = m.team_id
                    WHERE t.character_id = %s
                    ORDER BY mm.team_member_id, mm.slot
                    """,
                    (character_id,),
                )
                move_rows = [dict(item) for item in cur.fetchall()]
    except Exception as exc:
        print(f"fetch_character_detail_payload error: {exc}")
        return None

    moves_by_member = {}
    for move_row in move_rows:
        member_moves = moves_by_member.setdefault(move_row['team_member_id'], [])
        move_type = normalize_character_type(move_row.get('move_type'))
        member_moves.append({
            'slot': move_row.get('slot'),
            'name': move_row.get('move_name') or '',
            'type': move_type,
            'category': (move_row.get('move_category') or '').lower(),
        })

    teams_by_id = {}
    game_filters = []
    for team_row in team_rows:
        game_label = localize_character_game_label(team_row.get('game_label') or '') or 'Autres'
        if game_label not in game_filters:
            game_filters.append(game_label)
        teams_by_id[team_row['id']] = {
            'id': team_row['id'],
            'team_key': team_row.get('team_key'),
            'game_label': game_label,
            'battle_label': localize_character_battle_label(team_row.get('battle_label') or ''),
            'location_label': localize_character_location(team_row.get('location_label') or ''),
            'heading_path': team_row.get('heading_path') or [],
            'prize_text': localize_character_text(team_row.get('prize_text') or ''),
            'team_size': int(team_row.get('team_size') or 0),
            'notes': localize_character_note(team_row.get('notes') or ''),
            'members': [],
        }

    for member_row in member_rows:
        member_types = [
            type_payload
            for type_payload in (
                normalize_character_type(member_row.get('type1')),
                normalize_character_type(member_row.get('type2')),
            )
            if type_payload
        ]
        team_entry = teams_by_id.get(member_row['team_id'])
        if not team_entry:
            continue
        team_entry['members'].append({
            'id': member_row['id'],
            'slot': int(member_row.get('slot') or 0),
            'pokemon_id': member_row.get('pokemon_id'),
            'pokedex_number': member_row.get('pokedex_number'),
            'pokemon_slug': member_row.get('pokemon_slug'),
            'pokemon_name': member_row.get('pokemon_name') or '',
            'display_name': member_row.get('pokemon_display_name') or member_row.get('pokemon_name') or '',
            'form_label': member_row.get('pokemon_form_label') or '',
            'gender': member_row.get('gender') or '',
            'level_text': member_row.get('level_text') or '',
            'level_value': member_row.get('level_value'),
            'held_item_name': member_row.get('held_item_name') or '',
            'ability_name': member_row.get('ability_name') or '',
            'types': member_types,
            'image': member_row.get('pokemon_image') or '',
            'link': f"/pokemon/{member_row['pokemon_slug']}" if member_row.get('pokemon_slug') else None,
            'moves': moves_by_member.get(member_row['id'], []),
        })

    signature = None
    theme = build_character_theme(
        row.get('signature_pokemon_type1'),
        row.get('signature_pokemon_type2'),
    )
    if row.get('signature_pokemon_slug') or row.get('signature_pokemon_display_name'):
        signature = {
            'id': row.get('signature_pokemon_id'),
            'name': row.get('signature_pokemon_slug'),
            'display_name': row.get('signature_pokemon_display_name') or humanize_resource_name(row.get('signature_pokemon_slug') or ''),
            'image': row.get('signature_pokemon_image') or '',
            'link': f"/pokemon/{row['signature_pokemon_slug']}" if row.get('signature_pokemon_slug') else None,
            'types': theme['types'],
        }

    raw_scraped = row.get('raw_scraped') or {}
    character_blob = raw_scraped.get('character', {}) if isinstance(raw_scraped, dict) else {}
    relations = character_blob.get('relations', [])
    localized_role = localize_character_role(
        row.get('role_name'),
        row.get('role_slug'),
        row.get('categories') or [],
        row.get('infobox') or {},
    )
    localized_first_appearance = localize_character_text(row.get('first_appearance') or '')
    localized_description = localize_character_text(row.get('description') or '')
    localized_personality = localize_character_text(row.get('personality') or '')
    localized_appearance = localize_character_text(row.get('appearance') or '')
    localized_biography = localize_character_text(row.get('biography') or '')
    signature_name = (signature or {}).get('display_name') or ''

    if character_text_needs_fallback(localized_description):
        localized_description = build_character_french_fallback(
            'description',
            localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            localized_role,
            row.get('region_name') or '',
            signature_name,
            localized_first_appearance,
            int(row.get('team_count') or 0),
        )
    if localized_personality and character_text_needs_fallback(localized_personality):
        localized_personality = build_character_french_fallback(
            'personality',
            localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            localized_role,
            row.get('region_name') or '',
            signature_name,
            localized_first_appearance,
            int(row.get('team_count') or 0),
        )
    if localized_appearance and character_text_needs_fallback(localized_appearance):
        localized_appearance = build_character_french_fallback(
            'appearance',
            localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            localized_role,
            row.get('region_name') or '',
            signature_name,
            localized_first_appearance,
            int(row.get('team_count') or 0),
        )
    if character_text_needs_fallback(localized_biography):
        localized_biography = build_character_french_fallback(
            'biography',
            localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            localized_role,
            row.get('region_name') or '',
            signature_name,
            localized_first_appearance,
            int(row.get('team_count') or 0),
        )

    return normalize_payload({
        'id': row.get('id'),
        'slug': row.get('slug'),
        'name': row.get('name'),
        'display_name': localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
        'role': localized_role,
        'role_slug': row.get('role_slug') or '',
        'region': row.get('region_name') or '',
        'region_slug': row.get('region_slug') or '',
        'gender': localize_character_gender(row.get('gender') or ''),
        'age': row.get('age'),
        'hometown': row.get('hometown') or '',
        'description': localized_description,
        'personality': localized_personality,
        'appearance': localized_appearance,
        'biography': localized_biography,
        'image': pick_character_image(row, prefer_artwork=True),
        'portrait': pick_character_image(row, prefer_artwork=False),
        'first_appearance': localized_first_appearance,
        'anime': bool(row.get('anime')),
        'manga': bool(row.get('manga')),
        'games': bool(row.get('games')),
        'categories': row.get('categories') or [],
        'sections': row.get('sections') or {},
        'infobox': row.get('infobox') or {},
        'team_count': int(row.get('team_count') or 0),
        'quote_count': int(row.get('quote_count') or 0),
        'aliases': aliases,
        'quotes': [
            {
                'quote_text': localize_character_text(item.get('quote_text') or ''),
                'source_label': localize_character_text(item.get('source_label') or ''),
            }
            for item in quotes
        ],
        'signature_pokemon': signature,
        'theme': theme,
        'teams': list(teams_by_id.values()),
        'game_filters': game_filters,
        'relations': relations if isinstance(relations, list) else [],
        'generation_number': generation_number_from_name(row.get('region_generation_key')),
        'generation_logo': get_generation_logo_path(generation_number_from_name(row.get('region_generation_key'))),
        'source': {
            'page_title': row.get('source_page_title') or '',
            'page_url': row.get('source_page_url') or '',
        },
    })


# Noms français de l'anime -> noms (anglais) utilisés dans la base
FR_CHARACTER_NAMES = {
    'sacha': 'Ash', 'ondine': 'Misty', 'pierre': 'Brock', 'regis': 'Gary',
    'flora': 'May', 'aurore': 'Dawn', 'lem': 'Clemont', 'clem': 'Bonnie',
    'jacky': 'Tracey', 'pierre-alexandre': 'Gary', 'chen': 'Oak', 'professeur chen': 'Oak',
    'samuel chen': 'Oak', 'agatha': 'Agatha', 'olga': 'Lorelei', 'peter': 'Lance',
    'morgane': 'Sabrina', 'erika': 'Erika', 'auguste': 'Blaine', 'koga': 'Koga',
    'major bob': 'Lt. Surge', 'giovanni': 'Giovanni', 'joelle': 'Joy', 'jenny': 'Jenny',
    'goh': 'Goh', 'chloe': 'Chloe', 'liko': 'Liko', 'roy': 'Roy',
}


def _fr_character_alias(query):
    folded = fold_search_text(query).strip()
    if len(folded) < 3:
        return None
    for fr_name, en_name in FR_CHARACTER_NAMES.items():
        if fr_name.startswith(folded):
            return en_name
    return None


def build_character_search_results(query, limit=6):
    q = str(query or '').strip()
    if not q:
        return []

    pattern = f"%{q}%"
    alias = _fr_character_alias(q)
    alias_pattern = f"{alias}%" if alias else pattern
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT
                        c.slug,
                        c.name,
                        COALESCE(c.display_name, c.name) AS display_name,
                        c.image_url,
                        c.official_artwork_url,
                        c.image_local_path,
                        c.official_artwork_local_path,
                        cr.name AS role_name,
                        rg.name AS region_name,
                        COALESCE(team_counts.team_count, 0) AS team_count,
                        CASE
                            WHEN LOWER(c.slug) = LOWER(%s) THEN 0
                            WHEN LOWER(COALESCE(c.display_name, c.name)) = LOWER(%s) THEN 1
                            WHEN LOWER(c.name) = LOWER(%s) THEN 2
                            ELSE 3
                        END AS rank_order
                    FROM characters c
                    LEFT JOIN character_roles cr ON cr.id = c.role_id
                    LEFT JOIN regions rg ON rg.id = c.region_id
                    LEFT JOIN (
                        SELECT character_id, COUNT(*) AS team_count
                        FROM character_teams
                        GROUP BY character_id
                    ) team_counts ON team_counts.character_id = c.id
                    WHERE
                        unaccent(c.slug) ILIKE unaccent(%s)
                        OR unaccent(c.name) ILIKE unaccent(%s)
                        OR unaccent(COALESCE(c.display_name, c.name)) ILIKE unaccent(%s)
                        OR c.name ILIKE %s
                        OR EXISTS (
                            SELECT 1
                            FROM character_aliases ca
                            WHERE ca.character_id = c.id
                              AND unaccent(ca.alias) ILIKE unaccent(%s)
                        )
                    ORDER BY rank_order, COALESCE(team_counts.team_count, 0) DESC, COALESCE(c.display_name, c.name){FR_COLLATION}
                    LIMIT %s
                    """,
                    (q, q, q, pattern, pattern, pattern, alias_pattern, pattern, limit),
                )
                rows = cur.fetchall()
    except Exception as exc:
        print(f"build_character_search_results error: {exc}")
        return []

    results = []
    for row in rows:
        results.append({
            'entity': 'character',
            'slug': row.get('slug'),
            'name': row.get('name'),
            'display_name': localize_character_name(row.get('display_name') or row.get('name'), row.get('slug')),
            'route': f"/personnage/{row.get('slug')}",
            'image': pick_character_image(row, prefer_artwork=True),
            'role': localize_character_role(row.get('role_name'), ''),
            'region': row.get('region_name') or '',
            'team_count': int(row.get('team_count') or 0),
        })
    return results


def select_primary_character_team(teams):
    team_list = list(teams or [])
    if not team_list:
        return None

    def team_score(team):
        members = list(team.get('members') or [])
        size = len(members) or int(team.get('team_size') or 0)
        has_battle = 0 if team.get('battle_label') else 1
        has_named_game = 0 if team.get('game_label') and team.get('game_label') != 'Autres' else 1
        return (
            -size,
            has_battle,
            has_named_game,
            str(team.get('game_label') or ''),
            str(team.get('battle_label') or ''),
            int(team.get('id') or 0),
        )

    return sorted(team_list, key=team_score)[0]


def build_character_compare_payload(slug):
    character = fetch_character_detail_payload(slug)
    if not character:
        return None

    teams = list(character.get('teams') or [])
    primary_team = select_primary_character_team(teams)
    primary_members = list((primary_team or {}).get('members') or [])

    return normalize_payload({
        'slug': character.get('slug'),
        'name': character.get('name'),
        'display_name': character.get('display_name') or character.get('name'),
        'role': character.get('role') or 'Personnage',
        'region': character.get('region') or '',
        'image': character.get('image') or character.get('portrait') or '',
        'description_excerpt': truncate_copy(character.get('description') or character.get('biography') or '', 180),
        'signature_pokemon': character.get('signature_pokemon'),
        'theme': character.get('theme') or {},
        'team_count': int(character.get('team_count') or 0),
        'quote_count': int(character.get('quote_count') or 0),
        'games': bool(character.get('games')),
        'anime': bool(character.get('anime')),
        'manga': bool(character.get('manga')),
        'primary_team': {
            'team_key': primary_team.get('team_key'),
            'game_label': primary_team.get('game_label') or '',
            'battle_label': primary_team.get('battle_label') or '',
            'location_label': primary_team.get('location_label') or '',
            'notes': primary_team.get('notes') or '',
            'team_size': len(primary_members) or int(primary_team.get('team_size') or 0),
            'members': [
                {
                    'slot': member.get('slot'),
                    'pokedex_number': member.get('pokedex_number'),
                    'pokemon_slug': member.get('pokemon_slug'),
                    'display_name': member.get('display_name') or member.get('pokemon_name') or '',
                    'image': member.get('image') or '',
                    'link': member.get('link'),
                    'types': member.get('types') or [],
                }
                for member in primary_members
            ],
        } if primary_team else None,
    })
