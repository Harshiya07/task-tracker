"""One list of tasks across every project the viewer can see (goal 6).

Searching, filtering, sorting and paging all happen in SQL, so the browser
only ever receives one page of results.
"""

from math import ceil

from flask import Blueprint, render_template, request, url_for

import lifecycle
from auth import login_required
from db import get_db
from projects import VISIBLE, viewer
from tasks import PRIORITIES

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

    The CSV export (goal 7) will use this too, so the list and the file
    always contain the same tasks.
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

    return render_template(
        "task_list.html", tasks=rows, filters=filters, total=total, page=page, pages=pages,
        first=(page - 1) * PAGE_SIZE + 1, last=(page - 1) * PAGE_SIZE + len(rows),
        projects=projects, people=people, sorts=SORTS, page_url=page_url,
    )