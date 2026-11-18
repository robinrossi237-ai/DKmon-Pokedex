"""PostgreSQL-only sync helper; use DKMON_DB=postgres and requirements-postgres.txt."""

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import hashlib
import json
import re
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass
from html import unescape
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin

import requests
from psycopg2.extras import Json

from config import API_SERVER_DIR, bootstrap_env, slugify_name
from database import get_conn, init_db

bootstrap_env()

BULBAPEDIA_API = "https://bulbapedia.bulbagarden.net/w/api.php"
BULBAPEDIA_BASE = "https://bulbapedia.bulbagarden.net"
DEFAULT_OUTPUT_DIR = API_SERVER_DIR / "data" / "bulbapedia" / "characters"
DEFAULT_CRAWL_DELAY = 5.0
DEFAULT_TIMEOUT = 30
MAX_SECTION_CHARS = 2_500
MAX_GALLERY_IMAGES = 120

REGION_NAMES = (
    "Kanto",
    "Johto",
    "Hoenn",
    "Sinnoh",
    "Unova",
    "Kalos",
    "Alola",
    "Galar",
    "Paldea",
    "Hisui",
    "Orre",
    "Fiore",
    "Almia",
    "Oblivia",
    "Pasio",
    "Ransei",
)

DEFAULT_CHARACTER_CATEGORIES = (
    "Champions",
    "Gym Leaders",
    "Elite Four",
    "Professors",
    "Rivals",
    "Frontier Brains",
    "Trial Captains",
    "Kahunas",
    "Villains",
    "Player characters",
)

ROLE_CATEGORY_RULES = (
    ("champions", "Champion"),
    ("gym leaders", "Gym Leader"),
    ("elite four", "Elite Four"),
    ("professors", "Professor"),
    ("rivals", "Rival"),
    ("frontier brains", "Frontier Brain"),
    ("trial captains", "Trial Captain"),
    ("kahunas", "Kahuna"),
    ("team rocket members", "Villain"),
    ("villains", "Villain"),
    ("player characters", "Player"),
)

INFOBOX_ROLE_KEYS = (
    "role",
    "class",
    "trainerclass",
    "title",
    "occupation",
    "trainer",
)

INFOBOX_REGION_KEYS = (
    "region",
    "hometown",
    "home",
    "city",
)

IMAGE_FIELD_KEYS = (
    "image",
    "img",
    "art",
    "artwork",
    "sprite",
)

ALIAS_KEYS = (
    "jname",
    "tmname",
    "romanizedname",
    "realname",
    "alias",
    "name",
)

RELATION_KEYS = (
    "relatives",
    "family",
    "friends",
    "companions",
    "counterpart",
)

GAME_CODE_MAP = {
    "DP": "Pokemon Diamond and Pearl",
    "PT": "Pokemon Platinum",
    "HGSS": "Pokemon HeartGold and SoulSilver",
    "BW": "Pokemon Black and White",
    "B2W2": "Pokemon Black 2 and White 2",
    "SM": "Pokemon Sun and Moon",
    "USUM": "Pokemon Ultra Sun and Ultra Moon",
    "SMUSUM": "Pokemon Sun, Moon, Ultra Sun and Ultra Moon",
    "BDSP": "Pokemon Brilliant Diamond and Shining Pearl",
    "SV": "Pokemon Scarlet and Violet",
    "XY": "Pokemon X and Y",
    "ORAS": "Pokemon Omega Ruby and Alpha Sapphire",
    "LGPE": "Pokemon Let's Go, Pikachu! and Let's Go, Eevee!",
    "LA": "Pokemon Legends: Arceus",
}

REGIONAL_PREFIX_FORMS = {
    "alolan": "Alola",
    "galarian": "Galar",
    "hisuian": "Hisui",
    "paldean": "Paldea",
}

NEGATIVE_CHARACTER_CATEGORY_KEYWORDS = (
    "terminology",
    "trainer classes",
    "game mechanics",
    "locations",
    "lists",
)

GENERIC_CHARACTER_TITLES = {
    "pokemon champion",
    "gym leader",
    "elite four",
    "pokemon professor",
    "rival",
    "villain",
}


@dataclass
class BulbapediaPage:
    title: str
    slug: str
    display_title: str
    page_url: str
    html: str
    wikitext: str
    categories: list[str]
    sections: list[dict]
    fetched_at: str


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "DKmon-Pokedex/1.0 (Bulbapedia character sync; contact: local-dev)",
            "Accept": "application/json",
        }
    )
    return session


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def clean_text(value: str) -> str:
    text = unescape(value or "")
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def fold_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    ascii_only = "".join(char for char in normalized if not unicodedata.combining(char))
    return ascii_only.replace("_", " ").lower()


def normalize_unknown_prefix(value: str) -> str:
    text = value or ""
    text = re.sub(r"^Unknown(?=[A-Z])", "", text)
    return clean_text(text)


def clean_template_value(value: str) -> str:
    text = clean_text(value)
    if text.lower() in {"yes", "no"}:
        return ""
    if len(text) == 1 and text.lower() in {"s", "p", "m"}:
        return ""
    return text


def normalize_template_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold_text(value)).strip()


