# Architecture

Answer each of these, in your own words, once the system has taken real shape.

- What are the moving pieces, and how do they talk to each other?
- Where does each piece run?
- What is the request path for one representative user action, end to end?
- What did you decide *not* to build, and why?

## Current state (10 Dec)

The app is live at https://task-tracker-1-8mct.onrender.com. All ten goals are built: login and roles, projects, tasks with blocking tasks and status rules, assignment, the All tasks list with bulk changes and CSV export, the dashboard, history, and overdue alerts.

## Where each piece runs

```
Reviewer's browser  --HTTPS-->  Render (Flask app, run by gunicorn)  --SQL-->  Supabase (PostgreSQL)
```

| Piece | Online | On my computer |
|---|---|---|
| Flask app | Render, free web service, Singapore region. Render installs `requirements.txt` and starts the app with `gunicorn app:app` | `flask --app app run`, inside the virtual environment |
| PostgreSQL | Supabase, free project, Sydney region | PostgreSQL 18, database `tracker` |
| Settings | Environment variables in Render's dashboard | The `.env` file |

- **gunicorn** runs the app online, because Flask's own server is only meant for development. gunicorn does not run on Windows, so I still use `flask run` locally.
- **The app reaches Supabase through its "session pooler"**, not the direct address. The direct address only works over IPv6, which Render does not support.
- **Supabase's Data API is switched off.** Supabase can expose tables to the internet through its own API, but this app talks to the database only through Flask, so that API would be an extra way in with nothing gained.
- **The online and local databases are separate**, with their own passwords. `schema.sql` creates the same tables in both, and is safe to re-run because every statement uses `IF NOT EXISTS`.
- **Updating the live site:** Render redeploys automatically after every `git push` to `main`. A change to `schema.sql` must also be run in Supabase's SQL editor.
- **Online, the login cookie is only sent over HTTPS** (`COOKIE_SECURE=1`). Locally there is no HTTPS, so the setting is off there.
- **The free plan sleeps after 15 minutes without visitors**, so the first visit afterwards can take up to a minute.

| File | Job |
|---|---|
| `app.py` | Creates the app, loads settings from `.env`, connects the other parts, and has a `create-user` terminal command |
| `db.py` | Opens one database connection per request. After the response is ready, it saves the request's changes if the status is below 400 and undoes them otherwise, then closes the connection |
| `auth.py` | Login and logout pages, loading the current user, role checks (`login_required`, `manager_required`) and the anti-forgery check on forms |
| `projects.py` | Project pages: list, view, create, edit, archive, restore, and adding or removing members. It also holds `VISIBLE`, the one SQL condition that decides which projects a user may see |
| `lifecycle.py` | The status rules: which moves are legal from each status, and the reason when one is not. It has no database code, so the rules can be read in one place |
| `tasks.py` | Task pages and every change to a task: create, edit, blocking tasks, status moves, assigning, comments and deleting, plus the My tasks page. Each change writes its history entry through one function, `record()` |
| `dashboard.py` | The dashboard (the landing page) and the overdue alerts page. It also counts each person's alerts for the badge in the navigation, on every page |
| `task_list.py` | The All tasks page: search, filters, sorting and pages, all turned into one SQL query. Also bulk changes and the CSV export. `filter_sql()` builds the conditions, so the list and the CSV always contain the same tasks |
| `seed.py` | The `seed-demo` command, which fills the database with demo managers, members, projects and tasks for reviewers. It refuses to run twice |
| `static/style.css` | One stylesheet for every page (blues, purples and white) |
| `errors.py` | `RuleError`, raised when a change breaks a business rule. The app turns it into a page explaining why, with status 409 |
| `templates/` | The HTML pages. `base.html` is the shared layout that the other pages extend |

### One request from end to end: logging in

1. The browser shows `login.html`, which includes a hidden anti-forgery token tied to the visitor's session.
2. The user submits their email and password, which the browser posts to `/login`.
3. Before the page code runs, `auth.py` compares the form's token with the session's. A missing or wrong token is refused with status 400.
4. `login()` lowercases the email and looks up that user with a parameterised query (`%s`), so typed text can never change the SQL.
5. `check_password_hash` compares the typed password with the stored hash. The real password is never stored.
6. If it matches, the session is cleared and refilled with only the user's ID. Flask stores the session in a cookie signed with `SECRET_KEY`, so it cannot be edited without the signature failing.
7. On every later request, `auth.py` reads that ID and loads the user, including their current role, from the database.
8. If it does not match, the same message is shown whether the email or the password was wrong, so the page does not reveal who has an account.

