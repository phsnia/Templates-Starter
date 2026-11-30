"""Database-first scaffold: read table schema → generate a full vertical slice.

Usage:
    uv run python scripts/scaffold_db.py                     # list tables
    uv run python scripts/scaffold_db.py product warehouse   # scaffold specific tables
    uv run python scripts/scaffold_db.py --all               # scaffold all tables
    uv run python scripts/scaffold_db.py --all --force       # overwrite existing slices
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect
from sqlacodegen.generators import DeclarativeGenerator

SKIP_TABLES = {"alembic_version"}
MIXIN_COLS = {"created_at", "updated_at"}
PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ── colour helpers ───────────────────────────────────────────────────────────


def _bold(msg: str) -> str:
    return f"\033[1m{msg}\033[0m"


def _green(msg: str) -> str:
    return f"\033[32m{msg}\033[0m"


def _red(msg: str) -> str:
    return f"\033[31m{msg}\033[0m"


# ── naming helpers ───────────────────────────────────────────────────────────


def to_pascal(name: str) -> str:
    return "".join(w.capitalize() for w in name.split("_"))


def to_kebab(name: str) -> str:
    return name.replace("_", "-")


# ── introspection ────────────────────────────────────────────────────────────


@dataclass
class ColumnInfo:
    name: str
    sa_type: Any
    nullable: bool
    is_pk: bool
    has_unique: bool  # single-column unique
    server_default: str | None
    autoincrement: bool = False


@dataclass
class TableInfo:
    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    pk_columns: list[str] = field(default_factory=list)
    unique_constraints: list[dict] = field(default_factory=list)
    check_constraints: list[dict] = field(default_factory=list)
    indexes: list[dict] = field(default_factory=list)


def _inspect_tables(conn, table_names: list[str] | None) -> list[TableInfo]:
    insp = sa_inspect(conn)
    all_tables = [t for t in insp.get_table_names() if t not in SKIP_TABLES]

    if table_names is not None:
        missing = set(table_names) - set(all_tables)
        if missing:
            print(_red(f"Tables not found in database: {', '.join(sorted(missing))}"))
            sys.exit(1)
        all_tables = [t for t in all_tables if t in set(table_names)]

    results = []
    for tbl in all_tables:
        pk_info = insp.get_pk_constraint(tbl)
        pk_cols = set(pk_info["constrained_columns"]) if pk_info else set()

        # single-column unique constraints
        uqs = insp.get_unique_constraints(tbl)
        single_uniq_cols: set[str] = set()
        composite_uqs: list[dict] = []
        for uq in uqs:
            cols = uq["column_names"]
            if len(cols) == 1:
                single_uniq_cols.add(cols[0])
            else:
                composite_uqs.append(uq)

        checks = []
        with contextlib.suppress(NotImplementedError):
            checks = insp.get_check_constraints(tbl)

        indexes_raw = insp.get_indexes(tbl)
        # skip indexes that mirror a unique constraint (already handled)
        indexes = [idx for idx in indexes_raw if not idx.get("unique")]

        columns_raw = insp.get_columns(tbl)
        columns = []
        for col in columns_raw:
            sd = col.get("default")
            if sd is not None:
                sd = str(sd).strip("'\"")  # MySQL inspector wraps defaults in quotes
            columns.append(
                ColumnInfo(
                    name=col["name"],
                    sa_type=col["type"],
                    nullable=col["nullable"],
                    is_pk=col["name"] in pk_cols,
                    has_unique=col["name"] in single_uniq_cols,
                    server_default=sd,
                    autoincrement=col.get("autoincrement", False),
                )
            )

        results.append(
            TableInfo(
                name=tbl,
                columns=columns,
                pk_columns=list(pk_cols),
                unique_constraints=composite_uqs,
                check_constraints=checks,
                indexes=indexes,
            )
        )
    return results


async def introspect(table_names: list[str] | None) -> list[TableInfo]:
    from app.core.config import settings
    from app.infra.database.factory import DatabaseEngineFactory

    engine = DatabaseEngineFactory.create(settings.DB_PROVIDER, settings.DATABASE_URL, settings)
    try:
        async with engine.connect() as conn:
            return await conn.run_sync(_inspect_tables, table_names)
    finally:
        await engine.dispose()


# ── type mapping ─────────────────────────────────────────────────────────────


@dataclass
class TypeMapping:
    python_type: str
    sa_import: str | None  # None means no extra import needed
    sa_column_expr: str | None  # None means bare mapped_column()
    pydantic_field_kwargs: dict[str, Any] = field(default_factory=dict)
    needs_decimal_import: bool = False
    needs_date_import: bool = False
    needs_datetime_import: bool = False
    todo: bool = False


def map_column_type(col: ColumnInfo) -> TypeMapping:
    t = col.sa_type

    # MySQL TINYINT(1) → Boolean
    if (
        isinstance(t, sa.types.SmallInteger)
        or (hasattr(t, "display_width") and getattr(t, "display_width", None) == 1)
    ) and hasattr(t, "display_width"):
        return TypeMapping("bool", "Boolean", "Boolean")

    if isinstance(t, sa.types.Boolean):
        return TypeMapping("bool", "Boolean", "Boolean")

    if isinstance(t, sa.types.String) and not isinstance(t, sa.types.Text):
        length = getattr(t, "length", None) or 255
        kwargs: dict[str, Any] = {"max_length": length}
        if not col.nullable:
            kwargs["min_length"] = 1
        return TypeMapping("str", "String", f"String({length})", pydantic_field_kwargs=kwargs)

    if isinstance(t, sa.types.Text):
        return TypeMapping("str", "Text", "Text")

    if isinstance(t, sa.types.Numeric) and not isinstance(t, sa.types.Float):
        p = getattr(t, "precision", None) or 10
        s = getattr(t, "scale", None) or 2
        return TypeMapping(
            "Decimal",
            "Numeric",
            f"Numeric({p}, {s})",
            pydantic_field_kwargs={"ge": 0, "max_digits": p, "decimal_places": s},
            needs_decimal_import=True,
        )

    if isinstance(t, sa.types.Float):
        return TypeMapping("float", "Float", "Float")

    if isinstance(t, sa.types.BigInteger):
        return TypeMapping("int", "BigInteger", "BigInteger")

    if isinstance(t, sa.types.Integer):
        return TypeMapping("int", None, None)

    if isinstance(t, sa.types.DateTime):
        return TypeMapping("datetime", "DateTime", "DateTime", needs_datetime_import=True)

    if isinstance(t, sa.types.Date):
        return TypeMapping("date", "Date", "Date", needs_date_import=True)

    if isinstance(t, sa.types.JSON):
        return TypeMapping("dict", "JSON", "JSON")

    return TypeMapping("str", "String", "String(255)", todo=True)


# ── code generation ──────────────────────────────────────────────────────────


def _has_col(table: TableInfo, name: str) -> bool:
    return any(c.name == name for c in table.columns)


def _mixin_for(table: TableInfo) -> str | None:
    has_created = _has_col(table, "created_at")
    has_updated = _has_col(table, "updated_at")
    if has_created and has_updated:
        return "TimestampMixin"
    if has_created:
        return "CreatedAtMixin"
    return None


def _fk_refs(table: TableInfo, all_table_names: set[str]) -> list[str]:
    """Return table names referenced by *_id columns in this table."""
    refs = []
    for col in table.columns:
        if col.name.endswith("_id") and not col.is_pk:
            ref_table = col.name[:-3]  # strip _id
            if ref_table in all_table_names:
                refs.append(ref_table)
    # deduplicate preserving order
    seen: set[str] = set()
    out: list[str] = []
    for r in refs:
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def _async_to_sync_url(url: str) -> str:
    return url.replace("+aiosqlite", "").replace("+asyncmy", "+pymysql").replace("+asyncpg", "+psycopg2")


def _is_bool_type(t: Any) -> bool:
    if isinstance(t, sa.types.Boolean):
        return True
    return hasattr(t, "display_width") and getattr(t, "display_width", None) == 1


def _post_process_models(raw: str, table: TableInfo) -> str:
    """Transform sqlacodegen output to match project conventions."""
    mixin = _mixin_for(table)
    has_uuid_pk = any(c.is_pk and isinstance(c.sa_type, sa.types.String) for c in table.columns)
    has_bool_default = any(
        c.name not in MIXIN_COLS and c.server_default is not None and _is_bool_type(c.sa_type)
        for c in table.columns
    )
    needs_text = any(
        c.name not in MIXIN_COLS
        and not c.is_pk
        and c.server_default is not None
        and not _is_bool_type(c.sa_type)
        for c in table.columns
    )

    out: list[str] = []
    skip_base = False
    sa_import_idx: int | None = None

    for line in raw.splitlines():
        if "class Base(DeclarativeBase):" in line:
            skip_base = True
            continue
        if skip_base:
            if line.strip() == "pass":
                continue
            if line.strip() == "":
                skip_base = False
                continue
            skip_base = False

        if line.startswith("from typing import"):
            continue
        if line == "import datetime":
            out.append("from datetime import datetime")
            continue
        if line == "import decimal":
            out.append("from decimal import Decimal")
            continue

        if line.startswith("from sqlalchemy import"):
            sa_parts = [p.strip() for p in line.split("import", 1)[1].split(",")]
            if has_bool_default and "true" not in sa_parts:
                sa_parts.append("true")
            if not needs_text and "text" in sa_parts:
                sa_parts.remove("text")
            sa_parts.sort()
            sa_import_idx = len(out)
            out.append(f"from sqlalchemy import {', '.join(sa_parts)}")
            continue

        if "from sqlalchemy.orm import" in line:
            parts = [p.strip() for p in line.split("import", 1)[1].split(",")]
            parts = [p for p in parts if p != "DeclarativeBase"]
            out.append(f"from sqlalchemy.orm import {', '.join(parts)}")
            out.append("")
            if has_uuid_pk:
                out.append("from app.common.ids import new_uuid")
            db_imports = ["Base"]
            if mixin:
                db_imports.append(mixin)
            out.append(f"from app.infra.database import {', '.join(db_imports)}")
            continue

        if line.strip().startswith("class ") and "(Base):" in line:
            if mixin:
                line = line.replace("(Base):", f"({mixin}, Base):")

        if mixin and line.strip().startswith(("created_at:", "updated_at:")):
            continue

        line = re.sub(r"Optional\[(\S+?)\]", r"\1 | None", line)
        line = line.replace("datetime.datetime", "datetime")
        line = line.replace("decimal.Decimal", "Decimal")
        line = line.replace(", nullable=False", "")
        line = re.sub(r"__tablename__ = '(.+?)'", r'__tablename__ = "\1"', line)

        if has_uuid_pk and "primary_key=True" in line and "String(" in line:
            line = re.sub(r"(primary_key=True)\)", r"\1, default=new_uuid)", line)
        if has_bool_default and "Boolean" in line and "server_default=text(" in line:
            line = re.sub(
                r"server_default=text\(['\"]1['\"]\)",
                "default=True, server_default=true()",
                line,
            )

        out.append(line)

    # Remove SA imports unused after mixin column removal
    if sa_import_idx is not None:
        rest = "\n".join(out[sa_import_idx + 1 :])
        parts = [p.strip() for p in out[sa_import_idx].split("import", 1)[1].split(",")]
        used = [p for p in parts if re.search(r"\b" + re.escape(p) + r"\b", rest)]
        if used:
            out[sa_import_idx] = f"from sqlalchemy import {', '.join(used)}"
        else:
            out.pop(sa_import_idx)

    class_idx = next((i for i, l in enumerate(out) if l.strip().startswith("class ")), len(out))
    body = "\n".join(out[class_idx:])
    out = [
        l
        for l in out
        if not (l == "from datetime import datetime" and "datetime" not in body)
        and not (l == "from decimal import Decimal" and "Decimal" not in body)
    ]

    return "\n".join(out) + "\n"


def gen_models(table: TableInfo) -> str:
    from app.core.config import settings

    sync_url = _async_to_sync_url(settings.DATABASE_URL)
    sync_engine = sa.create_engine(sync_url)
    try:
        metadata = sa.MetaData()
        metadata.reflect(sync_engine, only=[table.name])
        generator = DeclarativeGenerator(metadata, sync_engine, set())
        raw = generator.generate()
        return _post_process_models(raw, table)
    finally:
        sync_engine.dispose()


def gen_schemas(table: TableInfo, all_table_names: set[str]) -> str:
    pascal = to_pascal(table.name)
    mappings = {col.name: map_column_type(col) for col in table.columns}

    needs_datetime = False
    needs_date = False
    needs_decimal = False
    needs_field = False

    create_cols = []
    read_cols = []

    for col in table.columns:
        m = mappings[col.name]
        py_type = m.python_type

        # Read schema: all columns
        read_py = py_type
        if col.nullable or col.name in ("created_at", "updated_at"):
            read_py = f"{py_type} | None"
        read_cols.append(f"    {col.name}: {read_py}")

        # Create schema: skip id, created_at, updated_at
        if col.name in ("id", "created_at", "updated_at"):
            if m.needs_datetime_import or col.name in ("created_at", "updated_at"):
                needs_datetime = True
            continue

        if m.needs_datetime_import:
            needs_datetime = True
        if m.needs_date_import:
            needs_date = True
        if m.needs_decimal_import:
            needs_decimal = True

        field_kwargs = dict(m.pydantic_field_kwargs)
        is_optional = col.nullable or col.server_default is not None

        if is_optional and col.nullable:
            create_py = f"{py_type} | None"
            default = "None"
        elif is_optional and col.server_default is not None:
            create_py = py_type
            # provide a sensible default from server_default
            sd = col.server_default
            if py_type == "bool":
                default = "True" if sd in ("1", "true", "True") else "False"
            elif py_type == "int":
                default = sd.strip("'\"") if sd.strip("'\"").lstrip("-").isdigit() else "0"
            elif py_type == "Decimal":
                stripped = sd.strip("'\"")
                default = f'Decimal("{stripped}")'
            else:
                default = None  # no default, just required
        else:
            create_py = py_type
            default = None

        if field_kwargs:
            needs_field = True
            parts = []
            for k, v in field_kwargs.items():
                parts.append(f"{k}={v}" if isinstance(v, int) else f"{k}={v!r}")
            kw_str = ", ".join(parts)
            if default is not None:
                f_str = f"    {col.name}: {create_py} = Field(default={default}, {kw_str})"
                create_cols.append(f_str)
            else:
                create_cols.append(f"    {col.name}: {create_py} = Field({kw_str})")
        elif default is not None:
            create_cols.append(f"    {col.name}: {create_py} = {default}")
        else:
            create_cols.append(f"    {col.name}: {create_py}")

    # also check read cols for datetime
    for col in table.columns:
        m = mappings[col.name]
        if m.needs_datetime_import:
            needs_datetime = True
        if m.needs_date_import:
            needs_date = True

    imports = []
    dt_imports = []
    if needs_datetime:
        dt_imports.append("datetime")
    if needs_date:
        dt_imports.append("date")
    if dt_imports:
        imports.append(f"from datetime import {', '.join(dt_imports)}")
    if needs_decimal:
        imports.append("from decimal import Decimal")
    imports.append("")

    pydantic_imports = ["BaseModel"]
    if needs_field:
        pydantic_imports.append("Field")
    imports.append(f"from pydantic import {', '.join(pydantic_imports)}")

    lines = imports + [
        "",
        "",
        f"class {pascal}Create(BaseModel):",
        *create_cols,
        "",
        "",
        f"class {pascal}Read(BaseModel):",
        *read_cols,
        "",
        '    model_config = {"from_attributes": True}',
    ]
    return "\n".join(lines) + "\n"


def gen_repository(table: TableInfo) -> str:
    pascal = to_pascal(table.name)
    return f"""from app.common.repository import BaseRepository

