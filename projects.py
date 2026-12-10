import re

import psycopg
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from auth import login_required, manager_required
from db import get_db

bp = Blueprint("projects", __name__, url_prefix="/projects")

# The one definition of "projects this person may see": managers see every
# project, members only the ones they belong to. Every query that lists
# projects (and later tasks) includes it, so the rule lives in one place.
VISIBLE = """(%(is_manager)s OR EXISTS (
    SELECT 1 FROM project_members m
    WHERE m.project_id = p.id AND m.user_id = %(user_id)s))"""


def viewer():
    """The values VISIBLE needs, for whoever is logged in."""
    return {"is_manager": g.user["role"] == "manager", "user_id": g.user["id"]}


def get_project(project_id):
    """Load one project, or answer 404 if it is missing or not visible."""
    project = get_db().execute(
        f"""SELECT p.*, u.name AS owner_name
            FROM projects p JOIN users u ON u.id = p.owner_id
            WHERE p.id = %(id)s AND {VISIBLE}""",
        {**viewer(), "id": project_id},
    ).fetchone()
    if project is None:
        # 404 rather than 403, so outsiders cannot even tell it exists.
        abort(404)
    return project


def require_active(project):
    """Archived projects are read-only until a manager restores them."""
    if project["archived_at"] is not None:
        abort(409, "This project is archived. Restore it before changing it.")


def all_users():
    return get_db().execute("SELECT id, name FROM users ORDER BY name").fetchall()


@bp.get("")
@login_required
def index():
    archived = request.args.get("archived") == "1"
    projects = get_db().execute(
        f"""SELECT p.*, u.name AS owner_name
            FROM projects p JOIN users u ON u.id = p.owner_id
            WHERE {VISIBLE} AND (p.archived_at IS NOT NULL) = %(archived)s
            ORDER BY p.name""",
        {**viewer(), "archived": archived},
    ).fetchall()
    return render_template("projects.html", projects=projects, archived=archived)


@bp.get("/<int:project_id>")
@login_required
def show(project_id):
    project = get_project(project_id)
    members = get_db().execute(
        """SELECT u.id, u.name FROM project_members m JOIN users u ON u.id = m.user_id
           WHERE m.project_id = %s ORDER BY u.name""",
        [project_id],
    ).fetchall()
    member_ids = {member["id"] for member in members}
    others = [user for user in all_users() if user["id"] not in member_ids]
    tasks = get_db().execute(
           """SELECT t.*, (t.status <> 'done' AND t.due_date < current_date) IS TRUE AS is_overdue,
                  (SELECT string_agg(u.name, ', ' ORDER BY u.name) FROM task_assignees a
                   JOIN users u ON u.id = a.user_id WHERE a.task_id = t.id) AS assignees
           FROM tasks t WHERE t.project_id = %s AND t.deleted_at IS NULL
           ORDER BY t.status = 'done', t.due_date NULLS LAST, t.priority DESC, t.id""",
        [project_id],
    ).fetchall()
    return render_template(
        "project.html", project=project, members=members, others=others, tasks=tasks
    )


@bp.route("/new", methods=["GET", "POST"])
@manager_required
def new():
    return project_form(None)


@bp.route("/<int:project_id>/edit", methods=["GET", "POST"])
@manager_required
def edit(project_id):
    project = get_project(project_id)
    require_active(project)
    return project_form(project)


def project_form(project):
    """Show the create/edit form, or save it. project is None when creating."""
    values = project or {}
    if request.method == "POST":
        values = request.form
        key = values.get("key", "").strip().upper()
        name = values.get("name", "").strip()
        description = values.get("description", "").strip()
        owner_id = values.get("owner_id", type=int)

        # Checked here too, to show a friendly message. The database checks
        # the same rules again, in case any code ever skips this.
        error = None
        if not re.fullmatch(r"[A-Z][A-Z0-9]{1,9}", key):
            error = "The key must be 2 to 10 letters or digits, starting with a letter."
        elif not name:
            error = "Enter a project name."
        elif owner_id not in {user["id"] for user in all_users()}:
            error = "Choose an owner."

        if error is None:
            db = get_db()
            try:
                # A savepoint: if the insert fails, only it is undone and the
                # rest of the request can carry on.
                with db.transaction():
                    if project is None:
                        project_id = db.execute(
                            """INSERT INTO projects (key, name, description, owner_id)
                               VALUES (%s, %s, %s, %s) RETURNING id""",
                            [key, name, description, owner_id],
                        ).fetchone()["id"]
                    else:
                        project_id = project["id"]
                        db.execute(
                            """UPDATE projects SET key = %s, name = %s, description = %s,
                               owner_id = %s WHERE id = %s""",
                            [key, name, description, owner_id, project_id],
                        )
            except psycopg.errors.UniqueViolation:
                error = f"Another project already uses the key {key}."
            else:
                # The owner always belongs to their own project.
                add_member_row(project_id, owner_id)
                flash("Project saved.")
                return redirect(url_for("projects.show", project_id=project_id))
        flash(error)
        status = 400
    else:
        status = 200
    return render_template(
        "project_form.html", project=project, values=values, users=all_users()
    ), status


@bp.post("/<int:project_id>/archive")
@manager_required
def archive(project_id):
    get_project(project_id)
    get_db().execute("UPDATE projects SET archived_at = now() WHERE id = %s", [project_id])
    flash("Project archived. Nothing was deleted, and you can restore it.")
    return redirect(url_for("projects.show", project_id=project_id))


@bp.post("/<int:project_id>/restore")
@manager_required
def restore(project_id):
    get_project(project_id)
    get_db().execute("UPDATE projects SET archived_at = NULL WHERE id = %s", [project_id])
    flash("Project restored.")
    return redirect(url_for("projects.show", project_id=project_id))


def add_member_row(project_id, user_id):
    # ON CONFLICT DO NOTHING: adding someone who is already a member is harmless.
    get_db().execute(
        """INSERT INTO project_members (project_id, user_id) VALUES (%s, %s)
           ON CONFLICT DO NOTHING""",
        [project_id, user_id],
    )


@bp.post("/<int:project_id>/members")
@manager_required
def add_member(project_id):
    require_active(get_project(project_id))
    user_id = request.form.get("user_id", type=int)
    if user_id not in {user["id"] for user in all_users()}:
        abort(400, "Choose a person to add.")
    add_member_row(project_id, user_id)
    flash("Member added.")
    return redirect(url_for("projects.show", project_id=project_id))


@bp.post("/<int:project_id>/members/<int:user_id>/remove")
@manager_required
def remove_member(project_id, user_id):
    project = get_project(project_id)
    require_active(project)
    if user_id == project["owner_id"]:
        abort(409, "The owner cannot be removed. Choose another owner first.")
    # Imported here, not at the top, because tasks.py already imports this
    # file; importing each other at the top would fail.
    from tasks import unassign_from_project

    # Unassign first and record it in each task's history. Same transaction,
    # so either both happen or neither does.
    count = unassign_from_project(project_id, user_id)
    get_db().execute(
        "DELETE FROM project_members WHERE project_id = %s AND user_id = %s",
        [project_id, user_id],
    )
    flash(f"Member removed and unassigned from {count} task(s).")
    return redirect(url_for("projects.show", project_id=project_id))