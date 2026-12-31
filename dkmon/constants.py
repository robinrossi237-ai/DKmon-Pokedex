"""Données de référence : types, régions, contenus éditoriaux, libellés français."""


KNOWN_RARE_POKEMON_IDS = [
    144, 145, 146, 150, 151,
    243, 244, 245, 249, 250, 251,
    377, 378, 379, 380, 381, 382, 383, 384, 385, 386,
    480, 481, 482, 483, 484, 485, 486, 487, 488, 489, 490, 491, 492, 493,
    494, 638, 639, 640, 641, 642, 643, 644, 645, 646, 647, 648, 649,
    716, 717, 718, 719, 720, 721,
    785, 786, 787, 788, 789, 790, 791, 792, 800, 801, 802, 807, 808, 809,
    888, 889, 890, 891, 892, 893, 894, 895, 896, 897, 898, 905,
    1001, 1002, 1003, 1004, 1007, 1008, 1009, 1010, 1014, 1015,
    1016, 1017, 1020, 1021, 1022, 1023, 1024, 1025,
]

TYPE_COLORS = {
    "normal": "#9da0aa", "fire": "#ff4d4d", "water": "#4d9dff",
    "electric": "#f5c518", "grass": "#4ade80", "ice": "#7ed6ff",
    "fighting": "#e85d2a", "poison": "#b45eff", "ground": "#d4a55a",
    "flying": "#7eb8ff", "psychic": "#ff6baa", "bug": "#91c61d",
    "rock": "#b8a038", "ghost": "#7b62a3", "dragon": "#6c4ff0",
    "dark": "#5a5a78", "steel": "#9eb8c4", "fairy": "#ff9eee"
}

FR_TYPE_NAMES = {
    "normal": "Normal", "fire": "Feu", "water": "Eau",
    "electric": "Électrik", "grass": "Plante", "ice": "Glace",
    "fighting": "Combat", "poison": "Poison", "ground": "Sol",
    "flying": "Vol", "psychic": "Psy", "bug": "Insecte",
    "rock": "Roche", "ghost": "Spectre", "dragon": "Dragon",
    "dark": "Ténèbres", "steel": "Acier", "fairy": "Fée"
}

STAT_LABELS_FR = {
    "hp": "PV",
    "attack": "Attaque",
    "defense": "Défense",
    "special-attack": "Attaque Spé.",
    "special-defense": "Défense Spé.",
    "speed": "Vitesse",
}

GENERATION_LABELS_FR = {
    "generation-i": "Génération I",
    "generation-ii": "Génération II",
    "generation-iii": "Génération III",
    "generation-iv": "Génération IV",
    "generation-v": "Génération V",
    "generation-vi": "Génération VI",
    "generation-vii": "Génération VII",
    "generation-viii": "Génération VIII",
    "generation-ix": "Génération IX",
}

GENERATION_NUMBERS = {
    "generation-i": 1,
    "generation-ii": 2,
    "generation-iii": 3,
    "generation-iv": 4,
    "generation-v": 5,
    "generation-vi": 6,
    "generation-vii": 7,
    "generation-viii": 8,
    "generation-ix": 9,
}

COLOR_NAMES_FR = {
    "black": "Noir",
    "blue": "Bleu",
    "brown": "Marron",
    "gray": "Gris",
    "green": "Vert",
    "pink": "Rose",
    "purple": "Violet",
    "red": "Rouge",
    "white": "Blanc",
    "yellow": "Jaune",
}

HABITAT_NAMES_FR = {
    "cave": "Grotte",
    "forest": "Foret",
    "grassland": "Prairie",
    "mountain": "Montagne",
    "rare": "Rare",
    "rough-terrain": "Terrain accidenté",
    "sea": "Mer",
    "urban": "Urbain",
    "waters-edge": "Bord de l'eau",
}

HABITAT_NAMES_FR["rough-terrain"] = "Terrain accidente"

DAMAGE_CLASS_LABELS_FR = {
    "physical": "Physique",
    "special": "Speciale",
    "status": "Statut",
}

GENERIC_Z_MOVE_BY_TYPE = {
    "normal": "breakneck-blitz",
    "fire": "inferno-overdrive",
    "water": "hydro-vortex",
    "electric": "gigavolt-havoc",
    "grass": "bloom-doom",
    "ice": "subzero-slammer",
    "fighting": "all-out-pummeling",
    "poison": "acid-downpour",
    "ground": "tectonic-rage",
    "flying": "supersonic-skystrike",
    "psychic": "shattered-psyche",
    "bug": "savage-spin-out",
    "rock": "continental-crush",
    "ghost": "never-ending-nightmare",
    "dragon": "devastating-drake",
    "dark": "black-hole-eclipse",
    "steel": "corkscrew-crash",
    "fairy": "twinkle-tackle",
}

Z_CRYSTAL_BY_MOVE = {
    "breakneck-blitz": "normalium-z--held",
    "inferno-overdrive": "firium-z--held",
    "hydro-vortex": "waterium-z--held",
    "gigavolt-havoc": "electrium-z--held",
    "bloom-doom": "grassium-z--held",
    "subzero-slammer": "icium-z--held",
    "all-out-pummeling": "fightinium-z--held",
    "acid-downpour": "poisonium-z--held",
    "tectonic-rage": "groundium-z--held",
    "supersonic-skystrike": "flyinium-z--held",
    "shattered-psyche": "psychium-z--held",
    "savage-spin-out": "buginium-z--held",
    "continental-crush": "rockium-z--held",
    "never-ending-nightmare": "ghostium-z--held",
    "devastating-drake": "dragonium-z--held",
    "black-hole-eclipse": "darkinium-z--held",
    "corkscrew-crash": "steelium-z--held",
    "twinkle-tackle": "fairium-z--held",
    "catastropika": "pikanium-z--held",
    "10-000-000-volt-thunderbolt": "pikashunium-z--held",
    "extreme-evoboost": "eevium-z--held",
    "pulverizing-pancake": "snorlium-z--held",
    "lets-snuggle-forever": "mimikium-z--held",
    "sinister-arrow-raid": "decidium-z--held",
    "malicious-moonsault": "incinium-z--held",
    "oceanic-operetta": "primarium-z--held",
    "splintered-stormshards": "lycanium-z--held",
    "clangorous-soulblaze": "kommonium-z--held",
    "guardian-of-alola": "tapunium-z--held",
    "stoked-sparksurfer": "aloraichium-z--held",
    "searing-sunraze-smash": "solganium-z--held",
    "menacing-moonraze-maelstrom": "lunalium-z--held",
    "light-that-burns-the-sky": "ultranecrozium-z--held",
    "soul-stealing-7-star-strike": "marshadium-z--held",
}

