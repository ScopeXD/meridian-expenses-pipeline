import importlib
import secrets

import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Isolate database and signing key for this test
    db_path = tmp_path / "test_expenses.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET_KEY", secrets.token_hex(32))

    # Import/reload app only after environment is configured
    import app as app_module
    importlib.reload(app_module)

    # Seed the isolated database
    from seed import seed_database
    seed_database(db_path)

    # Provide Flask test client
    app_module.app.config["TESTING"] = True

    with app_module.app.test_client() as test_client:
        yield test_client