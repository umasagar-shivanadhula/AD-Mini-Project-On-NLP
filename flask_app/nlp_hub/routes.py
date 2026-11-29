"""NLP routes. One generic route serves every registered module."""
from flask import Blueprint, abort, current_app, jsonify, render_template, request
from flask_login import current_user, login_required

from .history.service import save_analysis

MAX_CHARS = 20_000


def create_blueprint(modules):
    bp = Blueprint("nlp_hub", __name__)

    def error(message, status):
        return jsonify({"error": message}), status

    @bp.get("/")
    def index():
        return render_template("home.html", modules=modules.values())

    @bp.get("/features/<name>")
    @login_required
    def feature(name):
        module = modules.get(name)
        if module is None:
            abort(404)
        return render_template("feature.html", module=module, max_chars=MAX_CHARS)

    @bp.get("/api/modules")
    def list_modules():
        return jsonify([
            {"name": m.name, "title": m.title, "description": m.description}
            for m in modules.values()
        ])

    @bp.post("/api/<name>")
    @login_required
    def analyse(name):
        module = modules.get(name)
        if module is None:
            return error(f"Unknown feature: {name}", 404)

        body = request.get_json(silent=True)
        text = body.get("text") if isinstance(body, dict) else None
        if not isinstance(text, str) or not text.strip():
            return error("Please enter some text.", 400)
        if len(text) > MAX_CHARS:
            return error(f"Text is too long (limit {MAX_CHARS:,} characters).", 413)

        text = text.strip()
        try:
            result = module.run(text)
        except ValueError as exc:
            return error(str(exc), 400)
        except Exception:
            current_app.logger.exception("Module %s failed", name)
            return error("Analysis failed. Check the server log for details.", 500)

        save_analysis(current_user, name, text, result)
        return jsonify(result)

    return bp
