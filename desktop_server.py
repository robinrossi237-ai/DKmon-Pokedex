"""Loopback-only WSGI server used by the desktop application."""

import os
import socket
import threading


os.environ.setdefault("DKMON_OFFLINE", "1")
os.environ.setdefault("DKMON_DB", "sqlite")


def free_port():
    with socket.socket() as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        return server_socket.getsockname()[1]


if __name__ == "__main__":
    port = int(os.environ.get("PORT") or free_port())
    os.environ["PORT"] = str(port)

    import dkmon
    from waitress import serve

    def warm_up():
        # Prépare le catalogue de recherche juste après le premier affichage de l'accueil,
        # pour que la première recherche (Ctrl+K) réponde tout de suite.
        dkmon.core.first_home_served.wait(dkmon.HOME_FIRST_WAIT_SECONDS)
        try:
            client = dkmon.app.test_client()
            client.get("/api/search?q=pi&scope=all")
            client.get("/api/search?q=pi&scope=pokemon")
        except Exception as exc:  # préchauffage facultatif
            print(f"warm_up: {exc}", flush=True)

    threading.Thread(target=warm_up, name="dkmon-warmup", daemon=True).start()

    print(f"DKMON_READY port={port}", flush=True)
    serve(dkmon.app, host="127.0.0.1", port=port, threads=8)
