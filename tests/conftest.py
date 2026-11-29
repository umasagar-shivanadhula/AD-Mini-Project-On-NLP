import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nlp_hub import create_app  # noqa: E402
from nlp_hub.extensions import db  # noqa: E402
from nlp_hub.models import AnalysisRecord, User  # noqa: E402
from nlp_hub.modules import load_modules  # noqa: E402

PASSWORD = "correct-horse-battery"


@pytest.fixture(scope="session")
def base_config():
    """Never touches the real database or depends on a local .env."""
    return {
        "TESTING": True,
        "SECRET_KEY": "test-only-key",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",  # in memory, new for each app
        "SESSION_COOKIE_SECURE": False,
        "WTF_CSRF_ENABLED": False,  # CSRF has its own tests in test_auth.py
    }


@pytest.fixture(scope="session")
def nlp_config(base_config):
    """For tests of NLP behaviour only. Login is tested in test_auth.py."""
    return {**base_config, "LOGIN_DISABLED": True}


@pytest.fixture(scope="session")
def modules():
    return load_modules()


@pytest.fixture
def app(base_config, modules):
    return create_app(modules, base_config)


@pytest.fixture
def client(app):
    return app.test_client()


def register(client, username="asha", password=PASSWORD, confirm=None, query=""):
    return client.post(f"/auth/register{query}", data={
        "username": username, "password": password,
        "confirm": password if confirm is None else confirm})


def log_in(client, username="asha", password=PASSWORD, query=""):
    return client.post(f"/auth/login{query}",
                       data={"username": username, "password": password})


def all_users(app):
    with app.app_context():
        return db.session.execute(db.select(User)).scalars().all()


def all_records(app):
    with app.app_context():
        query = db.select(AnalysisRecord).order_by(AnalysisRecord.id)
        return db.session.execute(query).scalars().all()
