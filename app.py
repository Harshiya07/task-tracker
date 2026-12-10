import os
import mimetypes

import click
from dotenv import load_dotenv
from flask import Flask, render_template
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash

import lifecycle
from db import close_db, finish_request, get_db
from errors import RuleError
import auth
import projects
import seed
import tasks
import dashboard
import task_list



load_dotenv()  # reads .env

# Windows can report .css files with the wrong type, which makes browsers
# ignore the stylesheet. This sets it correctly everywhere.
mimetypes.add_type("text/css", ".css")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
# Online, the login cookie must only travel over HTTPS. Locally there is no HTTPS.
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE") == "1"
app.after_request(finish_request)  # commit or undo the request's changes
app.teardown_appcontext(close_db)  # runs close_db at the end of every request
app.register_blueprint(auth.bp)  # adds the /login and /logout pages
app.register_blueprint(projects.bp)  # adds the /projects pages
app.register_blueprint(tasks.bp)  # adds the task pages
app.register_blueprint(dashboard.bp)  # adds the dashboard and alerts
app.register_blueprint(task_list.bp)  # adds the list of all tasks
app.cli.add_command(seed.seed_demo)  # adds: flask --app app seed-demo

# Lets every template use these names.
app.jinja_env.globals.update(
    STATUSES=lifecycle.STATUSES,
    PRIORITIES=tasks.PRIORITIES,
    move_label=lifecycle.move_label,
)


@app.errorhandler(RuleError)
def rule_error(error):
    """A broken business rule: explain it, with status 409 (conflict)."""
    return render_template("error.html", title="That change was rejected", message=error), 409


@app.errorhandler(HTTPException)
def http_error(error):
    """403, 404 and other errors, shown inside our own page layout."""
    return render_template("error.html", title=error.name, message=error.description), error.code





@app.cli.command("create-user")
@click.argument("email")
@click.argument("name")
@click.argument("role")
def create_user(email, name, role):
    """Add a user from the terminal: flask --app app create-user EMAIL NAME ROLE"""
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
    get_db().execute(
        "INSERT INTO users (email, name, password_hash, role) VALUES (%s, %s, %s, %s)",
        [email.lower(), name, generate_password_hash(password), role],
    )
    get_db().commit()  # terminal commands are not requests, so save here
    click.echo(f"Created {role}: {email}")