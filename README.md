# Tasklane: Project Management Platform

A lightweight Jira/Trello-style platform: projects, members and tasks, with JWT authentication and **centralized, configurable Policy-Based Access Control (PBAC)**. RBAC is deliberately not used.

- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL
- **Frontend:** React 18 + Vite (React Router)
- **DevOps:** Docker, Docker Compose, GitHub Actions CI

## Quick start

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| Web app | http://localhost:3000 |
| API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |

No `.env` file is required (safe dev defaults are built into `docker-compose.yml`). For anything beyond local use, copy `.env.example` to `.env` and set a real `SECRET_KEY`. Migrations run automatically when the backend container starts.

## Architecture

```
backend/app
├── main.py              app factory, CORS, request logging, router wiring
├── core/                config (env-based), security (JWT, bcrypt), logging, exceptions
├── db/                  engine/session, declarative base
├── models/              SQLAlchemy models (user, project, task)
├── schemas/             Pydantic request/response models
├── authz/               PBAC: engine.py, predicates.py, policies.json
├── services/            business logic (auth, project, task); calls authorize(...)
└── api/                 deps (db session, current user) + thin route handlers
```

Request flow: **route** (HTTP and validation only) → **service** (business logic) → **`authorize(user, action, resource)`** (policy decision) → **database**.
Routes contain no business rules. Services contain no permission rules; they ask the authorization layer.

### Policy-Based Access Control

All decisions go through one function:

```python
authorize(user, "task:delete", task)   # raises ForbiddenError (HTTP 403) if denied
```

Policies live in [`backend/app/authz/policies.json`](backend/app/authz/policies.json) rather than in code. A policy is a small rule tree built from registered **predicates** (`is_project_member`, `is_project_owner`, `is_task_creator`, `is_task_assignee`, `task_status_is`, `task_has_assignee`, `task_info_complete`) and the combinators `all`, `any` and `not`:

```json
"task:delete": {
  "description": "A task can be deleted only when it is Todo and the requester is the project owner",
  "rule": { "all": [
    { "predicate": "task_status_is", "args": { "status": "todo" } },
    { "predicate": "is_project_owner" }
  ]}
}
```

- **Default deny:** an action without a policy is refused.
- **Fail fast:** policies referencing an unknown predicate stop the app at startup.
- **Configurable:** point `POLICY_FILE` at a different JSON file to change rules without touching code.

| Requirement | Action | Rule |
|---|---|---|
| Project visibility | `project:view` | member |
| Project update / delete | `project:update`, `project:delete` | owner |
| Task creation | `task:create` | member |
| Task update | `task:update` | member AND (creator OR assignee) |
| Task delete | `task:delete` | status is `todo` AND owner |
| Task completion | `task:complete` | has assignee AND info complete |

`task:complete` is evaluated against the task *as it would be saved*, so a request that sets the assignee and `status=completed` together is judged on the final state. A denied request persists nothing.

### Database schema

```
users(id, email UNIQUE, full_name, hashed_password, is_active, created_at)
projects(id, name, description, status CHECK, owner_id→users, created_at, updated_at)
project_members(project_id→projects, user_id→users, joined_at)  PK(project_id, user_id)
tasks(id, project_id→projects, title, description, status CHECK, priority CHECK,
      due_date, creator_id→users, assignee_id→users NULL, completed_at, created_at, updated_at)
revoked_tokens(jti PK, expires_at)
```

- Membership is a proper many-to-many table. The owner is stored on the project and is always also a member.
- Foreign keys use deliberate `ON DELETE` rules: deleting a project cascades to its tasks and memberships, deleting an assignee sets `assignee_id` to NULL, and users referenced as owner/creator are `RESTRICT`ed.
- Check constraints enforce valid `status` / `priority` values at the database level.
- Indexes cover the hot query paths: `(project_id, status)`, `(project_id, priority)`, `assignee_id`, `creator_id`, `project_members.user_id`, `users.email`.
- Migration: `backend/alembic/versions/0001_initial_schema.py`.

## API

