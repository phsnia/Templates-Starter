#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# load .env if present
if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

# ── helpers ──────────────────────────────────────────────────────────────────

_bold() { printf '\033[1m%s\033[0m\n' "$*"; }
_green() { printf '\033[32m%s\033[0m\n' "$*"; }
_red()   { printf '\033[31m%s\033[0m\n' "$*"; }

# ── sub-commands ─────────────────────────────────────────────────────────────

cmd_setup() {
    _bold "==> Installing dependencies..."
    uv sync --dev

    if [ ! -f .env ]; then
        cp .env.example .env
        _green "Created .env from .env.example — edit it before serving."
    fi

    _bold "==> Running migrations..."
    uv run alembic upgrade head

    _green "Setup complete."
}

cmd_serve() {
    local host="${1:-127.0.0.1}"
    local port="${2:-8000}"
    _bold "Starting dev server on ${host}:${port}"
    echo "  Scalar docs → http://${host}:${port}/docs"
    uv run fastapi dev app/main.py --host "$host" --port "$port"
}

cmd_migrate() {
    if [ $# -eq 0 ]; then
        _bold "==> Upgrading database to head..."
        uv run alembic upgrade head
    else
        local msg="$1"
        _bold "==> Generating migration: ${msg}"
        uv run alembic revision --autogenerate -m "$msg"
        _green "Review the new file in migrations/versions/ before running ./run.sh migrate"
    fi
}

cmd_scaffold() {
    local name="${1:?Usage: ./run.sh scaffold <slice_name>}"

    # validate snake_case
    if [[ ! "$name" =~ ^[a-z][a-z0-9_]*$ ]]; then
        _red "Error: slice name must be snake_case (got '${name}')"
        exit 1
    fi

    local feat="app/features/${name}"
    local test_file="tests/test_${name}.py"

    if [ -d "$feat" ]; then
        _red "Error: ${feat}/ already exists"
        exit 1
    fi

    _bold "Scaffolding slice: ${name}"

    # derive class names: snake_case → PascalCase
    local pascal
    pascal=$(echo "$name" | sed -E 's/(^|_)([a-z])/\U\2/g')

    mkdir -p "$feat"

    # __init__.py
    : > "${feat}/__init__.py"

    # models.py
    cat > "${feat}/models.py" <<PYEOF
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.common.ids import new_uuid
from app.infra.database import Base, TimestampMixin


class ${pascal}(TimestampMixin, Base):
    __tablename__ = "${name}"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(255))
PYEOF

    # schemas.py
    cat > "${feat}/schemas.py" <<PYEOF
from datetime import datetime

from pydantic import BaseModel, Field


class ${pascal}Create(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ${pascal}Read(BaseModel):
    id: str
    name: str
    created_at: datetime | None
    updated_at: datetime | None

    model_config = {"from_attributes": True}
PYEOF

    # repository.py
    cat > "${feat}/repository.py" <<PYEOF
from app.common.repository import BaseRepository

from .models import ${pascal}


class ${pascal}Repository(BaseRepository[${pascal}]):
    model = ${pascal}
PYEOF

    # service.py
    cat > "${feat}/service.py" <<PYEOF
from app.common.exceptions import NotFoundError

from .models import ${pascal}
from .repository import ${pascal}Repository
from .schemas import ${pascal}Create, ${pascal}Read


class ${pascal}Service:
    def __init__(self, repo: ${pascal}Repository) -> None:
        self._repo = repo

    async def create(self, data: ${pascal}Create) -> ${pascal}Read:
        entity = await self._repo.add(${pascal}(**data.model_dump()))
        return ${pascal}Read.model_validate(entity)

    async def get_by_id(self, entity_id: str) -> ${pascal}Read:
        entity = await self._repo.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(f"${pascal} {entity_id} not found")
        return ${pascal}Read.model_validate(entity)

    async def list(self, skip: int, limit: int) -> list[${pascal}Read]:
        return [${pascal}Read.model_validate(e) for e in await self._repo.list(skip, limit)]
PYEOF

    # dependencies.py
    cat > "${feat}/dependencies.py" <<PYEOF
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.dependencies import get_db

from .repository import ${pascal}Repository
from .service import ${pascal}Service


def get_${name}_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> ${pascal}Repository:
    return ${pascal}Repository(db)


def get_${name}_service(
    repo: Annotated[${pascal}Repository, Depends(get_${name}_repo)],
) -> ${pascal}Service:
    return ${pascal}Service(repo)
PYEOF

    # router.py
    local kebab
    kebab=$(echo "$name" | tr '_' '-')
    cat > "${feat}/router.py" <<PYEOF
from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_${name}_service
from .schemas import ${pascal}Create, ${pascal}Read
from .service import ${pascal}Service

router = APIRouter(tags=["${kebab}"])

Service = Annotated[${pascal}Service, Depends(get_${name}_service)]


@router.post(
    "",
    response_model=${pascal}Read,
    status_code=201,
    summary="Create a ${name}",
    responses={409: {"model": ErrorResponse, "description": "Already exists"}},
)
async def create_${name}(data: ${pascal}Create, svc: Service) -> ${pascal}Read:
    return await svc.create(data)


@router.get("", response_model=list[${pascal}Read], summary="List ${name}s")
async def list_${name}s(svc: Service, page: PageParams) -> list[${pascal}Read]:
    return await svc.list(page.skip, page.limit)


@router.get(
    "/{${name}_id}",
    response_model=${pascal}Read,
    summary="Get a ${name} by id",
    responses={404: {"model": ErrorResponse, "description": "Not found"}},
)
async def get_${name}(${name}_id: str, svc: Service) -> ${pascal}Read:
    return await svc.get_by_id(${name}_id)
PYEOF

    # test file
    cat > "${test_file}" <<PYEOF
from httpx import AsyncClient


async def _create(client: AsyncClient, name: str = "Test") -> str:
    r = await client.post("/${kebab}", json={"name": name})
    assert r.status_code == 201
    return r.json()["id"]


async def test_${name}_crud(client: AsyncClient) -> None:
    entity_id = await _create(client)
    data = (await client.get(f"/${kebab}/{entity_id}")).json()
    assert data["name"] == "Test"
    assert data["created_at"] is not None
    assert len((await client.get("/${kebab}")).json()) == 1


async def test_${name}_not_found(client: AsyncClient) -> None:
    assert (await client.get("/${kebab}/nope")).status_code == 404
PYEOF

    _green "Created:"
    echo "  ${feat}/__init__.py"
    echo "  ${feat}/models.py"
    echo "  ${feat}/schemas.py"
    echo "  ${feat}/repository.py"
    echo "  ${feat}/service.py"
    echo "  ${feat}/dependencies.py"
    echo "  ${feat}/router.py"
    echo "  ${test_file}"
    echo ""
    _bold "Next steps:"
    echo "  1. Edit models.py — add your columns"
    echo "  2. Register in app/main.py:"
    echo "       from app.features.${name}.router import router as ${name}_router"
    echo "       app.include_router(${name}_router, prefix=\"/${kebab}\")"
    echo "  3. Register model in migrations/env.py and tests/conftest.py:"
    echo "       import app.features.${name}.models  # noqa: F401"
    echo "  4. ./run.sh migrate \"add ${name}\""
}

cmd_scaffold_db() {
    uv run python scripts/scaffold_db.py "$@"
}

cmd_test() {
    _bold "==> Running tests..."
    uv run pytest "$@"
}

cmd_lint() {
    _bold "==> Ruff check..."
    uv run ruff check . "$@"
    _bold "==> Ruff format check..."
    uv run ruff format --check .
    _green "All clean."
}

cmd_help() {
    cat <<EOF
Usage: ./run.sh <command> [args]

Commands:
  setup                  Install deps, init .env, run migrations
  serve [host] [port]    Start dev server (default 127.0.0.1:8000)
  migrate                Upgrade DB to latest migration
  migrate "<message>"    Auto-generate a new migration
  scaffold <name>        Generate a new feature slice (snake_case)
  scaffold-db [tables]   Generate slices from existing DB tables (db-first)
  test [pytest-args]     Run pytest
  lint                   Run ruff check + format
  help                   Show this message
EOF
}

# ── dispatch ─────────────────────────────────────────────────────────────────

cmd="${1:-help}"
shift || true

case "$cmd" in
    setup)    cmd_setup "$@" ;;
    serve)    cmd_serve "$@" ;;
    migrate)  cmd_migrate "$@" ;;
    scaffold) cmd_scaffold "$@" ;;
    scaffold-db) cmd_scaffold_db "$@" ;;
    test)     cmd_test "$@" ;;
    lint)     cmd_lint "$@" ;;
    help|-h|--help) cmd_help ;;
    *)
        _red "Unknown command: ${cmd}"
        cmd_help
        exit 1
        ;;
esac
