# Schema

Answer each of these, in your own words.

- Table by table: what columns and types does each one have?
- Which relationships are one-to-many, and which are many-to-many?
- Which constraints are enforced by the database, and which by application code — and why did you draw the line there?
- What did you deliberately denormalise?
- What would break first if this had 100x the data?

The full definition is in [schema.sql](../schema.sql). This file describes every table in the app.

## Tables

Every `id` is an `integer` numbered by the database (`GENERATED ALWAYS AS IDENTITY`), so the application never chooses IDs itself.

### users

People who can log in.

| Column | Type | Rules |
|---|---|---|
| `id` | integer | Primary key |
| `email` | text | Required, unique, must be lowercase |
| `name` | text | Required, cannot be empty |
| `password_hash` | text | Required. A one-way hash of the password, never the password itself |
| `role` | text | Required, either `manager` or `member` |
| `created_at` | timestamptz | Set automatically when the row is created |

### projects

Client projects.

| Column | Type | Rules |
|---|---|---|
| `id` | integer | Primary key |
| `key` | text | Required, unique, 2 to 10 capital letters or digits starting with a letter, such as `WEB` |
| `name` | text | Required, cannot be empty |
| `description` | text | Optional; empty text if not given |
| `owner_id` | integer | Required; must be an existing user |
| `archived_at` | timestamptz | Empty while active; the date and time it was archived otherwise |
| `created_at` | timestamptz | Set automatically |

### project_members

Who is on which project.

| Column | Type | Rules |
|---|---|---|
| `project_id` | integer | Must be an existing project |
| `user_id` | integer | Must be an existing user |

The primary key is the pair (`project_id`, `user_id`), so the same person cannot be added to a project twice.

### tasks

| Column | Type | Rules |
|---|---|---|
| `id` | integer | Primary key |
| `project_id` | integer | Required; the project it belongs to |
| `title` | text | Required, cannot be empty |
| `description` | text | Empty text if not given |
| `priority` | smallint | 1 to 4 (Low, Medium, High, Urgent) |
| `status` | text | One of `backlog`, `in_progress`, `in_review`, `blocked`, `done` |
| `blocked_from` | text | `in_progress` or `in_review`. Set only while the task is blocked, so unblocking knows where to return |
| `due_date` | date | Optional |
| `completed_at` | timestamptz | Set only while the task is Done |
| `created_by` | integer | The user who created it |
| `created_at`, `updated_at` | timestamptz | Set automatically; `updated_at` changes with every change or comment |
| `deleted_at` | timestamptz | Empty unless deleted. Deleting only sets this |

Two checks keep related columns in step: a task is Blocked exactly when `blocked_from` is set, and Done exactly when `completed_at` is set. `UNIQUE (id, project_id)` exists so that other tables can refer to a task and its project together.

### task_blockers

| Column | Type | Rules |
|---|---|---|
| `task_id` | integer | The task that is blocked |
| `blocker_id` | integer | The task blocking it |
| `project_id` | integer | Their shared project |

The primary key is (`task_id`, `blocker_id`). Both foreign keys include `project_id`, so the database refuses a blocker from another project. A task cannot block itself.

### task_events

The history of every task. Rows are only ever added.

| Column | Type | Rules |
|---|---|---|
| `id` | bigint | Primary key; also gives the order of events |
| `task_id` | integer | The task |
| `actor_id` | integer | Who did it |
| `kind` | text | `created`, `changed`, `assigned`, `unassigned`, `commented` or `deleted` |
| `field` | text | For changes: which field |
| `old_value`, `new_value` | text | For changes: before and after, as readable text. A comment's text is in `new_value` |
| `created_at` | timestamptz | When it happened |

A trigger refuses every `UPDATE`, `DELETE` and `TRUNCATE` on this table, for everyone, including managers and anyone using SQL directly. Someone who owns the database could still remove the trigger itself, so this protects against mistakes and the application, not against the database owner.

### task_assignees

| Column | Type | Rules |
|---|---|---|
| `task_id` | integer | The task |
| `user_id` | integer | The person assigned |
| `project_id` | integer | The task's project |

The primary key is (`task_id`, `user_id`), so nobody is assigned to the same task twice. One foreign key checks that the task is in `project_id`; the other points at `project_members`, so the database refuses to assign anyone who is not a member of the task's project. That second key has no `ON DELETE CASCADE` on purpose: removing a member is refused while they are still assigned, so the application must unassign them first, which records each unassignment in history.