from .models import {pascal}


class {pascal}Repository(BaseRepository[{pascal}]):
    model = {pascal}
"""


def gen_service(table: TableInfo, all_table_names: set[str]) -> str:
    pascal = to_pascal(table.name)
    fk_refs = _fk_refs(table, all_table_names)

    imports = ["from app.common.exceptions import NotFoundError"]
    if fk_refs:
        for ref in fk_refs:
            ref_pascal = to_pascal(ref)
            imports.append(f"from app.features.{ref}.service import {ref_pascal}Service")
    imports.append("")
    imports.append(f"from .models import {pascal}")
    imports.append(f"from .repository import {pascal}Repository")
    imports.append(f"from .schemas import {pascal}Create, {pascal}Read")

    # constructor
    init_params = ["        self,", f"        repo: {pascal}Repository,"]
    init_body = ["        self._repo = repo"]
    for ref in fk_refs:
        ref_pascal = to_pascal(ref)
        ref_plural = ref + "s" if not ref.endswith("s") else ref
        init_params.append(f"        {ref_plural}: {ref_pascal}Service,")
        init_body.append(f"        self._{ref_plural} = {ref_plural}")

    # create method
    create_body = []
    for ref in fk_refs:
        ref_pascal = to_pascal(ref)
        ref_plural = ref + "s" if not ref.endswith("s") else ref
        # find columns that reference this table
        for col in table.columns:
            if col.name == f"{ref}_id":
                line = f"        await self._{ref_plural}.get_by_id(data.{col.name})"
                create_body.append(line + "  # 404 if missing")

    create_body.append(f"        entity = await self._repo.add({pascal}(**data.model_dump()))")
    create_body.append(f"        return {pascal}Read.model_validate(entity)")

    # list method — add filter params for FK-like columns
    fk_cols = [
        col
        for col in table.columns
        if col.name.endswith("_id") and not col.is_pk and col.name[:-3] in all_table_names
    ]

    if fk_cols:
        list_params = ["        self,", "        skip: int,", "        limit: int,"]
        for fc in fk_cols:
            list_params.append(f"        {fc.name}: str | None = None,")

        list_body = ["        where = []"]
        for fc in fk_cols:
            list_body.append(f"        if {fc.name}:")
            list_body.append(f"            where.append({pascal}.{fc.name} == {fc.name})")
        list_body.append("        rows = await self._repo.list(skip, limit, *where)")
        list_body.append(f"        return [{pascal}Read.model_validate(r) for r in rows]")

        list_method = f"""    async def list(
{chr(10).join(list_params)}
    ) -> list[{pascal}Read]:
{chr(10).join(list_body)}"""
    else:
        list_method = f"""    async def list(self, skip: int, limit: int) -> list[{pascal}Read]:
        return [{pascal}Read.model_validate(e) for e in await self._repo.list(skip, limit)]"""

    return f"""{chr(10).join(imports)}