### One request from end to end: moving a task to Done

1. The task page shows only the moves `lifecycle.legal_moves` allows. With an unfinished blocking task, there is no Done button.
2. Clicking **Move to Done** posts `status=done` to `/tasks/<id>/move`, with the anti-forgery token.
3. `auth.py` loads the user and checks the token.
4. `get_task` loads the task through the shared `VISIBLE` condition; a task in a project the user cannot see answers 404. `get_task_for_change` then locks the row (`FOR UPDATE`), so nobody else can change it until this request finishes, and refuses deleted tasks and archived projects.
5. `lifecycle.check_move` checks the move again. The server never trusts the page, because anyone can send a request without it. An illegal move raises `RuleError`, which becomes a 409 page with the reason.
6. If legal, one `UPDATE` sets the status and `completed_at`, and `record()` adds the history entry.
7. `db.finish_request` commits both together, because the response succeeded. Had anything failed, both would be undone.

### One request from end to end: a bulk change

1. On All tasks, the user ticks tasks, chooses *Move to status → Done* and clicks Apply. The form posts the task ids to `/tasks/bulk`.
2. `bulk()` sorts the ids. Every bulk change locks tasks in the same order, so two bulk changes can never wait for each other forever (a deadlock).
3. For each task: `find_task` checks the user can see it. Then, inside a **savepoint** (`db.transaction()`), `get_task_for_change` locks it and `apply_change` calls `move_task`, the same function the task page's buttons use, so the rules cannot differ between the two.
4. If a rule is broken, the savepoint undoes only that task's changes and the reason is kept for the report. The other tasks carry on.
5. The result page lists every task as Done or Rejected with the reason. It answers with status 200, so `db.finish_request` saves all the successful changes together.

### Settings

- **Virtual environment (`venv`):** a private copy of Python for this project, so its libraries do not clash with other projects. It is not committed; `.gitignore` excludes it.
- **`.env`:** the database connection string and `SECRET_KEY`. It stays on my computer; `.gitignore` excludes it, so passwords never reach GitHub. The hosting service gets the same values as environment variables.
- **`requirements.txt`:** the exact list of libraries and versions. The hosting service reads it to install the same versions, so the app behaves the same there as on my computer.

## The moving pieces, and how they talk

```
Browser  --HTTP forms-->  Flask app  --SQL (psycopg)-->  PostgreSQL
(pages)                   (rules)                        (data and constraints)
```

- **Browser:** shows the HTML pages Flask builds, and sends ordinary forms and links. There is no JavaScript.
- **Flask app:** checks who is asking, applies the rules, runs SQL and builds the pages. Every permission and status rule is checked here, even when the page already hides a button, because anyone can send a request without using the page.
- **PostgreSQL:** stores the data, and uses constraints and triggers so that invalid data cannot be saved even if the app has a bug.

It is one app and one database rather than a separate frontend and backend. Every page in the brief is a list or a form, and splitting them would mean two codebases and an API between them, for no benefit at this size.

Inside the app, each file has one job: `auth.py` decides who is asking, `projects.py` holds the shared visibility rule, `lifecycle.py` holds the status rules, `tasks.py` holds every change to a task, and the other files (`dashboard.py`, `task_list.py`) only call those. A request runs in one database transaction, which `db.py` saves only if the response succeeded.

## What I decided not to build

- **A separate frontend or an API.** Not needed for forms and lists (see above).
- **An outside login service.** Flask's signed session cookie and hashed passwords cover two roles.
- **An ORM.** I wrote SQL by hand, so every query and constraint is visible in the code and in `schema.sql`.
- **Stored alerts or stored dashboard totals.** Both are worked out from the tasks on every visit, so they cannot drift out of date (decisions.md, Decision 9).
- **User management pages, JavaScript and the stretch ideas.** See plan.md, "What I cut".