def strip_html_tags(fragment: str) -> str:
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", fragment, flags=re.I | re.S)
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<sup\b[^>]*class=\"reference\"[^>]*>.*?</sup>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</p>", "\n\n", text, flags=re.I)
    text = re.sub(r"</li>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return clean_text(text)


def split_top_level(content: str, delimiter: str = "|") -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    curly_depth = 0
    square_depth = 0
    i = 0
    while i < len(content):
        if content.startswith("{{", i):
            curly_depth += 1
            current.append("{{")
            i += 2
            continue
        if content.startswith("}}", i) and curly_depth > 0:
            curly_depth -= 1
            current.append("}}")
            i += 2
            continue
        if content.startswith("[[", i):
            square_depth += 1
            current.append("[[")
            i += 2
            continue
        if content.startswith("]]", i) and square_depth > 0:
            square_depth -= 1
            current.append("]]")
            i += 2
            continue
        if content[i] == delimiter and curly_depth == 0 and square_depth == 0:
            parts.append("".join(current))
            current = []
            i += 1
            continue
        current.append(content[i])
        i += 1

    parts.append("".join(current))
    return parts


def template_block_to_text(block: str) -> str:
    inner = block[2:-2] if block.startswith("{{") and block.endswith("}}") else block
    parts = split_top_level(inner)
    if not parts:
        return ""

    template_name = normalize_template_name(parts[0])
    positional: list[str] = []
    for part in parts[1:]:
        if "=" in part:
            continue
        positional.append(part.strip())

    if template_name == "player":
        return "player"
    if template_name == "pdollar":
        return "P$"
    if template_name == "rt" and positional:
        route_no = clean_text(positional[0])
        return f"Route {route_no}".strip()
    if template_name == "hm" and positional:
        number = clean_text(positional[0])
        move = clean_text(positional[1]) if len(positional) > 1 else ""
        return clean_text(f"HM {number} {move}")

    cleaned = []
    for raw in positional:
        value = clean_template_value(raw)
        if value:
            cleaned.append(value)

    for candidate in reversed(cleaned):
        if candidate:
            return candidate
    return cleaned[0] if cleaned else ""


def strip_wiki_markup(value: str) -> str:
    text = value or ""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.I | re.S)
    text = re.sub(r"<ref[^/]*/>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = text.replace("{{!}}", "|")

    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"\{\{([^{}]+)\}\}", lambda match: template_block_to_text(match.group(0)), text)

    text = re.sub(r"\[\[([^|\]]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]#]+)(?:#[^\]]+)?\]\]", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"\{\{[^{}]+\}\}", " ", text)
    return clean_text(text)


def extract_file_name(value: str) -> str | None:
    if not value:
        return None

    match = re.search(r"\[\[(?:File|Image):([^|\]]+)", value, flags=re.I)
    if match:
        return clean_text(match.group(1))

    match = re.search(r"([A-Za-z0-9 _().,'-]+\.(?:png|jpg|jpeg|gif|svg|webp))", value, flags=re.I)
    if match:
        return clean_text(match.group(1))

    return None


def extract_intro_paragraphs(html: str) -> list[str]:
    content = html
    first_h2 = re.search(r"<h2\b", content, flags=re.I)
    if first_h2:
        content = content[: first_h2.start()]

    paragraphs = []
    for match in re.finditer(r"<p\b[^>]*>(.*?)</p>", content, flags=re.I | re.S):
        text = strip_html_tags(match.group(1))
        if text:
            paragraphs.append(text)
    return paragraphs


def extract_sections_from_html(html: str) -> dict[str, str]:
    headings = list(
        re.finditer(
            r"<h([23])\b[^>]*>.*?<span[^>]*class=\"mw-headline\"[^>]*>(.*?)</span>.*?</h\1>",
            html,
            flags=re.I | re.S,
        )
    )
    sections: dict[str, str] = {}
    for index, heading in enumerate(headings):
        title = strip_html_tags(heading.group(2))
        if not title:
            continue
        start = heading.end()
        end = headings[index + 1].start() if index + 1 < len(headings) else len(html)
        body = html[start:end]
        body = re.sub(r"<table\b[^>]*>.*?</table>", " ", body, flags=re.I | re.S)
        text = strip_html_tags(body)
        if text:
            sections[title] = text[:MAX_SECTION_CHARS]
    return sections


def extract_infobox_image_url(html: str) -> str | None:
    match = re.search(
        r"<table\b[^>]*>.*?<img[^>]+src=\"([^\"]+)\"",
        html,
        flags=re.I | re.S,
    )
    if not match:
        return None

    src = unescape(match.group(1))
    if src.startswith("//"):
        return f"https:{src}"
    return urljoin(BULBAPEDIA_BASE, src)


def extract_infobox_templates(wikitext: str) -> list[dict]:
    templates = []
    for template in iter_top_level_templates(wikitext):
        template_name = clean_text(template["name"])
        if "infobox" not in normalize_template_name(template_name):
            if templates:
                break
            continue

        clean_args = {}
        for key, value in template["args"].items():
            cleaned = strip_wiki_markup(value)
            if cleaned:
                clean_args[key] = cleaned

        templates.append(
            {
                "name": template_name,
                "args": clean_args,
                "raw_args": template["args"],
            }
        )
    return templates


def merge_infobox_args(infobox_templates: list[dict]) -> tuple[dict[str, str], dict[str, str]]:
    merged_clean: dict[str, str] = {}
    merged_raw: dict[str, str] = {}
    for template in infobox_templates:
        for key, value in template["args"].items():
            if key not in merged_clean and value:
                merged_clean[key] = value
        for key, value in template["raw_args"].items():
            if key not in merged_raw and value:
                merged_raw[key] = value
    return merged_clean, merged_raw


def infer_role(categories: Iterable[str], infobox: dict[str, str]) -> str | None:
    category_text = fold_text(" | ".join(categories))
    for keyword, role_name in ROLE_CATEGORY_RULES:
        if fold_text(keyword) in category_text:
            return role_name

    for key in INFOBOX_ROLE_KEYS:
        raw = infobox.get(key)
        if raw:
            return canonicalize_role(strip_wiki_markup(raw))
    return None


def infer_region(categories: Iterable[str], infobox: dict[str, str]) -> str | None:
    for key in INFOBOX_REGION_KEYS:
        raw = infobox.get(key)
        if not raw:
            continue
        text = normalize_unknown_prefix(strip_wiki_markup(raw))
        for region_name in REGION_NAMES:
            if fold_text(region_name) in fold_text(text):
                return region_name

    joined = fold_text(" | ".join(categories))
    for region_name in REGION_NAMES:
        if fold_text(region_name) in joined:
            return region_name
    return None


def infer_gender(infobox: dict[str, str], categories: Iterable[str]) -> str | None:
    gender = strip_wiki_markup(infobox.get("gender", ""))
    if gender:
        return gender

    joined = fold_text(" | ".join(categories))
    if "female characters" in joined:
        return "Female"
    if "male characters" in joined:
        return "Male"
    return None


def infer_age(infobox: dict[str, str]) -> int | None:
    for key in ("age", "years", "ageyears"):
        raw = infobox.get(key)
        if not raw:
            continue
        text = strip_wiki_markup(raw)
        match = re.search(r"\d+", text)
        if match:
            return int(match.group(0))
    return None


def infer_hometown(infobox: dict[str, str]) -> str | None:
    for key in ("hometown", "home", "city", "town", "birthplace"):
        raw = infobox.get(key)
        if raw:
            value = normalize_unknown_prefix(strip_wiki_markup(raw))
            if value:
                return value
    return None