class {pascal}Service:
    def __init__(
{chr(10).join(init_params)}
    ) -> None:
{chr(10).join(init_body)}

    async def create(self, data: {pascal}Create) -> {pascal}Read:
{chr(10).join(create_body)}

    async def get_by_id(self, entity_id: str) -> {pascal}Read:
        entity = await self._repo.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(f"{pascal} {{entity_id}} not found")
        return {pascal}Read.model_validate(entity)

{list_method}
"""


def gen_dependencies(table: TableInfo, all_table_names: set[str]) -> str:
    pascal = to_pascal(table.name)
    name = table.name
    fk_refs = _fk_refs(table, all_table_names)

    imports = [
        "from typing import Annotated",
        "",
        "from fastapi import Depends",
        "from sqlalchemy.ext.asyncio import AsyncSession",
        "",
    ]
    if fk_refs:
        for ref in fk_refs:
            ref_pascal = to_pascal(ref)
            imports.append(f"from app.features.{ref}.dependencies import get_{ref}_service")
            imports.append(f"from app.features.{ref}.service import {ref_pascal}Service")
    imports.append("from app.infra.dependencies import get_db")
    imports.append("")
    imports.append(f"from .repository import {pascal}Repository")
    imports.append(f"from .service import {pascal}Service")

    # get_repo
    repo_fn = f"""
