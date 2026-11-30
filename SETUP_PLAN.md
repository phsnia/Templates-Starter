# SETUP_PLAN.md — FastAPI Vertical Slice Template

## Tech Stack

| Layer | Choice |
|-------|--------|
| Runtime | Python 3.12+ |
| Package manager | `uv` (`pyproject.toml`) |
| Framework | FastAPI + Uvicorn |
| Validation / Settings | Pydantic v2, `pydantic-settings` |
| Database | MySQL 8.x (Docker) |
| ORM | SQLAlchemy 2.0 async + `asyncmy` |
| Migrations | Alembic (async) |
| Lint / Format | `ruff` |
| Test | `pytest` + `pytest-asyncio` + `httpx` |
| Local infra | Docker Compose |

---

## Folder Structure

```
project-root/
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app factory, mount routers
│   │
│   ├── core/                    # System config & security primitives
│   │   ├── __init__.py
│   │   ├── config.py            # pydantic-settings Settings class
│   │   └── security.py          # Auth primitives (password hashing, JWT helpers)
│   │
│   ├── common/                  # Cross-slice shared components
│   │   ├── __init__.py
│   │   ├── exceptions.py        # Base exceptions + FastAPI exception handlers
│   │   └── pagination.py        # Shared pagination schemas/helpers
│   │
│   ├── infra/                   # External system connections
│   │   ├── __init__.py
│   │   ├── database.py          # AsyncEngine, async_session factory, Base
│   │   └── dependencies.py      # Shared deps (get_db session)
│   │
│   └── features/
│       ├── __init__.py
│       │
│       ├── health/              # Slice: health-check (minimal example)
│       │   ├── __init__.py
│       │   └── router.py
│       │
│       └── users/               # Slice: users (full example)
│           ├── __init__.py
│           ├── models.py        # SQLAlchemy model(s)
│           ├── schemas.py       # Pydantic request/response DTOs
│           ├── repository.py    # DB queries
│           ├── service.py       # Business logic
│           ├── router.py        # Endpoints
│           └── dependencies.py  # Slice-local DI wiring
│
├── migrations/                  # Alembic
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│
├── tests/
│   ├── conftest.py              # Shared fixtures (async client, test DB session)
│   ├── test_health.py
│   └── test_users.py
│
├── alembic.ini
├── pyproject.toml
├── .env.example
├── docker-compose.yml
├── Dockerfile
└── README.md
```

### What goes where

| Layer | Purpose | Examples |
|---|---|---|
| `core/` | System config, constants, security primitives | `Settings`, JWT helpers, password hashing |
| `common/` | Cross-slice shared components | Base exceptions, pagination, response wrappers |
| `infra/` | External system connections | DB engine + session, Redis client, HTTP clients |
| `features/<slice>/` | Self-contained business slice | Models, DTOs, repo, service, router, DI |

### Dependency boundaries

```
features/ ──► core/, common/, infra/    ✅  (slices import from shared layers)
core/, common/, infra/ ──► features/    ❌  (never, except Alembic model registration)
features/A/ ──► features/B/service.py   ✅  (cross-slice via service only)
features/A/ ──► features/B/models.py    ❌  (no direct model/repo imports)
features/A/ ──► features/B/repository   ❌  (same — go through service)
```

**Rule of thumb:** if only one slice uses it, it stays in that slice. Move to `common/` only when a second slice needs it — not before.

---

## Vertical Slice Rules

1. **Self-contained.** Each slice owns its models, schemas, repo, service, router and DI. No file in a slice imports from another slice's internals.
2. **Cross-slice communication.** If slice A needs data from slice B, A calls B's **service** (injected via `Depends`). Never import another slice's repository or model directly.
3. **Registering models with Alembic.** Every new slice's `models.py` must be imported in `migrations/env.py` so `Base.metadata` sees the tables. One import line per slice — that's the only place slice models are gathered.
4. **Router registration.** Each slice exposes a `router`. `app/main.py` imports and mounts them. That's the only place slices appear together.

---

## Request & DI Flow (users slice)

```
HTTP Request
  │
  ▼
router.py  ─── Depends(get_user_service) ───►  dependencies.py
  │                                                │
  │                                      Depends(get_user_repo)
  │                                                │
  │                                      Depends(get_db)  ← infra/dependencies.py
  │                                                │
  ▼                                                ▼
service.py  ◄──── UserRepository ◄──── AsyncSession
  │
  ▼
Pydantic Response (schemas.py)
```

**Concrete wiring:**

```python
# app/infra/dependencies.py
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

# app/features/users/dependencies.py
from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.dependencies import get_db
from .repository import UserRepository
from .service import UserService

def get_user_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> UserRepository:
    return UserRepository(db)

def get_user_service(repo: Annotated[UserRepository, Depends(get_user_repo)]) -> UserService:
    return UserService(repo)

# app/features/users/router.py
@router.get("/{user_id}", response_model=UserRead)
async def get_user(
    user_id: int,
    svc: Annotated[UserService, Depends(get_user_service)],
) -> UserRead:
    return await svc.get_by_id(user_id)
```

---

## Sample Configs

### pyproject.toml

