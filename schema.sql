-- People who can log in.
CREATE TABLE users (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         text NOT NULL UNIQUE CHECK (email = lower(email)),
    name          text NOT NULL CHECK (name <> ''),
    password_hash text NOT NULL,
    role          text NOT NULL CHECK (role IN ('manager', 'member')),
    created_at    timestamptz NOT NULL DEFAULT now()
);

-- Client projects.
CREATE TABLE projects (
    id          integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    key         text NOT NULL UNIQUE CHECK (key ~ '^[A-Z][A-Z0-9]{1,9}$'),
    name        text NOT NULL CHECK (name <> ''),
    description text NOT NULL DEFAULT '',
    owner_id    integer NOT NULL REFERENCES users (id),
    archived_at timestamptz,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Who is on which project.
CREATE TABLE project_members (
    project_id integer NOT NULL REFERENCES projects (id),
    user_id    integer NOT NULL REFERENCES users (id),
    PRIMARY KEY (project_id, user_id)
);