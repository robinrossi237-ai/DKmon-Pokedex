"""Tests des fonctionnalités ajoutées : recherche enrichie, comparateur, défi du jour."""


def test_search_options(client):
    data = client.get("/api/search-options").get_json()
    assert len(data["moves"]) > 500
    assert len(data["abilities"]) > 200


def test_pokedex_filter_by_move(client):
    data = client.get("/api/pokemon?move=earthquake").get_json()
    assert data["total"] > 100
    names = {p["name"] for p in data["pokemon"]}
    assert "garchomp" in names or data["total"] > len(data["pokemon"])


def test_pokedex_filter_by_move_and_type(client):
    all_eq = client.get("/api/pokemon?move=earthquake").get_json()["total"]
    filtered = client.get("/api/pokemon?move=earthquake&type=electric").get_json()["total"]
    assert 0 < filtered < all_eq


def test_pokedex_filter_by_ability(client):
    data = client.get("/api/pokemon?ability=levitate").get_json()
    assert data["total"] > 10


def test_game_comparator(client):
    r = client.get("/jeux/comparer?a=noir&b=blanc")
    assert r.status_code == 200
    assert "Noir" in r.get_data(as_text=True)
    assert client.get("/jeux/comparer").status_code == 200


def test_daily_challenge_flow(client):
    state = client.get("/api/daily-challenge").get_json()
    assert state["max_attempts"] == 4
    img = client.get("/api/daily-challenge/image")
    assert img.status_code == 200
    assert "pokemon-mystere" in img.headers.get("Content-Disposition", "")
    wrong = client.post("/api/daily-challenge/guess", json={"guess": "zzzz", "attempt": 1}).get_json()
    assert wrong["correct"] is False