def get_{name}_repo(db: Annotated[AsyncSession, Depends(get_db)]) -> {pascal}Repository:
    return {pascal}Repository(db)"""

    # get_service
    svc_params = [f"    repo: Annotated[{pascal}Repository, Depends(get_{name}_repo)],"]
    svc_args = ["repo"]
    for ref in fk_refs:
        ref_pascal = to_pascal(ref)
        ref_plural = ref + "s" if not ref.endswith("s") else ref
        dep = f"Annotated[{ref_pascal}Service, Depends(get_{ref}_service)]"
        svc_params.append(f"    {ref_plural}: {dep},")
        svc_args.append(ref_plural)

    svc_args_str = ", ".join(svc_args)
    svc_fn = f"""

def get_{name}_service(
{chr(10).join(svc_params)}
) -> {pascal}Service:
    return {pascal}Service({svc_args_str})
"""

    return "\n".join(imports) + "\n" + repo_fn + "\n" + svc_fn


def gen_router(table: TableInfo, all_table_names: set[str]) -> str:
    pascal = to_pascal(table.name)
    name = table.name
    kebab = to_kebab(name)
    fk_cols = [
        col
        for col in table.columns
        if col.name.endswith("_id") and not col.is_pk and col.name[:-3] in all_table_names
    ]

    # determine response codes
    has_unique = any(c.has_unique for c in table.columns) or table.unique_constraints
    has_fk = bool(fk_cols)

    err_404 = '{"model": ErrorResponse, "description": "Referenced entity not found"}'
    err_409 = '{"model": ErrorResponse, "description": "Already exists"}'
    post_responses = []
    if has_fk:
        post_responses.append(f"        404: {err_404}")
    if has_unique:
        post_responses.append(f"        409: {err_409}")

    post_resp_str = ""
    if post_responses:
        post_resp_str = "\n    responses={\n" + ",\n".join(post_responses) + ",\n    },"

    # list endpoint
    if fk_cols:
        list_params = ["    svc: Service,\n    page: PageParams,"]
        list_args = ["page.skip, page.limit"]
        for fc in fk_cols:
            list_params.append(f"    {fc.name}: str | None = None,")
            list_args.append(fc.name)
        list_params_str = "\n".join(list_params)
        list_args_str = ", ".join(list_args)

        list_fn = f"""@router.get("", response_model=list[{pascal}Read], summary="List {name}s")
