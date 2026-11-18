"""Point d'entrée de DKmon.

    python app.py            lance le site (port 8080 par défaut, variable PORT)

Le code est rangé par domaine dans le package dkmon/ (voir dkmon/__init__.py).
Ce fichier ré-exporte tout son contenu, pour que `import app` continue de fonctionner
dans les scripts de synchronisation et les tests (ex. app.fetch_move, app.load_games_catalog).
"""
import os

import dkmon

for _module in dkmon.MODULES:
    globals().update({name: value for name, value in vars(_module).items() if not name.startswith("__")})

app = dkmon.app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
