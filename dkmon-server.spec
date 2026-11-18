block_cipher = None

a = Analysis(
    ["desktop_server.py"],
    pathex=["."],
    datas=[
        ("templates", "templates"),
        ("static", "static"),
        ("data/dkmon-seed.db", "data"),
        ("data/games.json", "data"),
    ],
    hiddenimports=[
        "dkmon.core",
        "dkmon.constants",
        "dkmon.pokemon",
        "dkmon.characters",
        "dkmon.regions",
        "dkmon.anime",
        "dkmon.games",
        "dkmon.admin",
        "dkmon.home",
        "dkmon.search",
        "dkmon.views_pages",
        "dkmon.views_api",
        "waitress",
    ],
    excludes=["psycopg2", "tkinter", "pytest"],
)

pyz = PYZ(a.pure, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="dkmon-server",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="dkmon-server")
