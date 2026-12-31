"""Premier affichage de l'accueil : signal des préchauffages et index du catalogue partagé."""


def test_accueil_libere_les_prechauffages(client):
    import dkmon.core as core

    response = client.get("/")
    assert response.status_code == 200
    assert core.first_home_served.is_set()


def test_carte_mise_en_avant_ne_modifie_pas_le_catalogue(client):
    from dkmon import home

    snapshot = home._home_catalog_snapshot()
    slug = next(iter(snapshot["by_name"]))
    shared = snapshot["by_name"][slug]
    before = dict(shared)

    card = home.build_home_spotlight_pokemon(slug)
    assert card is not None and card is not shared
    card["display_name"] = "modifié"
    assert snapshot["by_name"][slug] == before
    assert home._home_catalog_snapshot() is snapshot  # réutilisé, pas reconstruit