async def list_{name}s(
{list_params_str}
) -> list[{pascal}Read]:
    return await svc.list({list_args_str})"""
    else:
        list_fn = f"""@router.get("", response_model=list[{pascal}Read], summary="List {name}s")
async def list_{name}s(svc: Service, page: PageParams) -> list[{pascal}Read]:
    return await svc.list(page.skip, page.limit)"""

    return f"""from typing import Annotated

from fastapi import APIRouter, Depends

from app.common.exceptions import ErrorResponse
from app.common.pagination import PageParams

from .dependencies import get_{name}_service
from .schemas import {pascal}Create, {pascal}Read
from .service import {pascal}Service

router = APIRouter(tags=["{kebab}"])

Service = Annotated[{pascal}Service, Depends(get_{name}_service)]


@router.post(
    "",
    response_model={pascal}Read,
    status_code=201,
    summary="Create a {name}",{post_resp_str}
)
async def create_{name}(data: {pascal}Create, svc: Service) -> {pascal}Read:
    return await svc.create(data)


{list_fn}


@router.get(
    "/{{{name}_id}}",
    response_model={pascal}Read,
    summary="Get a {name} by id",
    responses={{404: {{"model": ErrorResponse, "description": "Not found"}}}},
)
async def get_{name}({name}_id: str, svc: Service) -> {pascal}Read:
    return await svc.get_by_id({name}_id)
