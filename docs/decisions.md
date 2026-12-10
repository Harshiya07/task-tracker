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


## Decision 2: Putting data rules in the database

- **Chose:** `NOT NULL`, `UNIQUE`, `CHECK` and foreign keys in the tables, for every rule that must always be true: unique emails, valid roles and statuses, blocking tasks and assignees from the same project.
- **Rejected:** Checking these only in the Python code.
- **Why:** Python checks can be forgotten or have bugs, and two requests at the same moment can both pass a "does this already exist?" check. The database checks every row, whatever code sent it. Rules that depend on who is asking, like "only managers can archive", still belong in the Flask code, because the database does not know who is using the site.
- **Two small choices that follow from it:** the role is text with a `CHECK (role IN ('manager', 'member'))` rather than a roles table, since there are only two fixed roles. Projects are archived with an `archived_at` date rather than a yes/no flag or deleting them, because the brief says archiving must keep the data, and a date also records when it happened. Archived projects are read-only until restored, because changing finished work is more likely a mistake.

## Decision 3: One shared rule for who can see what

- **Chose:** A single SQL condition, `VISIBLE` in `projects.py`, included in every query that returns projects or tasks. Managers see every project; members see only projects they belong to.
- **Rejected:** Checking access separately in each page's code.
- **Why:** If each page wrote its own check, one forgotten check would leak a project. With one shared condition, the rule is written once, and something a user may not see is never even loaded. The dashboard, the All tasks list, the CSV export and the alerts all reuse it.
- **404, not 403:** a member opening a project they are not on gets "Not found". "Forbidden" would confirm that the project exists. Pages only managers may use, such as creating a project, answer 403, because they exist for everyone.

## Decision 4: Saving a request's changes only if it succeeded

- **Chose:** Saving (committing) a request's database changes only if its response status is below 400, and undoing them otherwise.
- **Rejected:** Saving whenever the request finished without a Python error.
- **Why:** A rejected change, such as an illegal status move, answers with an error page, not a Python error. Under the old rule, anything changed before the rule was checked would have been saved. Now a request is all or nothing.
- **Later reversed:** The first version of `db.py` used the rejected rule, and it worked for login and projects. I reversed it while building tasks, once errors started being shown as pages. One side effect: terminal commands such as `create-user` are not requests, so they now save explicitly.

## Decision 5: History that cannot be changed

- **Chose:** A trigger that refuses any update or delete on `task_events`, and one function, `record()`, that every change calls in the same transaction as the change. Deleting a task only sets `deleted_at`, so its history stays.
- **Rejected:** Relying on the code never editing history, and removing deleted tasks' rows.
- **Why:** The brief says nobody can rewrite history, managers included. With the trigger, even a bug or someone using SQL directly cannot do it. Writing the change and its history entry in one transaction means neither can be saved without the other. Removing a deleted task's row would remove its history too, which goal 9 forbids; the cost is that every task query must leave out deleted tasks.

## Decision 6: All status rules in one file

- **Chose:** `lifecycle.py`, a small file with no database code, listing the allowed moves. The task page uses it to show only legal buttons, and the server uses it to check every move, including bulk changes.
- **Rejected:** Writing the checks inside each page's code.
- **Why:** If the buttons and the server checks came from different code, they could disagree. One list means the rules are written once and are easy to read and explain.
- **Loops between blocking tasks are refused too:** before adding a blocking task, a recursive SQL query follows the chain of blockers and refuses if it leads back to the same task. If A waits for B and B waits for A, neither could ever be Done. It is a stretch idea in the brief, but it was one query.
- **Choices where the brief was open:** reopening a Done task returns it to In Progress, since reopening means there is more work. In Review cannot go back to In Progress, because the brief lists the allowed moves and says every other jump must be rejected.

## Decision 7: Who can assign, and how people are unassigned

- **Chose:** Anyone who can see a task can assign or unassign people, as long as those people are members of the task's project. When someone is removed from a project, the app unassigns them from each task first, recording each one in history, then removes the membership, all in one transaction.
- **Rejected:** Letting only managers assign; and `ON DELETE CASCADE`, where the database removes assignments by itself.
- **Why members can assign:** goal 1 lists exactly what only managers can do: create and archive projects, change who is on a project, and delete tasks. Assigning is not on that list. "Who is on a project" means membership, which stays manager-only, so the manager still controls who can be assigned at all.
- **Why no cascade:** goal 9 says every unassignment must appear in history, and a cascade would remove assignments silently. Without it, if the code ever forgot to unassign first, the database would refuse to remove the member instead of losing history.

## Decision 8: Alerts come back through a database trigger

- **Chose:** Storing dismissals in their own table, and a trigger on `tasks` that deletes a task's dismissals whenever its due date changes. Alerts themselves are not stored; they are worked out from the tasks on every page, like the dashboard numbers.
- **Rejected:** Deleting dismissals in the edit page's code; or storing the due date with the dismissal and comparing them.
- **Why:** The brief says the alert must come back if the due date changes. Bulk changes can also change due dates, and code in one page would have to be repeated there. The trigger works however the date is changed. Comparing stored dates would fail if a date was changed and then changed back, which is still a change.
- **Who sees which alerts:** everyone sees overdue tasks in projects they can see, but only people assigned to a task can dismiss its alert, as the brief says. The server checks this, not just the page. A task due today is not overdue until tomorrow, and "today" is the database server's date, in UTC.

## Decision 9: Bulk changes task by task, with savepoints

- **Chose:** Applying the change to each task inside its own savepoint, and reporting each task as Done or Rejected with the reason.
- **Rejected:** One transaction for the whole batch, where one bad task cancels everything; or committing after every task.
- **Why:** The brief says a batch must report per task, not fail as a whole. A savepoint undoes only the failed task's changes, while the rest of the batch is still saved together at the end. Committing after every task would also work, but a crash halfway would leave a half-done batch with no report.
- **Same rules everywhere:** I moved the status, assign and unassign code out of the task page's routes into functions (`move_task`, `assign_person`, `unassign_person`) that both the task page and bulk changes call, so the rules are not copied. At most 100 tasks per batch, locked in id order so two batches can never wait for each other forever (a deadlock).
