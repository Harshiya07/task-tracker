# Decisions

Log the decisions that actually shaped this codebase — the ones where a real alternative existed and
you picked one. At least five entries. For each: what you chose, what you rejected, and why. At least
one entry must be a decision you later reversed — say what changed your mind. It can be any entry
below, not necessarily the last one; add a **Later reversed:** line to whichever one it is.

## Decision 1: Python and Flask

- **Chose:** Python with Flask for the server, and PostgreSQL for the database.
- **Rejected:** Next.js with TypeScript, which was suggested first.
- **Why:** I know Python, C++, SQL and PostgreSQL, but not TypeScript or Next.js. The brief says no stack scores better than another, and that being unable to explain your own code is the most common way to fail. Learning a new framework in a few days would have used time meant for the goals.
- **Later reversed:** The first plan was Next.js, because it keeps the whole app in one codebase. I reversed it before writing any code, once I realised I could not explain code in a framework I had never used. Flask also keeps everything in one codebase.

## Decision 2: Writing the code myself

- **Chose:** Building the app myself, step by step, using AI only to explain ideas, review my code and write up these documents.
- **Rejected:** Submitting the complete version Claude generated on 8 December.
- **Why:** That version worked, but I had not written it and could not have answered detailed questions about it on the follow-up call. The brief says the decisions and reasoning matter more than the app. Writing it myself means it may have fewer features, but I can explain every part.

## Decision 3: Archiving with a date, not a yes/no flag

- **Chose:** An `archived_at` timestamp on projects. Empty means active; a date means archived.
- **Rejected:** A true/false `is_archived` column, or deleting archived projects.
- **Why:** The brief says archiving must hide a project without destroying its data, so deleting was not an option. A date gives the same yes/no answer (empty or not), and also records when the project was archived, at no extra cost. Restoring just empties it.

## Decision 4: Putting data rules in the database

- **Chose:** `NOT NULL`, `UNIQUE`, `CHECK` and foreign keys in the tables, for rules that must always be true (unique emails, valid roles, owners that exist).
- **Rejected:** Checking these only in the Python code.
- **Why:** Python checks can be forgotten or have bugs, and two requests at the same moment can both pass a "does this email exist?" check. The database checks every insert, whatever code sent it. Rules that depend on who is asking, like "only managers can archive", still belong in the Flask code, because the database does not know who is using the site.

## Decision 5: Storing the role as text with a CHECK

- **Chose:** `role text CHECK (role IN ('manager', 'member'))`.
- **Rejected:** A separate `roles` table, or a PostgreSQL `ENUM` type.
- **Why:** The brief only needs two fixed roles. A CHECK rejects typos just as well, is easy to read, and is easy to change later. A roles table would add a join to every permission check for no benefit at this size.

## Decision 6: Building login with Flask's own session

- **Chose:** Flask's signed session cookie, holding only the user's ID, plus my own small `login_required` and `manager_required` checks, and passwords hashed with Werkzeug (which comes with Flask).
- **Rejected:** Firebase or another outside login service, the Flask-Login library, and JWT tokens.
- **Why:** The brief only needs email and password with two roles. An outside service would add an account, keys and a second place where users live, while the users table already has to exist for project membership. Writing the checks myself keeps them short and means I can explain exactly what happens. JWTs suit separate frontends and mobile apps; this app is one site, where a cookie is simpler. The role is read from the database on every request rather than stored in the cookie, so a role change applies immediately.

## Decision 7: Checking forms with an anti-forgery token

- **Chose:** A random token stored in each visitor's session and added as a hidden field to every form. A post without the right token is refused.
- **Rejected:** No protection, or adding the Flask-WTF library for it.
- **Why:** Without it, another website could make a logged-in manager's browser submit one of our forms, for example to archive a project. The check is about 10 lines, so a library was not needed. The session cookie is also set to `SameSite=Lax` by Flask's default, which helps too, but the token does not depend on browser behaviour.

## Decision 8: One shared rule for who can see what

- **Chose:** A single SQL condition, `VISIBLE` in `projects.py`, included in every query that returns projects. Managers see every project; members see only projects they belong to.
- **Rejected:** Checking access separately in each page's code.
- **Why:** If each page wrote its own check, one forgotten check would leak a project. With one shared condition, the rule is written once, and a project a user may not see is never even loaded. Tasks will reuse the same condition.

## Decision 9: Answering 404 for projects a user cannot see

- **Chose:** "Not found" (404) when a member opens a project they are not on.
- **Rejected:** "Forbidden" (403).
- **Why:** 403 would confirm that the project exists, which tells outsiders something. 404 reveals nothing. Pages that only managers may use, such as creating a project, do answer 403, because they exist for everyone.

## Decision 10: Archived projects are read-only

