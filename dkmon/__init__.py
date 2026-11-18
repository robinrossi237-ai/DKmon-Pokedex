"""DKmon — encyclopédie Pokémon (Flask).

Organisation du package (chaque module ne dépend que de ceux listés avant lui) :
    core        application Flask, configuration, mode hors-ligne, utilitaires
    constants   données de référence (types, régions, libellés français…)
    pokemon     Pokémon : données locales, formes, capacités, catalogue, Pokédex
    characters  personnages
    regions     régions
    anime       séries animées
    games       jeux vidéo
    admin       console d'administration
    home        accueil
    search      recherche globale
    views_pages routes des pages HTML
    views_api   routes de l'API JSON
"""
import threading

from . import core, constants, pokemon, characters, regions, anime, games, admin, home, search
from . import views_pages, views_api  # enregistre les routes sur l'application

app = core.app

MODULES = (core, constants, pokemon, characters, regions, anime, games, admin, home, search,
           views_pages, views_api)

# Préchargements en arrière-plan : attaques/talents/formes/objets, puis fiches région
threading.Thread(target=pokemon.warm_local_caches, name="dkmon-warm-caches", daemon=True).start()
threading.Thread(target=regions.warm_region_payloads, name="dkmon-warm-regions", daemon=True).start()
threading.Thread(target=pokemon.get_learnset_index, name="dkmon-warm-learnsets", daemon=True).start()
