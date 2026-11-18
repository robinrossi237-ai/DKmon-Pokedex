"""Recherche globale (Pokémon + personnages)."""
from .pokemon import (
    build_pokemon_search_results,
)
from .characters import (
    build_character_search_results,
)

def build_global_search_results(query, limit=8):
    pokemon_results = build_pokemon_search_results(query, limit=limit)
    character_results = build_character_search_results(query, limit=max(3, min(limit, 6)))

    combined = []
    for result in pokemon_results:
        combined.append({
            'entity': 'pokemon',
            'name': result.get('name'),
            'display_name': result.get('display_name') or result.get('name'),
            'route': f"/pokemon/{result.get('name')}",
            'image': result.get('sprite') or '',
            'meta_primary': f"Pokémon #{str(result.get('pokedex_id') or '--').strip()}",
            'meta_secondary': '',
            'pokedex_id': result.get('pokedex_id'),
        })

    for result in character_results:
        secondary = result.get('region') or ''
        if result.get('team_count'):
            secondary = f"{secondary} • {result['team_count']} équipes" if secondary else f"{result['team_count']} équipes"
        combined.append({
            'entity': 'character',
            'name': result.get('slug'),
            'display_name': result.get('display_name') or result.get('name'),
            'route': result.get('route'),
            'image': result.get('image') or '',
            'meta_primary': result.get('role') or 'Personnage',
            'meta_secondary': secondary,
        })

    return combined[:limit]