SIGNATURE_Z_MOVES_BY_POKEMON = {
    "pikachu": ["catastropika", "10-000-000-volt-thunderbolt"],
    "eevee": ["extreme-evoboost"],
    "snorlax": ["pulverizing-pancake"],
    "mimikyu": ["lets-snuggle-forever"],
    "mimikyu-disguised": ["lets-snuggle-forever"],
    "mimikyu-busted": ["lets-snuggle-forever"],
    "decidueye": ["sinister-arrow-raid"],
    "incineroar": ["malicious-moonsault"],
    "primarina": ["oceanic-operetta"],
    "lycanroc": ["splintered-stormshards"],
    "lycanroc-midday": ["splintered-stormshards"],
    "lycanroc-midnight": ["splintered-stormshards"],
    "lycanroc-dusk": ["splintered-stormshards"],
    "kommo-o": ["clangorous-soulblaze"],
    "tapu-koko": ["guardian-of-alola"],
    "tapu-lele": ["guardian-of-alola"],
    "tapu-bulu": ["guardian-of-alola"],
    "tapu-fini": ["guardian-of-alola"],
    "raichu-alola": ["stoked-sparksurfer"],
    "solgaleo": ["searing-sunraze-smash"],
    "lunala": ["menacing-moonraze-maelstrom"],
    "necrozma": ["light-that-burns-the-sky"],
    "marshadow": ["soul-stealing-7-star-strike"],
}

TYPE_EFFECTIVENESS = {
    "normal": {"rock": 0.5, "ghost": 0, "steel": 0.5},
    "fire": {"fire": 0.5, "water": 0.5, "grass": 2, "ice": 2, "bug": 2, "rock": 0.5, "dragon": 0.5, "steel": 2},
    "water": {"fire": 2, "water": 0.5, "grass": 0.5, "ground": 2, "rock": 2, "dragon": 0.5},
    "electric": {"water": 2, "electric": 0.5, "grass": 0.5, "ground": 0, "flying": 2, "dragon": 0.5},
    "grass": {"fire": 0.5, "water": 2, "grass": 0.5, "poison": 0.5, "ground": 2, "flying": 0.5, "bug": 0.5, "rock": 2, "dragon": 0.5, "steel": 0.5},
    "ice": {"water": 0.5, "grass": 2, "ice": 0.5, "ground": 2, "flying": 2, "dragon": 2, "steel": 0.5},
    "fighting": {"normal": 2, "ice": 2, "poison": 0.5, "flying": 0.5, "psychic": 0.5, "bug": 0.5, "rock": 2, "ghost": 0, "dark": 2, "steel": 2, "fairy": 0.5},
    "poison": {"grass": 2, "poison": 0.5, "ground": 0.5, "rock": 0.5, "ghost": 0.5, "steel": 0, "fairy": 2},
    "ground": {"fire": 2, "electric": 2, "grass": 0.5, "poison": 2, "flying": 0, "bug": 0.5, "rock": 2, "steel": 2},
    "flying": {"electric": 0.5, "grass": 2, "fighting": 2, "bug": 2, "rock": 0.5, "steel": 0.5},
    "psychic": {"fighting": 2, "poison": 2, "psychic": 0.5, "dark": 0, "steel": 0.5},
    "bug": {"fire": 0.5, "grass": 2, "fighting": 0.5, "flying": 0.5, "psychic": 2, "ghost": 0.5, "dark": 2, "steel": 0.5, "fairy": 0.5},
    "rock": {"fire": 2, "ice": 2, "fighting": 0.5, "ground": 0.5, "flying": 2, "bug": 2, "steel": 0.5},
    "ghost": {"normal": 0, "psychic": 2, "ghost": 2, "dark": 0.5},
    "dragon": {"dragon": 2, "steel": 0.5, "fairy": 0},
    "dark": {"fighting": 0.5, "psychic": 2, "ghost": 2, "dark": 0.5, "fairy": 0.5},
    "steel": {"fire": 0.5, "water": 0.5, "electric": 0.5, "ice": 2, "rock": 2, "steel": 0.5, "fairy": 2},
    "fairy": {"fire": 0.5, "fighting": 2, "poison": 0.5, "dragon": 2, "dark": 2, "steel": 0.5},
}

ALL_TYPES = list(TYPE_EFFECTIVENESS.keys())

