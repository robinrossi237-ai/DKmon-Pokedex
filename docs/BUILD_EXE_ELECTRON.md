# DKmon : du site Flask à l'application Windows `.exe` (Electron)

> **Pour l'assistant IA (Copilot) qui exécute ce plan.**
> Lis ce document en entier avant de commencer. Suis les phases **dans l'ordre**,
> une à la fois, et vérifie les critères de validation à la fin de chaque phase
> avant de passer à la suivante. Ne saute aucune étape de vérification.

---

## 0. Contexte : ce qui existe déjà

DKmon est un Pokédex francophone : **Flask (Python 3.13) + PostgreSQL**, rendu côté serveur (Jinja) avec du JS vanilla.

| Élément | Emplacement | Remarque |
|---|---|---|
| Point d'entrée | `app.py` | Fichier mince : importe le package `dkmon` et lance `app.run()` sur `PORT` (défaut 8080). |
| Code de l'app | `dkmon/` | `core.py` (app Flask, `APP_DIR`, `OFFLINE_MODE`), `pokemon.py`, `characters.py`, `regions.py`, `anime.py`, `games.py`, `admin.py`, `home.py`, `search.py`, `views_pages.py`, `views_api.py`. |
| Couche base de données | `database.py` | **psycopg2 / PostgreSQL**. ~25 tables créées dans `init_db()`. |
| Config / env | `config.py` | `bootstrap_env()` lit `.env` et construit `DATABASE_URL` à partir de `PG*`. |
| Données hors ligne | `data/` (~136 Mo), `static/` (~417 Mo) | Images, cris, JSON : **tout est déjà local**. |
| Mode hors ligne | `DKMON_OFFLINE=1` (défaut) | `http_get` lève `OfflineModeError` ; aucune requête Internet. |
| Healthcheck | `GET /api/healthz` | Renvoie 200 quand le serveur est prêt. |
| Tests | `tests/` | `python -m pytest -q` : **40 tests doivent passer**. |

Outils disponibles sur la machine : Python 3.13.1 (SQLite 3.45.3 intégré), Node.js 24, npm 11.

**Objectif final :** un installateur `DKmon-Setup-x.y.z.exe`. Une fois installé, il ouvre une fenêtre Windows personnalisée (sans cadre, barre de titre DKmon) qui affiche le site **sans PostgreSQL, sans Python installé et sans Internet**.

### Architecture cible

```
DKmon.exe (Electron)
 ├─ main.js : démarre le serveur caché, attend /api/healthz, ouvre la fenêtre
 ├─ preload.js : expose minimize / maximize / close à la barre de titre
 └─ resources/
     ├─ server/dkmon-server.exe   ← Flask empaqueté par PyInstaller (--onedir)
     │   ├─ templates/, static/, data/
     │   └─ dkmon-seed.db         ← base SQLite pré-remplie (lecture seule)
     └─ icon.ico
%APPDATA%\DKmon\dkmon.db          ← copie modifiable de la base (créée au 1er lancement)
```

---

## Règles générales (à respecter pendant tout le travail)

1. **Commence par une branche Git :** `git checkout -b feature/desktop-exe`. Fais un commit à la fin de chaque phase.
2. **Ne casse pas le mode web.** L'app doit toujours pouvoir tourner avec `python app.py`. Garde PostgreSQL utilisable via une variable (`DKMON_DB=postgres`), mais SQLite devient le **défaut**.
3. **Ne réécris pas la logique métier.** On change le moteur de base et l'empaquetage, pas les fonctionnalités.
4. **Attention aux erreurs avalées :** beaucoup de fonctions de `database.py` font `except Exception: pass`. Pendant la migration, mets temporairement `DKMON_DEBUG_SQL=1` pour journaliser l'exception (`logging.exception`) dans ces blocs. Sinon une requête SQL cassée renverra `None` en silence et la page sera vide sans aucune erreur visible.
5. **Lance les tests après chaque modification significative :**
   ```bash
   set PYTHONIOENCODING=utf-8
   python -m pytest -q -p no:cacheprovider
   ```
6. **Ne commite pas** de `.db`, `build/`, `dist/`, `node_modules/` (voir la phase 5).