def extract_aliases(infobox: dict[str, str], display_name: str) -> list[str]:
    aliases: list[str] = []
    seen: set[str] = set()
    main_name = fold_text(display_name)
    for key in ALIAS_KEYS:
        raw = infobox.get(key)
        if not raw:
            continue
        value = strip_wiki_markup(raw)
        normalized = fold_text(value)
        if value and normalized not in seen and normalized != main_name:
            aliases.append(value)
            seen.add(normalized)
    return aliases


def get_section_text(sections: dict[str, str], candidates: Iterable[str]) -> str:
    indexed = [(title, fold_text(title)) for title in sections]
    for candidate in candidates:
        needle = fold_text(candidate)
        for title, folded_title in indexed:
            if folded_title == needle or needle in folded_title:
                return sections[title]
    return ""


def extract_quotes(sections: dict[str, str]) -> list[str]:
    quotes: list[str] = []
    for title, body in sections.items():
        if "quote" not in fold_text(title):
            continue
        for line in re.split(r"[\n•]+", body):
            line = clean_text(line)
            if len(line) >= 12:
                quotes.append(line)
    return quotes[:20]


def infer_media_flags(categories: Iterable[str]) -> tuple[bool, bool, bool]:
    joined = fold_text(" | ".join(categories))
    anime = "anime" in joined
    manga = "manga" in joined
    games = "game" in joined or not anime or not manga
    return anime, manga, games


def extract_team_hints(sections: dict[str, str]) -> list[dict]:
    hints = []
    for title, body in sections.items():
        lowered = fold_text(title)
        if "pokemon" in lowered or "team" in lowered or "party" in lowered:
            hints.append(
                {
                    "section": title,
                    "excerpt": body[:500],
                }
            )
    return hints[:10]


def build_official_artwork_ref(infobox: dict[str, str]) -> str | None:
    for key in IMAGE_FIELD_KEYS:
        raw = infobox.get(key)
        file_name = extract_file_name(raw or "")
        if file_name:
            return f"bulbapedia-file:{file_name}"
    return None


def parse_wikitext_headings(wikitext: str) -> list[dict]:
    headings = []
    for match in re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", wikitext, flags=re.M):
        title = strip_wiki_markup(match.group(2))
        if not title:
            continue
        headings.append(
            {
                "level": len(match.group(1)),
                "title": title,
                "start": match.start(),
            }
        )
    return headings


