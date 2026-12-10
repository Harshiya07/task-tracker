# Plan

Answer each of these, in your own words.

- How did you break the work into sessions?
- What order did you build in, and why that order?
- What did you estimate versus what it actually took?
- What did you cut when you ran short?

## How did you broke the work into sessions?

| Date | Session | What happened |
|---|---|---|
| 7 Dec | Reading | Read the brief and worked out what was being asked. |
| 8 Dec | Choosing a stack | Picked Flask and PostgreSQL over Next.js, because I need to explain my own code and is easier to work with pyhton and sql. |
| 9 Dec | Changing approach | Started to build the app step by step. |
| 10 Dec | Setup | Created the project, a Python virtual environment and a first Flask page, and made the first commit. Listed the libraries in `requirements.txt`, created a public GitHub repository and pushed to it. |

| 10 Dec | Database, part 1 | Designed the users, projects and project members tables in `schema.sql` and created them in a local PostgreSQL database. I had forgotten the PostgreSQL password, so I reset it first. |
| 10 Dec | Login (goal 1) | Connected Flask to PostgreSQL, added a terminal command to create users, then built login, logout, role checks and protection against forged forms. |
| 10 Dec | Projects (goal 2) | Built creating, editing, archiving and restoring projects, and adding and removing members. Members only see projects they belong to. |
| 10 Dec | Tasks, status rules, history (goals 3, 4, 9) | Built tasks with blocking tasks, the status rules, comments, deleting, and a timeline that cannot be changed. History was built at the same time as tasks, because every change has to write to it. |
| 10 Dec | Assignment (goal 5) | Built assigning and unassigning people, unassigning someone from a project's tasks when they leave the project, and a My tasks page. Then checked goals 1–5 and 9 against a fresh database with 45 automated checks run by Claude; all passed. |
| 10 Dec | Deployment | Put the app online: database on Supabase, app on Render. Problems: my Supabase password had special characters (fixed by encoding it), the copied connection string had a hidden line break at the end, and Chrome wrongly flagged the new site as dangerous (reported to Google for review). |
| 10 Dec | Dashboard and overdue alerts (goals 8 and 10) | Built the dashboard as the landing page and the alerts page with a count in the navigation. My disk filled up halfway through (0 GB free), which crashed another program; I freed space before committing so no file would be saved half-written. |
| 10 Dec | All tasks list (goal 6) | Built one list across all my projects with search, five filters, three sort orders and pages of 25, all done in SQL. Claude tested it with 32 tasks, including searches for `%` and `_` and invalid values typed into the address. |
| 10 Dec | Bulk changes, CSV export, design, demo data (goal 7) | Built bulk changes with a per-task report and CSV export, gave every page one shared blue and purple stylesheet, and added a command that fills the database with demo data. Then found that Render had not redeployed since the first deployment, so steps after it were not online yet. |
| 10 Dec | Submission | Wrote SUBMISSION.md, finished these documents, and checked the live site after the final deploy. |

## The order I am building in, and why

1. **Login, roles and projects** (goals 1 and 2). Every other page needs to know who the user is and what they may see, so this comes first. I plan to deploy as soon as login works, so hosting problems show up early.
2. **Tasks and status rules** (goals 3 and 4). Most later goals act on tasks.
3. **Assignment and history** (goals 5 and 9). History has to be written by every change, so it is built alongside the changes rather than added at the end.
4. **Dashboard and alerts** (goals 8 and 10). These only read data that the earlier steps create.
5. **Search, bulk changes and CSV export** (goals 6 and 7). Bulk changes reuse the single-task rules, so they come after those rules exist.

## Estimate versus actual

The brief suggests about 12 hours over a week.

| Part | Planned | Actual (from the commit times) |
|---|---|---|
| Setup | 30 minutes | About 1 hour |
| Login and projects | 2 hours | About 1 hour 30 minutes of commits, plus resetting the PostgreSQL password first |
| Tasks, status rules, history, assignment | 2 hours | About 3 hours |
| Deployment | 30 minutes | About 1 hour or 2 hours: the Supabase password, a hidden line break and Chrome's warning |
| Dashboard and alerts | 1.5 hours | About 1 hour, slowed by my disk filling up |
| All tasks list, bulk changes, CSV, design, demo data | 3 hours | About 3.5 hours, then about 1 hour to find and fix the missing Render deploys |

In total, about 10½ hours of building on 10 December, plus time on 7–9 December reading the brief and choosing a stack, which I did not time. Deployment and setup problems took longer than planned.


## What I cut

- **All stretch ideas except loop detection** (board view, time tracking, saved filters, @-mentions, email digests, custom fields, activity feed). The brief says the ten goals are the cutoff.
- **Managing users in the app.** Users are created with a terminal command (`create-user`) or the demo data; there is no sign-up, password reset or user admin page. The brief only asks for login with two roles.
- **Automated tests in the repository.** Every step was checked with automated tests, but those ran in Claude's scratch copy and are not committed. This is the first thing I would add.
- **Time zones.** "Today" and "this week" use the database server's date, in UTC.
- **JavaScript.** Every page is plain HTML forms, so the bulk change bar shows all its boxes at once instead of only the one the chosen change needs.
