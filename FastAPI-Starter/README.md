# FastAPI Vertical Slice Architecture Template

MySQL or SQLite, switched by `.env` only. No Docker needed.

## Quick start (SQLite, zero setup)

```bash
bash run.sh
```

This creates `.env` from `.env.example` (if missing), runs `uv sync`, applies migrations and starts
the server. Open http://localhost:8000/docs (Scalar API docs); the schema is at `/openapi.json`.

Step by step:

```bash
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

## Switch to MySQL

1. Install MySQL 8.x locally, then create the databases: `bash scripts/create-mysql-db.sh`
2. In `.env` set both (the URL scheme must match the provider, or startup fails):

```env
DB_PROVIDER=mysql
DATABASE_URL=mysql+asyncmy://root:secret@localhost:3306/app_db
```

3. `uv run alembic upgrade head`

## Run tests

```bash
uv run pytest                      # in-memory SQLite (default)
TEST_DATABASE_URL=mysql+asyncmy://root:secret@localhost:3306/app_db_test uv run pytest
```

## Project structure

```
app/
  core/            # Settings, security primitives
  common/          # Shared exceptions, pagination
  infra/database/  # Base, engine strategies (MySQL/SQLite), factory, session manager
  features/
    health/        # GET /health
    users/         # POST/GET /users
migrations/        # Alembic async (SQLite batch mode enabled)
tests/
```

## Adding a new slice

1. `mkdir app/features/<name>` with `models.py schemas.py repository.py service.py router.py dependencies.py`
2. Import `app.features.<name>.models` in `migrations/env.py` and `tests/conftest.py`
3. Include `<name>.router` in `app/main.py` and add its tag to `OPENAPI_TAGS`
4. `uv run alembic revision --autogenerate -m "add <name>"` → `uv run alembic upgrade head`
5. Write `tests/test_<name>.py`
