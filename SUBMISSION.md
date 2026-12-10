# Submission

## Links

- **GitHub repository:** https://github.com/Harshiya07/task-tracker
- **Live application:** https://task-tracker-1-8mct.onrender.com

## Notes for the reviewer

- **The first visit can take about a minute.** The app is on Render's free plan, which sleeps after 15 minutes without visitors. A Render "waking up" page or a slow first load is expected, not a broken deployment.
- **Chrome may show a "Dangerous site" warning.** Brand-new sites on free hosting that have a login form are sometimes flagged automatically. The site does not imitate anyone and asks only for the demo logins below. I reported the false flag to Google. If you see it, click **Details → visit this unsafe site**, or use another browser. This happened with me initilly but now is fixed. 
- **The demo data** has 3 managers, 10 members, 5 projects (one archived, to show restoring) and about 70 tasks in every status, with blocking tasks, comments, a deleted task, overdue alerts, and completions spread over the last 8 weeks for the dashboard chart.


## Demo credentials

| Role    | Email              | Password     |
|---------|--------------------|--------------|
| Manager | kapoor@example.com | demo-manager |
| Manager | mehta@example.com  | demo-manager |
| Member  | iyer@example.com   | demo-member  |
| Member  | khan@example.com   | demo-member  |

All demo members (`das@`, `reddy@`, `nair@`, `singh@`, `bose@`, `patel@`, `gupta@example.com`) use `demo-member`.

## Stack

| Layer    | What you used | Why |
|----------|---------------|-----|
| Frontend | HTML pages built by Flask with Jinja templates, one hand-written CSS file, no JavaScript | Every page is a list or a form; one app is simpler than a separate frontend and API |
| Backend | Python 3.12, Flask 3, psycopg 3 with hand-written SQL, run by gunicorn online | I know Python; plain SQL keeps every rule visible |
| Database | PostgreSQL (Supabase online, PostgreSQL 18 locally) | I know SQL, and constraints, foreign keys and triggers let the database enforce the rules too |
| Hosting | Render (app) and Supabase (database), free plans | Suggested by the brief; Render redeploys from GitHub, and Supabase is plain PostgreSQL (plus both were free to use and easy to implement)|

## Goal checklist

| # | Goal | Status | Notes |
|---|------|--------|-------|
| 1 | Accounts and roles | Done | Email and password login, manager and member roles, checked on the server for every request (403 for manager-only actions, 404 for projects a member is not in). Users are created by a terminal command or the demo data; there is no sign-up page. |
| 2 | Projects | Done | Key, name, description, owner; edit, archive and restore. Archived projects are hidden by default and read-only. |
| 3 | Tasks inside projects | Done | Title, description, priority, optional due date and blocking tasks from the same project (checked by the database). Deleting hides the task so its history survives. |
| 4 | Task lifecycle with rules | Done | Only legal moves are offered, and the server rejects illegal ones with a reason. Blocked returns to where it came from; reopening goes to In Progress. Loops between blocking tasks are also refused. |
| 5 | Assignment | Done | Any number of people per task, only project members (checked by the database too). Removing someone from a project unassigns them, recorded in history. My tasks lists everything assigned to you. |
| 6 | Finding things | Done | Search, filters for project, status, assignee, priority and overdue, three sort orders, 25 per page with the total. All in SQL. |
| 7 | Acting on many tasks at once | Done | Status move, assign, unassign or due date for up to 100 ticked tasks; each task gets its own savepoint and its own result line. CSV export of the filtered list (all pages). |
| 8 | Dashboard | Done | Open, overdue, due this week and completed this week; by status; open tasks by person; completions over 8 weeks as a bar chart. |
| 9 | History you cannot rewrite | Done | Creation, every field change with old and new values and who made it, assignments, comments. A database trigger refuses any edit or delete of history, for everyone. |
| 10 | Overdue alerts | Done | Alerts page and a count badge in the navigation. Only people assigned to a task can dismiss its alert; a database trigger brings it back whenever the due date changes. |

## How much time did you actually spend?

About 10½ hours of building on 10 December (the commit times show it), plus time on 7–9 December reading the brief, choosing a stack and deciding how to work, which I did not time. See docs/plan.md.

## What would you do next, with another 12 hours?

1. Commit the automated tests that checked each step into the repository, and run them on every push with GitHub Actions.
2. Add a page for managers to create users and reset passwords, and limit failed login attempts.
3. Add the indexes from docs/schema.md (trigram search, overdue tasks, `project_members (user_id)`) and keyset paging.
4. Use each person's time zone for "today" and "this week".

## What are you least happy with in this codebase, and why?

Most of what I'm not happy with comes from running everything on free plans.

The app sleeps after 15 minutes with no visitors, so the first person to open it waits up to a minute. Only one copy of the app runs, so if it crashes or restarts, the site is down until it comes back. With a paid plan I could keep it awake and run two copies.

My database is in Sydney (Supabase) and my app is in Singapore (Render's closest region), so every query has to travel between them. The dashboard runs several queries one after another, so that delay adds up. On paid plans I would put both in the same region. Supabase's free plan also pauses a project if nobody uses it for a while, and it can't restore the database to an earlier point, which I would want for real users. Chrome also flagged my new onrender.com address as dangerous because it has a login form. My own domain would fix that, but it costs money.

There are also some shortcuts in my design I would fix next. The app opens a new database connection for every request, which is slow across regions and could run out of connections if many people used it at once; a connection pool would fix that. The alert count in the navigation runs a query on every page, and search reads every task because it can't use an index. I would add the right indexes for both (more in docs/schema.md). Last, every step was tested with automated checks, but those tests aren't in the repository, so they can't run on each push. That's the first thing I would add.