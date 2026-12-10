import os

import click
from dotenv import load_dotenv
from flask import Flask, render_template
from werkzeug.security import generate_password_hash

from db import close_db, get_db
import auth
import projects
from auth import login_required

load_dotenv()  # reads .env

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.teardown_appcontext(close_db)  # runs close_db at the end of every request
app.register_blueprint(auth.bp)  # adds the /login and /logout pages
app.register_blueprint(projects.bp)  # adds the /projects pages

@app.route("/")
@login_required
def home():
    return render_template("home.html")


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
    click.echo(f"Created {role}: {email}")