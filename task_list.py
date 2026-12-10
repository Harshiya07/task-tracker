"""One list of tasks across every project the viewer can see (goal 6),
plus bulk changes and CSV export (goal 7).

Searching, filtering, sorting and paging all happen in SQL, so the browser
only ever receives one page of results.
"""

import csv
import io
from datetime import date
from math import ceil

from flask import Blueprint, Response, abort, render_template, request, url_for
from werkzeug.exceptions import HTTPException

import lifecycle
from auth import login_required
from db import get_db
from errors import RuleError
from projects import VISIBLE, viewer
from tasks import (PRIORITIES, assign_person, change_field, find_task, get_task_for_change,
                   move_task, unassign_person)

bp = Blueprint("task_list", __name__)

PAGE_SIZE = 25

# The user only chooses a key. Only these fixed pieces of SQL are ever used,
# so nothing the user types can end up inside the ORDER BY.
SORTS = {
    "due": ("Due date", "t.due_date NULLS LAST, t.priority DESC"),
    "priority": ("Priority", "t.priority DESC, t.due_date NULLS LAST"),
    "updated": ("Last update", "t.updated_at DESC"),
}


def read_filters(args):
    """The filters from the address, with anything invalid ignored."""
    assignee = args.get("assignee", "")
    priority = args.get("priority", type=int)
    return {
        "q": args.get("q", "").strip(),
        "project": args.get("project", type=int),
        "status": args.get("status") if args.get("status") in lifecycle.STATUSES else None,
        "priority": priority if priority in PRIORITIES else None,
        # A person's id, or "none" for tasks nobody is assigned to.
        "assignee": assignee if assignee == "none" or assignee.isdigit() else None,
        "overdue": args.get("overdue") == "1",
        "sort": args.get("sort") if args.get("sort") in SORTS else "due",
    }


def filter_sql(filters):
    """The WHERE conditions and values for these filters.

    The list and the CSV export both use this, so they always contain the
    same tasks.
    """
    where = [VISIBLE, "t.deleted_at IS NULL", "p.archived_at IS NULL"]
    values = viewer()
    if filters["q"]:
        # Search for % and _ literally, instead of as ILIKE wildcards.
        term = filters["q"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        values["q"] = f"%{term}%"
        where.append("(t.title ILIKE %(q)s OR t.description ILIKE %(q)s)")
    if filters["project"]:
        values["project"] = filters["project"]
        where.append("t.project_id = %(project)s")
    if filters["status"]:
        values["status"] = filters["status"]
        where.append("t.status = %(status)s")
    if filters["priority"]:
        values["priority"] = filters["priority"]
        where.append("t.priority = %(priority)s")
    if filters["assignee"] == "none":
        where.append("NOT EXISTS (SELECT 1 FROM task_assignees a WHERE a.task_id = t.id)")
    elif filters["assignee"]:
        values["assignee"] = int(filters["assignee"])
        where.append("""EXISTS (SELECT 1 FROM task_assignees a
                                WHERE a.task_id = t.id AND a.user_id = %(assignee)s)""")
    if filters["overdue"]:
        where.append("t.status <> 'done' AND t.due_date < current_date")
    return " AND ".join(where), values


# Everything the list shows for each task. Shared with the CSV export.
COLUMNS = """t.id, t.title, t.status, t.priority, t.due_date, t.updated_at,
       p.key AS project_key, p.name AS project_name,
       (t.status <> 'done' AND t.due_date < current_date) IS TRUE AS is_overdue,
       (SELECT string_agg(u.name, ', ' ORDER BY u.name) FROM task_assignees a
        JOIN users u ON u.id = a.user_id WHERE a.task_id = t.id) AS assignees"""


@bp.get("/tasks")
@login_required
def index():
    db = get_db()
    filters = read_filters(request.args)
    where, values = filter_sql(filters)

    total = db.execute(
        f"SELECT count(*) AS n FROM tasks t JOIN projects p ON p.id = t.project_id WHERE {where}",
        values,
    ).fetchone()["n"]
    pages = max(1, ceil(total / PAGE_SIZE))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)

    rows = db.execute(
        f"""SELECT {COLUMNS}
            FROM tasks t JOIN projects p ON p.id = t.project_id
            WHERE {where}
            ORDER BY {SORTS[filters["sort"]][1]}, t.id
            LIMIT %(limit)s OFFSET %(offset)s""",
        {**values, "limit": PAGE_SIZE, "offset": (page - 1) * PAGE_SIZE},
    ).fetchall()

    # Choices for the filter boxes: only projects and people this viewer can see.
    projects = db.execute(
        f"""SELECT p.id, p.key, p.name FROM projects p
            WHERE {VISIBLE} AND p.archived_at IS NULL ORDER BY p.key""",
        viewer(),
    ).fetchall()
    people = db.execute(
        f"""SELECT DISTINCT u.id, u.name FROM users u
            JOIN project_members m ON m.user_id = u.id
            JOIN projects p ON p.id = m.project_id
            WHERE {VISIBLE} ORDER BY u.name, u.id""",
        viewer(),
    ).fetchall()

    # Page links keep the current filters.
    args = request.args.to_dict()

    def page_url(number):
        return url_for("task_list.index", **{**args, "page": number})

    export_args = {key: value for key, value in args.items() if key != "page"}

    return render_template(
        "task_list.html", tasks=rows, filters=filters, total=total, page=page, pages=pages,
        first=(page - 1) * PAGE_SIZE + 1, last=(page - 1) * PAGE_SIZE + len(rows),
        projects=projects, people=people, sorts=SORTS, page_url=page_url,
        export_url=url_for("task_list.export", **export_args),
    )