"""


def gen_test(table: TableInfo, all_table_names: set[str]) -> str:
    name = table.name
    kebab = to_kebab(name)

    # sample data for _create helper
    sample_fields: dict[str, str] = {}
    for col in table.columns:
        if col.name in ("id", "created_at", "updated_at"):
            continue
        m = map_column_type(col)
        if m.python_type == "str" and col.name.endswith("_id"):
            continue  # FK — handled separately in test
        if m.python_type == "str":
            if col.has_unique:
                sample_fields[col.name] = '"Test"'
            else:
                sample_fields[col.name] = '"Test"'
        elif m.python_type == "int":
            sample_fields[col.name] = "1"
        elif m.python_type == "Decimal":
            sample_fields[col.name] = '"10.00"'
        elif m.python_type == "float":
            sample_fields[col.name] = "1.0"
        elif m.python_type == "bool":
            sample_fields[col.name] = "true"
        elif m.python_type == "dict":
            sample_fields[col.name] = "{}"
        elif col.nullable or col.server_default:
            continue  # optional, skip from sample
        else:
            sample_fields[col.name] = '"test"'

    # keep only non-nullable required fields for minimal sample
    required_sample: dict[str, str] = {}
    for col in table.columns:
        if col.name in ("id", "created_at", "updated_at"):
            continue
        if (col.nullable or col.server_default is not None) and (
            col.name in sample_fields and not col.name.endswith("_id")
        ):
            continue  # skip optional from required sample
        if col.name in sample_fields:
            required_sample[col.name] = sample_fields[col.name]

    json_str = ", ".join(f'"{k}": {v}' for k, v in required_sample.items())

    # check if needs FK helpers
    fk_cols = [
        col
        for col in table.columns
        if col.name.endswith("_id") and not col.is_pk and col.name[:-3] in all_table_names
    ]

    helpers = []
    create_json_parts = [json_str] if json_str else []

    for fc in fk_cols:
        ref_name = fc.name[:-3]
        ref_kebab = to_kebab(ref_name)
        ref_var = f"{ref_name}_id"
        # add a helper to create the referenced entity
        # find the ref table's required fields
        helpers.append(f"""