def parse_template_block(block: str) -> dict:
    inner = block[2:-2]
    parts = split_top_level(inner)
    name = clean_text(parts[0]) if parts else ""
    args: dict[str, str] = {}
    positional: list[str] = []

    positional_index = 1
    for part in parts[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            key = clean_text(key).lower().replace(" ", "_")
            if key:
                args[key] = value.strip()
        else:
            positional.append(part.strip())
            args[str(positional_index)] = part.strip()
            positional_index += 1

    return {
        "name": name,
        "args": args,
        "positional": positional,
        "raw": block,
    }


def iter_top_level_templates(wikitext: str) -> list[dict]:
    templates = []
    depth = 0
    start = None
    i = 0

    while i < len(wikitext) - 1:
        if wikitext.startswith("{{", i):
            if depth == 0:
                start = i
            depth += 1
            i += 2
            continue

        if wikitext.startswith("}}", i) and depth > 0:
            depth -= 1
            i += 2
            if depth == 0 and start is not None:
                block = wikitext[start:i]
                parsed = parse_template_block(block)
                parsed["start"] = start
                parsed["end"] = i
                templates.append(parsed)
                start = None
            continue

        i += 1

    return templates


def clean_int(value: str | None) -> int | None:
    text = clean_text(value or "")
    match = re.search(r"\d+", text)
    if match:
        return int(match.group(0))
    return None


def normalize_gender(value: str | None) -> str | None:
    text = fold_text(strip_wiki_markup(value or ""))
    if text in {"female", "f"}:
        return "Female"
    if text in {"male", "m"}:
        return "Male"
    raw = strip_wiki_markup(value or "")
    return raw or None


def normalize_form_label(raw_form: str | None) -> str | None:
    text = strip_wiki_markup(raw_form or "")
    text = text.lstrip("-").strip()
    if not text:
        return None

    normalized = {
        "alolan": "Alola",
        "galarian": "Galar",
        "hisuian": "Hisui",
        "paldean": "Paldea",
        "gigantamax": "Gmax",
        "gmax": "Gmax",
    }.get(fold_text(text))
    return normalized or clean_text(text)


def split_pokemon_name_and_form(raw_name: str | None, raw_form: str | None) -> tuple[str, str | None]:
    name = strip_wiki_markup(raw_name or "")
    form_label = normalize_form_label(raw_form)
    lowered = fold_text(name)

    for prefix, normalized_form in REGIONAL_PREFIX_FORMS.items():
        token = f"{prefix} "
        if lowered.startswith(token):
            name = name[len(token):].strip()
            form_label = form_label or normalized_form
            lowered = fold_text(name)
            break

    if lowered.startswith("mega "):
        suffix = name[5:].strip()
        if suffix.endswith(" X") or suffix.endswith(" Y"):
            form_label = form_label or f"Mega {suffix[-1]}"
            name = suffix[:-2].strip()
        else:
            form_label = form_label or "Mega"
            name = suffix
    elif lowered.startswith("gigantamax "):
        name = name[len("gigantamax "):].strip()
        form_label = form_label or "Gmax"
    elif lowered.startswith("totem "):
        name = name[len("totem "):].strip()
        form_label = form_label or "Totem"

    return clean_text(name), form_label


def normalize_lookup_suffix(form_label: str) -> list[str]:
    slug = slugify_name(form_label)
    suffixes = [slug]

    form_map = {
        "alola": ["alola"],
        "galar": ["galar"],
        "hisui": ["hisui"],
        "paldea": ["paldea"],
        "gmax": ["gmax"],
        "mega": ["mega"],
        "mega-x": ["mega-x", "mega"],
        "mega-y": ["mega-y", "mega"],
        "west": ["west", "west-sea"],
        "west-sea": ["west-sea", "west"],
        "east": ["east", "east-sea"],
        "east-sea": ["east-sea", "east"],
        "therian": ["therian"],
        "incarnate": ["incarnate"],
        "origin": ["origin"],
        "altered": ["altered"],
        "totem": ["totem"],
        "female": ["female"],
        "male": ["male"],
        "midday": ["midday"],
        "midnight": ["midnight"],
        "dusk": ["dusk"],
    }
    for candidate in form_map.get(slug, []):
        if candidate not in suffixes:
            suffixes.append(candidate)
    return suffixes


def pokemon_name_candidates(pokemon_name: str, form_label: str | None) -> list[str]:
    base_slug = slugify_name(pokemon_name)
    candidates = [base_slug]

    if form_label:
        for suffix in normalize_lookup_suffix(form_label):
            candidate = f"{base_slug}-{suffix}"
            if candidate not in candidates:
                candidates.insert(0, candidate)

    return candidates


def normalize_game_label(value: str | None) -> str | None:
    text = strip_wiki_markup(value or "")
    if not text:
        return None

    normalized = GAME_CODE_MAP.get(text.upper().replace(" ", ""))
    return normalized or text


def extract_gallery_images(wikitext: str, limit: int = MAX_GALLERY_IMAGES) -> list[str]:
    images = []
    seen = set()
    for match in re.finditer(r"\[\[(?:File|Image):([^|\]]+)", wikitext, flags=re.I):
        file_name = clean_text(match.group(1))
        if not file_name:
            continue
        ref = f"bulbapedia-file:{file_name}"
        if ref in seen:
            continue
        seen.add(ref)
        images.append(ref)
        if len(images) >= limit:
            break
    return images


def extract_relations(infobox: dict[str, str]) -> list[dict]:
    relations = []
    seen = set()
    for key in RELATION_KEYS:
        raw = infobox.get(key)
        if not raw:
            continue

        for part in re.split(r"<br\s*/?>|\n", raw, flags=re.I):
            text = strip_wiki_markup(part)
            if not text:
                continue

            relation_type = None
            match = re.search(r"\(([^)]+)\)", text)
            if match:
                relation_type = clean_text(match.group(1))
                name = clean_text(text[: match.start()])
            else:
                name = text

            key_value = (fold_text(name), fold_text(relation_type or ""))
            if name and key_value not in seen:
                seen.add(key_value)
                relations.append(
                    {
                        "name": name,
                        "relation": relation_type,
                    }
                )
    return relations


def infer_first_appearance(infobox: dict[str, str], sections: dict[str, str]) -> str:
    for key in ("debut", "games", "series"):
        value = strip_wiki_markup(infobox.get(key, ""))
        if value:
            return value[:500]

    history = get_section_text(sections, ("History", "Role"))
    return history[:500] if history else ""


def infer_battle_theme(sections: dict[str, str]) -> str | None:
    music = get_section_text(sections, ("Music",))
    if not music:
        return None

    match = re.search(r"Battle!\s*\([^)]+\)", music)
    if match:
        return clean_text(match.group(0))

    first_sentence = music.split(".")[0].strip()
    return first_sentence[:200] if first_sentence else None


def parse_team_member_template(args: dict[str, str], slot: int) -> dict | None:
    base_name = args.get("pokemon") or args.get("name")
    if not base_name:
        return None

    pokemon_name, form_label = split_pokemon_name_and_form(base_name, args.get("form"))
    if not pokemon_name:
        return None

    moves = []
    for move_slot in range(1, 5):
        move_name = strip_wiki_markup(args.get(f"move{move_slot}", ""))
        if not move_name:
            continue
        moves.append(
            {
                "slot": move_slot,
                "move_name": move_name,
                "move_type": strip_wiki_markup(args.get(f"move{move_slot}type", "")) or None,
                "move_category": strip_wiki_markup(args.get(f"move{move_slot}cat", "")) or None,
            }
        )

    level_text = strip_wiki_markup(args.get("level", ""))
    return {
        "slot": slot,
        "pokemon_name": pokemon_name,
        "pokemon_form_label": form_label,
        "gender": normalize_gender(args.get("gender")),
        "level_text": level_text or None,
        "level_value": clean_int(level_text),
        "held_item_name": strip_wiki_markup(args.get("held") or args.get("item") or args.get("helditem") or "") or None,
        "ability_name": strip_wiki_markup(args.get("ability", "")) or None,
        "type1": strip_wiki_markup(args.get("type1", "")) or None,
        "type2": strip_wiki_markup(args.get("type2", "")) or None,
        "pokedex_number": clean_int(args.get("ndex")),
        "moves": moves,
        "raw_payload": {
            key: strip_wiki_markup(value) if isinstance(value, str) else value
            for key, value in args.items()
        },
    }


def build_team_record(page_slug: str, team_index: int, party_args: dict[str, str], heading_path: list[str]) -> dict:
    game_label = normalize_game_label(party_args.get("game"))
    if not game_label:
        for item in reversed(heading_path):
            if fold_text(item) != "pokemon":
                game_label = item
                break

    battle_label = strip_wiki_markup(party_args.get("class", "")) or None
    location_label = strip_wiki_markup(party_args.get("locationname") or party_args.get("location") or "") or None
    prize_text = strip_wiki_markup(party_args.get("prize", "")) or None

    label_seed = game_label or battle_label or location_label or f"team-{team_index}"
    team_key = f"{page_slug}-{team_index:03d}-{slugify_name(label_seed)}"

    return {
        "team_key": team_key,
        "game_label": game_label,
        "battle_label": battle_label,
        "location_label": location_label,
        "heading_path": heading_path,
        "prize_text": prize_text,
        "team_size": clean_int(party_args.get("pokemon")),
        "notes": strip_wiki_markup(party_args.get("classlink", "")) or None,
        "members": [],
        "raw_payload": {
            "party": {
                key: strip_wiki_markup(value) if isinstance(value, str) else value
                for key, value in party_args.items()
            },
            "heading_path": heading_path,
        },
    }


def parse_character_teams(page: BulbapediaPage) -> list[dict]:
    headings = parse_wikitext_headings(page.wikitext)
    templates = iter_top_level_templates(page.wikitext)

    current_headings: list[str] = []
    heading_index = 0
    team_index = 0
    teams: list[dict] = []

    i = 0
    while i < len(templates):
        template = templates[i]
        while heading_index < len(headings) and headings[heading_index]["start"] < template["start"]:
            heading = headings[heading_index]
            depth = max(0, heading["level"] - 2)
            current_headings = current_headings[:depth]
            current_headings.append(heading["title"])
            heading_index += 1

        template_name = normalize_template_name(template["name"])
        if template_name != "party":
            i += 1
            continue

        team_index += 1
        team = build_team_record(page.slug, team_index, template["args"], list(current_headings))
        i += 1
        slot = 1

        while i < len(templates):
            child = templates[i]
            child_name = normalize_template_name(child["name"])
            if child_name == "party end":
                break
            if child_name in {"pokemon", "pokemon link"}:
                member = parse_team_member_template(child["args"], slot)
                if member:
                    team["members"].append(member)
                    slot += 1
            i += 1

        if team["members"]:
            team["team_size"] = len(team["members"])
            teams.append(team)

        if i < len(templates) and normalize_template_name(templates[i]["name"]) == "party end":
            i += 1

    return teams


def infer_signature_pokemon(teams: list[dict]) -> dict | None:
    if not teams:
        return None

    counter: Counter = Counter()
    last_slot_bonus: Counter = Counter()
    exemplar: dict[tuple[str, str | None], dict] = {}

    for team in teams:
        if not team.get("members"):
            continue
        for member in team["members"]:
            key = (member["pokemon_name"], member.get("pokemon_form_label"))
            counter[key] += 1
            exemplar[key] = member
        last_member = team["members"][-1]
        last_key = (last_member["pokemon_name"], last_member.get("pokemon_form_label"))
        last_slot_bonus[last_key] += 1

    if not counter:
        return None

    best_key = max(counter, key=lambda key: (counter[key], last_slot_bonus[key], key[0]))
    best_member = exemplar[best_key]
    return {
        "name": best_member["pokemon_name"],
        "form": best_member.get("pokemon_form_label"),
    }


def canonicalize_role(value: str | None) -> str | None:
    text = clean_text(value or "")
    lowered = fold_text(text)
    if not lowered:
        return None
    if lowered in {"no", "yes"}:
        return None

    role_rules = (
        ("champion", "Champion"),
        ("elite four", "Elite Four"),
        ("gym leader", "Gym Leader"),
        ("frontier brain", "Frontier Brain"),
        ("tower tycoon", "Frontier Brain"),
        ("factory head", "Frontier Brain"),
        ("dome ace", "Frontier Brain"),
        ("palace maven", "Frontier Brain"),
        ("pike queen", "Frontier Brain"),
        ("hall matron", "Frontier Brain"),
        ("castle valet", "Frontier Brain"),
        ("arcade star", "Frontier Brain"),
        ("pyramid king", "Frontier Brain"),
        ("brain", "Frontier Brain"),
        ("trial captain", "Trial Captain"),
        ("captain", "Trial Captain"),
        ("kahuna", "Kahuna"),
        ("professor", "Professor"),
        ("rival", "Rival"),
        ("villain", "Villain"),
        ("team rocket", "Villain"),
        ("team star", "Villain"),
        ("player", "Player"),
    )
    for keyword, canonical in role_rules:
        if keyword in lowered:
            return canonical
    return text


def is_likely_character_page(normalized: dict, page: BulbapediaPage) -> bool:
    character = normalized["character"]
    categories = [fold_text(item) for item in page.categories]
    title = fold_text(page.title)

    has_character_category = any("characters" in category for category in categories)
    has_structured_signals = any(
        (
            character.get("teams"),
            character.get("region"),
            character.get("hometown"),
            character.get("relations"),
            character.get("image"),
        )
    )
    has_negative_category = any(
        keyword in category
        for category in categories
        for keyword in NEGATIVE_CHARACTER_CATEGORY_KEYWORDS
    )

    if title in GENERIC_CHARACTER_TITLES:
        return False
    if title.startswith("pokemon ") and has_negative_category and not has_structured_signals:
        return False
    if has_negative_category and not has_character_category and not has_structured_signals:
        return False
    return has_character_category or has_structured_signals


class BulbapediaClient:
    def __init__(self, delay_seconds: float, timeout: int):
        self.delay_seconds = delay_seconds
        self.timeout = timeout
        self.last_request_at = 0.0
        self.session = build_session()

    def _wait(self) -> None:
        elapsed = time.monotonic() - self.last_request_at
        if elapsed < self.delay_seconds:
            time.sleep(self.delay_seconds - elapsed)

    def _get(self, params: dict) -> dict:
        self._wait()
        response = self.session.get(
            BULBAPEDIA_API,
            params=params,
            timeout=self.timeout,
        )
        self.last_request_at = time.monotonic()
        response.raise_for_status()
        return response.json()

    def fetch_page(self, title: str) -> BulbapediaPage:
        payload = self._get(
            {
                "action": "parse",
                "format": "json",
                "formatversion": "2",
                "page": title,
                "redirects": "true",
                "prop": "text|wikitext|categories|sections|displaytitle",
            }
        )
        parsed = payload["parse"]
        resolved_title = parsed["title"]
        slug = slugify_name(resolved_title)
        return BulbapediaPage(
            title=resolved_title,
            slug=slug,
            display_title=strip_html_tags(parsed.get("displaytitle", resolved_title)),
            page_url=f"{BULBAPEDIA_BASE}/wiki/{resolved_title.replace(' ', '_')}",
            html=parsed.get("text", ""),
            wikitext=parsed.get("wikitext", ""),
            categories=[item["category"] for item in parsed.get("categories", []) if item.get("category")],
            sections=parsed.get("sections", []),
            fetched_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )

    def list_category_members(self, category_name: str, limit: int | None = None) -> list[str]:
        titles: list[str] = []
        cmcontinue: str | None = None

        while True:
            params = {
                "action": "query",
                "format": "json",
                "formatversion": "2",
                "list": "categorymembers",
                "cmtitle": f"Category:{category_name}",
                "cmnamespace": "0",
                "cmlimit": "200",
            }
            if cmcontinue:
                params["cmcontinue"] = cmcontinue

            payload = self._get(params)
            members = payload.get("query", {}).get("categorymembers", [])
            for member in members:
                title = member.get("title")
                if not title:
                    continue
                titles.append(title)
                if limit and len(titles) >= limit:
                    return titles

            cmcontinue = payload.get("continue", {}).get("cmcontinue")
            if not cmcontinue:
                return titles


def normalize_character_page(page: BulbapediaPage) -> dict:
    infobox_templates = extract_infobox_templates(page.wikitext)
    infobox_clean, infobox_raw = merge_infobox_args(infobox_templates)
    intro_paragraphs = extract_intro_paragraphs(page.html)
    sections = extract_sections_from_html(page.html)
    role = infer_role(page.categories, infobox_raw)
    region = infer_region(page.categories, infobox_raw)
    gender = infer_gender(infobox_raw, page.categories)
    age = infer_age(infobox_raw)
    hometown = infer_hometown(infobox_raw)
    display_name = page.display_title or page.title
    aliases = extract_aliases(infobox_raw, display_name)
    quotes = extract_quotes(sections)
    anime, manga, games = infer_media_flags(page.categories)
    image_url = extract_infobox_image_url(page.html)
    official_artwork_ref = build_official_artwork_ref(infobox_raw)
    description = intro_paragraphs[0] if intro_paragraphs else ""
    biography = "\n\n".join(intro_paragraphs[:3]).strip()
    team_hints = extract_team_hints(sections)
    gallery_images = extract_gallery_images(page.wikitext)
    relations = extract_relations(infobox_raw)
    teams = parse_character_teams(page)
    signature_pokemon = infer_signature_pokemon(teams)
    personality = get_section_text(sections, ("Character", "Personality", "Character profile"))
    appearance = get_section_text(sections, ("Appearance",))
    first_appearance = infer_first_appearance(infobox_raw, sections)
    battle_theme = infer_battle_theme(sections)

    return {
        "character": {
            "name": display_name,
            "slug": page.slug,
            "role": role,
            "region": region,
            "anime": anime,
            "games": games,
            "manga": manga,
            "age": age,
            "gender": gender,
            "hometown": hometown,
            "description": description,
            "personality": personality,
            "appearance": appearance,
            "biography": biography,
            "image": image_url,
            "official_artwork": image_url,
            "official_artwork_ref": official_artwork_ref,
            "first_appearance": first_appearance,
            "battle_theme": battle_theme,
            "quotes": quotes,
            "relations": relations,
            "teams": teams,
            "team_hints": team_hints,
            "aliases": aliases,
            "categories": page.categories,
            "infobox": infobox_clean,
            "infobox_templates": [template["name"] for template in infobox_templates],
            "sections": sections,
            "gallery_images": gallery_images,
            "signature_pokemon": signature_pokemon,
            "source": {
                "provider": "bulbapedia",
                "page_title": page.title,
                "page_url": page.page_url,
                "fetched_at": page.fetched_at,
                "page_sections": page.sections,
                "infobox_template_names": [template["name"] for template in infobox_templates],
            },
        }
    }


def write_json(path: Path, payload: dict) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def table_exists(table_name: str, conn=None) -> bool:
    owns_conn = conn is None
    try:
        if owns_conn:
            conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass(%s) AS name", (table_name,))
            row = cur.fetchone()
            return bool(row and row["name"])
    except Exception:
        return False
    finally:
        if owns_conn and conn is not None:
            conn.close()


def ensure_source_provider(conn, slug: str = "bulbapedia") -> int | None:
    if not table_exists("source_providers", conn):
        return None

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO source_providers (slug, name, provider_kind, base_url, updated_at)
            VALUES (%s, %s, %s, %s, NOW())
            ON CONFLICT (slug) DO UPDATE
            SET name = EXCLUDED.name,
                provider_kind = EXCLUDED.provider_kind,
                base_url = EXCLUDED.base_url,
                updated_at = NOW()
            RETURNING id
            """,
            (slug, "Bulbapedia", "wiki", BULBAPEDIA_BASE),
        )
        row = cur.fetchone()
        return row["id"] if row else None


def resolve_or_create_region(conn, region_name: str | None) -> int | None:
    if not region_name or not table_exists("regions", conn):
        return None

    slug = slugify_name(region_name)
    sort_order = REGION_NAMES.index(region_name) + 1 if region_name in REGION_NAMES else 999
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM regions WHERE slug = %s OR name = %s", (slug, region_name))
        row = cur.fetchone()
        if row:
            return row["id"]

        cur.execute(
            """
            INSERT INTO regions (slug, name, sort_order, updated_at)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (slug) DO UPDATE
            SET name = EXCLUDED.name,
                sort_order = EXCLUDED.sort_order,
                updated_at = NOW()
            RETURNING id
            """,
            (slug, region_name, sort_order),
        )
        row = cur.fetchone()
        return row["id"] if row else None


def resolve_or_create_role(conn, role_name: str | None) -> int | None:
    if not role_name or not table_exists("character_roles", conn):
        return None

    slug = slugify_name(role_name)
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM character_roles WHERE slug = %s OR name = %s", (slug, role_name))
        row = cur.fetchone()
        if row:
            return row["id"]

        cur.execute(
            """
            INSERT INTO character_roles (slug, name, description)
            VALUES (%s, %s, %s)
            ON CONFLICT (slug) DO UPDATE
            SET name = EXCLUDED.name
            RETURNING id
            """,
            (slug, role_name, "Imported from Bulbapedia character sync."),
        )
        row = cur.fetchone()
        return row["id"] if row else None


def resolve_pokemon_id(
    conn,
    pokemon_name: str | None,
    form_label: str | None = None,
    pokedex_number: int | None = None,
) -> int | None:
    if not pokemon_name or not table_exists("pokemon", conn):
        return None

    base_name, normalized_form = split_pokemon_name_and_form(pokemon_name, form_label)
    candidates = pokemon_name_candidates(base_name, normalized_form)

    with conn.cursor() as cur:
        for candidate in candidates:
            cur.execute("SELECT pokemon_id FROM pokemon WHERE name = %s LIMIT 1", (candidate,))
            row = cur.fetchone()
            if row:
                return row["pokemon_id"]

        species_slug = slugify_name(base_name)
        cur.execute(
            """
            SELECT pokemon_id
            FROM pokemon
            WHERE species_name = %s
            ORDER BY CASE WHEN name = %s THEN 0 ELSE 1 END, pokemon_id
            LIMIT 1
            """,
            (species_slug, species_slug),
        )
        row = cur.fetchone()
        if row:
            return row["pokemon_id"]

        if pokedex_number is not None:
            cur.execute("SELECT pokemon_id FROM pokemon WHERE pokemon_id = %s LIMIT 1", (pokedex_number,))
            row = cur.fetchone()
            if row:
                return row["pokemon_id"]

    return None


def store_raw_document(conn, normalized: dict, page: BulbapediaPage, source_provider_id: int | None) -> None:
    if not table_exists("raw_source_documents", conn):
        return

    character = normalized["character"]
    content_hash = hashlib.md5(page.html.encode("utf-8")).hexdigest()
    with conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM raw_source_documents
            WHERE entity_type = %s
              AND entity_slug = %s
              AND source_url = %s
            """,
            ("character", character["slug"], page.page_url),
        )
        cur.execute(
            """
            INSERT INTO raw_source_documents (
                source_provider_id,
                entity_type,
                entity_slug,
                source_url,
                content_hash,
                content_html,
                content_text,
                metadata,
                fetched_at,
                parsed_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
            """,
            (
                source_provider_id,
                "character",
                character["slug"],
                page.page_url,
                content_hash,
                page.html,
                page.wikitext,
                Json(
                    {
                        "page_title": page.title,
                        "categories": page.categories,
                        "gallery_images": character.get("gallery_images", []),
                    }
                ),
            ),
        )