```toml
[project]
name = "fastapi-vsa-template"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi[standard]>=0.115",
    "uvicorn[standard]>=0.30",
    "sqlalchemy[asyncio]>=2.0",
    "asyncmy>=0.2",
    "alembic>=1.13",
    "pydantic-settings>=2.4",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "httpx>=0.27",
    "ruff>=0.6",
]

[tool.ruff]
target-version = "py312"
line-length = 99

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

### .env.example

```env
DATABASE_URL=mysql+asyncmy://root:secret@localhost:3306/app_db
TEST_DATABASE_URL=mysql+asyncmy://root:secret@localhost:3306/app_db_test
DEBUG=true
```

### docker-compose.yml

```yaml
services:
  mysql:
    image: mysql:8.4
    ports:
      - "3306:3306"
    environment:
      MYSQL_ROOT_PASSWORD: secret
      MYSQL_DATABASE: app_db
    volumes:
      - mysql_data:/var/lib/mysql
      - ./scripts/init-test-db.sql:/docker-entrypoint-initdb.d/init-test-db.sql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 5s
      retries: 10

volumes:
  mysql_data:
```

`scripts/init-test-db.sql`: `CREATE DATABASE IF NOT EXISTS app_db_test;`

---

## Step-by-step Checklist

### Phase 1 — Project scaffold

- [ ] `uv init` → edit `pyproject.toml` with deps above
- [ ] `uv sync` (creates venv + lockfile)
- [ ] Create folder tree: `app/core/`, `app/common/`, `app/infra/`, `app/features/health/`, `app/features/users/`, `tests/`, `migrations/`
- [ ] Write `app/core/config.py` — `Settings` class reading `.env`
- [ ] Write `app/infra/database.py` — `create_async_engine`, `async_sessionmaker(expire_on_commit=False)`, `Base`
- [ ] Write `app/common/exceptions.py` — base exceptions + FastAPI handlers
- [ ] Write `app/infra/dependencies.py` — `get_db` (with commit/rollback)

### Phase 2 — Health slice (smoke test)

- [ ] `app/features/health/router.py` — single `GET /health` returning `{"status": "ok"}`
- [ ] `app/main.py` — create app, register exception handlers, include health router
- [ ] `docker-compose up -d` MySQL
- [ ] `uvicorn app.main:app --reload` → verify `/health`
- [ ] `tests/test_health.py` — async httpx test

### Phase 3 — Users slice (full example)

- [ ] `models.py` — `User` table
- [ ] `schemas.py` — `UserCreate`, `UserRead`
- [ ] `repository.py` — `create`, `get_by_id`, `list`
- [ ] `service.py` — thin orchestration calling repo
- [ ] `dependencies.py` — DI chain: session → repo → service
- [ ] `router.py` — CRUD endpoints
- [ ] Register router in `main.py`

### Phase 4 — Alembic

- [ ] `alembic init -t async migrations`
- [ ] Edit `migrations/env.py`: import `Base`, every slice's `models`, and wire async engine from Settings
- [ ] `alembic revision --autogenerate -m "init"`
- [ ] `alembic upgrade head`

**`migrations/env.py` key parts:**

```python
from app.core.config import settings
from app.infra.database import Base

# Register every slice's models so Base.metadata sees their tables
import app.features.users.models  # noqa: F401

def get_url() -> str:
    return settings.DATABASE_URL

def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    engine = create_async_engine(get_url())
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()
```

Leave `sqlalchemy.url` in `alembic.ini` empty — `env.py` overrides it from Settings.

### Phase 5 — Tests

- [ ] Add `app_db_test` to Docker Compose (or init script) + `TEST_DATABASE_URL` to `.env.example`
- [ ] `tests/conftest.py` — create tables on test DB, override `get_db`, provide `AsyncClient` fixture
- [ ] `tests/test_users.py` — create, read, list
- [ ] `pytest` green

**Test DB strategy:** Tests use a separate MySQL database (`app_db_test`) in the same Docker instance. `conftest.py` creates all tables before the session and drops them after. Each test function gets its own transaction that is rolled back — no data leaks between tests.

```python
# tests/conftest.py (key parts)
from app.core.config import settings
from app.infra.database import Base
from app.infra.dependencies import get_db

TEST_URL = settings.DATABASE_URL.replace("/app_db", "/app_db_test")
engine = create_async_engine(TEST_URL)
TestSession = async_sessionmaker(engine, expire_on_commit=False)

@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest_asyncio.fixture
async def db_session():
    async with TestSession() as session:
        yield session
        await session.rollback()

@pytest_asyncio.fixture
async def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
```

### Phase 6 — Polish

- [ ] `ruff check . --fix && ruff format .`
- [ ] Dockerfile (multi-stage, uv-based)
- [ ] README with one-command local dev instructions

---

## Adding a New Slice (recipe)

1. `mkdir app/features/<name>` with `models.py`, `schemas.py`, `repository.py`, `service.py`, `router.py`, `dependencies.py`.
2. Import `<name>.models` in `migrations/env.py`.
3. Include `<name>.router` in `app/main.py`.
4. `alembic revision --autogenerate -m "add <name>"` → `alembic upgrade head`.
5. Write `tests/test_<name>.py`.
