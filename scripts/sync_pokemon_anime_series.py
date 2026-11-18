import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))  # racine du projet (config, database, app)
import argparse
import importlib.util
import sys
from pathlib import Path


def load_app_module():
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    sys.path.insert(0, str(app_path.parent))
    spec = importlib.util.spec_from_file_location("dkmon_app", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(
        description="Synchronise toutes les series Pokemon Jikan dans la base DKmon."
    )
    parser.parse_args()

    module = load_app_module()
    result = module.sync_pokemon_anime_series_catalog()

    print("Pokemon anime sync complete")
    print(f"total_found={result.get('total_found', 0)}")
    print(f"written={result.get('written', 0)}")
    print(f"downloaded_images={result.get('downloaded_images', 0)}")


if __name__ == "__main__":
    main()
