"""Tests for scripts/scaffold_db.py — database-first scaffold."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    text,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FEAT = PROJECT_ROOT / "app" / "features"


@pytest.fixture
def test_db(tmp_path):
    """Create a temporary SQLite database with test tables."""
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}")
    meta = MetaData()

    Table(
        "test_item",
        meta,
        Column("id", String(36), primary_key=True),
        Column("name", String(255), nullable=False),
        Column("description", Text, nullable=True),
        Column("price", Numeric(10, 2), nullable=False, server_default=text("0")),
        Column("is_active", Boolean, server_default=text("1")),
        Column("quantity", Integer, nullable=False, server_default=text("0")),
        Column("category_id", String(36), nullable=True),
        Column("created_at", DateTime),
        Column("updated_at", DateTime),
        UniqueConstraint("name", name="uq_test_item_name"),
        CheckConstraint("quantity >= 0", name="ck_test_item_quantity_non_negative"),
        Index("idx_test_item_category", "category_id"),
    )

    Table(
        "simple_thing",
        meta,
        Column("id", String(36), primary_key=True),
        Column("label", String(100), nullable=False),
        Column("created_at", DateTime),
    )

    Table("alembic_version", meta, Column("version_num", String(32), primary_key=True))

    meta.create_all(engine)
    engine.dispose()
    return db_path


GENERATED_SLICES = ["test_item", "simple_thing"]


def _run(db_path: Path, *args: str) -> subprocess.CompletedProcess:
    """Run scaffold_db.py as a subprocess with a test database."""
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite+aiosqlite:///{db_path}",
        "DB_PROVIDER": "sqlite",
    }
    return subprocess.run(
        [sys.executable, "scripts/scaffold_db.py", *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(PROJECT_ROOT),
    )


def _revert_registration(name: str) -> None:
    """Remove lines added by register_slice for a given slice name."""
    for filepath in [
        PROJECT_ROOT / "migrations" / "env.py",
        PROJECT_ROOT / "tests" / "conftest.py",
        PROJECT_ROOT / "app" / "main.py",
    ]:
        if not filepath.exists():
            continue
        original = filepath.read_text(encoding="utf-8")
        lines = [
            ln
            for ln in original.splitlines(True)
            if f"features.{name}." not in ln
            and f"{name}_router" not in ln
            and f'"name": "{name.replace("_", "-")}"' not in ln
        ]
        filepath.write_text("".join(lines), encoding="utf-8")


@pytest.fixture(autouse=True)
def cleanup():
    yield
    for name in GENERATED_SLICES:
        d = FEAT / name
        if d.exists():
            shutil.rmtree(d)
        t = PROJECT_ROOT / "tests" / f"test_{name}.py"
        if t.exists():
            t.unlink()
        _revert_registration(name)


# ── listing ──────────────────────────────────────────────────────────────────


def test_list_tables_excludes_alembic(test_db):
    r = _run(test_db)
    assert r.returncode == 0
    assert "alembic_version" not in r.stdout
    assert "test_item" in r.stdout
    assert "simple_thing" in r.stdout


# ── generation: test_item ────────────────────────────────────────────────────


@pytest.fixture
def gen_test_item(test_db):
    r = _run(test_db, "test_item")
    assert r.returncode == 0, r.stderr
    return FEAT / "test_item"


def test_models_timestamp_mixin(gen_test_item):
    content = (gen_test_item / "models.py").read_text()
    assert "class TestItem(TimestampMixin, Base):" in content
    assert '__tablename__ = "test_item"' in content


def test_models_columns(gen_test_item):
    content = (gen_test_item / "models.py").read_text()
    assert "String(255)" in content
    assert "Numeric(10, 2)" in content
    assert "UniqueConstraint" in content
    assert "created_at: Mapped" not in content
    assert "updated_at: Mapped" not in content


def test_models_table_args(gen_test_item):
    content = (gen_test_item / "models.py").read_text()
    assert "CheckConstraint" in content
    assert "Index" in content
    assert "__table_args__" in content


def test_schemas_create_excludes_id_timestamps(gen_test_item):
    content = (gen_test_item / "schemas.py").read_text()
    create_section = content.split("class TestItemCreate")[1].split("class ")[0]
    lines = [ln.strip().split(":")[0] for ln in create_section.splitlines() if ":" in ln]
    assert "id" not in lines
    assert "created_at" not in lines
    assert "updated_at" not in lines


def test_schemas_read_has_all_fields(gen_test_item):
    content = (gen_test_item / "schemas.py").read_text()
    read_section = content.split("class TestItemRead")[1]
    for f in ("id", "name", "description", "price", "is_active", "quantity", "created_at"):
        assert f"{f}:" in read_section


def test_schemas_field_validators(gen_test_item):
    content = (gen_test_item / "schemas.py").read_text()
    assert "max_length=255" in content
    assert "ge=0" in content


def test_repository_extends_base(gen_test_item):
    content = (gen_test_item / "repository.py").read_text()
    assert "BaseRepository[TestItem]" in content


def test_service_crud(gen_test_item):
    content = (gen_test_item / "service.py").read_text()
    assert "async def create" in content
    assert "async def get_by_id" in content
    assert "async def list" in content
    assert "NotFoundError" in content


def test_router_endpoints(gen_test_item):
    content = (gen_test_item / "router.py").read_text()
    assert "@router.post" in content
    assert "@router.get" in content
    assert "status_code=201" in content
    assert "ErrorResponse" in content
    assert "PageParams" in content


def test_dependencies(gen_test_item):
    content = (gen_test_item / "dependencies.py").read_text()
    assert "Depends(get_db)" in content
    assert "TestItemRepository" in content
    assert "TestItemService" in content


def test_init_empty(gen_test_item):
    assert (gen_test_item / "__init__.py").read_text().strip() == ""


def test_test_file_generated(gen_test_item):
    t = PROJECT_ROOT / "tests" / "test_test_item.py"
    assert t.exists()
    assert "async def test_" in t.read_text()


# ── simple_thing: only created_at → CreatedAtMixin ───────────────────────────


def test_created_at_mixin_only(test_db):
    r = _run(test_db, "simple_thing")
    assert r.returncode == 0, r.stderr
    content = (FEAT / "simple_thing" / "models.py").read_text()
    assert "CreatedAtMixin, Base" in content
    assert "TimestampMixin" not in content


# ── safety ───────────────────────────────────────────────────────────────────


def test_skip_existing_dir(test_db):
    (FEAT / "test_item").mkdir(parents=True, exist_ok=True)
    r = _run(test_db, "test_item")
    assert "exists" in r.stdout.lower() or "skip" in r.stdout.lower()


def test_force_overwrites(test_db):
    r = _run(test_db, "test_item")
    assert r.returncode == 0, r.stderr
    r = _run(test_db, "test_item", "--force")
    assert r.returncode == 0, r.stderr
    assert (FEAT / "test_item" / "models.py").exists()
