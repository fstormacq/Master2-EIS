#!/usr/bin/env python3
"""Step 1.3: extract the physical schema (PS) of the studied tables from the
restored seed dump, and generate a DDL that DB-Main can import.

Input: the PostgreSQL catalogue of the database restored by restore_dump.sh
(container ps-check, or $PS_CONTAINER). Everything is read from the catalogue (pg_catalog and
information_schema), never from the text of the dump: the COPY blocks of the
dump contain DDL strings that a regex would take for real definitions.

Output (in --out, default 01-schema-reconstruction/physical-schema/):

  columns.csv            one row per column (type, nullability, default)
  primary_keys.csv       one row per column of a PRIMARY KEY, UNIQUE constraint
                         or unique index (column "kind")
  foreign_keys.csv       one row per column of a declared FK, with "internal"
                         (target in the subset), ON DELETE/UPDATE, deferrable.
                         Ground truth for the FK inference of step 1.4.
  indexes.csv            one row per column of an index (PK indexes included)
  check_constraints.csv  one row per CHECK constraint
  ps_dbmain.sql          DDL of the studied tables with the internal FK
  ps_dbmain_nofk.sql     same DDL without any FK (blind FK inference)
  ps_dbmain_with_stubs.sql  same DDL with all FK, plus one stub table (primary
                         key only) per table outside the subset that is the
                         target of an FK
  ps_dbmain_test_a_asset.sql  A_ASSET only, to test the import in DB-Main
  ps_dbmain_import.sql   same DDL as ps_dbmain.sql, with the column names
                         reserved by DB-Main (TEXT) between double quotes:
                         the file to import into DB-Main

The five DDL files come from the same function, ddl(), which works on the rows
written to the CSV files (not on the catalogue). The DDL is plain SQL for
DB-Main (File > Extract > SQL): upper-case names, no schema prefix, standard
types (NUMERIC, VARCHAR, CHAR, TIMESTAMP), no DEFAULT (PostgreSQL casts such as
NULL::numeric), FK as ALTER TABLE at the end without DEFERRABLE / ON DELETE
(both stay in foreign_keys.csv), CHECK rewritten as COL IN ('Y','N'), and the
unique index of A_ASSET written as a UNIQUE constraint so that DB-Main shows it
as a secondary identifier.

Checks (the script stops with exit code 2 and a message if one fails, and
then writes nothing: the files of --out stay as they were):

  - every table of the list exists in the schema adempiere;
  - for each table, the columns of the database are the COLUMNNAME_* constants
    of I_<Table>.java minus the virtual columns (AD_Column.ColumnSQL not NULL,
    read from the database);
  - the counts of the reference version 4ae098f (22 tables, 704 columns,
    22 PK, 96 FK of which 36 internal, 57 CHECK, 1 unique index); disable with
    --no-expected to run on another version (bonus A);
  - no PostgreSQL syntax ("::", "ANY (", "adempiere.") left in the DDL;
  - each DDL file loads without error in an empty database (created and
    dropped on the same server); disable with --no-ddl-check.

A primary key that is not on <TABLE>_ID is reported with a "note:" line but is
not an error (A_ASSET_INFO_OTH at 4ae098f, see the README).

Usage (from the repository root, after tools/physical_schema/restore_dump.sh):
    uv run tools/physical_schema/extract_ps.py
    uv run tools/physical_schema/extract_ps.py --checks drop    # CHECK left out of the DDL
or with plain Python (3.9 or later): python3 tools/physical_schema/extract_ps.py

--psql gives the command that runs psql on the restored database (default:
psql in the container $PS_CONTAINER, ps-check by default, the variable read by
restore_dump.sh). For a local server, e.g.:
    --psql "psql -h localhost -p 5432 -U postgres -d adempiere"

Only the Python standard library is used. psql must support --csv (12+).

Author: Claude Opus 5.5 (AI-generated), 29.11.2026. To be reviewed by the group.
Prompt, model and checks: AI_USAGE.md, section "1.3 Physical schema extraction".
Commands and expected results: REPRODUCE.md, section 1.3.
"""