REGION_SHOWCASE = [
    {
        "slug": "kanto",
        "name": "Kanto",
        "generation": 1,
        "color": "#ff6b6b",
        "description": "La région d'origine, avec les premières arènes, la Route Victoire et les starters les plus iconiques.",
        "starters": [
            {"id": 1, "slug": "bulbasaur", "name": "Bulbasaur"},
            {"id": 4, "slug": "charmander", "name": "Charmander"},
            {"id": 7, "slug": "squirtle", "name": "Squirtle"},
        ],
    },
    {
        "slug": "johto",
        "name": "Johto",
        "generation": 2,
        "color": "#4ecdc4",
        "description": "Une région pleine de traditions, de tours sacrées et de mystères liés à Lugia et Ho-Oh.",
        "starters": [
            {"id": 152, "slug": "chikorita", "name": "Chikorita"},
            {"id": 155, "slug": "cyndaquil", "name": "Cyndaquil"},
            {"id": 158, "slug": "totodile", "name": "Totodile"},
        ],
    },
    {
        "slug": "hoenn",
        "name": "Hoenn",
        "generation": 3,
        "color": "#45b7d1",
        "description": "Une région très vaste entre océan, volcans et routes aériennes, marquée par Kyogre, Groudon et Rayquaza.",
        "starters": [
            {"id": 252, "slug": "treecko", "name": "Treecko"},
            {"id": 255, "slug": "torchic", "name": "Torchic"},
            {"id": 258, "slug": "mudkip", "name": "Mudkip"},
        ],
    },
    {
        "slug": "sinnoh",
        "name": "Sinnoh",
        "generation": 4,
        "color": "#96ceb4",
        "description": "Une région de mythes et de sommets enneigés, où Dialga, Palkia et Giratina marquent l'histoire du monde.",
        "starters": [
            {"id": 387, "slug": "turtwig", "name": "Turtwig"},
            {"id": 390, "slug": "chimchar", "name": "Chimchar"},
            {"id": 393, "slug": "piplup", "name": "Piplup"},
        ],
    },
    {
        "slug": "unova",
        "name": "Unova",
        "generation": 5,
        "color": "#ffeaa7",
        "description": "Une région moderne inspirée d'une grande métropole, avec des duos légendaires forts comme Reshiram et Zekrom.",
        "starters": [
            {"id": 495, "slug": "snivy", "name": "Snivy"},
            {"id": 498, "slug": "tepig", "name": "Tepig"},
            {"id": 501, "slug": "oshawott", "name": "Oshawott"},
        ],
    },
    {
        "slug": "kalos",
        "name": "Kalos",
        "generation": 6,
        "color": "#dda0dd",
        "description": "Une région élégante inspirée de la France, connue pour l'arrivée de la Méga-Évolution.",
        "starters": [
            {"id": 650, "slug": "chespin", "name": "Chespin"},
            {"id": 653, "slug": "fennekin", "name": "Fennekin"},
            {"id": 656, "slug": "froakie", "name": "Froakie"},
        ],
    },
    {
        "slug": "alola",
        "name": "Alola",
        "generation": 7,
        "color": "#ffb347",
        "description": "Une région insulaire baignée de soleil, avec les épreuves des îles, Solgaleo, Lunala et les Ultra-Chimères.",
        "starters": [
            {"id": 722, "slug": "rowlet", "name": "Rowlet"},
            {"id": 725, "slug": "litten", "name": "Litten"},
            {"id": 728, "slug": "popplio", "name": "Popplio"},
        ],
    },
    {
        "slug": "galar",
        "name": "Galar",
        "generation": 8,
        "color": "#87ceeb",
        "description": "Une région où les stades, le spectacle et les combats Dynamax donnent un ton très sportif à l'aventure.",
        "starters": [
            {"id": 810, "slug": "grookey", "name": "Grookey"},
            {"id": 813, "slug": "scorbunny", "name": "Scorbunny"},
            {"id": 816, "slug": "sobble", "name": "Sobble"},
        ],
    },
    {
        "slug": "paldea",
        "name": "Paldea",
        "generation": 9,
        "color": "#f4a261",
        "description": "Une région ouverte et très libre, avec une académie centrale, les trésors de la Zone Zéro et une nouvelle génération de starters.",
        "starters": [
            {"id": 906, "slug": "sprigatito", "name": "Sprigatito"},
            {"id": 909, "slug": "fuecoco", "name": "Fuecoco"},
            {"id": 912, "slug": "quaxly", "name": "Quaxly"},
        ],
    },
]

REGION_ROLE_PRIORITY = {
    "champion": 0,
    "league-champion": 0,
    "elite-four": 1,
    "gym-leader": 2,
    "trial-captain": 2,
    "kahuna": 2,
    "professor": 3,
    "rival": 4,
    "frontier-brain": 5,
    "villain": 6,
    "player-character": 7,
}

