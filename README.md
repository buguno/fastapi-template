# FastAPI Template

[![Python](https://img.shields.io/badge/dynamic/toml?url=https://raw.githubusercontent.com/buguno/fastapi-template/master/pyproject.toml&query=project.requires-python&label=python&logo=python&logoColor=white&color=3776AB)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org)
[![PostgreSQL](https://img.shields.io/badge/dynamic/yaml?url=https://raw.githubusercontent.com/buguno/fastapi-template/master/compose.yaml&query=$.services.db.image&label=database&logo=postgresql&logoColor=white&color=4169E1)](compose.yaml)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/buguno/fastapi-template/badges/coverage.json)](.github/workflows/coverage-badge.yaml)
[![License: MIT](https://img.shields.io/github/license/buguno/fastapi-template)](LICENSE)

An opinionated starting point for building async REST APIs with FastAPI, SQLAlchemy 2.0 and PostgreSQL. It ships a complete, fully tested user + JWT authentication slice so that new projects begin with a working vertical instead of an empty folder.

Everything in this repository is meant to be copied, renamed and extended.

---

## Table of contents

- [Highlights](#highlights)
- [Tech stack](#tech-stack)
- [Requirements](#requirements)
- [Getting started](#getting-started)
- [Environment variables](#environment-variables)
- [Task runner](#task-runner)
- [Project structure](#project-structure)
- [Architecture](#architecture)
- [API reference](#api-reference)
- [Database and migrations](#database-and-migrations)
- [Sysadmin seed](#sysadmin-seed)
- [Email](#email)
- [Docker image](#docker-image)
- [Production checklist](#production-checklist)
- [Testing](#testing)
- [Tooling and configuration](#tooling-and-configuration)
- [Continuous integration](#continuous-integration)
- [Conventions](#conventions)
- [Known trade-offs](#known-trade-offs)
- [Extending the template](#extending-the-template)
- [License](#license)

---

## Highlights

- **Fully async** — async engine, `AsyncSession`, async route handlers and services end to end.
- **Layered architecture** — routers handle HTTP, services hold business rules, models hold persistence. Services never import FastAPI.
- **Domain exceptions** — business errors are raised as plain Python exceptions and translated to HTTP status codes by a single global handler.
- **JWT authentication** — login by email or username, typed access and refresh tokens, revocation on password change, Argon2 hashing off the event loop, and a reusable `CurrentUser` dependency.
- **Account safety** — the current password is required to change your own password or email, rate limits on the whole API with stricter ones on login, signup and account changes, and one error text for duplicates and for bad logins.
- **Roles and policies** — a `UserRole` enum, an idempotent startup seed for the first sysadmin, and a `policies/` layer for who may do what, including a guard that always keeps one sysadmin.
- **One transaction per request** — `get_session` commits or rolls back, and services only `flush`.
- **Observability** — request ids, leveled access and audit logs, security headers and opt-in CORS.
- **Versioned API** — resources under `/v1`, paginated lists with `total`, and `/health` with a bounded database check.
- **Safe defaults** — an unset `ENVIRONMENT` means production, placeholder secrets are refused there, and the OpenAPI schema is hidden.
- **Transactional email** — an async SMTP sender with autoescaped Jinja2 templates and a dark-mode-ready welcome email (not called by any endpoint yet, see [Email](#email)).
- **100% test coverage** — statements and branches, enforced across the whole `app/` package.
- **Real PostgreSQL in tests** — Testcontainers spins up a throwaway database, so tests exercise the same engine as production.
- **Ready-made tooling** — Ruff (lint + format), Pyright, typos, Alembic, Dependabot and a pull-request CI gate (migrations, lint, types, tests) that must pass before anything reaches `master`.

---

## Tech stack

| Concern | Choice |
| --- | --- |
| Language | Python 3.14 |
| Web framework | FastAPI (`fastapi[standard]`) |
| ORM | SQLAlchemy 2.0 (async, `mapped_as_dataclass`) |
| Database driver | psycopg 3 (`postgresql+psycopg://`) |
| Migrations | Alembic (async template) |
| Settings | pydantic-settings |
| Auth | PyJWT + pwdlib (Argon2) |
| Rate limiting | slowapi (on top of `limits`) |
| Email | aiosmtplib + Jinja2 |
| Dependency manager | Poetry 2.x |
| Task runner | poethepoet (Poetry plugin) |
| Lint + format | Ruff |
| Type checking | Pyright |
| Spell check | typos |
| Tests | pytest, pytest-asyncio, pytest-cov, pytest-random-order |
| Test data | Faker, factory-boy, freezegun |
| Test database | Testcontainers (PostgreSQL 19) |

`greenlet` is declared as a direct dependency on purpose — see [Known trade-offs](#known-trade-offs).

---

## Requirements

- **Python 3.14+**
- **Poetry 2.x**
- **Docker** — required to run the test suite; Testcontainers talks to the Docker daemon to start PostgreSQL. You do *not* need PostgreSQL installed locally.
- **PostgreSQL** — only for actually running the application (not for tests).

### Installing the task runner

Tasks are defined under `[tool.poe.tasks]` and exposed as native Poetry commands. Install the plugin once:

```bash
pipx install poetry
pipx inject poetry "poethepoet[poetry_plugin]"
```

> On zsh, the quotes around `"poethepoet[poetry_plugin]"` are mandatory. Without them the shell tries to expand the square brackets as a glob and fails with `zsh: no matches found`.

---

## Getting started

```bash
# 1. Install dependencies
poetry install

# 2. Create your local environment file
cp .env.example .env

# 3. Edit .env: ENVIRONMENT=development for local work, database credentials,
#    a fresh secret key, the sysadmin account and the SMTP settings
#    (see Environment variables)

# 4. Start PostgreSQL (credentials match DATABASE_URL in .env.example)
docker compose up -d --wait

# 5. Apply migrations
poetry run alembic upgrade head

# 6. Run the development server
poetry serve
```

`compose.yaml` runs `postgres:19` with a named volume (`pgdata`) mounted at `/var/lib/postgresql`, so data survives restarts. `docker compose down` keeps it; `docker compose down -v` wipes it. The port is published on `127.0.0.1` only, so the database is reachable from your machine but not from the local network (the credentials in `.env.example` are public). If port `5432` is already in use, change the middle number of `ports` (`127.0.0.1:<new>:5432`) and the port in `DATABASE_URL`.

**Upgrading the local database to a new PostgreSQL major version.** Dependabot proposes new `postgres` tags for `compose.yaml`, and a major version cannot read the data directory of the previous one. From PostgreSQL 18 the image also keeps its data in `/var/lib/postgresql/<major>/docker` and **refuses to start when `/var/lib/postgresql/data` is mounted**, which is why the volume is mounted one level up. If you have data from an older compose file that you want to keep, dump it first (`docker compose exec db pg_dump -U app_user pg_db > backup.sql`), then `docker compose down -v`, start the new version and restore (`docker compose exec -T db psql -U app_user pg_db < backup.sql`). If the data is disposable, `docker compose down -v` is enough.

The API is then available at `http://127.0.0.1:8000`, with interactive docs at `/docs` and `/redoc` **when `ENVIRONMENT=development`**. `.env.example` ships with `ENVIRONMENT=production` and placeholder secrets, which the app refuses to start with, so edit the copy before the first run.

To activate the virtual environment in your shell:

```bash
eval $(poetry env activate)
```

`poetry shell` was removed in Poetry 2.x. If you prefer it, `pipx inject poetry poetry-plugin-shell` brings it back.

---

## Environment variables

Settings are loaded by `app/settings.py` through pydantic-settings, which reads `.env` and real environment variables (environment variables win).

| Variable | Required | Example | Purpose |
| --- | --- | --- | --- |
| `ENVIRONMENT` | No (defaults to `production`) | `production` | `development` or `production`. Anything else stops the app at startup. Docs (`/docs`, `/redoc`) are exposed **only** with `development`, so a missing variable fails closed |
| `DATABASE_URL` | **Yes** | `postgresql+psycopg://user:pass@127.0.0.1:5432/app_db` | Async SQLAlchemy connection URL. Use `127.0.0.1`, not `localhost`, against the compose database: it publishes the port on IPv4 only, and `localhost` can resolve to `::1` first |
| `SECRET_KEY` | **Yes** | 64-char hex string | Signs and verifies JWTs. At least 32 characters, or the app refuses to start |
| `ALGORITHM` | **Yes** | `HS256` | JWT signing algorithm: `HS256`, `HS384` or `HS512` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | **Yes** | `30` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | No | `7` | Refresh token lifetime |
| `RATE_LIMIT_DEFAULT` | No | `100/minute` | General limit per client address, applied to every route except `/health` |
| `SIGNUP_RATE_LIMIT` | No | `5/minute` | Stricter limit for `POST /v1/users`, which runs Argon2 and is public |
| `ACCOUNT_CHANGE_RATE_LIMIT` | No | `5/minute` | Strict limit for `PUT` and `PATCH` on a user, because a stolen token could use them to guess the current password |
| `LOG_LEVEL` | No | `INFO` | Minimum level shown for the `app` loggers (`DEBUG`, `INFO`, `WARNING` or `ERROR`). It is a floor, not the level of each message: failed logins are `WARNING` and 5xx responses are `ERROR` whatever you set, as long as the floor is not above them |
| `CORS_ORIGINS` | No | `[]` | JSON list of allowed origins, e.g. `["https://app.example.com"]`. Empty means CORS is off. `*` is refused in production |
| `DB_POOL_SIZE` | No | `5` | Connections kept in the pool |
| `DB_MAX_OVERFLOW` | No | `10` | Extra connections allowed under load |
| `DB_POOL_TIMEOUT_SECONDS` | No | `10` | How long a request waits for a free connection |
| `DB_CONNECT_TIMEOUT_SECONDS` | No | `5` | How long opening a connection may take |
| `HEALTH_CHECK_TIMEOUT_SECONDS` | No | `3` | `/health` answers `503` if the database takes longer |
| `LOGIN_RATE_LIMIT` | No | `10/minute` | Login attempts allowed per client address, in [`limits`](https://limits.readthedocs.io) notation (`5/minute`, `100/hour`). A malformed value stops the app at startup |
| `RATE_LIMIT_STORAGE_URI` | No | `memory://` | Where the counters live. Use `redis://host:6379` to share them across workers |
| `SYSADMIN_USERNAME` | **Yes** | `sysadmin` | Username of the seeded sysadmin |
| `SYSADMIN_EMAIL` | **Yes** | `sysadmin@email.com` | Email of the seeded sysadmin, used to log in |
| `SYSADMIN_PASSWORD` | **Yes** | a strong password | Password of the seeded sysadmin |
| `SMTP_HOST` | **Yes** | `smtp.example.com` | SMTP server host. All `SMTP_*` values are required even though no endpoint sends email yet |
| `SMTP_PORT` | No (defaults to `587`) | `587` | SMTP server port |
| `SMTP_USER` | **Yes** | `user@example.com` | SMTP login |
| `SMTP_PASSWORD` | **Yes** | a strong password | SMTP password |
| `SMTP_FROM` | **Yes** | `no-reply@example.com` | `From` address of outgoing email |
| `SMTP_USE_TLS` | No (defaults to `true`) | `true` | Upgrade the connection with STARTTLS |

Generate a secret key from a Python shell:

```python
import secrets

print(secrets.token_hex(32))
```

Or as a one-liner in your terminal:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

`token_hex(32)` produces 32 random bytes rendered as 64 hexadecimal characters — comfortably above the 256-bit key that HS256 expects.

Two things worth knowing:

- **The URL driver matters.** It must be an async dialect (`postgresql+psycopg://`). A plain `postgresql://` URL fails at import time, because `create_async_engine` rejects sync drivers.
- **`.env` is gitignored**, `.env.example` is committed. Never commit real credentials.
- **Every variable marked required has no default.** The app fails at import with `Field required` if one is missing, so existing `.env` files need the `SYSADMIN_*` and `SMTP_*` keys copied from `.env.example`.
- **Placeholders are refused in production.** With `ENVIRONMENT=production`, a `SECRET_KEY` or `SYSADMIN_PASSWORD` that still starts with `change-me` stops the app at startup. `.env.example` ships with `ENVIRONMENT=production`, so copy it and edit it before the first run, or set `ENVIRONMENT=development` locally.

### Disabling the docs in production

`documentation_urls()` in `app/main.py` reads `settings.is_production` and turns off `/docs`, `/redoc` **and** `/openapi.json` together. Hiding the pages alone would not hide the API: the full contract can be rebuilt from the schema endpoint.

---

## Task runner

Defined in `[tool.poe.tasks]`. Because `poetry_command = ""` is set, they run as first-class Poetry commands:

| Command | What it does |
| --- | --- |
| `poetry serve` | Starts the dev server (`fastapi dev app/main.py`) with hot reload |
| `poetry lint` | Runs `ruff check` |
| `poetry format` | Runs `ruff check --fix` then `ruff format` |
| `poetry coverage` | Regenerates the HTML coverage report (`coverage html --show-contexts`) |
| `poetry typecheck` | Runs `pyright` |
| `poetry test` | Runs lint, then the type check, then the test suite, then `coverage` |

`poetry test` accepts extra arguments through `$POE_EXTRA_ARGS`, so you can narrow a run:

```bash
poetry test tests/routers/test_users.py
```

The coverage HTML report lands in `htmlcov/` (gitignored); open `htmlcov/index.html` to browse it. `--cov-context=test` is enabled, so the report shows *which test* covered each line.

`poetry coverage` exists so you can rebuild that report without re-running the suite. It reads the existing `.coverage` file, so it reflects the **last** pytest run rather than the current state of the code.

---

## Project structure

```bash
.
├── .github/
│   ├── dependabot.yml          # Weekly updates: pip (minor and patch grouped), github-actions, docker-compose
│   └── workflows/
│       ├── ci.yaml             # On pull requests: tests (migrations check, lint, types) and the docker job
│       └── coverage-badge.yaml # On master: measures coverage and publishes the badge file
├── app/
│   ├── main.py                 # App wiring: /v1 routers, middleware, CORS, error handlers
│   ├── settings.py             # Pydantic settings loaded from .env
│   ├── database.py             # Async engine, get_session dependency, DbSession alias
│   ├── security.py             # Password hashing (sync and async) and JWT creation
│   ├── dependencies.py         # get_current_user, CurrentUser alias
│   ├── exceptions.py           # Domain exceptions (HTTP-agnostic)
│   ├── rate_limit.py           # slowapi limiter, general limit dependency
│   ├── observability.py        # Request id, access log, audit log, security headers
│   ├── seed.py                 # Idempotent sysadmin seed, run on startup
│   ├── mail.py                 # Async SMTP sender (aiosmtplib + Jinja2)
│   ├── policies/
│   │   └── user.py             # Who may do what to whom (manage, list, delete, role, password check)
│   ├── enums/
│   │   ├── token.py            # TokenType
│   │   ├── user.py             # UserRole
│   │   └── __init__.py         # Re-exports
│   ├── templates/
│   │   └── emails/
│   │       └── welcome.html    # Welcome email (table layout, inline CSS)
│   ├── models/
│   │   ├── base.py             # table_registry (SQLAlchemy registry)
│   │   ├── user.py             # User model
│   │   └── __init__.py         # Re-exports so metadata sees every table
│   ├── schemas/
│   │   ├── user.py             # UserSchema, UserReplace, UserUpdate, UserRoleUpdate, UserPublic, UserList
│   │   ├── token.py            # TokenPair, Token
│   │   ├── message.py          # Message
│   │   └── filters.py          # FilterPage (pagination)
│   ├── routers/
│   │   ├── users.py            # /v1/users endpoints
│   │   ├── auth.py             # /v1/auth endpoints
│   │   └── health.py           # /health
│   └── services/
│       ├── user.py             # User business rules
│       └── auth.py             # Authentication business rules
├── migrations/                 # Alembic (async env.py)
│   └── versions/
├── tests/
│   ├── conftest.py             # Fixtures and UserFactory
│   ├── test_main.py            # Error mapping, docs urls, /v1 layout
│   ├── test_database.py        # get_session and the unit of work
│   ├── test_migrations.py      # upgrade, check and downgrade on a real database
│   ├── test_observability.py   # Request id, logs, audit, headers, CORS
│   ├── test_rate_limit.py      # General, login, signup limits
│   ├── test_settings.py        # Startup validation
│   ├── test_security.py        # JWT behaviour
│   ├── test_seed.py            # Sysadmin seed
│   ├── test_mail.py            # Email rendering and sending
│   ├── routers/                # HTTP-level tests
│   └── services/               # Unit tests for business rules
├── compose.yaml                # Local PostgreSQL for development
├── Dockerfile                  # Multi-stage, non-root image of the application
├── .dockerignore
├── .editorconfig
├── .env.example
├── .pre-commit-config.yaml     # Hooks: whitespace, secrets, ruff, typos; pyright on push
├── SECURITY.md                 # How to report a vulnerability privately
├── alembic.ini
└── pyproject.toml
```

### Why `models/__init__.py` re-exports

`table_registry.metadata` only knows about tables whose modules have been **imported**. If nobody imports `app/models/post.py`, then `create_all` (in tests) and Alembic's autogenerate silently ignore that table — no error, it just disappears.

`app/models/__init__.py` re-exports every model so a single `from app.models import table_registry` guarantees a complete metadata. **Add one line per new model.** `__all__` is what stops Ruff's `F401` from deleting the "unused" imports.

---

## Architecture

The dependency direction is strictly one-way. Nothing below ever imports from the layer above it:

```mermaid
%% Generated by https://gitdiagram.com/buguno/fastapi-template
flowchart TD

subgraph group_application_entry_and_operations["Application entry and operations"]
  node_main["FastAPI application<br/>[main.py]"]
  node_health["Health endpoint<br/>[health.py]"]
  node_limit["Rate limiting<br/>[rate_limit.py]"]
  node_observe["Observability<br/>[observability.py]"]
  node_settings["Configuration<br/>[settings.py]"]
end

subgraph group_authentication_and_users["Authentication and users"]
  node_authroute["Authentication routes"]
  node_userroute["User routes<br/>[users.py]"]
  node_authservice["Authentication service"]
  node_userservice["User service"]
  node_policy["User policy"]
  node_user["User model"]
  node_authschema["Token schema"]
  node_filters["User filters<br/>[filters.py]"]
end

subgraph group_persistence_and_integrations["Persistence and integrations"]
  node_database[("Database access<br/>[database.py]")]
  node_dependencies["Request dependencies<br/>[dependencies.py]"]
  node_security["Security utilities<br/>[security.py]"]
  node_mail["Email support<br/>[mail.py]"]
  node_seed["Administrative seeding<br/>[seed.py]"]
end

node_client(("API client"))
node_postgres[("PostgreSQL")]
node_smtp{{"Email service"}}

node_client -->|"sends requests"| node_main
node_main -->|"mounts routes"| node_authroute
node_main -->|"mounts routes"| node_userroute
node_main -->|"mounts routes"| node_health
node_main -->|"initializes database"| node_database
node_main -->|"configures logging"| node_observe
node_main -->|"configures retry handling"| node_limit
node_health -->|"checks database"| node_database
node_authroute -->|"authenticates"| node_authservice
node_authroute -->|"uses session"| node_database
node_authroute -->|"uses dependencies"| node_dependencies
node_authroute -->|"applies rate limits"| node_limit
node_authroute -->|"uses token schema"| node_authschema
node_userroute -->|"changes role"| node_userservice
node_userroute -->|"uses session"| node_database
node_userroute -->|"uses dependencies"| node_dependencies
node_userroute -->|"applies rate limits"| node_limit
node_userroute -->|"uses filters"| node_filters
node_authservice -->|"reads user"| node_user
node_authservice -->|"creates token"| node_security
node_authservice -->|"returns token pair"| node_authschema
node_userservice -->|"checks permissions"| node_policy
node_userservice -->|"revokes sessions"| node_authservice
node_userservice -->|"updates user"| node_user
node_dependencies -->|"uses session"| node_database
node_dependencies -->|"verifies token"| node_security
node_database -->|"reads configuration"| node_settings
node_postgres -.->|"stores API data"| node_database

click node_main "https://github.com/buguno/fastapi-template/blob/master/app/main.py"
click node_health "https://github.com/buguno/fastapi-template/blob/master/app/routers/health.py"
click node_limit "https://github.com/buguno/fastapi-template/blob/master/app/rate_limit.py"
click node_observe "https://github.com/buguno/fastapi-template/blob/master/app/observability.py"
click node_settings "https://github.com/buguno/fastapi-template/blob/master/app/settings.py"
click node_userroute "https://github.com/buguno/fastapi-template/blob/master/app/routers/users.py"
click node_filters "https://github.com/buguno/fastapi-template/blob/master/app/schemas/filters.py"
click node_database "https://github.com/buguno/fastapi-template/blob/master/app/database.py"
click node_dependencies "https://github.com/buguno/fastapi-template/blob/master/app/dependencies.py"
click node_security "https://github.com/buguno/fastapi-template/blob/master/app/security.py"
click node_mail "https://github.com/buguno/fastapi-template/blob/master/app/mail.py"
click node_seed "https://github.com/buguno/fastapi-template/blob/master/app/seed.py"

classDef toneNeutral fill:#f8fafc,stroke:#334155,stroke-width:1.5px,color:#0f172a
classDef toneBlue fill:#dbeafe,stroke:#2563eb,stroke-width:1.5px,color:#172554
classDef toneAmber fill:#fef3c7,stroke:#d97706,stroke-width:1.5px,color:#78350f
classDef toneMint fill:#dcfce7,stroke:#16a34a,stroke-width:1.5px,color:#14532d
classDef toneRose fill:#ffe4e6,stroke:#e11d48,stroke-width:1.5px,color:#881337
classDef toneIndigo fill:#e0e7ff,stroke:#4f46e5,stroke-width:1.5px,color:#312e81
classDef toneTeal fill:#ccfbf1,stroke:#0f766e,stroke-width:1.5px,color:#134e4a
class node_main,node_health,node_limit,node_observe,node_settings,node_client toneBlue
class node_authroute,node_userroute,node_authservice,node_userservice,node_policy,node_user,node_authschema,node_filters,node_postgres toneAmber
class node_database,node_dependencies,node_security,node_mail,node_seed toneMint
class node_smtp toneIndigo
```

[![Architecture diagram](https://gitdiagram.com/diagram-badge.svg)](https://gitdiagram.com/buguno/fastapi-template?utm_source=readme&utm_medium=badge)

> Diagram generated by [gitdiagram.com](https://gitdiagram.com/buguno/fastapi-template). It is a snapshot: regenerate it when the structure changes.

Arrows read as "uses"; the one dotted arrow is the external system. The key property is that `services/` has no arrow pointing at the routes or at anything in the HTTP layer: it never imports FastAPI, which is what makes it testable without a `TestClient`.

### Routers — the HTTP boundary

Routers declare paths, status codes and response models, then delegate. They stay short by design.

```python
@router.get('/{user_id}', response_model=UserPublic)
async def read_user(
    user_id: int, session: DbSession, current_user: CurrentUser
):
    return await user_service.get_user(session, user_id, current_user)
```

### Services — the business rules

Services receive an `AsyncSession` plus plain data, return models, and raise domain exceptions. They ask `policies/` whether the action is allowed and call `audit()` for security-relevant events. They only `flush`; the commit belongs to the request (see [Unit of work](#unit-of-work)). **They never import FastAPI**, which makes them testable without HTTP.

### Domain exceptions and the global handler

`app/exceptions.py` defines `DomainError` and its subclasses. Each subclass owns its default `message`, so a `raise` carries no text:

```python
class UserNotFound(DomainError):
    message = 'User not found'


raise UserNotFound()  # str(exc) == 'User not found'
```

This keeps every user-facing error text in one file. Pass an argument (`UserNotFound('custom')`) only when one site really needs a different text.

`InvalidCredentials` is the base of every authentication failure and is mapped to `401`. Its two subclasses carry the two texts: `IncorrectLogin` (`Incorrect email or password`) and `InvalidToken` (`Could not validate credentials`).

`app/main.py` maps each class to a status code in a single place. The handler walks the exception's MRO, so a subclass inherits the status of its closest mapped parent:

```python
STATUS_BY_ERROR = {
    UserAlreadyExists: HTTPStatus.CONFLICT,
    CannotDeleteLastSysadmin: HTTPStatus.CONFLICT,
    CannotDemoteLastSysadmin: HTTPStatus.CONFLICT,
    UserNotFound: HTTPStatus.NOT_FOUND,
    NotEnoughPermissions: HTTPStatus.FORBIDDEN,
    IncorrectPassword: HTTPStatus.FORBIDDEN,
    InvalidCredentials: HTTPStatus.UNAUTHORIZED,
    TooManyRequests: HTTPStatus.TOO_MANY_REQUESTS,
}


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError):
    status = status_for(exc)
    return JSONResponse(status_code=status, content={'detail': str(exc)})
```

The real handler also adds `WWW-Authenticate: Bearer` to a `401` and `Retry-After` to a `429`.

This is what keeps routers free of `try/except`. Unmapped `DomainError` subclasses fall back to `400`.

The response shape (`{'detail': ...}`) intentionally matches FastAPI's own `HTTPException`, so clients see one consistent error format.

HTTP-level tests assert the literal text (`{'detail': 'Incorrect email or password'}`), not `Exception.message`, because the text is part of the public contract and a change must be noticed. Service tests only assert the exception type.

### Annotated dependency aliases

Ruff's `FAST002` rule requires `Annotated` dependencies. Each alias lives next to the function it wraps. The ones that need the user model sit in `app/dependencies.py`, which imports `app/database.py` and `app/security.py` but is imported by neither, so there is no cycle:

```python
# app/database.py
DbSession = Annotated[AsyncSession, Depends(get_session, scope='function')]

# app/dependencies.py
CurrentUser = Annotated[User, Depends(get_current_user)]
```

Usage: `async def update_user(session: DbSession, current_user: CurrentUser)`.

One consequence: `Annotated` parameters have no default value, so they must come **before** any parameter that does. In `read_users(session, current_user, filters)`, a `limit: int = 100` parameter would have to go last.

---

## API reference

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | — | Liveness plus database ping (bounded by `HEALTH_CHECK_TIMEOUT_SECONDS`); `503` if the database is unreachable. Not versioned and not rate limited |
| `POST` | `/v1/users` | — | Create a user |
| `GET` | `/v1/users` | Bearer (SYSADMIN) | List users (paginated, ordered by id) with `total`, `offset` and `limit`. Regular users get `403`, because the list exposes every email |
| `GET` | `/v1/users/me` | Bearer | The logged-in user: `id`, `username`, `email` and `role`. Use it instead of decoding the JWT |
| `GET` | `/v1/users/{user_id}` | Bearer | Read your own user (SYSADMIN: any user) |
| `PUT` | `/v1/users/{user_id}` | Bearer | Replace your own user (SYSADMIN: any user). Changing the password or email of your own account needs `current_password` |
| `PATCH` | `/v1/users/{user_id}` | Bearer | Partial update; all fields optional (SYSADMIN: any user). Same `current_password` rule |
| `PUT` | `/v1/users/{user_id}/role` | Bearer (SYSADMIN) | Change a user's role. The last sysadmin cannot be demoted (`409`) |
| `DELETE` | `/v1/users/{user_id}` | Bearer | Delete your own user (send the password in the `X-Current-Password` header; the request has no body), or any regular user as SYSADMIN (no header). A sysadmin can delete only itself, never another sysadmin (demote first), and never the last one (`409`) |
| `POST` | `/v1/auth/token` | — | Log in, returns an access token and a refresh token |
| `POST` | `/v1/auth/refresh` | Bearer (refresh token) | Exchange a refresh token for a new access and refresh token |
| `POST` | `/v1/auth/logout` | Bearer (access token) | End every session of the user, on every device: it bumps `token_version`, so all access and refresh tokens issued before stop working |

### Authentication flow

1. `POST /v1/auth/token` with form fields `username` (the user's **email or username**, case-insensitive) and `password`, following the OAuth2 password flow. A value containing `@` is looked up as an email, anything else as a username, so a username can never shadow someone else's email. Emails are lowercased on input (schemas, login and seed) and by migration `d4a9b7c15e68` for existing rows. Usernames get the same treatment (migration `f6c1d9e37a80`, constraint `ck_users_username_lowercase`). Input rules: username 3–50 characters (trimmed, lowercased), password 8–128 characters. The database enforces the email rule with the `ck_users_email_lowercase` check constraint (`email = lower(email)`), so even raw SQL cannot insert a mixed-case email.
2. The response is `{"access_token": "...", "refresh_token": "...", "token_type": "bearer"}`.
3. Send `Authorization: Bearer <token>` on protected routes.
4. When the access token expires, call `POST /v1/auth/refresh` sending the **refresh token** as the Bearer token. It returns a new pair.

```bash
# Log in
curl -X POST http://127.0.0.1:8000/v1/auth/token \
  -d "username=user@example.com&password=secret"

# Use the access token
curl http://127.0.0.1:8000/v1/users/1 \
  -H "Authorization: Bearer $ACCESS_TOKEN"

# Change your own password (needs the current one)
curl -X PATCH http://127.0.0.1:8000/v1/users/1 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"password": "a-new-password", "current_password": "secret"}'

# Delete your own account: the password goes in a header, not in a body
curl -X DELETE http://127.0.0.1:8000/v1/users/1 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "X-Current-Password: secret"
```

**The `sub` claim holds the user id** (as a string) — `get_current_user` in `app/dependencies.py` looks the user up by id, so changing an email does not invalidate tokens and no email is leaked in the JWT.

### Tokens and sessions

Login returns two tokens, told apart by the `type` claim:

| Token | `type` | Lifetime | Accepted by |
| --- | --- | --- | --- |
| Access | `access` | `ACCESS_TOKEN_EXPIRE_MINUTES` | every protected route |
| Refresh | `refresh` | `REFRESH_TOKEN_EXPIRE_DAYS` | `POST /v1/auth/refresh` only |

Claims are fixed in `create_token` (`app/security.py`): `sub` (user id), `type`, `ver`, `iat`, `exp`. Callers cannot add or override claims. Sending a refresh token to a normal route, or an access token to `/auth/refresh`, returns `401`.

`ver` is the user's `token_version`. It is incremented whenever the password changes (by the user or by a sysadmin), so every token issued before that stops working, including refresh tokens. The user must log in again after changing the password.

`/auth/refresh` returns a **new pair**, so a client that keeps refreshing stays logged in. There is no cap on total session length and no server-side list of used refresh tokens, so a stolen refresh token works until it expires or the password changes. Add a claim with the original login time if you need an absolute limit, or a `jti` store if you need single-use refresh tokens.

### Rate limiting

Limits are per client address, in [`limits`](https://limits.readthedocs.io) notation, and come in two layers: a general one, and stricter ones on the routes that are expensive or sensitive.

| Scope | Variable | Default | Mechanism |
| --- | --- | --- | --- |
| Every route except `/health` | `RATE_LIMIT_DEFAULT` | `100/minute` | `enforce_general_limit` dependency on the `users` and `auth` routers |
| `POST /v1/auth/token` | `LOGIN_RATE_LIMIT` | `10/minute` | `@limiter.limit` (slowapi) |
| `POST /v1/users` | `SIGNUP_RATE_LIMIT` | `5/minute` | `@limiter.limit` (slowapi), because signup hashes a password with Argon2 |
| `PUT`, `PATCH`, `DELETE /v1/users/{id}` | `ACCOUNT_CHANGE_RATE_LIMIT` | `5/minute` | `@limiter.limit` (slowapi), against guessing the current password |

Every attempt counts, successful or not. Past a limit the API answers `429` with `{"detail": "Too many requests, try again later"}` and a `Retry-After` header. A request to login or signup counts against both its own limit and the general one. All four values are validated at startup, so a typo fails fast instead of with a `500`.

`/health` is not limited: its router is simply not given the general dependency, so probes never get a `429`.

**Why the general limit is a dependency and not slowapi's `default_limits`.** `default_limits` is enforced by `SlowAPIMiddleware`, which finds the route through `route.endpoint`. On current FastAPI versions, routers added with `include_router` are wrapped in a structure the middleware cannot see, so it finds no handler and silently limits nothing. The tests would catch a regression (`tests/test_rate_limit.py`). The endpoints decorated with `@limiter.limit` keep `request` in their signature even when the body does not use it: slowapi reads it to find the client. The limiter runs without `headers_enabled`, so successful responses carry no `X-RateLimit-*` headers; that option would force a `response` parameter on every decorated endpoint. The `429` still carries `Retry-After`.

- **Counters are per process by default** (`memory://`). With several workers each one counts on its own, and a restart clears everything. Set `RATE_LIMIT_STORAGE_URI=redis://...` for a shared count. Redis adds a network call to every request.
- **Behind a reverse proxy**, `request.client.host` is the proxy address, so every user shares one counter. Run Uvicorn with `--proxy-headers` and a trusted forwarded-for list, or limit in the proxy.
- The limit is per address, not per account, so one address spraying many emails is stopped too. Clients behind one NAT share a counter.

### Pagination

`GET /v1/users` accepts `offset` and `limit` as query parameters, validated by `FilterPage`, and answers with the page plus `total` (how many users exist, not how many are in the page), `offset` and `limit`, so a client can draw pagination controls:

```python
class FilterPage(BaseModel):
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=100)
```

Passing the model through `Annotated[FilterPage, Query()]` flattens it into ordinary query parameters — the OpenAPI schema shows `offset` and `limit` as plain integers with their bounds, not a nested object. Invalid values return `422`.

The `le=100` ceiling is deliberate: without it, `?limit=999999` would drag the whole table.

### Trailing slashes

Collection routes have no final slash (`/v1/users`, as the OpenAPI schema shows). A request to `/v1/users/` gets Starlette's default `307` to the canonical path: a `GET` follows it, and a `POST` keeps its method and body, but a client that does not follow redirects fails. Set `redirect_slashes=False` on `FastAPI(...)` to answer `404` instead.

### API versioning

Every resource lives under `/v1` (`API_PREFIX` in `app/main.py`). `/health` stays at the root so probes keep working when the version changes. `OAuth2PasswordBearer(tokenUrl='v1/auth/token')` in `app/security.py` must match the real login path; `tests/test_main.py` compares it with the OpenAPI schema, so the Swagger *Authorize* button cannot silently break.

### Unit of work

`get_session` (`app/database.py`) owns the transaction of each request: it commits when the request succeeds and rolls back when anything raises, `DomainError` included. Services only `flush`, so several of them can run inside one request and either all persist or none does. The one exception is `seed_sysadmin`, which runs outside any request and commits its own session.

`DbSession` declares the dependency with `scope='function'`. With the default scope, the commit would run **after** the response was sent, and a failed commit could still have answered `201` to the client. `tests/test_database.py` forces a commit failure and asserts the client sees `500`; it fails if the scope is removed.

Inside a service, catch `IntegrityError` around `flush`, call `rollback` and raise the domain error, as `create_user` does.

### Security headers and CORS

`SecurityHeadersMiddleware` (`app/observability.py`) adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and `Cache-Control: no-store` to every response (without overriding one the route set). In production it also adds `Strict-Transport-Security` and a `Content-Security-Policy` of `default-src 'none'; frame-ancestors 'none'`. The policy is production-only because it would break the Swagger page, which only exists outside production.

CORS is **off** until `CORS_ORIGINS` lists at least one origin. Credentials are never enabled: the API authenticates with a `Bearer` header, not cookies. A `*` origin is accepted in development and refused in production.

### Observability

`RequestContextMiddleware` is a pure ASGI middleware, not `BaseHTTPMiddleware`, so it does not break context variables or streaming. For each request it:

- takes the id from `X-Request-ID` when it matches `[A-Za-z0-9._-]{8,64}`, otherwise generates one. A client-supplied id lands in every log line, so anything that could forge or break a line is discarded;
- returns the id in the `X-Request-ID` response header, error responses included. An unhandled exception is logged with its traceback while the id is still set, and answered as `500 {"detail": "Internal server error"}` with the id and the security headers;
- logs one access line to `app.access`: method, path, status and duration. The query string and headers are **not** logged because they can carry tokens. The method and path are escaped (`unicode_escape`) before they are logged, because the server decodes `%0A` in a path and a client could otherwise forge a log line.

Every line carries `request_id=...`. `audit(event, **fields)` writes security-relevant events to `app.audit`: `login.succeeded`, `login.failed` (without the identifier), `password.confirmation_failed`, `token.refreshed`, `user.created`, `password.changed`, `email.changed`, `role.changed` and `user.deleted`, with user ids only. Never pass passwords, tokens or emails to `audit`.

**Levels follow the outcome**, so a filter on `WARNING` or `ERROR` finds problems. `audit(event, level=...)` defaults to `INFO`; `login.failed` and `password.confirmation_failed` use `WARNING`. Access lines use `INFO` for 2xx and 3xx, `WARNING` for 4xx and `ERROR` for 5xx. `LOG_LEVEL` only sets the floor below which nothing is shown. Audit events are emitted before the request commits, so a commit that fails afterwards leaves a line for an action that did not persist.

### Authorization rules

The rules live in `app/policies/user.py`, away from both the routers and the services' queries:

- **Own record or sysadmin.** `GET`, `PUT`, `PATCH` and `DELETE` on `/v1/users/{user_id}` work on your own record; a sysadmin works on anyone's. Anything else is `NotEnoughPermissions` → `403`. The service runs this check **before** looking the user up, so a `403` never reveals whether a user exists.
- **Listing and role changes are for sysadmins.** `GET /v1/users` returns every email, so regular users get `403`.
- **The current password is required** to change your own password or email (in the JSON body of `PUT` and `PATCH`), and to delete your own account (in the `X-Current-Password` header, because a `DELETE` has no body: clients and proxies may drop one). The header is never logged, and CORS allows it only for the origins you list (`ensure_password_confirmed`). A stolen access token alone is therefore not enough to take over an account. A wrong or missing value is `IncorrectPassword` → `403`, deliberately not `401`: the session is still valid, and a `401` would make clients log the user out. A sysadmin acting on someone else does not know that password, so the check applies only when the actor is the target. A sysadmin changing its own password does need it. `PUT` always carries a password, so it always needs `current_password`.
- **Sysadmin lifecycle.** A sysadmin can delete only itself, never another sysadmin: demote first with `PUT /v1/users/{id}/role`. The last sysadmin can be neither deleted nor demoted. Both checks lock the sysadmin rows with `SELECT ... FOR UPDATE`, so two concurrent requests cannot each see the other sysadmin alive and leave none. `tests/services/test_user.py` proves it with two real sessions.

### Error responses

| Status | When |
| --- | --- |
| `401` | Missing, malformed, expired token, or bad credentials |
| `403` | Acting on another user's record, a sysadmin-only action, or a missing/incorrect `current_password` |
| `404` | User not found |
| `409` | Username or email already taken, or the last sysadmin would be deleted or demoted |
| `422` | Request body or query parameters failed validation |
| `429` | A rate limit was hit; see `Retry-After` |
| `500` | Unhandled error: `{"detail": "Internal server error"}`, with `X-Request-ID` to find the traceback in the logs |

Authentication failures all return the same message (`Incorrect email or password` on login, `Could not validate credentials` on token checks) regardless of cause. This is intentional — distinguishing "unknown email" from "wrong password" enables user enumeration. Tests assert this, so any attempt to make the messages more specific will fail the suite.

The same rule applies to duplicates: signup and update both answer `409` with `Username or email already exists`, without saying which field collided. This hides which usernames and emails are registered; it does not stop enumeration completely, since a signup that works still tells the caller the pair was free. Closing that needs an email-confirmation flow.

---

## Database and migrations

### The model

`User` uses SQLAlchemy 2.0's `mapped_as_dataclass`, which makes instances real dataclasses — that is what lets tests call `asdict(user)`.

```python
@mapped_as_dataclass(table_registry)
class User:
    __tablename__ = 'users'

    __table_args__ = (
        CheckConstraint(
            'username = lower(username)', name='ck_users_username_lowercase'
        ),
        CheckConstraint(
            'email = lower(email)', name='ck_users_email_lowercase'
        ),
    )

    id: Mapped[int] = mapped_column(init=False, primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, native_enum=False, length=20),
        default=UserRole.USER,
        server_default=UserRole.USER.name,
    )
    token_version: Mapped[int] = mapped_column(default=0, server_default='0')
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), init=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        init=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
```

- **`role`** is stored as a `VARCHAR` (`native_enum=False`), not a PostgreSQL enum type, so adding a role later is a plain migration instead of an `ALTER TYPE`.
- **`updated_at`** is refreshed on update through `onupdate=func.now()` — see the note in [Testing](#testing) about the time mock.
- **Timestamps are `timestamptz`.** Migration `b8e3f5a7c214` converted the old `timestamp` columns. Those values were written in the database session's time zone, so the migration reads them with the server's `TimeZone` setting. If your sessions used another zone, run `SET TIME ZONE '<zone>'` before upgrading.
- **`token_version`** is bumped on every password change and copied into each token as `ver`; a token whose `ver` no longer matches is rejected.
- **The two `CHECK` constraints** make the database refuse a mixed-case username or email, even from raw SQL.

Enums live in `app/enums/`, one module per domain, and are re-exported from `app/enums/__init__.py`. They sit outside `app/models/` so schemas and services can import them without loading the ORM.

### Alembic

`migrations/env.py` is the **async** template and pulls the URL from settings rather than `alembic.ini`:

```python
config.set_main_option('sqlalchemy.url', settings.DATABASE_URL)
target_metadata = table_registry.metadata
```

That is why `alembic.ini` still contains the placeholder `driver://user:pass@localhost/dbname` — it is never used.

```bash
# Create a migration from model changes
poetry run alembic revision --autogenerate -m "add posts table"

# Apply
poetry run alembic upgrade head

# Roll back one revision
poetry run alembic downgrade -1

# History
poetry run alembic history
```

**Always review autogenerated migrations.** Alembic does not detect every change — renames appear as drop + create, and server defaults or constraint changes are often missed. CI runs `alembic upgrade head` and `alembic check`, and `tests/test_migrations.py` also rolls everything back to `base` and up again, so a model change without a migration, or a migration that cannot be reversed, fails the build. Migrations that rewrite data (`d4a9b7c15e68`, `f6c1d9e37a80`) abort when two rows would collide, so back up before running them on real data.

`migrations/` is excluded from Ruff (`extend-exclude`), because Alembic generates files in its own style (double quotes, long lines). Fighting that on every `revision` is not worth it.

---

## Sysadmin seed

`seed_sysadmin` in `app/seed.py` runs from the FastAPI lifespan on every startup. If no user with `UserRole.SYSADMIN` exists, it creates one from `SYSADMIN_USERNAME`, `SYSADMIN_EMAIL` and `SYSADMIN_PASSWORD`. If one exists, it does nothing, so restarts are safe and changing the variables later does not overwrite the account.

The template seeds a sysadmin only. It does not seed an ordinary demo user, because a known password that ships by accident is worse than having to create a user on purpose.

Things to know before relying on it:

- **Workers do not race.** The seed takes a transaction-level advisory lock (`pg_advisory_xact_lock`), so when several workers start together the others wait for the first one to commit and then see its sysadmin. `tests/test_seed.py` runs four seeds at once.
- **Placeholders do not reach production.** With `ENVIRONMENT=production`, the app refuses to start while `SYSADMIN_PASSWORD` or `SECRET_KEY` still starts with `change-me`. The seed itself still runs in every environment.
- **Tests skip it.** The `client` fixture replaces `seed_sysadmin` with a no-op so the lifespan never touches the real `DATABASE_URL`. `tests/test_seed.py` calls the function directly against the test database.

---

## Email

`send_email` in `app/mail.py` renders a Jinja2 template from `app/templates/emails/` and sends it through `aiosmtplib`, using the `SMTP_*` settings. **No endpoint calls it yet**, and public signup deliberately does not: `welcome.html` prints a plain-text temporary password, so wiring it to signup would email the password the user just chose. Use it for a flow where an administrator creates the account, and send it from a `BackgroundTasks` task so the request does not wait for SMTP.

```python
from app.mail import send_email

await send_email(
    to='ana@example.com',
    subject='Welcome',
    template_name='welcome.html',
    context={
        'full_name': 'Ana Souza',
        'username': 'ana',
        'password': 'Tr0ca-me!',
    },
)
```

- **Autoescaping is on** for `.html`, so values such as `full_name` cannot inject markup.
- **The message is HTML only.** Adding a `text/plain` alternative would lower the chance of landing in spam.
- **`welcome.html` is built for email clients**: table layout, inline CSS, no JavaScript, no external fonts or images, and a `prefers-color-scheme: dark` variant. Outlook desktop ignores `border-radius` and `max-width`, so it shows square corners and a fixed 560 px width.
- **It contains a plain-text temporary password.** For a public product, a "set your password" link with a single-use token is safer.

The template has Jinja placeholders, so opening the file in a browser shows them literally. Render it first to preview:

```bash
poetry run python -c "
from app.mail import _env
html = _env.get_template('welcome.html').render(
    full_name='Ana Souza', username='ana', password='Tr0ca-me!')
open('/tmp/welcome_preview.html', 'w').write(html)
" && open /tmp/welcome_preview.html
```

---

## Docker image

The `Dockerfile` builds the application, not the database (`compose.yaml` only starts PostgreSQL).

```bash
docker build -t fastapi-template .
docker run --rm -p 8000:8000 --env-file .env fastapi-template
```

- **Two stages.** The first installs the locked dependencies with Poetry (`--only main`, no dev tools) into a `.venv`; the second copies that venv, `app/`, `migrations/` and `alembic.ini` onto a clean `python:3.14-slim`. Poetry and the build cache never reach the final image. The venv is built at the same path it runs from (`/app/.venv`), because its scripts hardcode it.
- **Non-root.** The process runs as the system user `monty` (uid `10001`).
- **Health check.** The image checks `/health` every 30 seconds, so `docker ps` shows `healthy` or `unhealthy`.
- **`.dockerignore`** keeps `.env`, `.git`, tests and local caches out of the build context. The `.env` file is passed at run time, never baked into the image.
- **Configuration is run-time only.** `WEB_CONCURRENCY` sets the number of Uvicorn workers (default 1) and `FORWARDED_ALLOW_IPS` sets which proxies are trusted for `X-Forwarded-For`. The default trusts only `127.0.0.1`, so behind a load balancer set it to the balancer's address; with the rate limit this decides whether every client shares one counter. With more than one worker also set `RATE_LIMIT_STORAGE_URI` to Redis.
- **Migrations are a separate step**, not part of the container start, so several replicas do not race each other: `docker run --rm --env-file .env fastapi-template alembic upgrade head`.
- **`DATABASE_URL` inside a container** cannot use `localhost`, which is the container itself. Put both on one Docker network and use the database's service name as the host.

I built the image and ran it against the compose database (migrations, `/health`, login, two workers, the health check turning `healthy`), but only on one machine and one architecture. CI builds the image and boots it on every pull request (the `docker` job, see [Continuous integration](#continuous-integration)); it does not publish it.

---

## Production checklist

- **`ENVIRONMENT=production`**, with a real `SECRET_KEY` (at least 32 random characters) and a real `SYSADMIN_PASSWORD`. The app refuses the `change-me` placeholders.
- **Run migrations before starting the app**: `alembic upgrade head`. Back up first if you are upgrading from a version that predates the lowercase and timezone migrations.
- **`CORS_ORIGINS`**: list only the browser origins that need the API, or leave it empty.
- **Rate limits behind a proxy**: start Uvicorn with `--proxy-headers` and a trusted forwarded-for list (or limit at the proxy), otherwise every client shares the proxy's address. With more than one worker, set `RATE_LIMIT_STORAGE_URI` to Redis.
- **Database pool**: size `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` so that workers times connections stays under PostgreSQL's `max_connections`.
- **Health checks**: point the load balancer at `/health` (`503` means the database is down). It is not versioned and not rate limited.
- **Logs**: ship the `app.access` and `app.audit` loggers to your log system, alert on `WARNING` and above, and use `X-Request-ID` to join a client report to its lines. `LOG_LEVEL=INFO` keeps both.
- **HTTPS** is terminated in front of the app; the app sends HSTS in production but does not redirect.

---

## Testing

```bash
poetry test                              # lint + type check + full suite + HTML coverage
poetry run pytest                        # suite only
poetry run pytest tests/routers -v       # a subset
poetry run pytest --cov-report=term-missing   # show uncovered lines
```

**Docker must be running.** Almost every test depends on the `session` fixture, which needs a container. Without the daemon you get `docker.errors.DockerException` at setup, not a helpful message. The first run also pulls the `postgres:19` image.

### How the database fixtures work

```python
@pytest.fixture(scope='session')
def engine():
    with PostgresContainer('postgres:19', driver='psycopg') as postgres:
        yield create_async_engine(postgres.get_connection_url())


@pytest_asyncio.fixture
async def session(engine):
    async with engine.begin() as conn:
        await conn.run_sync(table_registry.metadata.create_all)
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(table_registry.metadata.drop_all)
```

The container is **session-scoped** (one for the whole suite) while the schema is recreated per test. A function-scoped container would start and stop one Docker container per test.

The container fixture is deliberately **synchronous**: an async fixture with `scope='session'` would clash with `asyncio_default_fixture_loop_scope = 'function'` and raise `ScopeMismatch`.

### Available fixtures

| Fixture | Scope | Provides |
| --- | --- | --- |
| `engine` | session | Async engine bound to the Testcontainers database |
| `session` | function | `AsyncSession` with a freshly created schema |
| `client` | function | `TestClient` with `get_session` overridden to use the test session, and the startup seed disabled. The override never commits, so use the `real_session_client` in `tests/test_database.py` when a test must exercise the real unit of work |
| `user` | function | A persisted user; `user.clean_password` holds the plaintext password |
| `other_user` | function | A second persisted user, for permission tests |
| `sysadmin` | function | A persisted user with the `SYSADMIN` role; `clean_password` is set |
| `other_sysadmin` | function | A second sysadmin, for the last-sysadmin and concurrency tests |
| `sysadmin_token` | function | A valid bearer token for `sysadmin` |
| `reset_rate_limiter` | function, autouse | Clears the rate-limit counters, so one test cannot exhaust another's budget |
| `users` | function | Four persisted users, for pagination tests |
| `token` | function | A valid bearer token for `user` |
| `mock_db_time` | function | Context manager that freezes `created_at`/`updated_at` |
| `faker` | function | Faker instance (from the pytest plugin) |
| `faker_session_locale` | session | Sets the Faker locale to `pt_BR` |

### `user.clean_password`

The stored password is hashed, but login tests need the plaintext. The fixture attaches it as a runtime attribute:

```python
user.clean_password = password
```

This is genuine monkey patching — the attribute does not exist on the model. SQLAlchemy is unaware of it, so it is never persisted and does not survive a `session.refresh()`. It would also break if `User` used `slots=True`.

### `UserFactory`

`tests/conftest.py` defines a factory-boy factory used to build (not persist) users:

```python
UserFactory = make_factory(
    User,
    username=Sequence(lambda n: f'test{n}'),
    email=LazyAttribute(lambda obj: f'{obj.username}@test.com'),
    password=LazyAttribute(lambda obj: f'{obj.username}!secret'),
)
```

Three deliberate choices:

- It builds a plain `Factory`, not a `SQLAlchemyModelFactory`, because **factory-boy does not support `AsyncSession`**. Persistence is the fixture's job.
- It uses `make_factory` instead of a `class UserFactory(Factory)` with an inner `Meta`. Pylance reports that `Meta` overrides `Factory.Meta`, and subclassing `Factory.Meta` is not an option because the attribute does not exist at runtime. The trade-off is that `make_factory` is typed as returning `NoReturn`, so `build_batch` triggers a type error. The `users` fixture uses a list comprehension of `UserFactory.build()` instead.
- The names are imported from `factory.declarations` and `factory.helpers`, because the top-level `factory` package does not export them in a way Pylance accepts.
- `Sequence` is used instead of `factory.Faker` for the unique columns. Sequences guarantee uniqueness by construction; random Faker values can collide and cause flaky `UNIQUE` violations.

Note that `factory.Faker` keeps its **own** Faker instance, separate from the pytest fixture — the `pt_BR` locale does not reach it. Use `factory.Faker.override_default_locale('pt_BR')` if you switch to it.

### Faker determinism

The Faker pytest plugin seeds every test with `DEFAULT_SEED = 0` and calls `fake.unique.clear()` before each one. Data is therefore **reproducible across runs**, and two tests calling `faker.user_name()` in the same order receive the same value. Use `faker.unique` when persisting several records in one test.

### `mock_db_time`

`created_at` and `updated_at` are timezone-aware (`timestamptz`) and use `server_default=func.now()`, so the database decides their value and date assertions would be impossible. `mock_db_time` registers a temporary SQLAlchemy `before_insert` hook:

```python
with mock_db_time(model=User) as time:  # an aware UTC datetime
    session.add(User(...))
    await session.commit()
```

It only hooks **inserts**. If you add `onupdate=func.now()` to `updated_at`, you will also need a `before_update` listener — and at that point it should be a separate hook, since an update must not rewrite `created_at`.

### Time-based tests

`freezegun` drives token expiry tests:

```python
with freeze_time('2023-07-14 12:00:00'):
    token = login()

with freeze_time('2023-07-14 12:31:00'):
    # token is now expired
```

The 31-minute gap is tied to `ACCESS_TOKEN_EXPIRE_MINUTES=30`. Raising that value above 31 will break these tests.

### Test layout

- `tests/routers/` — HTTP level, through `TestClient`: status codes, JSON bodies, auth headers.
- `tests/services/` — unit level, through `session` only: business rules and domain exceptions.
- `tests/test_security.py`, `tests/test_database.py`, `tests/test_main.py`, `tests/test_seed.py`, `tests/test_mail.py` and the other top-level modules — the corresponding code. `test_mail.py` mocks `aiosmtplib.send`, so no email leaves the machine.
- `tests/test_migrations.py` creates a throwaway database inside the test container and runs `alembic upgrade head`, `alembic check`, `downgrade base` and `upgrade head` through a subprocess, because `migrations/env.py` reads `settings.DATABASE_URL` at import time.
- Two tests prove locking with **two real sessions**: concurrent seeds, and two sysadmins demoting each other at once. Each one fails if you remove the lock it guards (`pg_advisory_xact_lock`, `with_for_update()`).

Router tests already exercise the happy paths of the services. The service tests exist for the error branches. For a regular user, `UserNotFound` on update/delete is unreachable because the permission check runs first and guarantees the user exists; a sysadmin can reach it. The service tests use an unpersisted `unknown_user` fixture with a fabricated id.

`tests/` and every subdirectory contain `__init__.py`. This is not decorative: without it, pytest's default `prepend` import mode imports test modules by bare filename, so `tests/test_user.py` and `tests/routers/test_user.py` would collide with `import file mismatch`.

Tests run in **random order** (`--random-order`), which surfaces hidden inter-test dependencies.

---

## Tooling and configuration

### Ruff

```toml
[tool.ruff]
line-length = 79
extend-exclude = ['migrations', '.claude']

[tool.ruff.lint]
preview = true
select = ['I', 'F', 'E', 'W', 'PL', 'PT', 'FAST']

[tool.ruff.format]
preview = true
quote-style = 'single'
```

Rule sets: `I` (import sorting), `F` (pyflakes), `E`/`W` (pycodestyle), `PL` (pylint), `PT` (pytest style), `FAST` (FastAPI-specific).

### pre-commit

`.pre-commit-config.yaml` runs the same checks as CI before the code leaves your machine, so a problem is found at `git commit` instead of in the pull request. Install the hooks once:

```bash
poetry run pre-commit install
```

- **On commit:** whitespace and end-of-file fixes, TOML and YAML syntax, merge-conflict markers, private keys, a secret scan (`gitleaks`), `ruff check --fix`, `ruff format` and `typos`. The Ruff and typos hooks run through `poetry run`, so they use the project's own versions.
- **On push:** `pyright`, which is too slow to run on every commit.
- `migrations/` and `poetry.lock` are excluded: Alembic and Poetry write those in their own style, and `--force-exclude` makes Ruff respect the exclusion even when pre-commit passes the file names explicitly.
- Run everything on demand with `poetry run pre-commit run --all-files`. The first run downloads the hook repositories, so it needs network access.

### Pyright

```toml
[tool.pyright]
include = ['app', 'tests']
pythonVersion = '3.14'
typeCheckingMode = 'standard'
```

`poetry test` runs `ruff check`, then `pyright`, then the suite. The `pyright` package downloads Node on its first run, so the first run needs network access. Fix type errors in the code instead of silencing them with `# type: ignore`.

### Coverage

```toml
[tool.coverage.run]
core = "ctrace"
concurrency = ["thread", "greenlet"]
```

The `greenlet` concurrency setting matters: SQLAlchemy's async layer runs sync DBAPI code inside greenlets, and without it coverage misses lines executed there.

### typos

Spell-checks the codebase, with `selectin` allowlisted (a SQLAlchemy loader strategy) and Markdown files excluded.

### EditorConfig

4-space indentation everywhere, 2 spaces for `.yml`/`.yaml`. YAML forbids tabs outright, so the global `indent_style = space` is load-bearing there.

### VS Code

`.vscode/settings.json` points the Python extension at Poetry. Because Poetry stores virtualenvs outside the project by default, VS Code may not detect the interpreter — if imports show as unresolved while `poetry run` works, the interpreter is wrong.

Either select it manually (`Python: Select Interpreter`), or make Poetry create the venv in-project:

```bash
poetry config virtualenvs.in-project true --local
poetry env remove --all
poetry install
```

### Dependabot

`.github/dependabot.yml` checks three ecosystems weekly, in the `America/Sao_Paulo` timezone: `pip` (Python dependencies), `github-actions` (the actions used by the CI workflow) and `docker-compose` (the `postgres` image in `compose.yaml`). `postgres:19` is also pinned in `tests/conftest.py` (the test container) and in the CI workflow (the service container). Dependabot does not read either, so bump all three together when the major version changes. For `pip`, all minor and patch updates arrive in one grouped pull request (`groups`), and each major update keeps its own; security updates are not grouped, and a grouped PR that fails the suite has to be split by hand or reopened without the culprit.

---

## Continuous integration

`.github/workflows/ci.yaml` runs on pull requests targeting `master` and nowhere else. There is no `push` trigger, so merging into `master` does not start a second run. The job is named `test` and does: checkout → Python 3.14 → Poetry (+ the poe plugin) → `poetry install` → `alembic upgrade head` → `alembic check` → `poetry test` (lint, type check, tests). A Postgres 19 service container backs the two Alembic steps, so a model change without a migration fails the build. It has read-only `contents` permission, and a `concurrency` group cancels the previous run when you push again to the same PR.

A second job, `docker`, runs **after** `test` passes (`needs: test`) and publishes nothing. It builds the image from the `Dockerfile`, starts PostgreSQL from `compose.yaml` (so that file is exercised too), applies the migrations inside the image, runs the container with a throwaway `production` environment (the secrets are generated in the job with `openssl`), and polls `GET /health` for up to 60 seconds until it answers `{"status": "ok"}`. If it never does, the job prints the container and database logs and fails. The first attempts can fail while the app boots; that is expected and retried. The job is not part of the required check below, so add `docker` to the ruleset if a broken image should block a merge.

`poetry test` includes Pyright, which downloads Node the first time it runs, so the first CI run needs outbound network access.

The plugin injection step is required. Without `pipx inject poetry "poethepoet[poetry_plugin]"`, the runner fails with `The requested command test does not exist` — `poethepoet` is a Poetry plugin, not a project dependency.

### Coverage badge

`.github/workflows/coverage-badge.yaml` runs on every push to `master` (that is, after a merge), measures the coverage with the whole suite and writes a shields.io endpoint file, `coverage.json`, to a `badges` branch that holds nothing else. The badge at the top of this README reads that file. It uses only the `GITHUB_TOKEN` (`contents: write`); no external service and no secret, so Dependabot pull requests are not a problem.

- **The badge is updated after a merge, not before.** It shows the coverage of `master`, and it lags until the next merge. The colour is `brightgreen` at 100%, `green` from 90%, `yellow` from 80% and `red` below that. It never blocks anything: the suite and `--cov` in the pull request workflow do that.
- **The `badges` branch is created on the first run.** Until then, and until the workflow has run once on `master`, the badge image shows an error.
- **The suite runs twice per change** (once in the pull request, once after the merge). That is the price of a badge that does not depend on a third party.
- The ruleset described below protects the default branch only, so the push to `badges` does not need the required check.

### Requiring the check before merge

The workflow alone does not block anything. Blocking is a GitHub repository setting: a **ruleset** on the default branch that requires the `test` status check. The check name is the job's `name:` verbatim, so adding an emoji to it (as the `docker` job has) changes the name and the ruleset would wait for a check that never reports. With `gh`:

```bash
gh api -X POST repos/<owner>/<repo>/rulesets --input - <<'EOF'
{
  "name": "require-ci-before-merge",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [],
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    {
      "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": false,
        "required_status_checks": [ { "context": "test" } ]
      }
    }
  ]
}
EOF
```

- The `context` must match the job's `name:` (`test`). Renaming the job without updating the ruleset leaves every PR waiting on a check that never reports.
- **Do not add a `paths:` filter to the workflow.** A required check that is skipped blocks the PR forever.
- An empty `bypass_actors` list means repository admins cannot skip the check either.
- The rule only applies to the default branch. Pushes to feature branches are unaffected.

### CI environment variables

The CI needs **no repository secrets or variables**. Every value is a literal in the workflow, except `SECRET_KEY`, which a step generates on each run with `openssl rand -hex 32` and writes to `$GITHUB_ENV` (a literal key is flagged by secret scanners such as gitleaks and GitGuardian):

```yaml
env:
  ENVIRONMENT: development
  DATABASE_URL: postgresql+psycopg://ci:ci@localhost:5432/ci
  ALGORITHM: HS256
  ACCESS_TOKEN_EXPIRE_MINUTES: '30'
  SYSADMIN_USERNAME: sysadmin
  SYSADMIN_EMAIL: sysadmin@example.com
  SYSADMIN_PASSWORD: ci-password
  SMTP_HOST: smtp.example.com
  SMTP_USER: ci@example.com
  SMTP_PASSWORD: ci-password
  SMTP_FROM: no-reply@example.com
```

Why literals:

- The test suite does **not** connect to `DATABASE_URL` — Testcontainers provides its own database. The variable only exists because `app/database.py` calls `create_async_engine(settings.DATABASE_URL)` at import time, and the engine is lazy, so it never actually connects. It only has to be a **syntactically valid async URL**.
- SMTP is mocked and the startup seed is skipped, so no SMTP or sysadmin value is ever used.
- `ENVIRONMENT: development` is needed because `.env.example`-style placeholders are refused in production and the docs are hidden there.
- Pointing CI at real credentials would expose them to every pull request build for no benefit.
- **Dependabot and fork PRs cannot read repository secrets.** With a required check, a workflow that depends on `secrets.*` would fail on every Dependabot PR and make it impossible to merge.
- `${{ vars.X }}` is also risky: every settings field without a default is required, so an unset repository variable expands to an **empty string**, and `ACCESS_TOKEN_EXPIRE_MINUTES=''` raises a `ValidationError` at import.

**Caching.** `actions/setup-python` with `cache: poetry` stores the Poetry virtualenv, keyed by `poetry.lock`, so `poetry install` only downloads what changed. Poetry has to be installed *before* that step, because it is Poetry that tells `setup-python` where the cache lives. A second `actions/cache` step keeps `~/.cache/pyright-python`, where the `pyright` package puts the Node runtime it downloads on first use. Both caches are keyed by `poetry.lock`, so a dependency change rebuilds them. One possible improvement is left: a CI-specific task that skips the `coverage html` step, since nothing consumes the HTML report on a runner.

---

## Conventions

### Commits

Conventional Commits, lowercase, with a gerund verb:

```bash
feat(models): exporting table registry and user model
fix(poetry): fixing poetry lock and changing package mode equal false
chore(pyproject): adding poe tasks config
```

If you plan to use `commitizen` or `semantic-release`, prefer the standard `build(deps):` or `chore(deps):` over a custom `deps:` type, which those tools ignore.

### Naming

- **Routers use plural** (`routers/users.py`) — the HTTP resource is a collection.
- **Services use singular** (`services/user.py`) — the domain operates on one entity at a time.
- **Models are unprefixed** (`User`, not `UserModel`) — the module path already carries that information.
- **Schemas are named by role**: `UserSchema` (signup), `UserReplace` (`PUT`), `UserUpdate` (`PATCH`), `UserRoleUpdate`, `UserPublic` (output), `UserList` (page with `total`).

### Schemas

- `app/schemas/__init__.py` is intentionally **empty**. Import from the specific module (`from app.schemas.user import UserPublic`), which keeps the resource visible at the import site. Models are the exception, for the metadata reason explained above.
- One module per concept, rather than a catch-all `common.py`.
- `UserPublic` sets `model_config = ConfigDict(from_attributes=True)`, which is what allows returning a SQLAlchemy object directly from a handler. Without it, Pydantic rejects anything that is not a dict.

### Code style

Single quotes, 79-column lines, `HTTPStatus` constants instead of raw integers.

---

## Known trade-offs

**`greenlet` is a direct dependency.** SQLAlchemy declares it conditionally, and its platform marker list omits `arm64` — the value macOS reports on Apple Silicon. Poetry would resolve it, write it to the lock file and then skip installation without any error, leaving `ValueError: the greenlet library is required to use this function` at runtime. Declaring it directly bypasses the marker.

**Tests require Docker.** This buys fidelity: SQLite behaves differently from PostgreSQL in ways this codebase touches. Transaction state after an `IntegrityError` is the clearest example — PostgreSQL aborts the transaction and *requires* the rollback after a failed `flush` in the services, while SQLite would let the test pass without it.

**`Field(init=False)` in settings.** `Settings()` takes no arguments, but Pylance synthesizes an `__init__` from the model fields and reports missing arguments. `init=False` removes them from that synthetic signature. The trade-off is that you can no longer construct `Settings(DATABASE_URL=...)` explicitly — `# type: ignore[call-arg]` on the instantiation is the alternative if you want to keep that door open.

**The sysadmin seed runs on every startup.** It is idempotent and safe across workers, but it also means the app needs a reachable database and valid `SYSADMIN_*` values to boot.

**Settings are a module-level singleton.** `settings = Settings()` is built at import, so importing any module without a complete environment fails. Tests construct `Settings()` again under `monkeypatch.setenv`. Moving to a factory is possible but touches every import, so it is left as is.

**The template needs Python 3.14.** `requires-python` is `>=3.14`, and `get_current_user` uses the unparenthesized `except A, B:` form from PEP 758. `ruff format` on a 3.14 target removes the parentheses, so adding them back fights the formatter. Lower the requirement only if you also rewrite those clauses.

**What the template does not include.** Each of these is a product decision, not an oversight:

- **Logout ends every session, not one.** `POST /v1/auth/logout` bumps `token_version`, so all devices are signed out; the client should also discard its tokens. Ending a single session would need a `jti` denylist with storage. Refresh tokens are still not rotated and reuse is not detected, so a stolen refresh token works until the user logs out or changes the password.
- **No email verification**, so anyone can register an address that is not theirs, and a signup that works still reveals that a name was free.
- **No absolute session limit.** `/v1/auth/refresh` returns a new pair each time, so an active client never has to log in again.
- **Rate-limit counters live in one process** unless you point `RATE_LIMIT_STORAGE_URI` at Redis.

**`package-mode = false`.** This is an application, not a distributable library, so Poetry does not try to install the project itself. Without it, `poetry install` fails with `No file/folder found for package fastapi-template`, since the code lives in `app/` rather than `fastapi_template/`.

---

## Extending the template

### Adding a resource

1. **Model** — create `app/models/<resource>.py` and import `table_registry` from `app.models.base`.
2. **Re-export** — add it to `app/models/__init__.py` and to `__all__`. If it needs an enum, put it in `app/enums/<domain>.py` and re-export it from `app/enums/__init__.py`.
3. **Migration** — `poetry run alembic revision --autogenerate -m "create <resource> table"`, then review the output. Use `DateTime(timezone=True)` for timestamps.
4. **Schemas** — create `app/schemas/<resource>.py` with the input/output models.
5. **Policy** — if the resource has ownership or role rules, put them in `app/policies/<resource>.py` instead of inside the service.
6. **Service** — create `app/services/<resource>.py`. Take `AsyncSession` as the first argument, `flush` instead of `commit`, raise domain exceptions, call `audit()` for security-relevant changes, import nothing from FastAPI.
7. **Exceptions** — add any new `DomainError` subclasses with their `message`, and map them in `STATUS_BY_ERROR`.
8. **Router** — create `app/routers/<resources>.py` with its own `prefix` and `tags`, then `include_router` it in `app/main.py` under `API_PREFIX` with `dependencies=general_limit`. Add `@limiter.limit(...)` (and a `request: Request` parameter) to routes that are expensive or sensitive.
9. **Tests** — HTTP tests in `tests/routers/`, rule tests in `tests/services/`. Remember `__init__.py` in new directories. The suite must keep **100% coverage** and pass `pyright`.

### Growing beyond layers

The layered layout works well up to roughly 20–30 endpoints. Past that, consider grouping by domain instead:

```bash
app/users/{router.py,models.py,schemas.py,service.py}
app/auth/{router.py,schemas.py,service.py}
```

Do not start there — it only pays off once the layers themselves get large.

### If you change the `/v1/auth` path or the API prefix

`OAuth2PasswordBearer(tokenUrl='v1/auth/token')` in `app/security.py` must match the real login URL. If the prefix or the auth router's prefix changes, update it, or the *Authorize* button in `/docs` breaks. `tests/test_main.py` compares the two, so the suite fails instead of the button breaking silently.

## License

Licensed under the MIT License. See [`LICENSE`](LICENSE) for more details.
