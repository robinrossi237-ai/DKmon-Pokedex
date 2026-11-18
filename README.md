# DKmon — l'encyclopédie Pokémon

Fan site non officiel : Pokédex complet, personnages, régions, séries, outils de stratégie et mini-jeux.
Backend **Flask** + **SQLite** par défaut (PostgreSQL reste disponible en option), interface HTML/CSS/JS servie par Flask.
Le site fonctionne **100 % hors-ligne** : toutes les données et images sont locales.

## Structure

```
DKmon-Pokedex/
├── app.py               # application Flask (routes + API)
├── config.py            # chargement de l'environnement (.env.local)
├── database.py          # accès SQLite / PostgreSQL
├── fallback_cache.py
├── requirements.txt
├── templates/           # pages Jinja
├── static/
│   ├── css/  js/        # design system DKmon + scripts des pages
│   ├── images/          # Pokémon, personnages, régions, séries, jeux
│   ├── audio/cries/     # cris des Pokémon
│   └── vendor/          # Bootstrap, icônes, polices (servis en local)
├── data/                # données sources (Bulbapedia, jeux)
├── scripts/             # synchronisation et import des données
└── docs/                # schéma SQL
```

## Installation

```bash
python -m venv venv
venv\Scripts\activate            # Windows  (macOS/Linux : source venv/bin/activate)
pip install -r requirements.txt
```

Le mode SQLite ne demande aucune configuration supplémentaire. Pour utiliser PostgreSQL,
installe aussi `requirements-postgres.txt`, configure les variables `PG*` dans `.env.local`,
puis lance l'application avec `DKMON_DB=postgres`.

## Lancer le site

```bash
python app.py
```

Le site démarre sur **http://localhost:8080** (port modifiable avec la variable `PORT`).

Pour lancer le serveur WSGI utilisé par l'application de bureau, exécute `python desktop_server.py`.
Il écoute uniquement sur `127.0.0.1`; `DKMON_USER_DATA` permet de choisir le dossier de données utilisateur.

## Données

Le site lit uniquement la base locale (mode hors-ligne, `DKMON_OFFLINE=1` par défaut).
Pour compléter ou rafraîchir la base depuis internet, une seule fois :

```bash
python scripts/sync_offline_data.py      # attaques, formes, types, objets, cris…
python scripts/sync_pokedex.py           # catalogue Pokémon complet
```

Les autres scripts de `scripts/` (personnages Bulbapedia, séries, images…) se lancent de la même façon,
toujours depuis la racine du projet. Ajoute `--help` pour voir leurs options.
