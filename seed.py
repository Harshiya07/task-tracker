"""Demo data for reviewers: flask --app app seed-demo

Creates managers, members, projects and about 70 tasks that show every
feature: all statuses, blocking tasks, several people on one task, overdue
alerts, comments, a deleted task, an archived project, and completions
spread over the last eight weeks for the dashboard chart.

It writes rows directly with SQL so that the history can have realistic
dates in the past. Every row still has to pass the database's constraints.
It refuses to run twice.
"""

import random
from datetime import date, datetime, timedelta, timezone

import click
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from db import get_db
from lifecycle import STATUSES

MANAGER_PASSWORD = "demo-manager"
MEMBER_PASSWORD = "demo-member"

MANAGERS = [
    ("joshi@example.com", "Harshiya Joshi"),
    ("mehta@example.com", "Arjun Mehta"),
    ("kapoor@example.com", "Neha Kapoor"),
]
MEMBERS = [
    ("sharma@example.com", "Rahul Sharma"),
    ("iyer@example.com", "Priya Iyer"),
    ("khan@example.com", "Imran Khan"),
    ("das@example.com", "Ananya Das"),
    ("reddy@example.com", "Vikram Reddy"),
    ("nair@example.com", "Meera Nair"),
    ("singh@example.com", "Karan Singh"),
    ("bose@example.com", "Sneha Bose"),
    ("patel@example.com", "Rohan Patel"),
    ("gupta@example.com", "Aditi Gupta"),
]

# key, name, description, owner (index in MANAGERS), members (indexes in MEMBERS), archived
PROJECTS = [
    ("SITE", "Website redesign", "New public website with a faster checkout.", 0, [0, 1, 2, 3], False),
    ("MOB", "Mobile app", "First release of the customer app.", 1, [0, 4, 5, 6], False),
    ("INFRA", "Infrastructure", "Servers, monitoring and backups.", 2, [2, 6, 7], False),
    ("MKT", "Spring campaign", "Marketing campaign for the spring launch.", 0, [3, 8, 9], False),
    ("INTRA", "Old intranet", "Retired intranet, kept for reference.", 1, [1, 5], True),
]

TITLES = [
    "Design the landing page", "Write the API docs", "Fix the login timeout", "Set up error tracking",
    "Plan the user interviews", "Build the settings screen", "Review the privacy policy",
    "Add search to the catalogue", "Speed up the home page", "Write release notes",
    "Prepare the demo", "Migrate to the new database", "Test on older phones", "Design the onboarding",
    "Create the email templates", "Fix broken links", "Add dark mode", "Set up nightly backups",
    "Automate deployments", "Update the brand colours", "Translate into Hindi", "Write unit tests",
    "Clean up old accounts", "Add two-factor login", "Draft the social posts", "Order the banners",
    "Measure page load times", "Interview three customers", "Fix the payment rounding bug",
    "Archive old reports",
]
COMMENTS = [
    "Started on this today.", "Waiting for feedback from design.", "Looks good to me.",
    "Can we move this to next week?", "Found a small bug, fixing it now.", "Done on my side, please review.",
    "Added screenshots to the shared folder.", "This depends on the API changes.",
]
PATHS = {  # the statuses a task passes through to reach its current one
    "backlog": [],
    "in_progress": ["in_progress"],
    "in_review": ["in_progress", "in_review"],
    "blocked": ["in_progress", "blocked"],
    "done": ["in_progress", "in_review", "done"],
}