import argparse
import csv
import io
import os
import re
import shlex
import subprocess
import sys

DEFAULT_TABLES = "database-scope/studied-tables.txt"
DEFAULT_OUT = "01-schema-reconstruction/physical-schema"
# Same container as restore_dump.sh: both scripts read PS_CONTAINER.
DEFAULT_PSQL = f"docker exec -i {os.environ.get('PS_CONTAINER', 'ps-check')} psql -U postgres -d adempiere"
DEFAULT_MODELS = "target/base/src/org/adempiere/core/domains/models"
SCHEMA = "adempiere"
TEST_TABLE = "A_ASSET"
DDL_CHECK_DB = "ps_ddl_check"

# Reference values for ADempiere 4ae098f (ROADMAP_PS.md, "Valeurs attendues").
EXPECTED = {
    "tables": 22,
    "columns": 704,
    "primary keys": 22,
    "unique constraints": 0,
    "unique indexes": 1,
    "foreign keys": 96,
    "internal foreign keys": 36,
    "check constraints": 57,
}

FK_ACTIONS = {"a": "NO ACTION", "r": "RESTRICT", "c": "CASCADE", "n": "SET NULL", "d": "SET DEFAULT"}
FK_MATCH = {"s": "SIMPLE", "f": "FULL", "p": "PARTIAL"}


class CheckError(Exception):
    """A check failed: the output cannot be trusted."""


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------

def read_table_names(path):
    """Table names of the studied subset, upper case (comments, also at end of line, and blank lines skipped)."""
    with open(path, encoding="utf-8") as f:
        names = (l.split("#")[0].strip() for l in f)
        return [n.upper() for n in names if n]


class Psql:
    """Runs SQL through psql and returns the rows as dicts (psql --csv)."""

    def __init__(self, command):
        self.command = shlex.split(command)

    def run(self, sql, tables=(), csv_out=True, stdin_prefix=""):
        args = self.command + ["-X", "-q", "-v", "ON_ERROR_STOP=1",
                               "-v", "tables=" + ",".join(t.lower() for t in tables)]
        if csv_out:
            args.append("--csv")
        args += ["-f", "-"]
        try:
            p = subprocess.run(args, input=stdin_prefix + sql, capture_output=True,
                               text=True, encoding="utf-8")
        except FileNotFoundError as e:
            raise CheckError(f"cannot run {self.command[0]!r}: {e}") from e
        if p.returncode != 0:
            raise CheckError(f"psql failed (exit {p.returncode}):\n{p.stderr.strip()}")
        if not csv_out:
            return p.stdout
        return list(csv.DictReader(io.StringIO(p.stdout)))


# All queries take the table list as the psql variable :'tables' (lower case,
# comma-separated) and sort their result, so that two runs give identical files.
IN_TABLES = "r.relname = ANY (string_to_array(:'tables', ','))"
FROM_TABLES = f"""
FROM pg_class r JOIN pg_namespace n ON n.oid = r.relnamespace AND n.nspname = '{SCHEMA}'
"""

SQL_TABLES = f"""
SELECT upper(r.relname) AS table_name {FROM_TABLES}
WHERE r.relkind = 'r' AND {IN_TABLES} ORDER BY 1;
"""

SQL_COLUMNS = f"""
SELECT upper(c.table_name) AS table_name, c.ordinal_position, upper(c.column_name) AS column_name,
       c.data_type, c.character_maximum_length, c.numeric_precision, c.numeric_scale,
       c.is_nullable, c.column_default
FROM information_schema.columns c
WHERE c.table_schema = '{SCHEMA}' AND c.table_name = ANY (string_to_array(:'tables', ','))
ORDER BY 1, 2;
"""