REGION_DETAIL_CONTENT = {
    "kanto": {
        "headline": "Le point de depart historique du monde Pokemon",
        "summary": "Kanto pose les bases de la formule classique avec ses arenees, sa Ligue Pokemon, ses villes mythiques et un relief volontairement lisible entre plaines, forets, montagnes et facade maritime.",
        "history_notes": [
            "Plateau Indigo et Route Victoire pour la premiere grande montee vers la Ligue.",
            "Une region tres temperee, dense en villes iconiques comme Carmin sur Mer, Cramois Ile et Safrania.",
            "La frontiere avec Johto renforce son image de region fondatrice du monde Pokemon.",
        ],
        "games": ["Rouge / Bleu / Jaune", "FireRed / LeafGreen", "Let's Go Pikachu / Eevee"],
        "featured_pokemon": ["pikachu", "mewtwo", "dragonite", "gengar", "lapras", "snorlax"],
        "mechanics": [
            {
                "title": "La formule classique",
                "eyebrow": "Arenes et Ligue",
                "description": "Kanto est la region qui installe la boucle fondatrice: capturer, battre huit arenees, traverser la Route Victoire et viser le titre de Maitre.",
                "pokemon": ["bulbasaur", "charizard", "blastoise", "pikachu"],
            },
            {
                "title": "Les icones de la Gen I",
                "eyebrow": "Pokemon marquants",
                "description": "Entre Pikachu, Mewtwo et les oiseaux legendaires, Kanto reste le berceau des figures les plus reconnues de la licence.",
                "pokemon": ["mewtwo", "articuno", "zapdos", "moltres"],
            },
        ],
    },
    "johto": {
        "headline": "Une region de traditions, de tours sacrees et de continuites",
        "summary": "Johto est plus rurale que Kanto, plus humide aussi, et avance avec une identite faite de sanctuaires, de ruines, de forets et d'un lien permanent avec les mythes de Lugia et Ho-Oh.",
        "history_notes": [
            "Une region plus terrienne et traditionnelle, mais reliee directement a Kanto.",
            "Ecorcia, Rosalia et les Ruines d'Alpha lui donnent une forte couleur mystique.",
            "Le Mont Argent incarne sa frontiere et son grand sommet de fin d'aventure.",
        ],
        "games": ["Or / Argent / Cristal", "HeartGold / SoulSilver"],
        "featured_pokemon": ["lugia", "ho-oh", "tyranitar", "espeon", "umbreon", "celebi"],
        "mechanics": [
            {
                "title": "Tours sacrees et legendaries",
                "eyebrow": "Lore sacre",
                "description": "Johto est marquee par la Tour Ferraillee, la Tour Carillon et tout l'imaginaire qui entoure Lugia, Ho-Oh et les Pokemon legendaires de la region.",
                "pokemon": ["lugia", "ho-oh", "raikou", "suicune"],
            },
            {
                "title": "Le duo Kanto-Johto",
                "eyebrow": "Continuites",
                "description": "Aucune autre aventure classique ne fait autant sentir la continuite geographique et culturelle entre deux grandes regions du monde Pokemon.",
                "pokemon": ["chikorita", "cyndaquil", "totodile", "tyranitar"],
            },
        ],
    },
    "hoenn": {
        "headline": "Entre ocean, volcans et forces primordiales",
        "summary": "Hoenn alterne immensites maritimes, routes aeriennes, montagnes et villes portuaires. Sa mise en scene tourne autour de la tension entre terre et mer, avec un imaginaire tres fort autour de Kyogre, Groudon et Rayquaza.",
        "history_notes": [
            "Hoenn a longtemps ete la region des grands trajets aquatiques et des contrastes terre-mer.",
            "Lavandia, Poivressel, Atalanopolis et le Mont Memoria lui donnent une geographie tres distincte.",
            "Le ciel, les volcans et les fonds marins participent tous a son identite.",
        ],
        "games": ["Rubis / Saphir / Emeraude", "Omega Ruby / Alpha Sapphire"],
        "featured_pokemon": ["rayquaza", "groudon", "kyogre", "metagross", "gardevoir", "salamence"],
        "mechanics": [
            {
                "title": "Le trio meteorologique",
                "eyebrow": "Force de la region",
                "description": "Hoenn est inseparable du conflit entre Kyogre et Groudon, puis de l'equilibre impose par Rayquaza au-dessus du ciel de la region.",
                "pokemon": ["kyogre", "groudon", "rayquaza", "deoxys"],
            },
            {
                "title": "Une aventure oceanique",
                "eyebrow": "Geographie",
                "description": "La region est pensee comme une aventure de deplacements, de courants marins, de routes aquatiques et de lieux caches relies par la mer.",
                "pokemon": ["swampert", "sharpedo", "milotic", "wailord"],
            },
        ],
    },
    "sinnoh": {
        "headline": "Une terre de mythes, de neige et de memoire ancienne",
        "summary": "Sinnoh est coupee par le Mont Couronne et melange zones humides, routes enneigees, lacs sacres et recits cosmiques. C'est aussi la region moderne qui garde le plus fort lien avec son passe d'Hisui.",
        "history_notes": [
            "Le Mont Couronne separe la region et structure tout son voyage.",
            "Les lacs, le Monde Distorsion et les temples renforcent son poids mythologique.",
            "Sinnoh est aussi la region qui porte la memoire d'Hisui dans la chronologie moderne.",
        ],
        "games": ["Diamant / Perle / Platine", "Brilliant Diamond / Shining Pearl", "Legends: Arceus (Hisui)"],
        "featured_pokemon": ["dialga", "palkia", "giratina", "garchomp", "lucario", "arceus"],
        "mechanics": [
            {
                "title": "Les mythes fondateurs",
                "eyebrow": "Cosmogonie",
                "description": "Sinnoh rassemble Dialga, Palkia, Giratina, les gardiens des lacs et une vision presque cosmique de la creation du monde Pokemon.",
                "pokemon": ["dialga", "palkia", "giratina", "arceus"],
            },
            {
                "title": "Hisui dans l'ombre",
                "eyebrow": "Memoire ancienne",
                "description": "Aucune autre region moderne n'est autant reliee a une version historique pleinement exploree de son propre territoire.",
                "pokemon": ["typhlosion-hisui", "zorua-hisui", "braviary-hisui", "wyrdeer"],
            },
        ],
    },
    "unova": {
        "headline": "Une region tres urbaine, reliee par ses ponts et ses ideaux",
        "summary": "Unova transpose une grande energie metropolitaine dans Pokemon avec de vastes ponts, plusieurs peninsules, de grandes zones urbaines et une histoire marquee par l'opposition entre ideaux, verite et liberation Pokemon.",
        "history_notes": [
            "La region puise ouvertement dans l'imaginaire new-yorkais et nord-americain.",
            "Ses grands ponts et ses fleuves structurent visuellement le voyage.",
            "La narration autour de N, Team Plasma et du duo verite/ideaux en fait une region tres scenarisee.",
        ],
        "games": ["Noir / Blanc", "Noir 2 / Blanc 2"],
        "featured_pokemon": ["reshiram", "zekrom", "kyurem", "hydreigon", "volcarona", "genesect"],
        "mechanics": [
            {
                "title": "Ideaux contre verite",
                "eyebrow": "Recit central",
                "description": "Unova est la region qui met le plus frontalement en scene la question du rapport entre dresseurs et Pokemon, a travers N, Team Plasma et les dragons legendaires.",
                "pokemon": ["reshiram", "zekrom", "kyurem", "victini"],
            },
            {
                "title": "Une grande region de ponts",
                "eyebrow": "Geographie moderne",
                "description": "Ponts, fleuves, zones urbaines et contrastes industriels donnent a Unova une silhouette unique dans la saga principale.",
                "pokemon": ["snivy", "samurott", "excadrill", "braviary"],
            },
        ],
    },
    "kalos": {
        "headline": "Une region de beaute, d'elegance et de Mega-Evolution",
        "summary": "Kalos se distingue par sa forme en etoile, sa grande diversite de paysages et une mise en scene tres esthetique. C'est surtout la region qui a popularise la Mega-Evolution comme grand choc de generation.",
        "history_notes": [
            "Kalos s'organise entre Kalos Central, Cotier et Montagnard, avec Illumis au centre.",
            "Son identite repose beaucoup sur l'elegance, l'art, les rivieres et les grands axes visuels.",
            "L'energie de la Mega-Evolution y marque autant le gameplay que l'imaginaire de la region.",
        ],
        "games": ["X / Y", "Legends: Z-A"],
        "featured_pokemon": ["xerneas", "yveltal", "zygarde-50", "greninja", "sylveon", "aegislash"],
        "mechanics": [
            {
                "title": "La Mega-Evolution",
                "eyebrow": "Signature de region",
                "emblem": "/static/mega-evolution-emblem.png",
                "description": "Kalos a fait entrer la Mega-Evolution dans le coeur de la serie principale, avec une mise en scene tres forte autour des liens entre dresseurs et Pokemon.",
                "pokemon": ["lucario-mega", "charizard-mega-x", "gardevoir-mega", "absol-mega"],
            },
            {
                "title": "Une region en etoile",
                "eyebrow": "Identite visuelle",
                "description": "Rivieres, littoral, montagnes et Illumis donnent a Kalos une geographie tres marquee qui soutient son theme de beaute et de raffinement.",
                "pokemon": ["chesnaught", "delphox", "greninja", "talonflame"],
            },
        ],
    },
    "alola": {
        "headline": "Un archipel solaire marque par ses formes regionales et ses Capacites Z",
        "summary": "Alola repose sur quatre grandes iles, Aether Paradise et un voyage sans arenees traditionnelles. La region est surtout marquee par ses epreuves d'iles, ses formes d'Alola, ses Capacites Z et les Ultra-Chimeres.",
        "history_notes": [
            "Alola remplace les arenees classiques par les epreuves et les Kahunas.",
            "Chaque ile porte une identite propre, entre tourisme, nature et folklore local.",
            "La region est aussi le grand laboratoire des formes regionales modernes.",
        ],
        "games": ["Soleil / Lune", "Ultra-Soleil / Ultra-Lune"],
        "featured_pokemon": ["solgaleo", "lunala", "necrozma", "mimikyu", "lycanroc-midday", "decidueye"],
        "mechanics": [
            {
                "title": "Les formes d'Alola",
                "eyebrow": "Formes regionales",
                "description": "Alola a popularise les formes regionales avec des reinterpretations fortes de Pokemon classiques adaptees a la vie insulaire.",
                "pokemon": ["raichu-alola", "ninetales-alola", "marowak-alola", "exeggutor-alola"],
            },
            {
                "title": "Les Capacites Z",
                "eyebrow": "Puissance ceremonielle",
                "description": "Les Capacites Z donnent a Alola son grand systeme de puissance, a la fois spectaculaire et ancre dans la culture des iles.",
                "pokemon": ["decidueye", "incineroar", "primarina", "pikachu"],
            },
        ],
    },
    "galar": {
        "headline": "Une region de stades, de Wild Area et de Gigamax",
        "summary": "Galar melange campagne, villes modernes, montagnes enneigees et infrastructures sportives. L'aventure y prend une allure de grand spectacle, portee par les stades, le Wild Area, le Dynamax et les formes Gigamax.",
        "history_notes": [
            "Galar fait du parcours d'arenees un evenement mediatise et sportif.",
            "Le Wild Area change radicalement le rythme d'exploration de la region.",
            "L'Isle of Armor et le Crown Tundra prolongent sa carte avec des sous-zones tres marquees.",
        ],
        "games": ["Sword / Shield", "Isle of Armor", "Crown Tundra"],
        "featured_pokemon": ["zacian", "zamazenta", "eternatus", "dragapult", "corviknight", "urshifu-single-strike"],
        "mechanics": [
            {
                "title": "Gigamax",
                "eyebrow": "Formes geantes",
                "description": "Galar fait du gigantisme une signature de spectacle, avec des formes Gigamax tres identifiables pour certains Pokemon phares.",
                "pokemon": ["charizard-gmax", "pikachu-gmax", "corviknight-gmax", "urshifu-rapid-strike-gmax"],
            },
            {
                "title": "Le Wild Area",
                "eyebrow": "Exploration libre",
                "description": "Le Wild Area ouvre la carte comme jamais auparavant et donne a Galar une respiration differente entre les grands stades de la Ligue.",
                "pokemon": ["wooloo", "toxtricity-amped", "dragapult", "drednaw"],
            },
        ],
    },
    "paldea": {
        "headline": "Une grande peninsule ouverte autour de la Zone Zero",
        "summary": "Paldea mise sur l'exploration libre, la grande academie, la chasse au tresor et une carte organisee autour du Grand Cratere. Ses paysages changent fortement d'une province a l'autre et la Zone Zero donne a la region une aura unique.",
        "history_notes": [
            "Le Grand Cratere de Paldea domine toute l'identite visuelle de la region.",
            "L'Academie et la chasse au tresor structurent le voyage et sa narration.",
            "Paldea alterne plaines, deserts, montagnes, forets de bambou et grands littoraux.",
        ],
        "games": ["Scarlet / Violet", "The Hidden Treasure of Area Zero"],
        "featured_pokemon": ["koraidon", "miraidon", "terapagos", "ceruledge", "tinkaton", "baxcalibur"],
        "mechanics": [
            {
                "title": "La Teracristallisation",
                "eyebrow": "Signature moderne",
                "description": "Paldea place la Teracristallisation au centre de sa strategie, avec des affrontements qui changent de lecture selon le type Tera du Pokemon.",
                "pokemon": ["ceruledge", "palafin-hero", "tinkaton", "garchomp"],
            },
            {
                "title": "La Zone Zero et les Pokemon Paradoxe",
                "eyebrow": "Mystere de region",
                "description": "La Zone Zero et les Pokemon Paradoxe donnent a Paldea une profondeur de lore tres forte, entre science, mythes et anomalies temporelles.",
                "pokemon": ["great-tusk", "iron-valiant", "roaring-moon", "iron-bundle"],
            },
        ],
    },
}

