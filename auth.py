import secrets
from functools import wraps

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from db import get_db

bp = Blueprint("auth", __name__)


@bp.before_app_request
def load_user():
    """Before every request, look up who is logged in (or None)."""
    g.user = None
    user_id = session.get("user_id")
    if user_id is not None:
        # Read from the database each time, so a role change applies immediately.
        g.user = get_db().execute(
            "SELECT id, name, email, role FROM users WHERE id = %s", [user_id]
        ).fetchone()


@bp.before_app_request
def check_csrf():
    """Reject form posts that did not come from one of our own pages.

    Every form carries a secret token that other websites cannot read, so they
    cannot trick a logged-in user's browser into submitting our forms.
    """
    if request.method == "POST":
        expected = session.get("csrf_token")
        sent = request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(sent, expected):
            abort(400, "This form expired. Go back, refresh and try again.")


@bp.app_context_processor
def template_helpers():
    """Make csrf_token() usable inside every template."""
    def csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(16)
        return session["csrf_token"]
    return {"csrf_token": csrf_token}


def login_required(view):
    """Send logged-out visitors to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def manager_required(view):
    """Refuse non-managers on the server, even if the page hides the button."""
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "manager":
            abort(403, "Only managers can do this.")
        return view(*args, **kwargs)
    return wrapped


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = get_db().execute(
            "SELECT id, password_hash FROM users WHERE email = %s", [email]
        ).fetchone()
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()  # start a fresh session for the new login
            session["user_id"] = user["id"]
            return redirect(url_for("dashboard.home"))
        # Same message whether the email or the password was wrong,
        # so the page does not reveal who has an account.
        flash("Wrong email or password.")
        return render_template("login.html"), 401
    return render_template("login.html")


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))