# --- Bulk changes (goal 7) -----------------------------------------------------

MAX_BULK = 100


def apply_change(task, action, form):
    """Apply one bulk change to one locked task. Returns what happened."""
    if action == "status":
        target = form.get("status", "")
        move_task(task, target)
        return f"Moved to {lifecycle.STATUSES[target]}."
    if action == "assign":
        assign_person(task, form.get("user_id", type=int))
        return "Assigned."
    if action == "unassign":
        unassign_person(task, form.get("user_id", type=int))
        return "Unassigned."
    if action == "due_date":
        text = form.get("due_date", "")
        try:
            new_date = date.fromisoformat(text) if text else None
        except ValueError:
            raise RuleError("That is not a valid date.")
        if task["due_date"] == new_date:
            return "Already had that due date; nothing changed."
        change_field(task, "due_date", new_date)
        return f"Due date set to {new_date}." if new_date else "Due date removed."
    raise RuleError("Choose a change to make.")


@bp.post("/tasks/bulk")
@login_required
def bulk():
    action = request.form.get("action", "")
    # Sorted, so two bulk changes always lock tasks in the same order
    # and cannot end up waiting for each other forever (a deadlock).
    task_ids = sorted(set(request.form.getlist("task_ids", type=int)))
    if not task_ids:
        abort(400, "Select at least one task.")
    if len(task_ids) > MAX_BULK:
        abort(400, f"Select at most {MAX_BULK} tasks at once.")

    db = get_db()
    results = []
    for task_id in task_ids:
        task = find_task(task_id)
        if task is None:
            results.append({"id": task_id, "title": None, "ok": False,
                            "message": "Not found, or you cannot see it."})
            continue
        try:
            # A savepoint for each task: if this one fails, only its own
            # changes are undone, and the others are still saved.
            with db.transaction():
                locked = get_task_for_change(task_id)
                message = apply_change(locked, action, request.form)
            results.append({"id": task_id, "title": task["title"], "key": task["project_key"],
                            "ok": True, "message": message})
        except RuleError as error:
            results.append({"id": task_id, "title": task["title"], "key": task["project_key"],
                            "ok": False, "message": str(error)})
        except HTTPException as error:  # for example, the project is archived
            results.append({"id": task_id, "title": task["title"], "key": task["project_key"],
                            "ok": False, "message": error.description})

    back = request.form.get("back", "")
    return render_template(
        "bulk_result.html", results=results,
        succeeded=sum(r["ok"] for r in results),
        back=back if back.startswith("/tasks") else url_for("task_list.index"),
    )


# --- CSV export (goal 7) -------------------------------------------------------

def safe_cell(value):
    """Stop a spreadsheet from running a cell as a formula (CSV injection)."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


@bp.get("/tasks/export.csv")
@login_required
def export():
    filters = read_filters(request.args)
    where, values = filter_sql(filters)
    # The same filters and order as the list, but every matching task, not one page.
    rows = get_db().execute(
        f"""SELECT {COLUMNS}
            FROM tasks t JOIN projects p ON p.id = t.project_id
            WHERE {where}
            ORDER BY {SORTS[filters["sort"]][1]}, t.id""",
        values,
    ).fetchall()

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Key", "Title", "Project", "Status", "Priority", "Due date",
                     "Overdue", "Assigned to", "Last update"])
    for row in rows:
        writer.writerow([safe_cell(cell) for cell in [
            f"{row['project_key']}-{row['id']}", row["title"], row["project_name"],
            lifecycle.STATUSES[row["status"]], PRIORITIES[row["priority"]], row["due_date"],
            "yes" if row["is_overdue"] else "no", row["assignees"],
            row["updated_at"].strftime("%Y-%m-%d %H:%M"),
        ]])
    return Response(
        out.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tasks.csv"},
    )