HOME_EDITORIAL_CONTENT = {
    "paldea": {
        "slug": "paldea",
        "icon": "fa fa-map-location-dot",
        "title": "Paldea et la nouvelle generation",
        "eyebrow": "Documentation region",
        "accent": "#7c3aed",
        "mention": "Paldea",
        "summary_html": "<span class=\"home-editorial-inline-tag\">Paldea</span> ouvre l'ere moderne de la saga avec une structure beaucoup plus libre, une academie centrale et un voyage pense pour l'exploration a grande echelle.",
        "body_html": "Le Grand Cratere, la Zone Zero, les Pokemon Paradoxe et la Teracristallisation donnent a la generation IX une identite de mystere scientifique et de decouverte permanente.",
        "source_url": "https://bulbapedia.bulbagarden.net/wiki/Paldea_region",
        "source_label": "Lire la documentation",
        "browse_url": "/pokedex?generation=9",
        "browse_label": "Voir tout",
        "pokemon_source": {
            "mode": "slugs",
            "items": ["koraidon", "miraidon", "tinkaton", "ceruledge", "palafin-hero", "baxcalibur", "meowscarada", "skeledirge", "quaquaval"],
        },
    },
    "mega": {
        "slug": "mega",
        "icon": "fa fa-burst",
        "title": "Mega-Evolution",
        "eyebrow": "Grande mecanique de Kalos",
        "accent": "#0ea5e9",
        "mention": "Kalos",
        "summary_html": "Portee par <span class=\"home-editorial-inline-tag\">Kalos</span>, la Mega-Evolution place la transformation temporaire au coeur du combat et renforce le lien entre dresseur, Mega-Gemme et Pokemon.",
        "body_html": "Bulbapedia la decrit comme une mutation de combat spectaculaire, reservee a certaines especes et pensee pour bouleverser autant le design que la strategie pendant un affrontement.",
        "source_url": "https://bulbapedia.bulbagarden.net/wiki/Mega_Evolution",
        "source_label": "Lire la documentation",
        "browse_url": "/pokedex?special=mega",
        "browse_label": "Voir tout",
        "emblem": "/static/mega-evolution-emblem.png",
        "pokemon_source": {
            "mode": "slugs",
            "items": [
                "venusaur-mega", "charizard-mega-x", "charizard-mega-y", "blastoise-mega",
                "gardevoir-mega", "lucario-mega", "rayquaza-mega", "garchomp-mega",
                "absol-mega", "metagross-mega", "salamence-mega", "diancie-mega",
            ],
        },
    },
    "alola": {
        "slug": "alola",
        "icon": "fa fa-sun",
        "title": "Formes d'Alola",
        "eyebrow": "Formes regionales",
        "accent": "#f59e0b",
        "mention": "Alola",
        "summary_html": "Avec <span class=\"home-editorial-inline-tag\">Alola</span>, la saga a montre qu'un meme Pokemon pouvait changer d'apparence, de type et parfois de temperament selon son environnement.",
        "body_html": "Les formes d'Alola ont servi de point de depart aux formes regionales modernes, en reinterpretant de grands classiques autour d'un archipel, de ses iles et de sa culture locale.",
        "source_url": "https://bulbapedia.bulbagarden.net/wiki/Regional_form",
        "source_label": "Lire la documentation",
        "browse_url": "/pokedex?special=alola",
        "browse_label": "Voir tout",
        "pokemon_source": {
            "mode": "slugs",
            "items": [
                "raichu-alola", "ninetales-alola", "marowak-alola", "exeggutor-alola",
                "muk-alola", "sandslash-alola", "vulpix-alola", "persian-alola",
                "dugtrio-alola", "golem-alola", "meowth-alola", "raticate-alola",
            ],
        },
    },
    "gmax": {
        "slug": "gmax",
        "icon": "fa fa-expand",
        "title": "Gigamax",
        "eyebrow": "Spectacle de Galar",
        "accent": "#ef4444",
        "mention": "Galar",
        "summary_html": "En <span class=\"home-editorial-inline-tag\">Galar</span>, le Gigamax transforme certains Pokemon en icones de stade gigantesques, avec une silhouette inedite et une presence encore plus theatrale.",
        "body_html": "Bulbapedia le relie directement au phenomene Dynamax: ce n'est pas seulement une question de taille, mais aussi de mise en scene, de design et d'impact visuel en arene.",
        "source_url": "https://bulbapedia.bulbagarden.net/wiki/Gigantamax",
        "source_label": "Lire la documentation",
        "browse_url": "/pokedex?special=gmax",
        "browse_label": "Voir tout",
        "pokemon_source": {
            "mode": "slugs",
            "items": [
                "charizard-gmax", "pikachu-gmax", "eevee-gmax", "meowth-gmax",
                "butterfree-gmax", "corviknight-gmax", "snorlax-gmax", "toxtricity-amped-gmax",
                "lapras-gmax", "gengar-gmax", "urshifu-single-strike-gmax", "venusaur-gmax",
            ],
        },
    },
}

