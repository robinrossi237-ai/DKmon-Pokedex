"""Tests de non-régression des pages et de l'API DKmon sur la base SQLite locale."""
import pytest

PAGES = [
    "/", "/pokedex", "/personnages", "/legendaires", "/regions", "/regions/kanto",
    "/jeux", "/jeux/noir", "/jeux/legends-za", "/series-pokemon", "/team-builder",
    "/comparateur", "/table-des-types", "/mini-jeux", "/guess", "/quiz", "/battle",
    "/favoris", "/pokemon/pikachu", "/personnage/cynthia", "/admin/personnages",
]


@pytest.mark.parametrize("path", PAGES)
def test_pages_repondent(client, path):
    response = client.get(path)
    assert response.status_code == 200, path
    assert b"<html" in response.data


def test_page_inconnue_renvoie_404(client):
    assert client.get("/cette-page-n-existe-pas").status_code == 404
    assert client.get("/jeux/jeu-inexistant").status_code == 404


def test_ancienne_adresse_de_jeu_redirige(client):
    response = client.get("/jeux/noir-blanc")
    assert response.status_code == 301
    assert response.headers["Location"].endswith("/jeux/noir")


def test_healthz(client):
    data = client.get("/api/healthz").get_json()
    assert data["status"] == "ok"
    assert data["pokemon_count"] >= 1025


# --- Recherche du Pokédex (bug « gen=0 » : la recherche ne trouvait rien sans filtre) ---
@pytest.mark.parametrize("query", [
    "q=pikachu",
    "q=pikachu&gen=0",
    "page=1&per_page=24&q=Dracaufeu&type=&gen=0&special=&sort=id",
])
def test_recherche_pokedex_trouve_des_resultats(client, query):
    data = client.get(f"/api/pokemon?{query}").get_json()
    assert data["total"] > 0, query


def test_filtre_generation(client):
    assert client.get("/api/pokemon?gen=1").get_json()["total"] == 151
    assert client.get("/api/pokemon?gen=0").get_json()["total"] >= 1025


def test_fiche_pokemon_api(client):
    data = client.get("/api/pokemon/charizard").get_json()
    assert data["display_name"]
    assert data["types"] == ["fire", "flying"]
    assert len(data["stats"]) == 6
    assert data["moves"], "les capacités doivent venir de la base locale"
    assert data["sprite"].startswith("/static/"), "image locale attendue"


def test_chaine_evolution_avec_embranchements(client):
    chain = client.get("/api/evolution-chain/67").get_json()  # Évoli
    assert chain[0]["name"] == "eevee" and chain[0]["stage"] == 1
    branches = [n for n in chain if n["stage"] == 2]
    assert len(branches) == 8 and all(n["parent"] == "eevee" for n in branches)


def test_recherche_globale(client):
    results = client.get("/api/search?q=sacha&scope=all").get_json()
    assert isinstance(results, list)


def test_catalogue_jeux(client):
    import app as dk
    games = dk.load_games_catalog()
    assert len(games) == 38
    heartgold = next(g for g in games if g["slug"] == "heartgold")
    assert [s["slug"] for s in heartgold["siblings"]] == ["soulsilver"]
    assert any(r["slug"] == "or" for r in heartgold["related"])


def test_personnages_images_locales(client):
    data = client.get("/api/characters?per_page=20").get_json()
    images = [c.get("image") or "" for c in data["results"]]
    assert images and all(not img.startswith("http") for img in images if img)


def test_mode_hors_ligne_actif():
    import app as dk
    assert dk.OFFLINE_MODE is True
    with pytest.raises(dk.OfflineModeError):
        dk.http_get("https://pokeapi.co/api/v2/pokemon/1")


def test_routes_admin_indisponibles_en_mode_desktop(client, monkeypatch):
    monkeypatch.setenv("DKMON_DESKTOP", "1")
    assert client.get("/admin/personnages").status_code == 404
    assert client.get("/api/admin/content/overview").status_code == 404


def test_user_posters_are_served_from_user_data(client, monkeypatch, tmp_path):
    import dkmon.views_pages as views_pages

    poster_root = tmp_path / "posters"
    poster_directory = poster_root / "anime"
    poster_directory.mkdir(parents=True)
    poster_path = poster_directory / "123-test.jpg"
    poster_path.write_bytes(b"poster")
    monkeypatch.setattr(views_pages, "ANIME_POSTER_DIR", str(poster_root))

    response = client.get("/user-posters/anime/123-test.jpg")

    assert response.status_code == 200
    assert response.data == b"poster"


def test_anime_posters_are_saved_in_user_data(tmp_path, monkeypatch):
    import dkmon.anime as anime

    poster_root = tmp_path / "posters"
    monkeypatch.setattr(anime, "ANIME_POSTER_DIR", str(poster_root))
    web_path, poster_directory, disk_path = anime.build_anime_poster_web_path(
        "series", 123, "Pokemon Journeys", ".jpg"
    )

    assert web_path == "/user-posters/series/123-pokemon-journeys.jpg"
    assert poster_directory == str(poster_root / "series")
    assert disk_path == str(poster_root / "series" / "123-pokemon-journeys.jpg")