---

## Phase 1 : passer de PostgreSQL à SQLite

C'est la phase la plus longue. On veut que l'app fonctionne avec un **simple fichier** `dkmon.db`.

### 1.1 Inventaire (déjà mesuré, à confirmer avec `grep`)

| Syntaxe PostgreSQL | Où | Équivalent SQLite |
|---|---|---|
| `%s` (placeholders) | partout | `?` |
| `JSONB`, `'{}'::jsonb` | `database.py` (~38), `dkmon/admin.py:511` | `TEXT` + `'{}'` ; sérialiser avec `json.dumps` |
| `psycopg2.extras.Json(x)` | ~14 appels | `json.dumps(x, ensure_ascii=False)` |
| `NOW()` | ~60 | `CURRENT_TIMESTAMP` |
| `SERIAL PRIMARY KEY` | ~21 | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `VARCHAR(n)` | partout | accepté tel quel par SQLite |
| `unaccent(x) ILIKE unaccent(%s)` | `database.py:1080,1096`, `dkmon/characters.py:732-738, 1385-1392` | `unaccent(x) LIKE unaccent(?)` avec une **fonction Python `unaccent` enregistrée** (voir 1.3) |
| `c.categories::text ILIKE ANY(%s)` | `dkmon/characters.py:671, 746` | Développer en `(c.categories LIKE ? OR c.categories LIKE ? …)`, un `?` par motif |
| `data->>'id'`, `data->'sprites'->…->>'front_default'` | `database.py:1092-1097, 1174` | SQLite ≥ 3.38 supporte `->` et `->>` ; **vérifier chaque cas**. En cas de doute : `json_extract(data, '$.id')` |
| `(data->>'id')::int`, `pokemon_id::text` | `database.py` | `CAST(json_extract(data,'$.id') AS INTEGER)`, `CAST(pokemon_id AS TEXT)` |
| `ON CONFLICT (...) DO UPDATE SET x = EXCLUDED.x` | ~14 | **identique** en SQLite (≥ 3.24) |
| `RETURNING` | 2 | **identique** en SQLite (≥ 3.35) |
| `RealDictCursor` (lignes en dict) | `get_conn()` | `conn.row_factory = sqlite3.Row` + conversion en `dict` |
| Colonnes JSONB renvoyées comme `dict` par psycopg2 | lectures (`row["data"]`, `raw_data`, `species_data`…) | En SQLite elles reviennent en **str** : il faut les décoder (voir 1.2) |

Commandes pour retrouver tous les cas :
```bash
grep -rn "ILIKE\|::\|->>\|unaccent\|Json(\|NOW()\|SERIAL\|ANY(" database.py dkmon scripts
grep -rn "get_conn" dkmon database.py scripts
```

### 1.2 Approche recommandée : une couche de compatibilité dans `database.py`

Le code utilise partout ce motif :
```python
with get_conn() as conn:
    with conn.cursor() as cur:
        cur.execute("... %s ...", (x,))
        row = cur.fetchone()      # row["data"] doit être un dict
        conn.commit()
```
`sqlite3` ne supporte pas `with conn.cursor()`, et son `with conn` ne ferme pas la connexion. Pour éviter de modifier 80 appels, crée **`db_sqlite.py`** (à la racine) avec des classes enveloppes :