@click.command("seed-demo")
@with_appcontext
def seed_demo():
    """Fill the database with demo data (only once)."""
    db = get_db()
    if db.execute("SELECT 1 FROM projects WHERE key = 'SITE'").fetchone():
        raise click.ClickException("Demo data is already there (a project with key SITE exists).")
    rng = random.Random(2026)  # fixed seed: the same data every time
    now = datetime.now(timezone.utc)
    today = date.today()

    def user(email, name, role, password):
        db.execute(
            """INSERT INTO users (email, name, password_hash, role) VALUES (%s, %s, %s, %s)
               ON CONFLICT (email) DO NOTHING""",
            [email, name, generate_password_hash(password), role],
        )
        return db.execute("SELECT id FROM users WHERE email = %s", [email]).fetchone()["id"]

    managers = [user(e, n, "manager", MANAGER_PASSWORD) for e, n in MANAGERS]
    members = [user(e, n, "member", MEMBER_PASSWORD) for e, n in MEMBERS]
    names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM users").fetchall()}

    def event(task_id, actor, kind, when, field=None, old=None, new=None):
        db.execute(
            """INSERT INTO task_events (task_id, actor_id, kind, field, old_value, new_value, created_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            [task_id, actor, kind, field, old, new, when],
        )

    titles = iter(rng.sample(TITLES * 3, len(TITLES) * 3))
    task_count = 0
    for key, name, description, owner, member_idx, archived in PROJECTS:
        project_id = db.execute(
            """INSERT INTO projects (key, name, description, owner_id) VALUES (%s, %s, %s, %s)
               RETURNING id""",
            [key, name, description, managers[owner]],
        ).fetchone()["id"]
        people = [managers[owner]] + [members[i] for i in member_idx]
        for person in people:
            db.execute("INSERT INTO project_members (project_id, user_id) VALUES (%s, %s)",
                       [project_id, person])

        created_here = []  # (task_id, status), to choose blocking tasks from
        for _ in range(5 if archived else 16):
            status = rng.choices(list(PATHS), weights=[4, 4, 2, 2, 6])[0]
            if status == "done":
                finished = now - timedelta(days=rng.uniform(0, 55))
                created = finished - timedelta(days=rng.uniform(3, 20))
            else:
                created = now - timedelta(days=rng.uniform(2, 40))
            # Status changes happen at even steps between creation and now (or completion).
            end = finished if status == "done" else now - timedelta(hours=rng.uniform(1, 30))
            steps = PATHS[status]
            times = [created + (end - created) * (i + 1) / (len(steps) + 1) for i in range(len(steps))]
            if status == "done":
                times[-1] = finished

            if status == "done":
                due = (finished + timedelta(days=rng.randint(-3, 6))).date()
            else:
                due = rng.choice([None, today - timedelta(days=rng.randint(1, 9)),
                                  today + timedelta(days=rng.randint(0, 6)),
                                  today + timedelta(days=rng.randint(7, 30))])

            actor = rng.choice(people)
            task_id = db.execute(
                """INSERT INTO tasks (project_id, title, description, priority, status, blocked_from,
                                      due_date, completed_at, created_by, created_at, updated_at)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                [project_id, next(titles), f"Part of the {name.lower()} work.", rng.randint(1, 4),
                 status, "in_progress" if status == "blocked" else None, due,
                 finished if status == "done" else None, actor, created,
                 times[-1] if times else created],
            ).fetchone()["id"]
            task_count += 1
            event(task_id, actor, "created", created)

            # One to three people (only project members), sometimes nobody.
            assigned = rng.sample(people, rng.choice([0, 1, 1, 1, 2, 3]))
            for person in assigned:
                db.execute("INSERT INTO task_assignees (task_id, user_id, project_id) VALUES (%s, %s, %s)",
                           [task_id, person, project_id])
                event(task_id, actor, "assigned", created + timedelta(minutes=5), new=names[person])

            previous = "backlog"
            for step, when in zip(steps, times):
                event(task_id, rng.choice(assigned or people), "changed", when,
                      "status", STATUSES[previous], STATUSES[step])
                previous = step

            if rng.random() < 0.5:
                event(task_id, rng.choice(people), "commented", created + (end - created) / 2,
                      new=rng.choice(COMMENTS))

            # Open tasks sometimes wait for an earlier, unfinished task in the same project.
            # Only earlier tasks, so there can be no loops.
            open_earlier = [t for t, s in created_here if s != "done"]
            if status != "done" and open_earlier and rng.random() < 0.25:
                blocker = rng.choice(open_earlier)
                db.execute("INSERT INTO task_blockers (task_id, blocker_id, project_id) VALUES (%s, %s, %s)",
                           [task_id, blocker, project_id])
                title = db.execute("SELECT title FROM tasks WHERE id = %s", [blocker]).fetchone()["title"]
                event(task_id, actor, "changed", created + timedelta(minutes=10),
                      "blocking tasks", None, f"#{blocker} {title}")
            created_here.append((task_id, status))

        if archived:
            db.execute("UPDATE projects SET archived_at = now() - interval '20 days' WHERE id = %s",
                       [project_id])

    # One deleted task, to show that its history is kept for managers.
    gone = db.execute("""SELECT t.id FROM tasks t JOIN projects p ON p.id = t.project_id
                         WHERE p.key = 'SITE' AND t.status = 'backlog'
                           AND NOT EXISTS (SELECT 1 FROM task_blockers b WHERE b.blocker_id = t.id)
                         ORDER BY t.id LIMIT 1""").fetchone()
    if gone:
        db.execute("UPDATE tasks SET deleted_at = now() - interval '2 days' WHERE id = %s", [gone["id"]])
        event(gone["id"], managers[0], "deleted", now - timedelta(days=2))

    db.commit()  # terminal commands are not requests, so save here
    click.echo(f"Created {len(managers)} managers, {len(members)} members, "
               f"{len(PROJECTS)} projects and {task_count} tasks.")
    click.echo(f"Passwords: managers '{MANAGER_PASSWORD}', members '{MEMBER_PASSWORD}'.")