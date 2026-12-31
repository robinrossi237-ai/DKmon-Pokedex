"""Personnages : noms français officiels et images corrigées."""


def test_noms_francais_et_qualificatifs():
    from dkmon.characters import localize_character_name as fr

    assert fr("Ash Ketchum", "ash-ketchum") == "Sacha"
    assert fr("Misty (anime)", "misty-anime") == "Ondine (anime)"
    assert fr("Professor Oak (Adventures)") == "Professeur Chen (La Grande Aventure)"
    assert fr("Blue (game)") == "Blue (jeu)"
    assert fr("Cynthia") == "Cynthia"  # même nom en français
    assert fr("Drake (Orange League)", "drake-orange-league") == "Drake (Orange League)"  # homonyme


def test_image_corrigee_remplace_l_icone_de_pokemon(monkeypatch):
    from dkmon import characters

    index = {
        "artworks": {
            "ash-ketchum": "/static/images/characters/artworks/ash-ketchum.png",  # Munja
            "ash-masters": "/static/images/characters/artworks/ash-masters.png",
            "yas": "/static/images/characters/artworks/yas.png",  # Tapatoe
        },
        "portraits": {},
    }
    monkeypatch.setattr(characters, "get_local_character_image_index", lambda: index)
    wrong_url = "https://archives.bulbagarden.net/media/upload/0292Shedinja.png"

    ash = {"slug": "ash-ketchum", "image_url": wrong_url, "official_artwork_url": wrong_url}
    assert characters.pick_character_image(ash).endswith("/ash-masters.png")
    assert characters.pick_character_image({"slug": "yas", "image_url": wrong_url}) == ""
    assert characters.pick_character_image({"slug": "cynthia", "image_url": "https://x/c.png"}) == "https://x/c.png"