```python
# db_sqlite.py : connexion SQLite compatible avec l'usage psycopg2 de DKmon
import json, os, re, sqlite3, unicodedata

JSON_COLUMNS = {  # colonnes stockées en JSON texte → décodées en dict/list à la lecture
    "data", "raw_data", "species_data", "source_payload", "categories", "sections",
    "infobox", "raw_scraped", "heading_path", "raw_payload", "metadata",
    # ⚠ compléter en relisant chaque CREATE TABLE de init_db() (toutes les colonnes JSONB)
}

def _unaccent(value):
    if value is None:
        return None
    text = unicodedata.normalize("NFKD", str(value))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()

_PG_TO_SQLITE = [
    (re.compile(r"%s"), "?"),
    (re.compile(r"\bNOW\(\)", re.I), "CURRENT_TIMESTAMP"),
    (re.compile(r"'(\{\}|\[\])'::jsonb", re.I), r"'\1'"),
    (re.compile(r"\bILIKE\b", re.I), "LIKE"),
]

def translate(sql):
    for pattern, repl in _PG_TO_SQLITE:
        sql = pattern.sub(repl, sql)
    return sql

def _decode(row):
    if row is None:
        return None
    out = dict(row)
    for key, value in out.items():
        if key in JSON_COLUMNS and isinstance(value, str) and value[:1] in "{[":
            try:
                out[key] = json.loads(value)
            except ValueError:
                pass
    return out

def _encode(params):
    if params is None:
        return ()
    return tuple(json.dumps(p, ensure_ascii=False) if isinstance(p, (dict, list)) else p
                 for p in params)

class CompatCursor:
    def __init__(self, raw):
        self._raw = raw
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        self._raw.close()
    def execute(self, sql, params=None):
        sql = translate(sql)
        if params is None and ";" in sql.strip().rstrip(";"):
            self._raw.executescript(sql)   # init_db() envoie plusieurs CREATE d'un coup
        else:
            self._raw.execute(sql, _encode(params))
        return self
    def executemany(self, sql, seq):
        self._raw.executemany(translate(sql), [_encode(p) for p in seq])
    def fetchone(self):
        return _decode(self._raw.fetchone())
    def fetchall(self):
        return [_decode(r) for r in self._raw.fetchall()]
    @property
    def rowcount(self):
        return self._raw.rowcount

class CompatConnection:
    def __init__(self, path):
        self._conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.create_function("unaccent", 1, _unaccent, deterministic=True)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
    def cursor(self):
        return CompatCursor(self._conn.cursor())
    def commit(self):
        self._conn.commit()
    def rollback(self):
        self._conn.rollback()
    def close(self):
        self._conn.close()
    def __enter__(self):
        return self
    def __exit__(self, exc_type, *_):
        if exc_type is None:
            self._conn.commit()
        else:
            self._conn.rollback()
        self._conn.close()
```

Points d'attention sur cette couche :
- `Json(x)` de psycopg2 : remplace l'import par une petite fonction `Json = lambda x: x` quand on est en SQLite. `_encode` sérialise déjà les dict/list.
- **`unaccent` est une fonction Python qui renvoie du minuscule.** Les deux côtés passent dedans, donc `LIKE` fonctionne sans souci d'accents ni de casse. C'est exactement le comportement attendu de `unaccent() ILIKE unaccent()`.
- `ILIKE ANY(%s)` ne peut **pas** se traduire par regex : réécris ces deux endroits à la main dans `dkmon/characters.py` (générer `" OR ".join("c.categories LIKE ?" ...)`).
- `SERIAL`, `JSONB`, `::int`, `::text` : corrige-les **directement dans le SQL** (`init_db()` et les requêtes concernées) plutôt que par regex, c'est plus sûr.
- `executescript` fait un COMMIT implicite et n'accepte pas de paramètres : réserve-le à `init_db()`.

### 1.3 Sélection du moteur dans `database.py`

```python
DB_ENGINE = os.environ.get("DKMON_DB", "sqlite").lower()

def get_sqlite_path():
    return os.environ.get("DKMON_DB_PATH") or os.path.join(APP_DIR_OR_ROOT, "data", "dkmon.db")

def get_conn():
    if DB_ENGINE == "postgres":
        ...  # code psycopg2 actuel, inchangé
    from db_sqlite import CompatConnection
    return CompatConnection(get_sqlite_path())
```
- Importe `psycopg2` **seulement** dans la branche postgres (import paresseux), pour que l'exe n'en dépende pas.
- `config.bootstrap_env()` ne doit plus exiger `DATABASE_URL` en mode SQLite.
- `get_database_diagnostics()` (`database.py:1201`) : ajouter un cas SQLite (chemin du fichier, nombre de lignes de `pokemon`).
- Retirer `psycopg2-binary` des dépendances obligatoires : le déplacer dans `requirements-postgres.txt`.

### 1.4 Script de migration PostgreSQL → SQLite