async def _create_{ref_name}(client: AsyncClient) -> str:
    r = await client.post("/{ref_kebab}", json={{"name": "Test {to_pascal(ref_name)}"}})
    assert r.status_code == 201
    return r.json()["id"]
""")
        create_json_parts.append(f'"{fc.name}": {ref_var}')

    has_timestamps = _has_col(table, "created_at")

    lines = ["from httpx import AsyncClient"]
    for h in helpers:
        lines.append(h)

    # _create helper
    if fk_cols:
        fk_setup = []
        fk_params = []
        for fc in fk_cols:
            ref_name = fc.name[:-3]
            fk_setup.append(f"    {ref_name}_id = await _create_{ref_name}(client)")
            fk_params.append(f'"{fc.name}": {ref_name}_id')

        all_json = ", ".join([json_str] + fk_params) if json_str else ", ".join(fk_params)
        lines.append(f"""
async def _create(client: AsyncClient) -> str:
{chr(10).join(fk_setup)}
    r = await client.post("/{kebab}", json={{{all_json}}})
    assert r.status_code == 201
    return r.json()["id"]
""")
    else:
        lines.append(f"""
async def _create(client: AsyncClient) -> str:
    r = await client.post("/{kebab}", json={{{json_str}}})
    assert r.status_code == 201
    return r.json()["id"]
""")

    # CRUD test
    ts_assert = '\n    assert data["created_at"] is not None' if has_timestamps else ""
    lines.append(f"""
async def test_{name}_crud(client: AsyncClient) -> None:
    entity_id = await _create(client)
    data = (await client.get(f"/{kebab}/{{entity_id}}")).json(){ts_assert}
    assert len((await client.get("/{kebab}")).json()) >= 1
""")

    # 404 test
    lines.append(f"""
async def test_{name}_not_found(client: AsyncClient) -> None:
    assert (await client.get("/{kebab}/nope")).status_code == 404
