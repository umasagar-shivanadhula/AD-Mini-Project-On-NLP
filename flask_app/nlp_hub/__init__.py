"""Next-Gen NLP Hub: Flask application factory."""
import secrets

from flask import Flask, request
from flask_login import current_user

from .auth import bp as auth_bp
from .config import load_config
from .errors import register_error_handlers
from .extensions import csrf, db, login_manager
from .history import bp as history_bp
from .modules import load_modules
from .routes import create_blueprint


def create_app(modules=None, config=None):
    """Build the app. Tests can pass their own modules and settings."""
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.from_mapping(load_config())
    app.config.update(config or {})
    app.json.sort_keys = False

    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = secrets.token_hex(32)
        app.logger.warning(
            "SECRET_KEY is not set. Using a temporary key, so everyone is "
            "logged out when the server restarts. See .env.example.")

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    if modules is None:
        modules = load_modules()
    app.extensions["nlp_modules"] = modules

    app.register_blueprint(create_blueprint(modules))
    app.register_blueprint(auth_bp)
    app.register_blueprint(history_bp)
    register_error_handlers(app)

    @app.context_processor
    def navigation():
        return {"nav_modules": list(modules.values())}

    @app.after_request
    def do_not_cache_private_pages(response):
        """Stops the Back button showing private pages after logout."""
        if request.endpoint != "static" and current_user.is_authenticated:
            response.headers["Cache-Control"] = "no-store"
        return response

    with app.app_context():
        db.create_all()
    return app
