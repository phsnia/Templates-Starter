# FastAPI Vertical Slice Architecture Template

## Quick start

```bash
# one command
bash scripts/run.sh

# or step by step
cp .env.example .env
docker compose up -d           # starts MySQL (port 3306) + creates app_db_test
uv sync                        # creates venv + installs deps
uv run alembic upgrade head    # run migrations
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/docs (Scalar API docs)

## Run tests

```bash
uv run pytest
```

## Project structure

```
app/
  core/        # Settings, security primitives
  common/      # Shared exceptions, pagination
  infra/       # DB engine, session, dependencies
  features/
    health/    # GET /health
    users/     # CRUD /users
migrations/    # Alembic async
tests/
```

## Adding a new slice

1. `mkdir app/features/<name>` with `models.py schemas.py repository.py service.py router.py dependencies.py`
2. Import `app.features.<name>.models` in `migrations/env.py`
3. Include `<name>.router` in `app/main.py`
4. `uv run alembic revision --autogenerate -m "add <name>"` → `uv run alembic upgrade head`
5. Write `tests/test_<name>.py`
