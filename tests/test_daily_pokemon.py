"""Pokémon du jour : celui d'hier est accessible, celui de demain reste caché."""
from datetime import date, timedelta


def test_pokemon_d_hier_et_demain_cache(client):
    from dkmon.views_api import pokemon_of_the_day_id

    today = client.get("/api/pokemon-of-the-day").get_json()
    yesterday = client.get("/api/pokemon-of-the-day?offset=-1").get_json()
    tomorrow = client.get("/api/pokemon-of-the-day?offset=1").get_json()

    assert yesterday["id"] == pokemon_of_the_day_id(date.today() - timedelta(days=1))
    assert tomorrow["id"] == today["id"]  # offset positif ramené à aujourd'hui
    assert today.get("cry", "").endswith(".ogg") or today.get("cry") is not None


def test_accueil_affiche_le_sommaire_et_le_trio(client):
    html = client.get("/").get_data(as_text=True)
    assert html.count("data-toc-item=") == 6 and html.count("data-toc-panel=") == 6
    assert 'id="daily-yesterday"' in html and 'id="daily-countdown"' in html