Crée `scripts/export_postgres_to_sqlite.py` :
1. Se connecte à PostgreSQL (`DKMON_DB=postgres`, identifiants du `.env`).
2. Crée un `data/dkmon.db` **vide** et appelle `init_db()` en mode SQLite pour créer le schéma.
3. Pour **chaque table** de `init_db()`, lit toutes les lignes de PostgreSQL et les insère dans SQLite. Les dict/list passent en `json.dumps`, les `datetime` en `isoformat()`. Les insertions se font dans une transaction, par lots de 500 (`executemany`).
4. Affiche un tableau `table | lignes PG | lignes SQLite`, et sort avec une erreur si un compte diffère.
5. Termine par `VACUUM;` et `ANALYZE;`.

Ordre d'insertion : respecte les clés étrangères (`regions` → `pokemon` → tables `pokemon_*` → `characters` → tables `character_*` → caches). Tu peux aussi faire `PRAGMA foreign_keys=OFF` pendant l'import.

Ajoute aussi des index si absents : `pokemon(name)`, `pokemon_cache(name)`, `characters(slug)`, et chaque `*_cache(name)`.

### 1.5 Adapter les autres scripts

- `scripts/create_local_db.py` et `scripts/sync_bulbapedia_characters.py` utilisent `get_conn` / psycopg2 : ils doivent fonctionner avec les deux moteurs. Sinon, documente en en-tête qu'ils nécessitent `DKMON_DB=postgres`.
- `tests/conftest.py` : forcer `DKMON_DB=sqlite` et pointer `DKMON_DB_PATH` vers `data/dkmon.db`.

### ✅ Validation phase 1

- [ ] PostgreSQL **arrêté** : `python app.py` démarre, et `/`, `/pokedex`, `/pokemon/charizard`, `/personnages`, `/jeux`, `/regions`, `/mini-jeux` s'affichent correctement.
- [ ] Recherche de personnage avec accent : `/personnages?q=pierre` et la recherche globale fonctionnent sans tenir compte des accents.
- [ ] `/api/pokemon?gen=1` renvoie `total == 151`, et `/api/pokemon?move=earthquake` renvoie environ 292.
- [ ] `python -m pytest -q` : **40 tests passent** avec SQLite.
- [ ] `DKMON_DB=postgres python app.py` fonctionne toujours (pas de régression du mode web).
- [ ] Le script de migration affiche des comptes identiques pour toutes les tables.
- Commit : `feat(db): moteur SQLite par défaut + migration depuis PostgreSQL`.

---

## Phase 2 : rendre l'app « empaquetable »

Une fois installée, l'app vit dans `C:\Program Files\DKmon\` (**lecture seule**). Il faut donc séparer les fichiers en lecture seule (code, static, base de départ) des fichiers modifiables (base de l'utilisateur, posters téléchargés).

### 2.1 Chemins

Dans `dkmon/core.py`, `APP_DIR` est calculé depuis `__file__`. Avec PyInstaller, les fichiers embarqués sont dans `sys._MEIPASS`. Remplace par :

```python
import sys
if getattr(sys, "frozen", False):
    APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

USER_DATA_DIR = os.environ.get("DKMON_USER_DATA") or APP_DIR   # fourni par Electron
```
Vérifie aussi `config.py` (`PROJECT_ROOT`, `API_SERVER_DIR`) et `database.py` : tout chemin vers `data/` ou `static/` doit dériver d'`APP_DIR`.

### 2.2 Base de données utilisateur

Au démarrage, si `DKMON_USER_DATA` est défini :
- base de départ en lecture seule : `APP_DIR/data/dkmon-seed.db` ;
- base de travail : `USER_DATA_DIR/dkmon.db`. **Si elle n'existe pas, copie le seed** (`shutil.copy2`) puis utilise-la ;
- donc `DKMON_DB_PATH = USER_DATA_DIR/dkmon.db`.

Cela garde les écritures (caches, admin) possibles même dans Program Files.

### 2.3 Écritures de fichiers

- `dkmon/anime.py:131` écrit des posters sur le disque : rediriger vers `USER_DATA_DIR/posters/` et servir ce dossier via une route Flask dédiée. En mode hors ligne strict, tu peux aussi désactiver ce téléchargement.
- Chercher toute autre écriture : `grep -rn "open(.*['\"]w\|makedirs\|\.save(" dkmon`.