HOME_LEGENDARY_FEATURED_SLUGS = [
    "articuno", "zapdos", "moltres", "mewtwo", "lugia", "ho-oh", "raikou", "suicune",
    "entei", "kyogre", "groudon", "rayquaza", "jirachi", "deoxys", "dialga", "palkia",
    "giratina", "heatran", "cresselia", "darkrai", "shaymin-land", "arceus", "reshiram",
    "zekrom", "kyurem", "victini", "xerneas", "yveltal", "zygarde-50", "diancie",
    "solgaleo", "lunala", "necrozma", "magearna", "zacian", "zamazenta", "eternatus",
    "kubfu", "urshifu-single-strike", "calyrex", "koraidon", "miraidon", "wo-chien",
    "chien-pao", "ting-lu", "chi-yu", "okidogi", "munkidori", "fezandipiti", "ogerpon",
    "terapagos",
]

HOME_MASTER_FEATURED_SLUGS = [
    "cynthia",
    "steven-stone",
    "diantha",
    "leon",
]

# Noms français officiels des personnages (nom anglais de base -> nom français).
# Le qualificatif entre parenthèses est traduit à part : « Misty (anime) » -> « Ondine (anime) ».
# Seuls les noms dont la traduction officielle est sûre figurent ici ; les autres restent tels quels.
CHARACTER_NAMES_FR = {
    # Kanto
    "Ash": "Sacha", "Ash Ketchum": "Sacha", "Brock": "Pierre", "Misty": "Ondine",
    "Lt. Surge": "Major Bob", "Erika": "Érika", "Sabrina": "Morgane", "Blaine": "Auguste",
    "Janine": "Jeannine", "Lance": "Peter", "Meowth": "Miaouss",
    "Professor Oak": "Professeur Chen", "Samson Oak": "Samson Chen",
    # Johto
    "Falkner": "Albert", "Bugsy": "Hector", "Whitney": "Blanche", "Morty": "Mortimer",
    "Pryce": "Frédo", "Clair": "Sandra", "Ethan": "Luth", "Lyra": "Célesta",
    "Professor Elm": "Professeur Orme",
    # Hoenn
    "Brawly": "Bastien", "Wattson": "Voltère", "Flannery": "Adriane", "Winona": "Alizée",
    "Tate": "Lévy", "Liza": "Tatia", "Tate and Liza": "Lévy et Tatia", "Wallace": "Marc",
    "Steven": "Pierre Rochard", "Steven Stone": "Pierre Rochard", "Sidney": "Damien",
    "Phoebe": "Spectra", "Drake": "Aragon", "Brendan": "Brice", "May": "Flora",
    "Professor Birch": "Professeur Seko",
    # Sinnoh
    "Roark": "Pierrick", "Gardenia": "Flo", "Maylene": "Mélina", "Crasher Wake": "Lovis",
    "Fantina": "Kiméra", "Byron": "Charles", "Candice": "Gladys", "Volkner": "Tanguy",
    "Dawn": "Aurore", "Lucas": "Louka", "Professor Rowan": "Professeur Sorbier",
    # Unova
    "Cilan": "Rachid", "Chili": "Armando", "Cress": "Noa", "Lenora": "Aloé", "Burgh": "Artie",
    "Elesa": "Inezia", "Clay": "Bardane", "Skyla": "Carolina", "Brycen": "Zhu",
    "Drayden": "Watson", "Cheren": "Tcheren", "Roxie": "Strykna", "Marlon": "Amana",
    "Alder": "Goyah", "Hilbert": "Ludvan", "Hilda": "Ludvina", "Nate": "Matis", "Rosa": "Mei",
    "Professor Juniper": "Professeure Keteleeria",
    # Kalos
    "Viola": "Violette", "Grant": "Lino", "Korrina": "Cornélia", "Ramos": "Amaro",
    "Clemont": "Lem", "Valerie": "Valériane", "Olympia": "Astera", "Wulfric": "Urup",
    "Diantha": "Dianthéa", "Calem": "Kalem", "Professor Sycamore": "Professeur Platane",
    # Alola
    "Ilima": "Althéo", "Lana": "Néphie", "Mallow": "Barbara", "Sophocles": "Chrys",
    "Acerola": "Margie", "Mina": "Oléa", "Kukui": "Euphorbe",
    "Professor Kukui": "Professeur Euphorbe", "Professor Burnet": "Professeure Raphia",
    # Galar
    "Milo": "Percy", "Nessa": "Donna", "Bea": "Faïza", "Allister": "Alistair", "Opal": "Sally",
    "Bede": "Travis", "Gordie": "Chaz", "Melony": "Lona", "Piers": "Peterson",
    "Marnie": "Rosemary", "Raihan": "Roy", "Leon": "Tarak", "Hop": "Nabil",
    "Mustard": "Mustar", "Peony": "Pivoine", "Professor Magnolia": "Professeure Magnolia",
    # Paldea
    "Katy": "Éva", "Brassius": "Colza", "Iono": "Mashynn", "Kofu": "Kombu", "Larry": "Okuba",
    "Ryme": "Laïm", "Tulip": "Tully", "Geeta": "Alisma", "Nemona": "Menzi", "Kieran": "Kassis",
    "Professor Sada": "Professeure Olim", "Professor Turo": "Professeur Turum",
    "Professor Laventon": "Professeur Lavande", "Professor Willow": "Professeur Saule",
    # Divers
    "Gym Leader": "Champion d'Arène", "Boy": "Garçon",
}