# PRIMARY KEY and UNIQUE constraints, plus unique indexes that do not back a
# PRIMARY KEY, UNIQUE or EXCLUDE constraint of their own table. The filter on
# contype matters: an FK also has an index in conindid, the index of the key it
# references. There is no UNIQUE constraint in the dump, but there is a unique
# index on A_ASSET(AD_CLIENT_ID, VALUE).
SQL_KEYS = f"""
SELECT upper(r.relname) AS table_name, upper(c.conname) AS constraint_name,
       CASE c.contype WHEN 'p' THEN 'PRIMARY KEY' ELSE 'UNIQUE' END AS kind,
       k.pos AS position, upper(a.attname) AS column_name
{FROM_TABLES}
JOIN pg_constraint c ON c.conrelid = r.oid AND c.contype IN ('p', 'u')
CROSS JOIN LATERAL unnest(c.conkey) WITH ORDINALITY AS k(attnum, pos)
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum
WHERE {IN_TABLES}
UNION ALL
SELECT upper(r.relname), upper(i.relname), 'UNIQUE INDEX', k.pos, upper(a.attname)
{FROM_TABLES}
JOIN pg_index x ON x.indrelid = r.oid AND x.indisunique
JOIN pg_class i ON i.oid = x.indexrelid
CROSS JOIN LATERAL unnest(x.indkey::int2[]) WITH ORDINALITY AS k(attnum, pos)
LEFT JOIN pg_attribute a ON a.attrelid = x.indrelid AND a.attnum = k.attnum
WHERE {IN_TABLES}
  AND NOT EXISTS (SELECT 1 FROM pg_constraint pc
                  WHERE pc.conrelid = x.indrelid AND pc.conindid = x.indexrelid
                    AND pc.contype IN ('p', 'u', 'x'))
ORDER BY 1, 3, 2, 4;
"""

# conkey and confkey are unnested together to keep the column pairs in order.
SQL_FOREIGN_KEYS = f"""
SELECT upper(r.relname) AS table_name, upper(c.conname) AS constraint_name, k.pos AS position,
       upper(a.attname) AS column_name, upper(f.relname) AS ref_table, upper(fa.attname) AS ref_column,
       fn.nspname AS ref_schema,
       f.relname = ANY (string_to_array(:'tables', ',')) AS internal,
       c.confdeltype, c.confupdtype, c.confmatchtype, c.condeferrable, c.condeferred
{FROM_TABLES}
JOIN pg_constraint c ON c.conrelid = r.oid AND c.contype = 'f'
JOIN pg_class f ON f.oid = c.confrelid
JOIN pg_namespace fn ON fn.oid = f.relnamespace
CROSS JOIN LATERAL unnest(c.conkey, c.confkey) WITH ORDINALITY AS k(attnum, ref_attnum, pos)
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum
JOIN pg_attribute fa ON fa.attrelid = c.confrelid AND fa.attnum = k.ref_attnum
WHERE {IN_TABLES}
ORDER BY 1, 2, 3;
"""

SQL_CHECKS = f"""
SELECT upper(r.relname) AS table_name, upper(c.conname) AS constraint_name,
       (SELECT string_agg(upper(a.attname), ';' ORDER BY k.pos)
        FROM unnest(c.conkey) WITH ORDINALITY AS k(attnum, pos)
        JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum) AS column_names,
       pg_get_constraintdef(c.oid) AS definition
{FROM_TABLES}
JOIN pg_constraint c ON c.conrelid = r.oid AND c.contype = 'c'
WHERE {IN_TABLES}
ORDER BY 1, 2;
"""

SQL_INDEXES = f"""
SELECT upper(r.relname) AS table_name, upper(i.relname) AS index_name, k.pos AS position,
       upper(a.attname) AS column_name, x.indisunique AS is_unique, x.indisprimary AS is_primary,
       upper(pc.conname) AS constraint_name, am.amname AS method,
       x.indpred IS NOT NULL AS is_partial
{FROM_TABLES}
JOIN pg_index x ON x.indrelid = r.oid
JOIN pg_class i ON i.oid = x.indexrelid
JOIN pg_am am ON am.oid = i.relam
CROSS JOIN LATERAL unnest(x.indkey::int2[]) WITH ORDINALITY AS k(attnum, pos)
LEFT JOIN pg_attribute a ON a.attrelid = x.indrelid AND a.attnum = k.attnum
LEFT JOIN pg_constraint pc ON pc.conrelid = x.indrelid AND pc.conindid = x.indexrelid
                          AND pc.contype IN ('p', 'u', 'x')  -- a self-referencing FK has the PK index as conindid
WHERE {IN_TABLES}
ORDER BY 1, 2, 3;
"""