### 2.4 Lanceur serveur dédié au bureau

Crée `desktop_server.py` à la racine :

```python
import os, socket, sys

os.environ.setdefault("DKMON_OFFLINE", "1")
os.environ.setdefault("DKMON_DB", "sqlite")

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]

if __name__ == "__main__":
    port = int(os.environ.get("PORT") or free_port())
    import dkmon
    print(f"DKMON_READY port={port}", flush=True)   # Electron lit cette ligne sur stdout
    from waitress import serve                       # serveur WSGI de production, pur Python
    serve(dkmon.app, host="127.0.0.1", port=port, threads=8)
```
- Ajoute `waitress` aux dépendances. Le serveur de dev Flask n'est pas fait pour la production, et `gunicorn` ne fonctionne pas sous Windows.
- **Écoute uniquement sur `127.0.0.1`** : jamais `0.0.0.0` dans la version bureau.
- Désactive ou protège les routes d'admin (`dkmon/admin.py`) dans la version bureau, par exemple avec la variable `DKMON_DESKTOP=1`.

### ✅ Validation phase 2

- [ ] `set DKMON_USER_DATA=%TEMP%\dkmon-test && python desktop_server.py` affiche `DKMON_READY port=…`, crée `%TEMP%\dkmon-test\dkmon.db` et sert le site sur ce port.
- [ ] Un second lancement réutilise la base existante (pas de nouvelle copie).
- [ ] Les tests passent toujours.
- Commit : `feat(desktop): chemins compatibles exe + lanceur waitress`.

---

## Phase 3 : empaqueter le serveur avec PyInstaller

### 3.1 Installation

```bash
python -m venv .venv-build
.venv-build\Scripts\activate
pip install -r requirements.txt waitress pyinstaller
```
Utilise un venv **propre**, sinon PyInstaller embarque des paquets inutiles.

### 3.2 Fichier `dkmon-server.spec`

Mode **`--onedir`** (dossier), pas `--onefile`. Avec 550 Mo de données, `--onefile` se décompresserait à chaque lancement : démarrage de plusieurs dizaines de secondes, et faux positifs fréquents des antivirus.

```python
# dkmon-server.spec
block_cipher = None
a = Analysis(
    ["desktop_server.py"],
    pathex=["."],
    datas=[
        ("templates", "templates"),
        ("static", "static"),
        ("data", "data"),                 # contient dkmon-seed.db
    ],
    hiddenimports=[
        "dkmon.core", "dkmon.constants", "dkmon.pokemon", "dkmon.characters",
        "dkmon.regions", "dkmon.anime", "dkmon.games", "dkmon.admin", "dkmon.home",
        "dkmon.search", "dkmon.views_pages", "dkmon.views_api", "waitress",
    ],
    excludes=["psycopg2", "tkinter", "pytest"],
)
pyz = PYZ(a.pure, cipher=block_cipher)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="dkmon-server",
          console=False, icon="desktop/build/icon.ico")
coll = COLLECT(exe, a.binaries, a.datas, name="dkmon-server")
```
- **`console=False`** : aucune fenêtre noire. Pour déboguer, passer temporairement à `True`.
- Avant de lancer le build, génère `data/dkmon-seed.db` avec `python scripts/build_seed_db.py` (base allégée : 343 Mo au lieu de 718), et exclus du build `data/dkmon.db` ainsi que les fichiers bruts inutiles à l'exécution (par exemple `data/bulbapedia/*/raw` s'ils existent). Vérifie d'abord ce que le code lit réellement.
- Commande : `pyinstaller dkmon-server.spec --noconfirm --clean` produit `dist/dkmon-server/dkmon-server.exe`.

### ✅ Validation phase 3

- [ ] **Sur une session sans Python dans le PATH** (ou après avoir renommé le venv), `dist\dkmon-server\dkmon-server.exe` démarre et le site s'affiche sur le port annoncé.
- [ ] Les images, les cris et le Pokédex complet fonctionnent, sans Internet (coupe le Wi-Fi pour tester).
- Commit : `build: spec PyInstaller du serveur`.