### alert_dismissals

| Column | Type | Rules |
|---|---|---|
| `user_id` | integer | Who dismissed the alert |
| `task_id` | integer | Which task |
| `dismissed_at` | timestamptz | When |

The primary key is (`user_id`, `task_id`). A dismissal only hides the alert for that person. A trigger on `tasks` deletes every dismissal of a task whenever its due date changes, so the alert comes back for everyone. Unlike `task_events`, these rows may be deleted: they are a setting, not history.

Alerts themselves are not stored. An alert is any task that is not Done, has a due date before today, and has no dismissal for the viewer, worked out each time a page loads. Storing them would mean keeping them up to date as dates pass and tasks change.

## Relationships

- **One-to-many:** a user owns many projects (`projects.owner_id`); a project has many tasks (`tasks.project_id`); a task has many history entries (`task_events.task_id`); a user creates many tasks and makes many history entries.
- **Many-to-many:** users and tasks, through `task_assignees`: a task can have several people and a person several tasks. Tasks and the tasks that block them, through `task_blockers`. Users and projects, through `project_members`. One person works on several projects, and one project has several people. A many-to-many relationship cannot be stored in a single column, so it needs its own table with one row per pairing.

## What the database enforces, and what the application enforces

**The database enforces rules that must always hold, whatever code writes the data:**

- Required values (`NOT NULL`) and non-empty names.
- Unique emails and unique project keys.
- Lowercase emails, so `Priya@example.com` and `priya@example.com` cannot become two accounts.
- Only the two valid roles.
- The project key's format.
- A project's owner, and every membership, must point to rows that exist (foreign keys).
- Nobody can be a member of the same project twice.
- A blocking task is in the same project, and a task cannot block itself.
- Only project members can be assigned to a project's tasks.
- Status and its related columns stay consistent (see the tasks table).
- History cannot be changed or deleted.
- A change of due date always brings that task's alert back (trigger).

If the application has a bug, the database still refuses invalid data.

**The application enforces rules that depend on who is asking**, such as "only managers can create or archive projects" and "members only see projects they belong to". The database cannot know who is using the website, so these belong in the Flask code. They are checked on the server for every request, not just hidden on the page.

It also enforces rules that depend on the previous state or need a clear message: which status moves are legal, no Done while a blocking task is unfinished, no loops between blocking tasks (a chain that leads back to the same task, which could never be finished), no changes to deleted tasks or archived projects, and a project's owner is always added as a member and cannot be removed. The key's format is checked in Python too, purely to show a clear message; the database checks it again.

## Deliberate denormalisation

- **`project_id` in `task_blockers` and `task_assignees`** repeats what the tasks already know. It is there so that foreign keys can prove both tasks share a project, and that an assignee is a member of it.
- **`completed_at` and `updated_at`** could be worked out from the history, but sorting and the dashboard need them quickly, without searching the history for every task.
- **History stores readable text**, such as priority "Urgent" rather than 4, and task titles in blocker changes. An entry keeps its meaning even if the value is renamed later.

## What would break first at 100 times the data

Today there are about 70 tasks. At 100 times more (around 7,000 tasks, with history growing faster still), in the order I expect problems:

1. **Text search.** `ILIKE '%word%'` cannot use an ordinary index, so every search reads every task. Fix: a trigram index (`pg_trgm`) on title and description, or PostgreSQL full-text search.
2. **The alert badge on every page.** It counts overdue tasks for the viewer on every page load. Fix: a partial index on `tasks (due_date) WHERE status <> 'done' AND deleted_at IS NULL`, and later caching the count for a minute.
3. **The visibility check for members.** It looks up `project_members` by `user_id`, but the primary key starts with `project_id`, so it cannot use it. Fix: an index on `project_members (user_id)`.
4. **Late pages of the list.** `OFFSET 5000` still reads and skips 5,000 rows. Fix: keyset paging ("the next 25 after the last one shown").
5. **The CSV export** builds the whole file in memory. Fix: stream it row by row.
6. **`task_events`** grows with every change and is never deleted. It is only ever read for one task at a time, using the `task_events_task` index, so it stays fast; it just takes space.

The dashboard counts and the sort orders use `tasks (project_id)` and scan one person's visible tasks, which stays fast well beyond this size.
