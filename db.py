import os

import psycopg
from flask import g
from psycopg.rows import dict_row


def get_db():
    """Open one database connection per request and reuse it."""
    if "db" not in g:
        g.db = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    return g.db


def close_db(error=None):
    """At the end of a request, save the changes if all went well, then disconnect."""
    db = g.pop("db", None)
    if db is not None:
        if error is None:
            db.commit()
        else:
            db.rollback()
        db.close()