Interactive docs: `/docs` (Swagger UI). OpenAPI spec: `/openapi.json` (a snapshot is committed at `docs/openapi.json`).

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/register` | Create account (201) |
| POST | `/api/v1/auth/login` | Returns JWT |
| POST | `/api/v1/auth/logout` | Revokes the token (204) |
| GET | `/api/v1/auth/me` | Current user |
| GET | `/api/v1/dashboard/stats` | Dashboard counts |
| POST/GET | `/api/v1/projects` | Create / list (search, status, page, page_size) |
| GET/PATCH/DELETE | `/api/v1/projects/{id}` | Read / update / delete |
| POST | `/api/v1/projects/{id}/members` | Add member by email |
| DELETE | `/api/v1/projects/{id}/members/{user_id}` | Remove member |
| POST/GET | `/api/v1/projects/{id}/tasks` | Create / list (`search`, `status`, `priority`, `assignee_id`, `sort_by`, `order`, `page`, `page_size`) |
| GET/PATCH/DELETE | `/api/v1/tasks/{id}` | Read / update / delete |

Conventions:
- Paginated lists return `{ "items": [], "total": 0, "page": 1, "page_size": 10, "pages": 0 }`.
- Errors always return `{ "error": { "code", "message", "details" } }` with accurate status codes: 400, 401, 403, 404, 409, 422, 500.
- Authenticate with `Authorization: Bearer <token>`. In Swagger UI, click **Authorize** and paste the `access_token`.

## Authentication

- Passwords are hashed with bcrypt. Registration requires 8 or more characters with at least one letter and one digit.
- Login returns an HS256 JWT (`sub`, `jti`, `iat`, `exp`). Login failures use one generic message to avoid revealing which emails exist.
- **Logout** stores the token's `jti` in `revoked_tokens`; revoked or expired tokens are rejected with 401.

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `pm_user` / `pm_password` / `pm_db` | Database credentials (compose) |
| `SECRET_KEY` | dev placeholder | JWT signing key. **Change for any real deployment** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token lifetime |
| `DATABASE_URL` | set by compose | SQLAlchemy URL (SQLite for local dev: `sqlite:///./app.db`) |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Allowed browser origins |
| `LOG_LEVEL` | `INFO` | Logging level |
| `POLICY_FILE` | built-in `policies.json` | Custom PBAC policy file |

## Local development (without Docker)

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./app.db
alembic upgrade head
uvicorn app.main:app --reload          # http://localhost:8000/docs

# Frontend (separate terminal; Vite proxies /api to :8000)
cd frontend
npm install
npm run dev                            # http://localhost:5173
```

## Tests

```bash
cd backend && pytest -q
```

20 tests run against in-memory SQLite and cover: registration/login/logout and token revocation, every PBAC rule over HTTP (allowed and denied paths), the policy engine itself (default deny, unknown predicate, `all`/`any`/`not`), member management, search/filter/pagination, and dashboard stats. CI (`.github/workflows/ci.yml`) runs lint, tests, the frontend build and the Docker image build.

## Assumptions

- Only the **project owner** can add/remove members (the brief does not say). This is the `project:manage_members` policy and is a one-line change in `policies.json`.
- **Viewing tasks** requires project membership.
- `task:update` also requires current membership, so a removed member cannot keep editing tasks they created.
- **"Required task information"** for completion means: title, description, priority and due date, plus an assignee.
- An assignee must be a project member. Removing a member unassigns their tasks.
- **"Active project"** = project with status `active` (the other status is `archived`). **"Pending tasks"** = To do + In progress.

## Trade-offs

- **Revocation list vs. refresh tokens:** a single access token plus a revocation table gives real logout with little complexity. Refresh tokens were left out for time. The revocation table needs a periodic purge of expired rows.
- **List endpoints** scope results with a membership SQL filter (the query-level equivalent of `project:view`) because evaluating policies row by row would break pagination. Single-resource endpoints always go through `authorize()`.
- **403 vs 404** for projects a user cannot see: 403 is used for clarity, at the cost of confirming the project exists. Switching to 404 is simple if enumeration matters.
- **Synchronous SQLAlchemy:** simpler and easier to reason about; async can be adopted later if throughput requires it.
- **Status changes** use a dropdown, not drag-and-drop (bonus item skipped).
- Auth token is stored in `localStorage` for simplicity; an HttpOnly cookie would be more robust against XSS.
- Not done: email notifications, attachments, caching, websockets, audit log.