# Columns of the application dictionary computed by an SQL expression: they
# have a COLUMNNAME_* constant in I_<Table>.java but no physical column.
SQL_VIRTUAL = f"""
SELECT upper(t.tablename) AS table_name, upper(c.columnname) AS column_name
FROM {SCHEMA}.ad_column c JOIN {SCHEMA}.ad_table t USING (ad_table_id)
WHERE lower(t.tablename) = ANY (string_to_array(:'tables', ',')) AND c.columnsql IS NOT NULL
ORDER BY 1, 2;
"""


def as_bool(v):
    return {"t": True, "f": False, "": None}[v]


def as_int(v):
    return int(v) if v != "" else None


def fetch(psql, tables):
    """Reads the catalogue. Returns a dict of lists of rows (dicts), one per CSV."""
    lower = [t.lower() for t in tables]
    found = [r["table_name"] for r in psql.run(SQL_TABLES, lower)]
    missing = [t for t in tables if t not in found]
    if missing:
        raise CheckError(f"table(s) not found in schema {SCHEMA}: {', '.join(missing)}")

    columns = psql.run(SQL_COLUMNS, lower)
    for c in columns:
        for k in ("ordinal_position", "character_maximum_length", "numeric_precision", "numeric_scale"):
            c[k] = as_int(c[k])
        c["is_nullable"] = c["is_nullable"] == "YES"

    keys = psql.run(SQL_KEYS, lower)
    for k in keys:
        k["position"] = int(k["position"])
        if not k["column_name"]:
            raise CheckError(f"unique index {k['constraint_name']} on {k['table_name']} has an expression column")

    fks = psql.run(SQL_FOREIGN_KEYS, lower)
    for f in fks:
        f["position"] = int(f["position"])
        f["internal"] = as_bool(f["internal"])
        f["on_delete"] = FK_ACTIONS[f.pop("confdeltype")]
        f["on_update"] = FK_ACTIONS[f.pop("confupdtype")]
        f["match"] = FK_MATCH[f.pop("confmatchtype")]
        f["deferrable"] = as_bool(f.pop("condeferrable"))
        f["initially_deferred"] = as_bool(f.pop("condeferred"))
        if f.pop("ref_schema") != SCHEMA:
            raise CheckError(f"FK {f['constraint_name']} references a table outside schema {SCHEMA}")

    checks = psql.run(SQL_CHECKS, lower)
    for c in checks:
        c["ddl_definition"] = ddl_check(c)

    indexes = psql.run(SQL_INDEXES, lower)
    for i in indexes:
        i["position"] = int(i["position"])
        for k in ("is_unique", "is_primary", "is_partial"):
            i[k] = as_bool(i[k])
        if not i["column_name"]:
            raise CheckError(f"index {i['index_name']} on {i['table_name']} has an expression column")

    # Target tables of the external FK: their columns and keys, for the stubs.
    ext = sorted({f["ref_table"] for f in fks if not f["internal"]})
    ext_lower = [t.lower() for t in ext]
    ext_columns = psql.run(SQL_COLUMNS, ext_lower) if ext else []
    for c in ext_columns:
        for k in ("ordinal_position", "character_maximum_length", "numeric_precision", "numeric_scale"):
            c[k] = as_int(c[k])
    ext_keys = psql.run(SQL_KEYS, ext_lower) if ext else []

    virtual = psql.run(SQL_VIRTUAL, lower)

    return {
        "columns": columns, "keys": keys, "fks": fks, "checks": checks, "indexes": indexes,
        "ext_columns": ext_columns, "ext_keys": ext_keys, "virtual": virtual,
    }


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------