def upsert_character_to_db(normalized: dict, page: BulbapediaPage) -> bool:
    init_db()
    if not table_exists("characters"):
        return False

    character = normalized["character"]
    try:
        with get_conn() as conn:
            source_provider_id = ensure_source_provider(conn)
            region_id = resolve_or_create_region(conn, character.get("region"))
            role_id = resolve_or_create_role(conn, character.get("role"))

            signature_pokemon_id = None
            signature = character.get("signature_pokemon") or {}
            if signature:
                signature_pokemon_id = resolve_pokemon_id(
                    conn,
                    signature.get("name"),
                    signature.get("form"),
                )

            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO characters (
                        slug, name, display_name, role_id, region_id,
                        gender, age, hometown, description, personality, appearance,
                        biography, image_url, official_artwork_url, first_appearance,
                        signature_pokemon_id, anime, manga, games,
                        categories, sections, infobox, raw_scraped, updated_at
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s, NOW()
                    )
                    ON CONFLICT (slug) DO UPDATE
                    SET name = EXCLUDED.name,
                        display_name = EXCLUDED.display_name,
                        role_id = EXCLUDED.role_id,
                        region_id = EXCLUDED.region_id,
                        gender = EXCLUDED.gender,
                        age = EXCLUDED.age,
                        hometown = EXCLUDED.hometown,
                        description = EXCLUDED.description,
                        personality = EXCLUDED.personality,
                        appearance = EXCLUDED.appearance,
                        biography = EXCLUDED.biography,
                        image_url = EXCLUDED.image_url,
                        official_artwork_url = EXCLUDED.official_artwork_url,
                        first_appearance = EXCLUDED.first_appearance,
                        signature_pokemon_id = EXCLUDED.signature_pokemon_id,
                        anime = EXCLUDED.anime,
                        manga = EXCLUDED.manga,
                        games = EXCLUDED.games,
                        categories = EXCLUDED.categories,
                        sections = EXCLUDED.sections,
                        infobox = EXCLUDED.infobox,
                        raw_scraped = EXCLUDED.raw_scraped,
                        updated_at = NOW()
                    RETURNING id
                    """,
                    (
                        character["slug"],
                        character["name"],
                        character["name"],
                        role_id,
                        region_id,
                        character.get("gender"),
                        character.get("age"),
                        character.get("hometown"),
                        character.get("description"),
                        character.get("personality"),
                        character.get("appearance"),
                        character.get("biography"),
                        character.get("image"),
                        character.get("official_artwork"),
                        character.get("first_appearance"),
                        signature_pokemon_id,
                        bool(character.get("anime")),
                        bool(character.get("manga")),
                        bool(character.get("games")),
                        Json(character.get("categories", [])),
                        Json(character.get("sections", {})),
                        Json(character.get("infobox", {})),
                        Json(normalized),
                    ),
                )
                row = cur.fetchone()
                character_id = row["id"] if row else None

                if character_id and table_exists("character_aliases", conn):
                    cur.execute("DELETE FROM character_aliases WHERE character_id = %s", (character_id,))
                    for alias in character.get("aliases", []):
                        cur.execute(
                            """
                            INSERT INTO character_aliases (character_id, alias, locale, alias_kind)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT DO NOTHING
                            """,
                            (character_id, alias, None, "alternate-name"),
                        )

                if character_id and table_exists("character_quotes", conn):
                    cur.execute("DELETE FROM character_quotes WHERE character_id = %s", (character_id,))
                    for quote in character.get("quotes", []):
                        cur.execute(
                            """
                            INSERT INTO character_quotes (character_id, quote_text, source_label)
                            VALUES (%s, %s, %s)
                            """,
                            (character_id, quote, "Bulbapedia"),
                        )

                if character_id and table_exists("character_sources", conn):
                    cur.execute(
                        """
                        INSERT INTO character_sources (
                            character_id, source_provider_id, page_title, page_url, fetched_at,
                            source_payload, raw_wikitext, raw_html, updated_at
                        )
                        VALUES (%s, %s, %s, %s, NOW(), %s, %s, %s, NOW())
                        ON CONFLICT (character_id, page_url) DO UPDATE
                        SET source_provider_id = EXCLUDED.source_provider_id,
                            page_title = EXCLUDED.page_title,
                            fetched_at = NOW(),
                            source_payload = EXCLUDED.source_payload,
                            raw_wikitext = EXCLUDED.raw_wikitext,
                            raw_html = EXCLUDED.raw_html,
                            updated_at = NOW()
                        """,
                        (
                            character_id,
                            source_provider_id,
                            page.title,
                            page.page_url,
                            Json(
                                {
                                    "source": character.get("source", {}),
                                    "relations": character.get("relations", []),
                                    "gallery_images": character.get("gallery_images", []),
                                    "team_count": len(character.get("teams", [])),
                                }
                            ),
                            page.wikitext,
                            page.html,
                        ),
                    )

                if character_id and table_exists("character_teams", conn):
                    cur.execute("DELETE FROM character_teams WHERE character_id = %s", (character_id,))
                    for team in character.get("teams", []):
                        cur.execute(
                            """
                            INSERT INTO character_teams (
                                character_id, source_provider_id, team_key, game_label, battle_label,
                                location_label, heading_path, prize_text, team_size, notes,
                                raw_payload, updated_at
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                            RETURNING id
                            """,
                            (
                                character_id,
                                source_provider_id,
                                team["team_key"],
                                team.get("game_label"),
                                team.get("battle_label"),
                                team.get("location_label"),
                                Json(team.get("heading_path", [])),
                                team.get("prize_text"),
                                team.get("team_size"),
                                team.get("notes"),
                                Json(team.get("raw_payload", {})),
                            ),
                        )
                        team_row = cur.fetchone()
                        team_id = team_row["id"] if team_row else None
                        if not team_id:
                            continue

                        for member in team.get("members", []):
                            pokemon_id = resolve_pokemon_id(
                                conn,
                                member.get("pokemon_name"),
                                member.get("pokemon_form_label"),
                                member.get("pokedex_number"),
                            )
                            cur.execute(
                                """
                                INSERT INTO character_team_members (
                                    team_id, slot, pokemon_id, pokemon_name, pokemon_form_label,
                                    gender, level_text, level_value, held_item_name, ability_name,
                                    type1, type2, pokedex_number, raw_payload
                                )
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                RETURNING id
                                """,
                                (
                                    team_id,
                                    member["slot"],
                                    pokemon_id,
                                    member["pokemon_name"],
                                    member.get("pokemon_form_label"),
                                    member.get("gender"),
                                    member.get("level_text"),
                                    member.get("level_value"),
                                    member.get("held_item_name"),
                                    member.get("ability_name"),
                                    member.get("type1"),
                                    member.get("type2"),
                                    member.get("pokedex_number"),
                                    Json(member.get("raw_payload", {})),
                                ),
                            )
                            member_row = cur.fetchone()
                            member_id = member_row["id"] if member_row else None
                            if not member_id:
                                continue

                            for move in member.get("moves", []):
                                cur.execute(
                                    """
                                    INSERT INTO character_team_member_moves (
                                        team_member_id, slot, move_name, move_type, move_category, raw_payload
                                    )
                                    VALUES (%s, %s, %s, %s, %s, %s)
                                    """,
                                    (
                                        member_id,
                                        move["slot"],
                                        move["move_name"],
                                        move.get("move_type"),
                                        move.get("move_category"),
                                        Json(move),
                                    ),
                                )

                store_raw_document(conn, normalized, page, source_provider_id)

            conn.commit()
        return True
    except Exception as exc:
        print(f"[db-warn] unable to upsert character {character['slug']}: {exc}")
        return False


def load_titles_from_file(path: Path) -> list[str]:
    titles = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#"):
            titles.append(line)
    return titles


def dedupe_preserve_order(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        key = value.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        result.append(value.strip())
    return result


def sync_characters(
    pages: list[str],
    categories: list[str],
    titles_file: Path | None,
    limit: int | None,
    output_dir: Path,
    delay_seconds: float,
    force_refresh: bool,
    write_raw: bool,
    save_db: bool,
    timeout: int,
) -> None:
    if save_db:
        init_db()

    client = BulbapediaClient(delay_seconds=delay_seconds, timeout=timeout)

    requested_titles = list(pages)
    if titles_file:
        requested_titles.extend(load_titles_from_file(titles_file))

    effective_categories = list(categories)
    if not requested_titles and not effective_categories:
        effective_categories = list(DEFAULT_CHARACTER_CATEGORIES)

    for category in effective_categories:
        requested_titles.extend(client.list_category_members(category, limit=limit))

    titles = dedupe_preserve_order(requested_titles)
    if limit:
        titles = titles[:limit]
    if not titles:
        raise SystemExit("No Bulbapedia page titles to process.")

    normalized_dir = output_dir / "normalized"
    raw_dir = output_dir / "raw"
    ensure_dir(normalized_dir)
    if write_raw:
        ensure_dir(raw_dir)

    print(
        f"Bulbapedia sync start: {len(titles)} page(s), "
        f"delay={delay_seconds:.1f}s, db={'on' if save_db else 'off'}"
    )

    processed = 0
    stored_to_db = 0
    for title in titles:
        slug = slugify_name(title)
        normalized_path = normalized_dir / f"{slug}.json"
        raw_path = raw_dir / f"{slug}.raw.json"

        if normalized_path.exists() and not force_refresh:
            print(f"skip {title}")
            continue

        try:
            page = client.fetch_page(title)
            normalized = normalize_character_page(page)
            if not is_likely_character_page(normalized, page):
                print(f"skip-non-character {page.title}")
                continue
            write_json(normalized_path, normalized)
            if write_raw:
                write_json(
                    raw_path,
                    {
                        "title": page.title,
                        "display_title": page.display_title,
                        "page_url": page.page_url,
                        "categories": page.categories,
                        "sections": page.sections,
                        "html": page.html,
                        "wikitext": page.wikitext,
                        "fetched_at": page.fetched_at,
                    },
                )
            if save_db and upsert_character_to_db(normalized, page):
                stored_to_db += 1

            processed += 1
            team_count = len(normalized["character"].get("teams", []))
            print(f"synced {page.title} -> {normalized_path.name} ({team_count} team(s))")
        except requests.HTTPError as exc:
            print(f"[fetch-failed] {title}: {exc}")
        except Exception as exc:
            print(f"[parse-failed] {title}: {exc}")

    print(
        f"Bulbapedia sync complete. "
        f"Processed: {processed}. "
        f"DB upserts: {stored_to_db}."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch Bulbapedia character pages via the MediaWiki API, normalize them "
            "to structured JSON, and optionally upsert them into the local character "
            "schema with teams, images, quotes, and raw source payloads."
        )
    )
    parser.add_argument("--page", action="append", default=[], help="Bulbapedia page title to sync.")
    parser.add_argument(
        "--category",
        action="append",
        default=[],
        help="Bulbapedia category name to expand into page titles.",
    )
    parser.add_argument("--titles-file", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--crawl-delay", type=float, default=DEFAULT_CRAWL_DELAY)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--write-raw", action="store_true")
    parser.add_argument("--save-db", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sync_characters(
        pages=args.page,
        categories=args.category,
        titles_file=args.titles_file,
        limit=args.limit,
        output_dir=args.output_dir,
        delay_seconds=args.crawl_delay,
        force_refresh=args.force_refresh,
        write_raw=args.write_raw,
        save_db=args.save_db,
        timeout=args.timeout,
    )
