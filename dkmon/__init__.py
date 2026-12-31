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

# Attente maximale du premier affichage de l'accueil avant de lancer les préchauffages lourds.
HOME_FIRST_WAIT_SECONDS = 15


def _warm_in_background():
    """Préchargements en arrière-plan, l'un après l'autre : attaques/talents/formes/objets
    tout de suite (rapide), puis fiches région et learnsets une fois l'accueil affiché,
    pour ne pas disputer le processeur à la première page."""
    pokemon.warm_local_caches()
    core.first_home_served.wait(HOME_FIRST_WAIT_SECONDS)
    regions.warm_region_payloads()
    try:
        pokemon.get_learnset_index()
    except Exception as exc:  # préchauffage facultatif
        print(f"warm learnsets warning: {exc}")


threading.Thread(target=_warm_in_background, name="dkmon-warm", daemon=True).start()