CSV_FIELDS = {
    "columns.csv": ("columns", ["table_name", "ordinal_position", "column_name", "data_type",
                                "character_maximum_length", "numeric_precision", "numeric_scale",
                                "is_nullable", "column_default"]),
    "primary_keys.csv": ("keys", ["table_name", "constraint_name", "kind", "position", "column_name"]),
    "foreign_keys.csv": ("fks", ["table_name", "constraint_name", "position", "column_name",
                                 "ref_table", "ref_column", "internal", "on_delete", "on_update",
                                 "match", "deferrable", "initially_deferred"]),
    "indexes.csv": ("indexes", ["table_name", "index_name", "position", "column_name", "is_unique",
                                "is_primary", "constraint_name", "method", "is_partial"]),
    "check_constraints.csv": ("checks", ["table_name", "constraint_name", "column_names",
                                         "definition", "ddl_definition"]),
}


def csv_value(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return v


def write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields)
        for r in rows:
            w.writerow([csv_value(r[k]) for k in fields])


# --------------------------------------------------------------------------
# DDL for DB-Main
# --------------------------------------------------------------------------

def ddl_type(c):
    """PostgreSQL type (information_schema fields) -> standard SQL type. Unknown type = error."""
    t, n, p, s = (c["data_type"], c["character_maximum_length"],
                  c["numeric_precision"], c["numeric_scale"])
    where = f"{c['table_name']}.{c['column_name']}"
    if t == "numeric":
        if p is None:
            return "NUMERIC"
        return f"NUMERIC({p})" if s == 0 else f"NUMERIC({p},{s})"
    if t == "character varying" and n is not None:
        return f"VARCHAR({n})"
    if t == "character" and n is not None:
        return f"CHAR({n})"
    if t == "timestamp without time zone":
        return "TIMESTAMP"
    raise CheckError(f"no DDL mapping for type {t!r} (length {n}) of {where}")


CHECK_IN = re.compile(r"^CHECK \(\((\w+) = ANY \(ARRAY\[(.+)\]\)\)\)$")
CHECK_ITEM = re.compile(r"^'((?:[^']|'')*)'::(?:bpchar|character varying|text)$")


def ddl_check(c):
    """pg_get_constraintdef() output -> CHECK (COL IN (...)). Unknown form = error.

    The input is the definition normalised by PostgreSQL, not the text of the dump."""
    m = CHECK_IN.match(c["definition"])
    if not m:
        raise CheckError(f"CHECK {c['constraint_name']} has an unsupported form: {c['definition']}")
    items = []
    for item in m.group(2).split(", "):
        im = CHECK_ITEM.match(item)
        if not im:
            raise CheckError(f"CHECK {c['constraint_name']}: unsupported value {item!r}")
        items.append(f"'{im.group(1)}'")
    return f"CHECK ({m.group(1).upper()} IN ({','.join(items)}))"

# Column names that DB-Main does not accept unquoted: TEXT is a type name for its
# SQL parser, which then loses the rest of the table (its columns, primary key and
# the FK towards it). Found by testing the import in DB-Main (17.12.2026).
# SQLInspect has the opposite problem: it loses "TEXT" between double quotes and
# every column after it (test of 17.12.2026). So only ps_dbmain_import.sql quotes
# these names; the other DDL files, read by SQLInspect, keep them unquoted.
DBMAIN_RESERVED = {"TEXT"}


def ident(name):
    """Column name for the DDL, between double quotes if DB-Main reserves it."""
    return f'"{name}"' if name.upper() in DBMAIN_RESERVED else name

def group(rows, *keys):
    """Groups sorted rows by the given keys, keeping their order."""
    out = {}
    for r in rows:
        out.setdefault(tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]], []).append(r)
    return out


