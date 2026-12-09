# Architecture

Answer each of these, in your own words, once the system has taken real shape.

- What are the moving pieces, and how do they talk to each other?
- Where does each piece run?
- What is the request path for one representative user action, end to end?
- What did you decide *not* to build, and why?

## Current state (10 Dec)

So far there is one Flask app with one page, which returns a line of text. It runs on my computer, inside a Python virtual environment.

- **Virtual environment (`venv`):** a private copy of Python for this project, so its libraries do not clash with other projects. It is not committed; `.gitignore` excludes it.
- **`requirements.txt`:** the exact list of libraries and versions. The hosting service reads it to install the same versions, so the app behaves the same there as on my computer.

## The planned design

```
Browser  ->  Flask app  ->  PostgreSQL
(pages)      (rules)        (data and constraints)
```

- **Browser:** shows pages and sends forms.
- **Flask app:** checks who is asking, applies the rules, runs SQL and builds the pages. Every permission and status rule is checked here, even when the page already hides a button, because anyone can send a request without using the page.
- **PostgreSQL:** stores the data, and uses constraints so that invalid data cannot be saved even if the app has a bug.

I plan one app and one database rather than a separate frontend and backend. Every page in the brief is a list or a form, and splitting them would mean two codebases and an API between them, for no benefit at this size.

*The rest of this file will be written once the app has taken shape.*
