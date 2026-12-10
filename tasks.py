from datetime import date

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

import lifecycle
from auth import login_required, manager_required
from db import get_db
from errors import RuleError
from projects import VISIBLE, get_project, require_active, viewer

bp = Blueprint("tasks", __name__)

PRIORITIES = {1: "Low", 2: "Medium", 3: "High", 4: "Urgent"}


# --- History -----------------------------------------------------------------

def record(task_id, kind, field=None, old=None, new=None):
    """Add a timeline entry by the current user, and mark the task as updated.

    Every change in this file calls this in the same transaction as the change,
    so a change can never be saved without its history entry, or the reverse.
    """
    db = get_db()
    db.execute(
        """INSERT INTO task_events (task_id, actor_id, kind, field, old_value, new_value)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        [task_id, g.user["id"], kind, field, old, new],
    )
    db.execute("UPDATE tasks SET updated_at = now() WHERE id = %s", [task_id])


# --- Loading tasks -----------------------------------------------------------

def find_task(task_id, lock=False):
    """A task the user may see, or None. Only managers can see deleted tasks."""
    return get_db().execute(
        f"""SELECT t.*, p.key AS project_key, p.name AS project_name, p.archived_at,
                   u.name AS creator_name,
                   (t.status <> 'done' AND t.due_date < current_date) IS TRUE AS is_overdue
            FROM tasks t
            JOIN projects p ON p.id = t.project_id
            JOIN users u ON u.id = t.created_by
            WHERE t.id = %(id)s AND {VISIBLE}
              AND (t.deleted_at IS NULL OR %(is_manager)s)
            {"FOR UPDATE OF t" if lock else ""}""",
        {**viewer(), "id": task_id},
    ).fetchone()


def get_task(task_id):
    task = find_task(task_id)
    if task is None:
        abort(404)
    return task


def get_task_for_change(task_id):
    """Load and lock a task, so two people cannot change it at the same moment."""
    task = find_task(task_id, lock=True)
    if task is None:
        abort(404)
    if task["deleted_at"] is not None:
        raise RuleError("This task has been deleted.")
    require_active(task)
    return task


def blockers_of(task_id):
    """The tasks that block this one."""
    return get_db().execute(
        """SELECT t.id, t.title, t.status FROM task_blockers b
           JOIN tasks t ON t.id = b.blocker_id WHERE b.task_id = %s ORDER BY t.id""",
        [task_id],
    ).fetchall()


def waiting_on(task_id):
    """The tasks that this one blocks."""
    return get_db().execute(
        """SELECT t.id, t.title, t.status FROM task_blockers b
           JOIN tasks t ON t.id = b.task_id WHERE b.blocker_id = %s ORDER BY t.id""",
        [task_id],
    ).fetchall()


def unfinished_blockers(task_id):
    return [b for b in blockers_of(task_id) if b["status"] != "done"]


def project_tasks(project_id):
    return get_db().execute(
        """SELECT t.*, (t.status <> 'done' AND t.due_date < current_date) IS TRUE AS is_overdue
           FROM tasks t WHERE t.project_id = %s AND t.deleted_at IS NULL
           ORDER BY t.status = 'done', t.due_date NULLS LAST, t.priority DESC, t.id""",
        [project_id],
    ).fetchall()


# --- Changing tasks ----------------------------------------------------------

def clean_fields(form):
    """Check the form's fields and return them ready to save."""
    title = form.get("title", "").strip()
    priority = form.get("priority", type=int)
    due = form.get("due_date", "")
    if not title:
        raise RuleError("Enter a title.")
    if priority not in PRIORITIES:
        raise RuleError("Choose a priority.")
    try:
        due_date = date.fromisoformat(due) if due else None
    except ValueError:
        raise RuleError("Enter the due date as YYYY-MM-DD.") from None
    return {
        "title": title,
        # Browsers send line breaks as \r\n; saving \n avoids fake "changes".
        "description": form.get("description", "").strip().replace("\r\n", "\n"),
        "priority": priority,
        "due_date": due_date,
    }


def change_field(task, field, value):
    """Save one field and record old and new values. Skips it if unchanged."""
    if task[field] == value:
        return
    # "field" only ever comes from clean_fields above, never from the user,
    # so putting it into the SQL text is safe.
    get_db().execute(f"UPDATE tasks SET {field} = %s WHERE id = %s", [value, task["id"]])
    readable = (lambda v: PRIORITIES[v]) if field == "priority" else (lambda v: None if v is None else str(v))
    record(task["id"], "changed", field, readable(task[field]), readable(value))


def set_blockers(task, new_ids):
    """Replace the list of tasks blocking this one."""
    before = blockers_of(task["id"])
    old_ids = {b["id"] for b in before}
    new_ids = set(new_ids)
    if old_ids == new_ids:
        return
    db = get_db()
    # Lock the project, so two people cannot each add half of a loop at once.
    db.execute("SELECT 1 FROM projects WHERE id = %s FOR UPDATE", [task["project_id"]])
    for blocker_id in new_ids - old_ids:
        blocker = db.execute(
            """SELECT id, title, status FROM tasks
               WHERE id = %s AND project_id = %s AND deleted_at IS NULL""",
            [blocker_id, task["project_id"]],
        ).fetchone()
        if blocker is None:
            raise RuleError("A blocking task must be in the same project.")
        if task["status"] == "done" and blocker["status"] != "done":
            raise RuleError("This task is Done. Reopen it before adding an unfinished blocking task.")
        # Follow the chain of blockers. If it leads back to this task, it is a
        # loop, and none of the tasks in it could ever be finished.
        loop = db.execute(
            """WITH RECURSIVE chain (id) AS (
                   SELECT %(blocker)s::integer
                   UNION
                   SELECT b.blocker_id FROM task_blockers b JOIN chain ON b.task_id = chain.id)
               SELECT 1 FROM chain WHERE id = %(task)s""",
            {"blocker": blocker_id, "task": task["id"]},
        ).fetchone()
        if loop:
            raise RuleError(f"#{blocker_id} {blocker['title']} already waits for this task, so it cannot also block it.")
        db.execute(
            "INSERT INTO task_blockers (task_id, blocker_id, project_id) VALUES (%s, %s, %s)",
            [task["id"], blocker_id, task["project_id"]],
        )
    db.execute(
        "DELETE FROM task_blockers WHERE task_id = %s AND blocker_id = ANY(%s)",
        [task["id"], list(old_ids - new_ids)],
    )
    names = lambda tasks: ", ".join(f"#{t['id']} {t['title']}" for t in tasks) or None
    record(task["id"], "changed", "blocking tasks", names(before), names(blockers_of(task["id"])))


# --- Assignment --------------------------------------------------------------

def assignees_of(task_id):
    return get_db().execute(
        """SELECT u.id, u.name FROM task_assignees a JOIN users u ON u.id = a.user_id
           WHERE a.task_id = %s ORDER BY u.name""",
        [task_id],
    ).fetchall()


def unassign_from_project(project_id, user_id):
    """Unassign someone from every task in a project, recording each one.

    Called when they are removed from the project. It must run before the
    membership row is deleted, or the database would refuse the deletion.
    """
    rows = get_db().execute(
        """DELETE FROM task_assignees a USING users u
           WHERE a.project_id = %s AND a.user_id = %s AND u.id = a.user_id
           RETURNING a.task_id, u.name""",
        [project_id, user_id],
    ).fetchall()
    for row in rows:
        record(row["task_id"], "unassigned", old=row["name"])
    return len(rows)


# --- Changes shared by task pages and bulk changes ---------------------------
# Each takes a task already loaded with get_task_for_change (so locked), and
# raises RuleError if the change breaks a rule. One home per rule: the task
# page and bulk changes (task_list.py) both call these.

def move_task(task, target):
    """Move a task to another status, following the rules in lifecycle.py."""
    lifecycle.check_move(task, target, unfinished_blockers(task["id"]))
    get_db().execute(
        """UPDATE tasks SET status = %(target)s,
               blocked_from = CASE WHEN %(target)s = 'blocked' THEN status END,
               completed_at = CASE WHEN %(target)s = 'done' THEN now() END
           WHERE id = %(id)s""",
        {"target": target, "id": task["id"]},
    )
    record(task["id"], "changed", "status", lifecycle.STATUSES[task["status"]], lifecycle.STATUSES[target])


def assign_person(task, user_id):
    person = get_db().execute(
        """SELECT u.id, u.name FROM project_members m JOIN users u ON u.id = m.user_id
           WHERE m.project_id = %s AND m.user_id = %s""",
        [task["project_id"], user_id],
    ).fetchone()
    # Checked here for a clear message; the database's foreign key checks it again.
    if person is None:
        raise RuleError("Only members of this task's project can be assigned to it.")
    added = get_db().execute(
        """INSERT INTO task_assignees (task_id, user_id, project_id) VALUES (%s, %s, %s)
           ON CONFLICT DO NOTHING""",
        [task["id"], user_id, task["project_id"]],
    ).rowcount
    if not added:
        raise RuleError(f"{person['name']} is already assigned.")
    record(task["id"], "assigned", new=person["name"])


def unassign_person(task, user_id):
    person = get_db().execute(
        """DELETE FROM task_assignees a USING users u
           WHERE a.task_id = %s AND a.user_id = %s AND u.id = a.user_id
           RETURNING u.name""",
        [task["id"], user_id],
    ).fetchone()
    if person is None:
        raise RuleError("That person is not assigned to this task.")
    record(task["id"], "unassigned", old=person["name"])




# --- Pages -------------------------------------------------------------------

@bp.get("/tasks/<int:task_id>")
@login_required
def show(task_id):
    task = get_task(task_id)
    can_change = not (task["deleted_at"] or task["archived_at"])
    moves = lifecycle.legal_moves(task, bool(unfinished_blockers(task_id))) if can_change else []
    timeline = get_db().execute(
        """SELECT e.*, u.name AS actor FROM task_events e JOIN users u ON u.id = e.actor_id
           WHERE e.task_id = %s ORDER BY e.id DESC""",
        [task_id],
    ).fetchall()
    assignees = assignees_of(task_id)
    assigned_ids = {person["id"] for person in assignees}
    # Only project members can be assigned, so only they are offered.
    assignable = get_db().execute(
        """SELECT u.id, u.name FROM project_members m JOIN users u ON u.id = m.user_id
           WHERE m.project_id = %s ORDER BY u.name""",
        [task["project_id"]],
    ).fetchall()
    return render_template(
        "task.html", task=task, moves=moves, can_change=can_change, timeline=timeline,
        blockers=blockers_of(task_id), waiting=waiting_on(task_id), assignees=assignees,
        assignable=[person for person in assignable if person["id"] not in assigned_ids],
    )


@bp.route("/projects/<int:project_id>/tasks/new", methods=["GET", "POST"])
@login_required
def new(project_id):
    project = get_project(project_id)
    require_active(project)
    return task_form(project, None)


@bp.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit(task_id):
    get_task(task_id)
    task = get_task_for_change(task_id)
    return task_form(get_project(task["project_id"]), task)


def task_form(project, task):
    """Show the create/edit form, or save it. task is None when creating."""
    values = task or {"priority": 2}
    blocker_ids = {b["id"] for b in blockers_of(task["id"])} if task else set()
    status = 200
    if request.method == "POST":
        values = request.form
        blocker_ids = set(values.getlist("blocker_ids", type=int))
        try:
            fields = clean_fields(values)
            if task is None:
                task_id = get_db().execute(
                    """INSERT INTO tasks (project_id, created_by, title, description, priority, due_date)
                       VALUES (%(project_id)s, %(created_by)s, %(title)s, %(description)s,
                               %(priority)s, %(due_date)s) RETURNING id""",
                    {**fields, "project_id": project["id"], "created_by": g.user["id"]},
                ).fetchone()["id"]
                record(task_id, "created")
                task = get_task_for_change(task_id)
            else:
                for field, value in fields.items():
                    change_field(task, field, value)
            set_blockers(task, blocker_ids)
            flash("Task saved.")
            return redirect(url_for("tasks.show", task_id=task["id"]))
        except RuleError as error:
            # Status 400 makes db.py undo everything this request changed.
            flash(str(error))
            status = 400
    candidates = [t for t in project_tasks(project["id"]) if task is None or t["id"] != task["id"]]
    return render_template(
        "task_form.html", project=project, task=task, values=values,
        blocker_ids=blocker_ids, candidates=candidates,
    ), status


@bp.post("/tasks/<int:task_id>/move")
@login_required
def move(task_id):
    get_task(task_id)
    task = get_task_for_change(task_id)
    # The server checks the move again, even though the page only shows legal buttons.
    move_task(task, request.form.get("status", ""))
    return redirect(url_for("tasks.show", task_id=task_id))

@bp.post("/tasks/<int:task_id>/comments")
@login_required
def comment(task_id):
    get_task(task_id)
    get_task_for_change(task_id)
    body = request.form.get("body", "").strip()
    if not body:
        raise RuleError("Write something before posting.")
    record(task_id, "commented", new=body)
    return redirect(url_for("tasks.show", task_id=task_id))


@bp.post("/tasks/<int:task_id>/delete")
@manager_required
def delete(task_id):
    get_task(task_id)
    task = get_task_for_change(task_id)
    # Release the tasks waiting for this one, recording it in their history.
    for waiting in waiting_on(task_id):
        other = find_task(waiting["id"], lock=True)
        set_blockers(other, [b["id"] for b in blockers_of(other["id"]) if b["id"] != task_id])
    set_blockers(task, [])
    # Hide the task instead of deleting the row, so its history survives.
    get_db().execute("UPDATE tasks SET deleted_at = now() WHERE id = %s", [task_id])
    record(task_id, "deleted")
    flash("Task deleted. Its history is kept.")
    return redirect(url_for("projects.show", project_id=task["project_id"]))




@bp.post("/tasks/<int:task_id>/assign")
@login_required
def assign(task_id):
    get_task(task_id)
    task = get_task_for_change(task_id)
    assign_person(task, request.form.get("user_id", type=int))
    return redirect(url_for("tasks.show", task_id=task_id))


@bp.post("/tasks/<int:task_id>/unassign")
@login_required
def unassign(task_id):
    get_task(task_id)
    task = get_task_for_change(task_id)
    unassign_person(task, request.form.get("user_id", type=int))
    return redirect(url_for("tasks.show", task_id=task_id))

@bp.get("/my-tasks")
@login_required
def my_tasks():
    """Everything assigned to the current user, across all their projects."""
    tasks = get_db().execute(
        f"""SELECT t.*, p.key AS project_key, p.name AS project_name,
                   (t.status <> 'done' AND t.due_date < current_date) IS TRUE AS is_overdue
            FROM tasks t
            JOIN projects p ON p.id = t.project_id
            JOIN task_assignees a ON a.task_id = t.id AND a.user_id = %(user_id)s
            WHERE {VISIBLE} AND t.deleted_at IS NULL AND p.archived_at IS NULL
            ORDER BY t.status = 'done', t.due_date NULLS LAST, t.priority DESC, t.id""",
        viewer(),
    ).fetchall()
    return render_template("my_tasks.html", tasks=tasks)