def ddl(ps, tables, fk_scope, checks, stubs=False, title="", commit="unknown", quote=False):
    """Builds the DDL of `tables` from the extracted rows.

    fk_scope: "none", "internal" (target among `tables`) or "all" (needs stubs).
    checks:   "rewrite" (COL IN (...)) or "drop".
    stubs:    add a table with its primary key only for each external FK target.
    quote:    write the names of DBMAIN_RESERVED between double quotes (DB-Main import)."""
    col = ident if quote else (lambda name: name)
    tables = sorted(tables)
    in_set = set(tables)
    cols = group([c for c in ps["columns"] if c["table_name"] in in_set], "table_name")
    keys = group([k for k in ps["keys"] if k["table_name"] in in_set], "table_name")
    chks = group([c for c in ps["checks"] if c["table_name"] in in_set], "table_name")
    fks = [f for f in ps["fks"] if f["table_name"] in in_set]
    if fk_scope == "none":
        fks = []
    elif fk_scope == "internal":
        fks = [f for f in fks if f["ref_table"] in in_set]
    elif not stubs:
        raise ValueError("fk_scope='all' needs stubs=True, otherwise the DDL does not load")

    out = [
        f"-- {title}",
        "-- Generated by tools/physical_schema/extract_ps.py from the PostgreSQL catalogue of the",
        f"-- restored seed dump (target/data/seed/Adempiere_pg.jar, ADempiere {commit}). Do not edit.",
        "-- Defaults, ON DELETE and DEFERRABLE are left out: see columns.csv and foreign_keys.csv.",
        "",
    ]

    for t in tables:
        lines = []
        for c in cols[t]:
            lines.append(f"  {col(c['column_name'])} {ddl_type(c)}" + ("" if c["is_nullable"] else " NOT NULL"))
        for name, rows in group(keys.get(t, []), "constraint_name").items():
            kind = "PRIMARY KEY" if rows[0]["kind"] == "PRIMARY KEY" else "UNIQUE"
            lines.append(f"  CONSTRAINT {name} {kind} ({', '.join(col(r['column_name']) for r in rows)})")
        if checks == "rewrite":
            for c in chks.get(t, []):
                lines.append(f"  CONSTRAINT {c['constraint_name']} {c['ddl_definition']}")
        out += [f"CREATE TABLE {t} (", ",\n".join(lines), ");", ""]

    if stubs:
        ext = sorted({f["ref_table"] for f in fks if f["ref_table"] not in in_set})
        ecols = group(ps["ext_columns"], "table_name", "column_name")
        ekeys = group([k for k in ps["ext_keys"] if k["kind"] == "PRIMARY KEY"], "table_name")
        if ext:
            out += ["-- Stub tables: outside the studied subset, only their primary key, so that",
                    "-- the FK towards them can be declared.", ""]
        for t in ext:
            pk = ekeys.get(t)
            if not pk:
                raise CheckError(f"stub {t}: no primary key")
            pk_cols = [k["column_name"] for k in pk]
            refs = {tuple(r["ref_column"] for r in rows)
                    for (_, _), rows in group([f for f in fks if f["ref_table"] == t],
                                              "table_name", "constraint_name").items()}
            if refs != {tuple(pk_cols)}:
                raise CheckError(f"stub {t}: FK reference {refs}, not the primary key {pk_cols}")
            lines = [f"  {k} {ddl_type(ecols[(t, k)][0])} NOT NULL" for k in pk_cols]
            lines.append(f"  CONSTRAINT {pk[0]['constraint_name']} PRIMARY KEY ({', '.join(pk_cols)})")
            out += [f"CREATE TABLE {t} (", ",\n".join(lines), ");", ""]

    if fks:
        out += ["-- Foreign keys", ""]
        for (t, name), rows in group(fks, "table_name", "constraint_name").items():
            out.append(f"ALTER TABLE {t} ADD CONSTRAINT {name} FOREIGN KEY "
                       f"({', '.join(col(r['column_name']) for r in rows)}) REFERENCES {rows[0]['ref_table']} "
                       f"({', '.join(col(r['ref_column']) for r in rows)});")
        out.append("")

    text = "\n".join(out)
    for bad in ("::", "ANY (", f"{SCHEMA}.", f"{SCHEMA.upper()}."):
        if bad in text:
            raise CheckError(f"PostgreSQL syntax {bad!r} left in the DDL ({title})")
    return text


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def java_columns(models_dir, table):
    """COLUMNNAME_* constants of I_<Table>.java (file names are mixed case)."""
    target = f"i_{table.lower()}.java"
    if not os.path.isdir(models_dir):
        raise CheckError(f"{models_dir} not found (is the submodule checked out? "
                         "git submodule update --init), or use --no-java-check")
    for name in os.listdir(models_dir):
        if name.lower() == target:
            with open(os.path.join(models_dir, name), encoding="utf-8") as f:
                return {v.upper() for v in re.findall(r'COLUMNNAME_\w+\s*=\s*"([^"]+)"', f.read())}
    raise CheckError(f"I_{table}.java not found in {models_dir}")


