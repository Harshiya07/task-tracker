# Plan

Answer each of these, in your own words.

- How did you break the work into sessions?
- What order did you build in, and why that order?
- What did you estimate versus what it actually took?
- What did you cut when you ran short?

## How I broke the work into sessions

| Date | Session | What happened |
|---|---|---|
| 7 Dec | Reading | Read the brief and worked out what was being asked. |
| 8 Dec | Choosing a stack | Picked Flask and PostgreSQL over Next.js, because I need to explain my own code (see decisions.md). Claude generated a complete version of the app as an experiment. |
| 9 Dec | Changing approach | Decided to set that version aside and write the app myself (see decisions.md). |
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

*More sessions will be added as the work happens.*

## The order I am building in, and why

1. **Login, roles and projects** (goals 1 and 2). Every other page needs to know who the user is and what they may see, so this comes first. I plan to deploy as soon as login works, so hosting problems show up early.
2. **Tasks and status rules** (goals 3 and 4). Most later goals act on tasks.
3. **Assignment and history** (goals 5 and 9). History has to be written by every change, so it is built alongside the changes rather than added at the end.
4. **Dashboard and alerts** (goals 8 and 10). These only read data that the earlier steps create.
5. **Search, bulk changes and CSV export** (goals 6 and 7). Bulk changes reuse the single-task rules, so they come after those rules exist.

## Estimate versus actual

The brief suggests about 12 hours over a week. By the time I started writing code myself, about a day and a half was left before the 11 December deadline.

*To be filled in with real hours at the end.*

## Working habits

- **Commit after each working piece**, with a message saying what changed, so the history shows the real order of the work.
- **Push a few times a day**, and always before stopping. A commit is only saved on my computer; a push copies the commits to GitHub, which is what reviewers see. Pushing often also keeps a backup.
- **Keep secrets out of the repository.** Passwords and connection strings go in a `.env` file, which `.gitignore` excludes.

## What I cut

*To be filled in at the end.*