CHARACTER_QUALIFIERS_FR = {
    "game": "jeu",
    "Adventures": "La Grande Aventure",
    "Origins": "Les Origines",
    "Orange League": "Ligue Orange",
}

# Homonymes : ces fiches ne sont pas le personnage du même nom dans les jeux.
CHARACTER_NAME_FR_EXCLUDED_SLUGS = {"drake-orange-league"}

HOME_MASTER_NAME_OVERRIDES = {
    "steven-stone": "Pierre Rochard",
    "diantha": "Dianthéa",
    "leon": "Tarak",
}

POKEMON_ANIME_SERIES_KEYWORDS = [
    ("Horizons", ["horizons"]),
    ("Journeys", ["journeys", "mezase pokemon master"]),
    ("Sun & Moon", ["sun & moon", "sun and moon"]),
    ("XY", ["xy", "xyz"]),
    ("Best Wishes", ["best wishes", "black & white", "black and white"]),
    ("Diamond & Pearl", ["diamond & pearl", "diamond and pearl"]),
    ("Advanced Generation", ["advanced generation"]),
    ("Original Series", ["indigo league", "orange islands", "johto journeys", "johto league champions", "master quest"]),
]

POKEMON_ANIME_SEARCH_TYPES = ["tv", "special", "ona", "ova"]