def check_java(ps, tables, models_dir):
    """Columns of the database = Java constants minus virtual columns, for each table."""
    db = group(ps["columns"], "table_name")
    virtual = group(ps["virtual"], "table_name")
    n_java = 0
    for t in tables:
        java = java_columns(models_dir, t)
        n_java += len(java)
        v = {r["column_name"] for r in virtual.get(t, [])}
        cols = {c["column_name"] for c in db.get(t, [])}
        if cols != java - v:
            raise CheckError(f"{t}: columns differ from I_{t}.java minus virtual columns\n"
                             f"  only in the database: {sorted(cols - (java - v))}\n"
                             f"  only in Java: {sorted((java - v) - cols)}")
        if v & cols:
            raise CheckError(f"{t}: virtual column(s) that exist physically: {sorted(v & cols)}")
    return n_java, len(ps["virtual"])


def counts(ps, tables):
    keys = ps["keys"]
    distinct = lambda rows: len({(r["table_name"], r["constraint_name"]) for r in rows})
    fks = ps["fks"]
    return {
        "tables": len(tables),
        "columns": len(ps["columns"]),
        "primary keys": distinct([k for k in keys if k["kind"] == "PRIMARY KEY"]),
        "unique constraints": distinct([k for k in keys if k["kind"] == "UNIQUE"]),
        "unique indexes": distinct([k for k in keys if k["kind"] == "UNIQUE INDEX"]),
        "foreign keys": distinct(fks),
        "internal foreign keys": distinct([f for f in fks if f["internal"]]),
        "check constraints": len(ps["checks"]),
    }


def check_ddl_loads(psql, files):
    """Loads each DDL file in an empty database on the same server."""
    psql.run(f"DROP DATABASE IF EXISTS {DDL_CHECK_DB}; CREATE DATABASE {DDL_CHECK_DB};", csv_out=False)
    try:
        for path, text in files:
            reset = f"\\connect {DDL_CHECK_DB}\nDROP SCHEMA public CASCADE;\nCREATE SCHEMA public;\n"
            try:
                psql.run(text, csv_out=False, stdin_prefix=reset)
            except CheckError as e:
                raise CheckError(f"{path} does not load in an empty database: {e}") from e
    finally:
        psql.run(f"DROP DATABASE IF EXISTS {DDL_CHECK_DB};", csv_out=False)


