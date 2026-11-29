"""Register, log in and log out."""
from urllib.parse import urlsplit

from flask import (Blueprint, flash, jsonify, redirect, render_template, request,
                   session, url_for)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy.exc import IntegrityError

from ..extensions import db, login_manager
from ..models import User
from .forms import LoginForm, RegisterForm

bp = Blueprint("auth", __name__, url_prefix="/auth")


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except ValueError:
        return None


@login_manager.unauthorized_handler
def unauthorized():
    """API callers get JSON; browsers are sent to the login page."""
    if request.path.startswith("/api/"):
        return jsonify({"error": "Log in to use this feature."}), 401
    flash("Log in to continue.", "info")
    # Only a page you can open with GET makes sense to return to.
    target = request.path if request.method == "GET" else None
    return redirect(url_for("auth.login", next=target))


def is_safe_next(target):
    """Only allow redirects to a path on this site (no open redirects)."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    if "\\" in target or any(ord(char) < 32 for char in target):
        return False
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc


def start_session(user):
    """Log the user in with a fresh session, then go where they were heading."""
    session.clear()
    login_user(user)
    target = request.args.get("next")
    return redirect(target if is_safe_next(target) else url_for("nlp_hub.index"))


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("nlp_hub.index"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(username=form.username.data)
        user.set_password(form.password.data)
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:  # someone took the name a moment ago
            db.session.rollback()
            form.username.errors = ["That username is taken."]
        else:
            response = start_session(user)
            flash("Account created. You are logged in.", "success")
            return response
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("nlp_hub.index"))
    form = LoginForm()
    failed = False
    if form.validate_on_submit():
        user = User.find_by_username(form.username.data)
        if user and user.check_password(form.password.data):
            response = start_session(user)
            flash(f"Logged in as {user.username}.", "success")
            return response
        failed = True  # one message, so we do not reveal which part was wrong
    return render_template("auth/login.html", form=form, failed=failed)


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    logout_user()
    flash("You are logged out.", "success")
    return redirect(url_for("nlp_hub.index"))