- **Chose:** Refusing edits and membership changes on an archived project until a manager restores it.
- **Rejected:** Allowing changes while archived.
- **Why:** The brief says archiving hides a project but keeps its data. It does not say what happens to changes. An archived project is finished work, so changing it is more likely a mistake than intended. Restoring takes one click if it really is needed. This was my own choice, where the brief left it open.

## Decision 11: When a request's changes are saved

- **Chose:** Saving (committing) a request's database changes only if its response status is below 400, and undoing them otherwise.
- **Rejected:** Saving whenever the request finished without a Python error.
- **Why:** A rejected change, such as an illegal status move, answers with an error page, not a Python error. Under the old rule, anything changed before the rule was checked would have been saved. Now a request is all or nothing.
- **Later reversed:** The first version of `db.py` used the rejected rule, and it worked for login and projects. I reversed it while building tasks, once errors started being shown as pages. One side effect: terminal commands such as `create-user` are not requests, so they now save explicitly.

## Decision 12: Deleting a task hides it

- **Chose:** Setting `deleted_at` instead of removing the row. Managers can still open a deleted task and read its history.
- **Rejected:** Removing the row.
- **Why:** Goal 3 says tasks can be deleted, and goal 9 says history can never be deleted. Removing the row would remove its history too. The cost is that every task query must leave out deleted tasks. Tasks that were waiting for a deleted task are released, and that is recorded in their history.

## Decision 13: History protected by the database

- **Chose:** A trigger that refuses any change to `task_events`, and one function, `record()`, that every change calls in the same transaction as the change.
- **Rejected:** Only relying on the code never editing history.
- **Why:** The brief says nobody can rewrite history, managers included. With the trigger, even a bug or someone using SQL directly cannot do it. Writing the change and its history entry in one transaction means neither can be saved without the other.

## Decision 14: All status rules in one file

- **Chose:** `lifecycle.py`, a small file with no database code, listing the allowed moves. The page uses it to show only legal buttons, and the server uses it to check every move.
- **Rejected:** Writing the checks inside each page's code.
- **Why:** If the buttons and the server checks came from different code, they could disagree. One list means the rules are written once and are easy to read and explain. Bulk changes (goal 7) will use it too.
- **Smaller choices where the brief was open:** Reopening a Done task returns it to In Progress, since reopening means there is more work. In Review cannot go back to In Progress, because the brief lists the allowed moves and says every other jump must be rejected.

## Decision 15: Refusing loops between blocking tasks

- **Chose:** Before adding a blocking task, following the chain of blockers with a recursive SQL query, and refusing if it leads back to the same task.
- **Rejected:** Allowing it, since loop detection is listed as a stretch idea.
- **Why:** If A waits for B and B waits for A, neither can ever be Done, so the Done rule would trap them forever. The check is one query, so it was worth doing even though it is optional.

## Decision 16: Unassigning in the app, not with a database cascade

- **Chose:** When someone is removed from a project, the app first unassigns them from each of its tasks, recording each one in the task's history, then removes the membership, all in one transaction.
- **Rejected:** `ON DELETE CASCADE`, where the database removes the assignments by itself.
- **Why:** Goal 9 says every unassignment must appear in the task's history. A cascade would remove assignments silently. Leaving the cascade out also means that if the code ever forgot to unassign first, the database would refuse to remove the member, instead of losing history without anyone noticing.

## Decision 17: Hosting on Render and Supabase

- **Chose:** Render for the Flask app and Supabase for PostgreSQL, both on free plans.
- **Rejected:** Vercel, and running my own server.
- **Why:** Both are suggested in the brief and free. Supabase is plain PostgreSQL, so `schema.sql` runs there unchanged. Render installs Python libraries from `requirements.txt` and redeploys on every push. Vercel suits apps with a separate JavaScript frontend; mine is one Python app that builds its own pages. My own server would mean managing security updates for no gain.
- **Cost of this choice:** the free Render plan sleeps when unused, so the first visit can be slow. The two services are in different regions (Sydney and Singapore, the closest Render offers), which adds a little time to every database query. A paid plan in one region would fix both.

## Decision 18: Members can assign tasks

- **Chose:** Anyone who can see a task can assign or unassign people, as long as those people are members of the task's project.
- **Rejected:** Letting only managers assign.
- **Why:** Goal 1 lists exactly what only managers can do: create and archive projects, change who is on a project, and delete tasks. Assigning is not on that list, and goal 5 adds only one limit: assignees must be project members. "Who is on a project" means membership, which stays manager-only. In practice, people often take a task themselves or pass it to a teammate, and the manager still controls who can be assigned at all.

## Decision 19: Alerts come back through a database trigger