---

## Phase 4 : l'application Electron

### 4.1 Initialisation

```bash
mkdir desktop && cd desktop
npm init -y
npm install --save-dev electron electron-builder
npm install electron-window-state
```

Structure :
```
desktop/
  package.json
  main.js          ← processus principal
  preload.js       ← pont sécurisé fenêtre ↔ main
  splash.html      ← écran de chargement (logo DKmon, fond #0a0838)
  build/icon.ico   ← icône 256×256 (générée depuis static/DKmon Logo.png)
```

### 4.2 `main.js` : comportement attendu

1. **Instance unique :** `app.requestSingleInstanceLock()`. Si une instance tourne déjà, remettre sa fenêtre au premier plan et quitter.
2. **Splash :** afficher `splash.html` dans une petite fenêtre sans cadre (420×300).
3. **Démarrer le serveur :**
   - chemin : `app.isPackaged ? path.join(process.resourcesPath, 'server', 'dkmon-server.exe') : '../dist/dkmon-server/dkmon-server.exe'` ;
   - `spawn(exe, [], { env: { ...process.env, DKMON_USER_DATA: app.getPath('userData'), DKMON_DESKTOP: '1' }, windowsHide: true })` ;
   - lire `stdout` jusqu'à `DKMON_READY port=(\d+)` ;
   - puis interroger `http://127.0.0.1:<port>/api/healthz` toutes les 300 ms jusqu'à recevoir 200 (au plus 60 s, sinon boîte de dialogue d'erreur avec le chemin du log).
