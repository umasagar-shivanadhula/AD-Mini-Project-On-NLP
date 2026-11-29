"""Settings, read from environment variables when the app is created."""
import os

TRUE_VALUES = {"1", "true", "yes", "on"}


def load_config(env=None):
    """Return the Flask settings. Empty variables count as unset."""
    env = os.environ if env is None else env
    secure_cookies = env.get("SESSION_COOKIE_SECURE", "").strip().lower() in TRUE_VALUES
    return {
        "SECRET_KEY": env.get("SECRET_KEY") or None,
        # A relative SQLite path is created inside flask_app/instance/
        "SQLALCHEMY_DATABASE_URI": env.get("DATABASE_URL") or "sqlite:///nlp_hub.db",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": secure_cookies,
        "WTF_CSRF_TIME_LIMIT": None,  # the token lasts as long as the session
        "MAX_CONTENT_LENGTH": 1 * 1024 * 1024,  # 1 MB request limit
        "HISTORY_PER_PAGE": 10,
    }