- **Chose:** Storing dismissals in their own table, and a trigger on `tasks` that deletes a task's dismissals whenever its due date changes.
- **Rejected:** Deleting dismissals in the edit page's code; or storing the due date with the dismissal and comparing them.
- **Why:** The brief says the alert must come back if the due date changes. Bulk changes (goal 7) will also change due dates, and code in one page would have to be repeated there. The trigger works however the date is changed. Comparing stored dates would fail if a date was changed and then changed back, which is still a change.
- **Who sees which alerts:** everyone sees overdue tasks in projects they can see, but only people assigned to a task can dismiss its alert, as the brief says. The server checks this, not just the page.
- **Smaller choices where the brief was open:** a task due today is not overdue until tomorrow. Weeks run Monday to Sunday. "Today" is the database server's date, in UTC.

## Decision 20: Dashboard numbers worked out on every visit

- **Chose:** Counting with SQL each time the dashboard opens, using one shared definition of which tasks a person can see.
- **Rejected:** Keeping running totals in a table.
- **Why:** At this size each count takes milliseconds, and counting fresh means the numbers can never be wrong. Running totals would have to be updated by every change, and a missed update would leave them wrong for good. The chart is plain HTML bars, so no chart library was needed.
- **What it counts:** "Completed this week" and the chart use `completed_at`, so a task that is reopened stops counting. A task with two people assigned counts once for each in "Open tasks by person".

## Decision 21: Searching, filtering and paging in SQL

- **Chose:** Turning the search box and filters into one SQL `WHERE`, with `LIMIT` and `OFFSET` for pages of 25, and a separate count query for the total.
- **Rejected:** Loading all tasks and filtering in Python or in the browser.
- **Why:** The brief requires it, and it is also what keeps the page fast as tasks grow: the database only sends one page. The filters live in the address (`/tasks?status=done&sort=priority`), so a filtered list can be bookmarked or shared, and the page links keep the filters.
- **Safety:** Every value goes into the query as a parameter. The sort order is chosen from a fixed list in the code, so text in the address can never become SQL. Invalid values are ignored rather than causing errors. In the search, `%` and `_` are searched for literally instead of acting as wildcards.
- **At 100 times the data:** `ILIKE '%word%'` reads every task. A trigram index (`pg_trgm`) or PostgreSQL's full-text search would fix that. `OFFSET` also slows down on very late pages, where "continue after the last task shown" (keyset paging) would be faster.

## Decision 22: Bulk changes task by task, with savepoints

- **Chose:** Applying the change to each task inside its own savepoint, and reporting each task as Done or Rejected with the reason.
- **Rejected:** One transaction for the whole batch, where one bad task cancels everything; or committing after every task.
- **Why:** The brief says a batch must report per task, not fail as a whole. A savepoint undoes only the failed task's changes, while the rest of the batch is still saved together at the end. Committing after every task would also work, but a crash halfway would leave a half-done batch with no report.
- **Same rules everywhere:** I moved the status, assign and unassign code out of the task page's routes into functions (`move_task`, `assign_person`, `unassign_person`) that both the task page and bulk changes call. Before that, the rules would have had to be copied.
- **Limits:** at most 100 tasks per batch, and tasks are locked in id order to avoid deadlocks. Changing a due date in bulk also brings back dismissed alerts, because the database trigger from Decision 19 does that whatever the source of the change.

## Decision 23: CSV export reuses the list's filters

- **Chose:** The export link carries the same filters as the list, and the export calls the same `filter_sql()` function, without paging.
- **Why:** The brief says to export "the currently filtered list". Sharing the function means the file and the screen cannot disagree. A cell starting with `=`, `+`, `-` or `@` gets a `'` in front, so a spreadsheet will not run a task title as a formula (CSV injection).
- **At 100 times the data:** the file is built in memory. Streaming it row by row would keep memory use flat for very large exports.

## Decision 24: Plain CSS, no framework

- **Chose:** One hand-written stylesheet, `static/style.css`, in blues, purples and white, using classes on the existing pages.
- **Rejected:** A CSS framework such as Bootstrap, or a JavaScript chart library.
- **Why:** About 200 lines of CSS covers every page, with nothing extra to download or learn. The dashboard chart is HTML bars, so it needs no JavaScript.
- **A problem it caused:** Windows reported `.css` files with the wrong type (`application/x-css`), so browsers ignored the stylesheet. One line in `app.py` sets the correct type.

## Decision 25: Demo data written with SQL

- **Chose:** A `seed-demo` command that inserts users, projects, tasks and their history directly, with dates spread over the last eight weeks.
- **Rejected:** Creating the demo tasks through the app's own functions.
- **Why:** The dashboard chart and the timelines need events in the past, and the app's functions always use the current time. The database constraints still check every row, and the data is generated from a fixed random seed, so it is the same every time. The command refuses to run twice, and it uses project keys that do not clash with ones I created by hand.