def submodule_commit():
    try:
        return subprocess.run(["git", "-C", "target", "rev-parse", "--short=7", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


# --------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", default=DEFAULT_TABLES, help="list of studied tables (default: %(default)s)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="output directory (default: %(default)s)")
    ap.add_argument("--psql", default=DEFAULT_PSQL, help="command that runs psql on the restored database (default: %(default)s)")
    ap.add_argument("--models", default=DEFAULT_MODELS, help="directory of the I_*.java interfaces (default: %(default)s)")
    ap.add_argument("--checks", choices=("rewrite", "drop"), default="rewrite",
                    help="CHECK constraints in the DDL: rewritten as COL IN (...) or left out (default: %(default)s)")
    ap.add_argument("--no-expected", action="store_true", help="do not compare the counts with the values of 4ae098f")
    ap.add_argument("--no-java-check", action="store_true", help="do not compare the columns with I_*.java")
    ap.add_argument("--no-ddl-check", action="store_true", help="do not load the generated DDL in an empty database")
    args = ap.parse_args()

    try:
        tables = read_table_names(args.tables)
        if len(set(tables)) != len(tables):
            raise CheckError(f"duplicate table name in {args.tables}")
        psql = Psql(args.psql)
        ps = fetch(psql, tables)

        n = counts(ps, tables)
        for k, v in n.items():
            print(f"{k:>22}: {v}" + ("" if args.no_expected else f"  (expected {EXPECTED[k]})"))
        if not args.no_expected:
            diff = {k: (n[k], EXPECTED[k]) for k in EXPECTED if n[k] != EXPECTED[k]}
            if diff:
                raise CheckError(f"counts differ from the reference values (found, expected): {diff}")
        ext = {f["ref_table"] for f in ps["fks"] if not f["internal"]}
        print(f"{'external FK targets':>22}: {len(ext)} tables")
        # Not an error: reported because H1 (step 1.4) assumes PK = <TABLE>_ID.
        # At 4ae098f: A_ASSET_INFO_OTH, whose PK is AD_CLIENT_ID (README, section 1.3).
        pks = group([k for k in ps["keys"] if k["kind"] == "PRIMARY KEY"], "table_name")
        for t, rows in pks.items():
            cols = [r["column_name"] for r in rows]
            if cols != [f"{t}_ID"]:
                print(f"note: primary key of {t} is ({', '.join(cols)}), not {t}_ID")

        if not args.no_java_check:
            n_java, n_virtual = check_java(ps, tables, args.models)
            print(f"Java check: {n_java} COLUMNNAME_* constants - {n_virtual} virtual columns"
                  f" = {n_java - n_virtual} columns in the database: ok")

        # Nothing is written before every check has passed: the DDL is built and
        # loaded in an empty database first, then the CSV and DDL files are
        # written together. A failed run leaves the previous, consistent set of
        # files untouched (no new CSV next to a stale DDL).
        commit = submodule_commit()
        n_tables = len(tables)
        # Last field: quote the names of DBMAIN_RESERVED (only for the DB-Main import).
        variants = [
            ("ps_dbmain.sql", tables, "internal", False,
             f"Physical schema of the {n_tables} studied tables, with the FK between them", False),
            ("ps_dbmain_nofk.sql", tables, "none", False,
             f"Physical schema of the {n_tables} studied tables, without FK (blind FK inference)", False),
            ("ps_dbmain_with_stubs.sql", tables, "all", True,
             f"Physical schema of the {n_tables} studied tables, all FK, with stub tables for external targets", False),
        ]
        if TEST_TABLE in tables:
            variants.append(("ps_dbmain_test_a_asset.sql", [TEST_TABLE], "internal", False,
                             f"Test file: {TEST_TABLE} only, for the DB-Main import", False))
        variants.append(("ps_dbmain_import.sql", tables, "internal", False,
                         f"Physical schema of the {n_tables} studied tables, with the FK between them, "
                         "for the import into DB-Main (TEXT between double quotes)", True))
        ddl_files = [(os.path.join(args.out, name), ddl(ps, tbls, scope, args.checks, stubs, title, commit, quote))
                     for name, tbls, scope, stubs, title, quote in variants]
        for path, text in ddl_files:
            print(f"{path}: {text.count('CREATE TABLE ')} CREATE TABLE, "
                  f"{text.count(' FOREIGN KEY ')} FOREIGN KEY, {text.count(' CHECK (')} CHECK")

        if not args.no_ddl_check:
            check_ddl_loads(psql, ddl_files)
            print(f"DDL check: the {len(ddl_files)} files load in an empty database: ok")

        # Every check passed: write the files.
        os.makedirs(args.out, exist_ok=True)
        for name, (key, fields) in CSV_FIELDS.items():
            write_csv(os.path.join(args.out, name), ps[key], fields)
        for path, text in ddl_files:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        print(f"written: {len(CSV_FIELDS)} CSV and {len(ddl_files)} DDL files in {args.out}")
    except CheckError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"ERROR: {e} (the default paths are relative: run the script from the repository root)",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
