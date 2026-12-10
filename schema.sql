
-- People who can log in.
CREATE TABLE IF NOT EXISTS users (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         text NOT NULL UNIQUE CHECK (email = lower(email)),
    name          text NOT NULL CHECK (name <> ''),
    password_hash text NOT NULL,
    role          text NOT NULL CHECK (role IN ('manager', 'member')),
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- Client projects.
CREATE TABLE IF NOT EXISTS projects (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    key         text NOT NULL UNIQUE CHECK (key ~ '^[A-Z][A-Z0-9]{1,9}$'),
    name        text NOT NULL CHECK (name <> ''),
    description text NOT NULL DEFAULT '',
    owner_id    integer NOT NULL REFERENCES users (id),
    archived_at timestamptz,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Who is on which project.
CREATE TABLE IF NOT EXISTS project_members (
    project_id integer NOT NULL REFERENCES projects (id),
    user_id    integer NOT NULL REFERENCES users (id),
    PRIMARY KEY (project_id, user_id)
);


-- Tasks. Every task belongs to exactly one project.
CREATE TABLE IF NOT EXISTS tasks (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_id   integer NOT NULL REFERENCES projects (id),
    title        text NOT NULL CHECK (title <> ''),
    description  text NOT NULL DEFAULT '',
    priority     smallint NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 4),
    status       text NOT NULL DEFAULT 'backlog'
                 CHECK (status IN ('backlog', 'in_progress', 'in_review', 'blocked', 'done')),
    -- Where an unblocked task goes back to. Only set while the task is blocked.
    blocked_from text CHECK (blocked_from IN ('in_progress', 'in_review')),
    due_date     date,
    completed_at timestamptz,
    created_by   integer NOT NULL REFERENCES users (id),
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    -- Deleting a task only sets this, so its history is never lost.
    deleted_at   timestamptz,
    -- The database itself keeps these pairs in step.
    CHECK ((status = 'blocked') = (blocked_from IS NOT NULL)),
    CHECK ((status = 'done') = (completed_at IS NOT NULL)),
    -- Lets other tables check that two things share a project (see task_blockers).
    UNIQUE (id, project_id)
);

-- Which task is blocked by which. Both must be in the same project.
CREATE TABLE IF NOT EXISTS task_blockers (
    task_id    integer NOT NULL,
    blocker_id integer NOT NULL,
    project_id integer NOT NULL,
    PRIMARY KEY (task_id, blocker_id),
    FOREIGN KEY (task_id, project_id) REFERENCES tasks (id, project_id),
    FOREIGN KEY (blocker_id, project_id) REFERENCES tasks (id, project_id),
    CHECK (task_id <> blocker_id)
);

-- The task timeline: creation, every change, and comments.
CREATE TABLE IF NOT EXISTS task_events (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id    integer NOT NULL REFERENCES tasks (id),
    actor_id   integer NOT NULL REFERENCES users (id),
    kind       text NOT NULL CHECK (kind IN
               ('created', 'changed', 'assigned', 'unassigned', 'commented', 'deleted')),
    field      text,
    old_value  text,
    new_value  text,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS tasks_project ON tasks (project_id);
CREATE INDEX IF NOT EXISTS task_events_task ON task_events (task_id, id);

-- Nobody can edit or delete history, not even with SQL, because this trigger
-- refuses every UPDATE, DELETE and TRUNCATE on the table.
CREATE OR REPLACE FUNCTION reject_history_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'task history cannot be changed or deleted';
END;
$$;

CREATE OR REPLACE TRIGGER task_events_append_only
    BEFORE UPDATE OR DELETE OR TRUNCATE ON task_events
    FOR EACH STATEMENT EXECUTE FUNCTION reject_history_change();


-- Who is assigned to which task. Only members of the task's project can be:
-- the second foreign key points at project_members, so the database refuses anyone else.
CREATE TABLE IF NOT EXISTS task_assignees (
    task_id    integer NOT NULL,
    user_id    integer NOT NULL,
    project_id integer NOT NULL,
    PRIMARY KEY (task_id, user_id),
    FOREIGN KEY (task_id, project_id) REFERENCES tasks (id, project_id),
    -- No ON DELETE CASCADE on purpose: the app must unassign people itself,
    -- so that each unassignment is recorded in the task's history.
    FOREIGN KEY (project_id, user_id) REFERENCES project_members (project_id, user_id)
);

CREATE INDEX IF NOT EXISTS task_assignees_user ON task_assignees (user_id);



-- When someone dismisses an overdue alert for a task (goal 10).
-- One row per person and task: dismissing only hides it for that person.
CREATE TABLE IF NOT EXISTS alert_dismissals (
    user_id      integer NOT NULL REFERENCES users (id),
    task_id      integer NOT NULL REFERENCES tasks (id),
    dismissed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, task_id)
);

-- If a task's due date changes, its alert must come back for everyone.
-- The database does this itself, so no code path (edit page, bulk edit
-- later, or SQL by hand) can change a due date and forget.
CREATE OR REPLACE FUNCTION clear_alert_dismissals() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM alert_dismissals WHERE task_id = NEW.id;
    RETURN NULL;
END;
$$;

CREATE OR REPLACE TRIGGER tasks_due_date_changed
    AFTER UPDATE OF due_date ON tasks
    FOR EACH ROW WHEN (OLD.due_date IS DISTINCT FROM NEW.due_date)
    EXECUTE FUNCTION clear_alert_dismissals();