POKEMON_ANIME_ERA_META = {
    "Original Series": {
        "label": "Série originale",
        "accent": "#ef4444",
        "surface": "rgba(239, 68, 68, 0.12)",
        "border": "rgba(239, 68, 68, 0.26)",
        "region_label": "Kanto & Johto",
        "region_slug": "kanto",
        "highlight": "Le grand point de depart de l'anime Pokemon, avec les premieres aventures de Sacha, Ondine et Pierre entre Kanto, les Iles Orange et Johto.",
    },
    "Advanced Generation": {
        "label": "Advanced Generation",
        "accent": "#16a34a",
        "surface": "rgba(22, 163, 74, 0.12)",
        "border": "rgba(22, 163, 74, 0.26)",
        "region_label": "Hoenn",
        "region_slug": "hoenn",
        "highlight": "La periode Hoenn, marquee par Flora, Max et un ton d'aventure plus mobile, avec les concours Pokemon et un vrai souffle de progression.",
    },
    "Diamond & Pearl": {
        "label": "Diamond & Pearl",
        "accent": "#2563eb",
        "surface": "rgba(37, 99, 235, 0.12)",
        "border": "rgba(37, 99, 235, 0.26)",
        "region_label": "Sinnoh",
        "region_slug": "sinnoh",
        "highlight": "La grande saga de Sinnoh, souvent consideree comme l'une des plus denses, avec Aurore, Paul et des combats qui ont beaucoup marque les fans.",
    },
    "Best Wishes": {
        "label": "Best Wishes",
        "accent": "#0f766e",
        "surface": "rgba(15, 118, 110, 0.12)",
        "border": "rgba(15, 118, 110, 0.24)",
        "region_label": "Unys",
        "region_slug": "unova",
        "highlight": "Le cycle Unys, plus rapide et plus frais, qui renouvelle le casting autour d'Iris et Rachid et accompagne l'arrivee de la cinquieme generation.",
    },
    "XY": {
        "label": "XY",
        "accent": "#f59e0b",
        "surface": "rgba(245, 158, 11, 0.12)",
        "border": "rgba(245, 158, 11, 0.25)",
        "region_label": "Kalos",
        "region_slug": "kalos",
        "highlight": "Le cycle Kalos donne a l'anime un rendu plus spectaculaire, avec Serena, la Mega-Evolution et quelques-uns des affrontements les plus iconiques de la serie.",
    },
    "Sun & Moon": {
        "label": "Sun & Moon",
        "accent": "#f97316",
        "surface": "rgba(249, 115, 22, 0.12)",
        "border": "rgba(249, 115, 22, 0.24)",
        "region_label": "Alola",
        "region_slug": "alola",
        "highlight": "Le passage a Alola assume un ton plus lumineux et scolaire, avec les epreuves d'iles, les Capacites Z et une mise en scene plus detendue.",
    },
    "Journeys": {
        "label": "Journeys",
        "accent": "#6366f1",
        "surface": "rgba(99, 102, 241, 0.12)",
        "border": "rgba(99, 102, 241, 0.24)",
        "region_label": "Monde Pokemon",
        "region_slug": "galar",
        "highlight": "Journeys ouvre l'anime a tout le monde Pokemon, avec un vrai tour des regions, Goh, le Tournoi du Couronnement Mondial et un lien fort avec Galar.",
    },
    "Horizons": {
        "label": "Horizons",
        "accent": "#7c3aed",
        "surface": "rgba(124, 58, 237, 0.12)",
        "border": "rgba(124, 58, 237, 0.24)",
        "region_label": "Paldea",
        "region_slug": "paldea",
        "highlight": "Horizons lance une nouvelle generation de heros autour de Liko et Roy, avec un ton plus feuilletonnant et un lien fort avec l'ere Paldea.",
    },
}

POKEMON_ANIME_ERA_ORDER = list(POKEMON_ANIME_ERA_META.keys())

ANIME_STATUS_LABELS_FR = {
    "finished airing": "Terminée",
    "currently airing": "En cours",
    "not yet aired": "À venir",
}

ANIME_TYPE_LABELS_FR = {
    "tv": "Série TV",
    "movie": "Film",
    "ova": "OVA",
    "ona": "ONA",
    "special": "Spécial",
}

ANIME_SOURCE_LABELS_FR = {
    "game": "Jeu vidéo",
    "manga": "Manga",
    "original": "Originale",
    "other": "Autre",
}

ANIME_SEASON_LABELS_FR = {
    "winter": "Hiver",
    "spring": "Printemps",
    "summer": "Ete",
    "fall": "Automne",
}

MEGA_STONE_BY_FORM = {
    "venusaur-mega": "venusaurite",
    "charizard-mega-x": "charizardite-x",
    "charizard-mega-y": "charizardite-y",
    "blastoise-mega": "blastoisinite",
    "beedrill-mega": "beedrillite",
    "pidgeot-mega": "pidgeotite",
    "alakazam-mega": "alakazite",
    "slowbro-mega": "slowbronite",
    "gengar-mega": "gengarite",
    "kangaskhan-mega": "kangaskhanite",
    "pinsir-mega": "pinsirite",
    "gyarados-mega": "gyaradosite",
    "aerodactyl-mega": "aerodactylite",
    "mewtwo-mega-x": "mewtwonite-x",
    "mewtwo-mega-y": "mewtwonite-y",
    "ampharos-mega": "ampharosite",
    "scizor-mega": "scizorite",
    "heracross-mega": "heracronite",
    "houndoom-mega": "houndoominite",
    "tyranitar-mega": "tyranitarite",
    "sceptile-mega": "sceptilite",
    "blaziken-mega": "blazikenite",
    "swampert-mega": "swampertite",
    "gardevoir-mega": "gardevoirite",
    "sableye-mega": "sablenite",
    "mawile-mega": "mawilite",
    "aggron-mega": "aggronite",
    "medicham-mega": "medichamite",
    "manectric-mega": "manectite",
    "sharpedo-mega": "sharpedonite",
    "camerupt-mega": "cameruptite",
    "steelix-mega": "steelixite",
    "altaria-mega": "altarianite",
    "banette-mega": "banettite",
    "absol-mega": "absolite",
    "glalie-mega": "glalitite",
    "salamence-mega": "salamencite",
    "metagross-mega": "metagrossite",
    "latias-mega": "latiasite",
    "latios-mega": "latiosite",
    "rayquaza-mega": None,
    "lopunny-mega": "lopunnite",
    "garchomp-mega": "garchompite",
    "lucario-mega": "lucarionite",
    "abomasnow-mega": "abomasite",
    "gallade-mega": "galladite",
    "audino-mega": "audinite",
    "diancie-mega": "diancite",
}

OFFICIAL_MEGA_FORMS = set(MEGA_STONE_BY_FORM.keys())

GENERATION_LOGO_FILENAMES = {
    1: "Generation 1.png",
    2: "Generation 2.png",
    3: "Generation 3.png",
    4: "Generation 4.png",
    5: "Generation 5.png",
    6: "Generation 6.png",
    7: "Generation 7.png",
    8: "Generation 8.png",
    9: "Generation 9.png",
}
