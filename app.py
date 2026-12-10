import os

import click
from dotenv import load_dotenv
from flask import Flask
from werkzeug.security import generate_password_hash

from db import close_db, get_db

load_dotenv()  # reads .env

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.teardown_appcontext(close_db)  # runs close_db at the end of every request


@app.route("/")
def home():
    row = get_db().execute("SELECT count(*) AS total FROM users").fetchone()
    return f"Hello, tracker! There are {row['total']} users."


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