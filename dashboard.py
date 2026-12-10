"""The dashboard (goal 8) and overdue alerts (goal 10)."""

from flask import Blueprint, abort, flash, g, redirect, render_template, url_for

from auth import login_required
from db import get_db
from projects import VISIBLE, viewer

bp = Blueprint("dashboard", __name__)

# The tasks a person can see: not deleted, in a project they can see that is
# not archived. Every number and alert starts from these, so they all agree.
SEEN_FROM = "tasks t JOIN projects p ON p.id = t.project_id"
SEEN_WHERE = f"{VISIBLE} AND t.deleted_at IS NULL AND p.archived_at IS NULL"

# Overdue alerts this person has not dismissed. "Overdue" means the same
# everywhere in the app: not Done, and the due date is before today.
ALERTS = f"""
    SELECT t.id, t.title, t.due_date, p.key AS project_key,
           current_date - t.due_date AS days_late,
           EXISTS (SELECT 1 FROM task_assignees a
                   WHERE a.task_id = t.id AND a.user_id = %(user_id)s) AS assigned_to_me
    FROM {SEEN_FROM}
    WHERE {SEEN_WHERE} AND t.status <> 'done' AND t.due_date < current_date
      AND NOT EXISTS (SELECT 1 FROM alert_dismissals d
                      WHERE d.task_id = t.id AND d.user_id = %(user_id)s)"""


@bp.app_context_processor
def alert_badge():
    """The count shown next to Alerts in the navigation, on every page."""
    if g.get("user") is None:
        return {}
    count = get_db().execute(f"SELECT count(*) AS n FROM ({ALERTS}) a", viewer()).fetchone()
    return {"alert_count": count["n"]}


@bp.get("/")
@login_required
def home():
    db = get_db()
    numbers = db.execute(
        f"""SELECT
              count(*) FILTER (WHERE t.status <> 'done') AS open,
              count(*) FILTER (WHERE t.status <> 'done' AND t.due_date < current_date) AS overdue,
              count(*) FILTER (WHERE t.status <> 'done' AND t.due_date >= current_date
                               AND t.due_date < date_trunc('week', current_date) + interval '1 week')
                AS due_this_week,
              count(*) FILTER (WHERE t.completed_at >= date_trunc('week', current_date))
                AS done_this_week
            FROM {SEEN_FROM} WHERE {SEEN_WHERE}""",
        viewer(),
    ).fetchone()

    rows = db.execute(
        f"SELECT t.status, count(*) AS n FROM {SEEN_FROM} WHERE {SEEN_WHERE} GROUP BY t.status",
        viewer(),
    ).fetchall()
    by_status = {row["status"]: row["n"] for row in rows}

    # Open tasks per person. A task with two people counts once for each.
    by_assignee = db.execute(
        f"""SELECT coalesce(u.name, 'Unassigned') AS name, count(*) AS n
            FROM {SEEN_FROM}
            LEFT JOIN task_assignees a ON a.task_id = t.id
            LEFT JOIN users u ON u.id = a.user_id
            WHERE {SEEN_WHERE} AND t.status <> 'done'
            GROUP BY u.id, u.name
            ORDER BY u.id IS NULL, n DESC, name""",
        viewer(),
    ).fetchall()

    # Tasks completed in each of the last 8 weeks (Monday to Sunday), including
    # weeks with none. A reopened task no longer counts: completed_at is cleared.
    weeks = db.execute(
        f"""WITH done AS (
                SELECT t.completed_at FROM {SEEN_FROM}
                WHERE {SEEN_WHERE}
                  AND t.completed_at >= date_trunc('week', current_date) - interval '7 weeks')
            SELECT w.start::date AS week, count(done.completed_at) AS n
            FROM generate_series(date_trunc('week', current_date) - interval '7 weeks',
                                 date_trunc('week', current_date), interval '1 week') AS w(start)
            LEFT JOIN done ON done.completed_at >= w.start
                          AND done.completed_at < w.start + interval '1 week'
            GROUP BY w.start ORDER BY w.start""",
        viewer(),
    ).fetchall()

    return render_template(
        "home.html", numbers=numbers, by_status=by_status, by_assignee=by_assignee, weeks=weeks,
        top=max(week["n"] for week in weeks) or 1,
    )


@bp.get("/alerts")
@login_required
def alerts():
    rows = get_db().execute(ALERTS + " ORDER BY t.due_date, t.id", viewer()).fetchall()
    return render_template("alerts.html", alerts=rows)


@bp.post("/alerts/<int:task_id>/dismiss")
@login_required
def dismiss(task_id):
    db = get_db()
    # Wait for anyone changing this task right now, so a due date change
    # cannot slip in between this check and the dismissal being saved.
    db.execute("SELECT 1 FROM tasks WHERE id = %s FOR SHARE", [task_id])
    alert = db.execute(
        f"SELECT * FROM ({ALERTS}) a WHERE a.id = %(task_id)s", {**viewer(), "task_id": task_id}
    ).fetchone()
    if alert is None:
        abort(404, "There is no alert for that task.")
    if not alert["assigned_to_me"]:
        abort(403, "Only people assigned to a task can dismiss its alert.")
    db.execute(
        "INSERT INTO alert_dismissals (user_id, task_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
        [g.user["id"], task_id],
    )
    flash("Alert dismissed. It will come back if the due date changes.")
    return redirect(url_for("dashboard.alerts"))