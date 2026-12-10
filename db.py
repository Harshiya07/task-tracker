import os

import psycopg
from flask import g
from psycopg.rows import dict_row


def get_db():
    """Open one database connection per request and reuse it."""
    if "db" not in g:
        g.db = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    return g.db


def finish_request(response):
    """Save the request's changes only if it succeeded (status below 400).

    Rule errors and failed forms answer 400 or 409, so everything that request
    changed is undone, and nothing is ever half-saved.
    """
    db = g.get("db")
    if db is not None:
        if response.status_code < 400:
            db.commit()
        else:
            db.rollback()
    return response


def close_db(error=None):
    """At the end of every request, disconnect. Anything not committed is discarded."""
    db = g.pop("db", None)
    if db is not None:
        db.close()