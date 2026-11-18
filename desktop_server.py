"""Loopback-only WSGI server used by the desktop application."""

import os
import socket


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

    print(f"DKMON_READY port={port}", flush=True)
    serve(dkmon.app, host="127.0.0.1", port=port, threads=8)
