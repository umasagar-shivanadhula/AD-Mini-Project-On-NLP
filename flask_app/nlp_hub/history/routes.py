"""The "My History" page."""
from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required

from .service import delete_analysis, paginate_history

bp = Blueprint("history", __name__, url_prefix="/history")

MAX_PAGE = 1_000_000
MAX_ID = 2**63 - 1  # largest integer SQLite can hold


def requested_page():
    return min(max(request.args.get("page", 1, type=int), 1), MAX_PAGE)


@bp.get("/")
@login_required
def index():
    page = requested_page()
    records = paginate_history(current_user, page, current_app.config["HISTORY_PER_PAGE"])
    if page > 1 and not records.items:  # e.g. the last item on a page was deleted
        return redirect(url_for("history.index", page=max(records.pages, 1)))
    return render_template("history.html", records=records,
                           modules=current_app.extensions["nlp_modules"])


@bp.post(f"/<int(max={MAX_ID}):record_id>/delete")
@login_required
def delete(record_id):
    if not delete_analysis(current_user, record_id):
        abort(404)
    flash("Analysis deleted.", "success")
    return redirect(url_for("history.index", page=requested_page()))
