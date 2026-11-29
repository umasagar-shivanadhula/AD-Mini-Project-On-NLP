"""Error responses: JSON for the API, a styled page for everything else."""
from flask import jsonify, render_template, request
from flask_wtf.csrf import CSRFError


def register_error_handlers(app):
    def respond(status, title, message):
        if request.path.startswith("/api/"):
            return jsonify({"error": message}), status
        return render_template("error.html", status=status, title=title,
                               message=message), status

    @app.errorhandler(CSRFError)
    def csrf_failed(_error):
        return respond(400, "This page expired",
                       "Your session token is missing or out of date. "
                       "Reload the page and try again.")

    @app.errorhandler(404)
    def not_found(_error):
        return respond(404, "Page not found",
                       "There is nothing at this address.")

    @app.errorhandler(413)
    def too_large(_error):
        return respond(413, "Too much data",
                       "That request is too large. Use a shorter text.")

    @app.errorhandler(500)
    def server_error(_error):
        return respond(500, "Something went wrong",
                       "The server could not finish the request. Try again.")
