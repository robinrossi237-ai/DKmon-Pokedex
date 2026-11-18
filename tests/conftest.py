import os
import sys

import pytest

# La racine du projet doit être importable (app, config, database)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("DKMON_OFFLINE", "1")
os.environ["DKMON_DB"] = "sqlite"
os.environ["DKMON_DB_PATH"] = os.path.join(ROOT, "data", "dkmon.db")


@pytest.fixture(scope="session")
def client():
    import app as dk
    dk.app.config["TESTING"] = True
    with dk.app.test_client() as test_client:
        yield test_client