4. **Fenêtre principale personnalisée :**
   ```js
   const state = windowStateKeeper({ defaultWidth: 1360, defaultHeight: 860 });
   win = new BrowserWindow({
     x: state.x, y: state.y, width: state.width, height: state.height,
     minWidth: 1024, minHeight: 640,
     frame: false,                         // pas de cadre Windows natif
     titleBarStyle: 'hidden',
     titleBarOverlay: { color: '#0a0838', symbolColor: '#ffcb05', height: 36 },
     backgroundColor: '#0a0838',
     icon: path.join(__dirname, 'build', 'icon.ico'),
     show: false,
     webPreferences: { preload: path.join(__dirname, 'preload.js'),
                       contextIsolation: true, nodeIntegration: false, sandbox: true },
   });
   state.manage(win);                       // mémorise taille / position / maximisé
   win.loadURL(`http://127.0.0.1:${port}/`);
   win.once('ready-to-show', () => { splash.destroy(); win.show(); });
   ```
   `titleBarOverlay` donne les vrais boutons Windows (réduire / agrandir / fermer) aux couleurs DKmon, avec le snap Windows 11 au survol. C'est l'option recommandée. L'alternative est de dessiner soi-même les boutons et de les relier via `preload.js` (`ipcRenderer.send('win:minimize')`, etc.).
5. **Zone de déplacement :** le header du site doit servir de barre de titre. Injecter du CSS au chargement, uniquement dans Electron :
   ```js
   win.webContents.on('did-finish-load', () => win.webContents.insertCSS(`
     .dk-header { -webkit-app-region: drag; padding-right: 140px; }
     .dk-header a, .dk-header button, .dk-header input, .dk-header .dropdown-menu
       { -webkit-app-region: no-drag; }
   `));
   ```
   Le `padding-right` évite que le menu passe sous les boutons Windows. Vérifie le nom réel de la classe du header dans `templates/base.html`.
6. **Liens externes :** `win.webContents.setWindowOpenHandler(({url}) => { if (!url.startsWith('http://127.0.0.1')) shell.openExternal(url); return { action: 'deny' }; })`. Bloque aussi `will-navigate` vers l'extérieur.
7. **Menu :** `Menu.setApplicationMenu(null)` (pas de barre de menu). Raccourcis : `F5` pour recharger, `F11` pour le plein écran, `Ctrl+Shift+I` pour les DevTools **en dev seulement**.
8. **Arrêt propre :** à `before-quit` et `window-all-closed`, tuer le serveur. Sous Windows, `child.kill()` ne tue pas les sous-processus : utiliser `spawn('taskkill', ['/pid', child.pid, '/T', '/F'])`.
9. **Logs :** rediriger stdout/stderr du serveur vers `app.getPath('logs')/server.log`.

### 4.3 `package.json` (electron-builder)

```json
{
  "name": "dkmon",
  "productName": "DKmon",
  "version": "1.0.0",
  "main": "main.js",
  "scripts": {
    "start": "electron .",
    "dist": "electron-builder --win nsis"
  },
  "build": {
    "appId": "com.dkmon.pokedex",
    "productName": "DKmon",
    "directories": { "output": "release" },
    "files": ["main.js", "preload.js", "splash.html", "build/icon.ico"],
    "extraResources": [
      { "from": "../dist/dkmon-server", "to": "server" }
    ],
    "asar": true,
    "win": { "target": "nsis", "icon": "build/icon.ico" },
    "nsis": {
      "oneClick": false,
      "allowToChangeInstallationDirectory": true,
      "createDesktopShortcut": true,
      "createStartMenuShortcut": true,
      "shortcutName": "DKmon",
      "installerLanguages": ["fr_FR"],
      "language": "1036"
    }
  }
}
```
Le serveur passe par **`extraResources`** (hors de l'archive asar) : un `.exe` ne peut pas être lancé depuis l'intérieur d'un asar.

### ✅ Validation phase 4

- [ ] `cd desktop && npm start` : splash, puis la fenêtre DKmon sans cadre Windows, avec les boutons aux couleurs DKmon.
- [ ] La fenêtre se déplace en tirant le header ; les liens et menus du header restent cliquables.
- [ ] Fermer puis rouvrir : même taille et même position.
- [ ] Après fermeture, **aucun** `dkmon-server.exe` dans le Gestionnaire des tâches.
- [ ] Un lien externe s'ouvre dans le navigateur par défaut, pas dans l'app.
- [ ] Lancer deux fois : une seule fenêtre.
- Commit : `feat(desktop): shell Electron avec fenêtre personnalisée`.

---

## Phase 5 : construire l'installateur

### 5.1 Script de build complet

Crée `build_exe.ps1` à la racine pour que tout se fasse en une commande :
```powershell
$ErrorActionPreference = "Stop"
# 0. Temporaires et caches sur D: (C: presque plein)
New-Item -ItemType Directory -Force D:\build-tmp | Out-Null
$env:TEMP = "D:\build-tmp"; $env:TMP = "D:\build-tmp"
$env:npm_config_cache = "D:\build-tmp\npm-cache"
$env:ELECTRON_CACHE = "D:\build-tmp\electron-cache"
$env:ELECTRON_BUILDER_CACHE = "D:\build-tmp\electron-builder-cache"
# 1. Base de départ allégée (HTML brut retiré, doublon pokemon_cache vidé)
.\.venv-build\Scripts\python.exe scripts\build_seed_db.py
# 1b. Icône et logo de l'app (non versionnés, générés depuis static/DKmon Logo.png)
.\.venv-build\Scripts\python.exe scripts\make_desktop_assets.py
# 2. Serveur Python
.\.venv-build\Scripts\pyinstaller.exe dkmon-server.spec --noconfirm --clean
# 3. Installateur Electron
Push-Location desktop
npm ci
npm run dist
Pop-Location
Write-Host "Installateur : desktop\release\DKmon Setup 1.0.0.exe"
```

### 5.2 `.gitignore` à compléter

```
build/
dist/
desktop/node_modules/
desktop/release/
.venv-build/
data/*.db
data/*.db-wal
data/*.db-shm
```

### 5.3 Taille

Environ 550 Mo de données, donc un installateur d'environ 600 Mo. Si c'est trop :
- convertir les images PNG/JPG de `static/images` en **WebP** (gain typique de 50 à 70 %), avec un script Pillow, puis mettre à jour les extensions dans le code et la base ;
- supprimer de `data/` les fichiers bruts qui ne servent qu'aux scripts de synchronisation.

Ces optimisations sont **facultatives**. Fais-les seulement après avoir obtenu un premier `.exe` fonctionnel.

### ✅ Validation finale

Sur un PC Windows **sans Python, sans PostgreSQL, sans Node, et hors ligne** (ou une VM, ou Windows Sandbox) :
- [ ] `DKmon Setup 1.0.0.exe` s'installe, en français, avec un raccourci sur le Bureau et dans le menu Démarrer.
- [ ] L'app démarre en moins de 10 secondes et toutes les sections fonctionnent : Pokédex et recherche (y compris par capacité ou talent), fiches, personnages, jeux, comparateur, régions, Team Builder (lien, image, Showdown), mini-jeux, mode sombre.
- [ ] Les favoris, l'équipe, les badges et le thème sont conservés après redémarrage. Electron conserve le `localStorage` par origine : garde donc **un port fixe** (voir la note ci-dessous).
- [ ] La désinstallation via « Applications » de Windows retire bien l'app.

> **⚠ Note importante sur le `localStorage` :** il est lié à l'origine `http://127.0.0.1:<port>`. Avec un port aléatoire à chaque lancement, l'utilisateur **perdrait ses favoris, son équipe et ses badges**. Solution : Electron essaie d'abord un port fixe (par exemple `47823`) et ne prend un port libre que si celui-ci est occupé. On passe ce port au serveur via la variable d'environnement `PORT`, que `desktop_server.py` lit déjà.

---

## Dépannage rapide

| Symptôme | Cause probable | Solution |
|---|---|---|
| Page vide, aucune erreur | Requête SQL cassée avalée par `except Exception: pass` | `DKMON_DEBUG_SQL=1`, lire `server.log` |
| `no such function: unaccent` | Fonction non enregistrée sur la connexion | `create_function("unaccent", …)` dans `CompatConnection` |
| `TypeError: string indices must be integers` | Colonne JSON non décodée | Ajouter la colonne à `JSON_COLUMNS` |
| `Error binding parameter` | dict/list passé tel quel à SQLite | Vérifier `_encode` et les appels `Json(...)` |
| `database is locked` | Écritures concurrentes (threads de préchauffage) | WAL + `timeout=30` (déjà prévu) ; éviter de garder une connexion ouverte longtemps |
| `TemplateNotFound` dans l'exe | `templates/` absent des `datas` ou `APP_DIR` faux | Vérifier le `.spec` et `sys._MEIPASS` |
| Fenêtre noire de console | `console=True` dans le `.spec` | Repasser à `False` |
| Antivirus bloque l'exe | Binaire PyInstaller non signé | Mode `--onedir` (déjà), et signer le code si l'app est distribuée publiquement |
| L'app ne se ferme pas complètement | Processus serveur orphelin | `taskkill /T /F` sur le PID |

---

## Récapitulatif des fichiers à créer ou modifier

| Fichier | Action |
|---|---|
| `db_sqlite.py` | **Créer** : couche de compatibilité SQLite |
| `database.py` | Modifier : choix du moteur, schéma SQLite, requêtes `->>`, `::`, `unaccent` |
| `dkmon/characters.py` | Modifier : `ILIKE ANY` (l. 671, 746) |
| `dkmon/admin.py` | Modifier : `'[]'::jsonb` (l. 511), désactiver en mode bureau |
| `dkmon/core.py` | Modifier : `APP_DIR` compatible PyInstaller, `USER_DATA_DIR` |
| `dkmon/anime.py` | Modifier : écritures de posters vers `USER_DATA_DIR` |
| `config.py` | Modifier : `DATABASE_URL` facultatif en SQLite |
| `scripts/export_postgres_to_sqlite.py` | **Créer** : migration |
| `desktop_server.py` | **Créer** : lanceur waitress |
| `dkmon-server.spec` | **Créer** : build PyInstaller |
| `desktop/` (`main.js`, `preload.js`, `splash.html`, `package.json`, `build/icon.ico`) | **Créer** : app Electron |
| `build_exe.ps1` | **Créer** : build complet |
| `requirements.txt` / `requirements-postgres.txt` | Modifier : ajouter `waitress`, sortir `psycopg2-binary` |
| `tests/conftest.py` | Modifier : forcer SQLite |
| `.gitignore` | Compléter |