""")

    return "\n".join(lines).lstrip("\n") + "\n"


# ── file writing ─────────────────────────────────────────────────────────────


def generate_slice(table: TableInfo, all_table_names: set[str]) -> list[str]:
    name = table.name
    feat_dir = PROJECT_ROOT / "app" / "features" / name
    test_file = PROJECT_ROOT / "tests" / f"test_{name}.py"

    files = {
        feat_dir / "__init__.py": "",
        feat_dir / "models.py": gen_models(table),
        feat_dir / "schemas.py": gen_schemas(table, all_table_names),
        feat_dir / "repository.py": gen_repository(table),
        feat_dir / "service.py": gen_service(table, all_table_names),
        feat_dir / "dependencies.py": gen_dependencies(table, all_table_names),
        feat_dir / "router.py": gen_router(table, all_table_names),
        test_file: gen_test(table, all_table_names),
    }

    written = []
    for path, content in files.items():
        rel = path.relative_to(PROJECT_ROOT)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"  {_green('✓')} {rel}")
        written.append(str(rel))
    return written


# ── auto-registration ────────────────────────────────────────────────────────


def _find_last_line_matching(lines: list[str], pattern: str) -> int:
    """Return the 0-based index of the last line matching pattern, or -1."""
    last = -1
    for i, line in enumerate(lines):
        if re.search(pattern, line):
            last = i
    return last


def register_slice(name: str) -> None:
    pascal = to_pascal(name)
    kebab = to_kebab(name)

    # 1. migrations/env.py — add model import
    env_path = PROJECT_ROOT / "migrations" / "env.py"
    env_lines = env_path.read_text(encoding="utf-8").splitlines(True)
    import_line = f"import app.features.{name}.models  # noqa: F401\n"
    if import_line.strip() not in [ln.strip() for ln in env_lines]:
        idx = _find_last_line_matching(
            [ln.rstrip("\n") for ln in env_lines], r"^import app\.features\.\w+\.models"
        )
        if idx >= 0:
            env_lines.insert(idx + 1, import_line)
            env_path.write_text("".join(env_lines), encoding="utf-8")
            print(f"  {_green('✓')} migrations/env.py — added model import")
        else:
            print(f"  {_red('✗')} migrations/env.py — could not find insertion point")
    else:
        print("  - migrations/env.py — already registered")

    # 2. tests/conftest.py — add model import
    conftest_path = PROJECT_ROOT / "tests" / "conftest.py"
    ct_lines = conftest_path.read_text(encoding="utf-8").splitlines(True)
    if import_line.strip() not in [ln.strip() for ln in ct_lines]:
        idx = _find_last_line_matching(
            [ln.rstrip("\n") for ln in ct_lines], r"^import app\.features\.\w+\.models"
        )
        if idx >= 0:
            ct_lines.insert(idx + 1, import_line)
            conftest_path.write_text("".join(ct_lines), encoding="utf-8")
            print(f"  {_green('✓')} tests/conftest.py — added model import")
        else:
            print(f"  {_red('✗')} tests/conftest.py — could not find insertion point")
    else:
        print("  - tests/conftest.py — already registered")

    # 3. app/main.py — router import, include_router, OPENAPI_TAGS
    main_path = PROJECT_ROOT / "app" / "main.py"
    main_text = main_path.read_text(encoding="utf-8")
    main_lines = main_text.splitlines(True)
    plain_lines = [ln.rstrip("\n") for ln in main_lines]

    router_import = f"from app.features.{name}.router import router as {name}_router\n"
    if router_import.strip() not in [ln.strip() for ln in main_lines]:
        pat = r"^from app\.features\.\w+\.router import router"
        idx = _find_last_line_matching(plain_lines, pat)
        if idx >= 0:
            main_lines.insert(idx + 1, router_import)
            plain_lines = [ln.rstrip("\n") for ln in main_lines]
            print(f"  {_green('✓')} app/main.py — added router import")

    # include_router
    include_line = f'    app.include_router({name}_router, prefix="/{kebab}")\n'
    if include_line.strip() not in [ln.strip() for ln in main_lines]:
        idx = _find_last_line_matching(plain_lines, r"app\.include_router\(")
        if idx >= 0:
            main_lines.insert(idx + 1, include_line)
            plain_lines = [ln.rstrip("\n") for ln in main_lines]
            print(f"  {_green('✓')} app/main.py — added include_router")

    # OPENAPI_TAGS
    tag_entry = f'    {{"name": "{kebab}", "description": "{pascal} management"}},'
    if tag_entry.strip().rstrip(",") not in main_text:
        idx = _find_last_line_matching(plain_lines, r'^\s+\{"name":')
        if idx >= 0:
            main_lines.insert(idx + 1, tag_entry + "\n")
            print(f"  {_green('✓')} app/main.py — added OPENAPI_TAGS entry")

    main_path.write_text("".join(main_lines), encoding="utf-8")


# ── main ─────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Scaffold slices from database tables")
    parser.add_argument("tables", nargs="*", help="Table names to scaffold")
    parser.add_argument("--all", action="store_true", help="Scaffold all tables")
    parser.add_argument("--force", action="store_true", help="Overwrite existing slices")
    args = parser.parse_args()

    # list mode
    if not args.tables and not args.all:
        tables = asyncio.run(introspect(None))
        if not tables:
            print("No tables found (excluding alembic_version).")
            return
        print(_bold("Available tables:"))
        for t in tables:
            col_count = len(t.columns)
            print(f"  {t.name} ({col_count} columns)")
        print("\nRun with table names or --all to scaffold.")
        return

    # scaffold mode
    table_names = None if args.all else args.tables
    tables = asyncio.run(introspect(table_names))

    if not tables:
        print("No tables to scaffold.")
        return

    all_table_names = {t.name for t in tables}

    generated = []
    for table in tables:
        feat_dir = PROJECT_ROOT / "app" / "features" / table.name
        if feat_dir.exists() and not args.force:
            print(_red(f"Skipping {table.name}: already exists (use --force)"))
            continue

        print(_bold(f"\n==> Scaffolding: {table.name}"))
        generate_slice(table, all_table_names)
        register_slice(table.name)
        generated.append(table.name)

    if generated:
        print(f"\n{_green(f'Done — {len(generated)} slice(s) scaffolded and registered.')}")


if __name__ == "__main__":
    os.chdir(PROJECT_ROOT)
    sys.path.insert(0, str(PROJECT_ROOT))
    main()
