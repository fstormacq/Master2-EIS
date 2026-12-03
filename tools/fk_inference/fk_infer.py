#!/usr/bin/env python3
"""Step 1.4: infer the foreign keys (FK) of the studied tables with heuristics,
measure their precision and recall against the declared FKs, and list the
candidate implicit FKs.

Plan, decisions and expected values: 01-schema-reconstruction/
foreign-key-inference/ROADMAP_FK.md (steps A to E; step F, the verdict on the
implicit FKs, is done by hand).

Inputs (step A). The text of the dump is never read.

  database-scope/studied-tables.txt           the 22 studied tables
  physical-schema/columns.csv                 columns and types (step 1.3)
  physical-schema/primary_keys.csv            primary keys (step 1.3)
  physical-schema/foreign_keys.csv            declared FKs = ground truth,
                                              read only for the evaluation
  restored database (container ps-check)      every table of the schema and its
                                              primary key; the dictionary
                                              (AD_TABLE, AD_COLUMN, AD_REF_TABLE)
                                              for H4; the data for step E
  ADempiere sources (target/, optional)       code evidence of step E

Heuristics (steps B and C). They never read the declared FKs.

  H1         column X_ID (not the primary key of its table) -> table X, if X
             exists in the database
  H2         H1, and same type as the primary key of X
  H1b        H1 with role names, tried in this order when the exact name fails:
             own identifier (never an FK), one-letter suffix, abbreviation,
             role at the end, role at the beginning (ROADMAP_FK.md, B)
  H4         the ADempiere dictionary: AD_COLUMN.AD_REFERENCE_ID says which
             columns reference a table (ROADMAP_FK.md, C)
  H4_TABLES  H4 without the fixed types (Account, Locator, Location, Product
             Attribute), to measure their contribution
  H1b+H4     union of H1b and H4

Output (in --out, default 01-schema-reconstruction/foreign-key-inference/):

  candidates_<H>.csv       FKs guessed by H. Common format of every heuristic:
                           table,column,target_table,target_column,rule
  details_<H>.csv          each guessed or declared FK labelled TP, FP or FN
  evaluation.csv           guessed, declared, TP, FP, FN, precision, recall of
                           each heuristic, for all declared FKs (96) and for
                           the internal ones (36)
  implicit_candidates.csv  step E: FKs guessed by H1b or H4 but not declared,
                           grouped by family, with the evidence computed
                           automatically (dictionary, sibling tables, data, code)

The evaluation reads every candidates_*.csv of --out that this script does not
write itself: another heuristic (H3 later) only has to write its file in the
common format.

Checks (the script stops with exit code 2 and writes nothing if one fails):

  - the counts of step 1.3 (22 tables, 704 columns, 22 primary keys, 96 FKs of
    which 36 internal) and 992 tables in the schema adempiere;
  - the primary keys of primary_keys.csv are the ones of the database;
  - the evaluation of H1, H2 and H1b gives the expected values of
    ROADMAP_FK.md, and H1 gives on A_ASSET_GROUP and A_ASSET_SPLIT the values
    of the manual check (02.12.2026).
  Disable the expected values with --no-expected (another version of ADempiere).

A primary key that is not on <TABLE>_ID is reported with a "note:" line but is
not an error (A_ASSET_INFO_OTH, whose primary key is AD_CLIENT_ID).

Usage (from the repository root, after tools/physical_schema/restore_dump.sh):
    uv run tools/fk_inference/fk_infer.py
or with plain Python (3.9 or later): python3 tools/fk_inference/fk_infer.py

--psql gives the command that runs psql on the restored database (default:
psql in the container $PS_CONTAINER, ps-check by default, as extract_ps.py).
For a local server, e.g.:
    --psql "psql -h localhost -p 5432 -U postgres -d adempiere"

Only the Python standard library is used. psql must support --csv (12+).

Author: Claude Opus 5.5 (AI-generated), 03.12.2026, from ROADMAP_FK.md.
Reviewed by the group. Prompt, model and checks: AI_USAGE.md, section 1.4.
Commands and expected results: REPRODUCE.md, section 1.4.
"""

import argparse
import csv
import glob
import io
import os
import re
import shlex
import subprocess
import sys

DEFAULT_TABLES = "database-scope/studied-tables.txt"
DEFAULT_PS = "01-schema-reconstruction/physical-schema"
DEFAULT_OUT = "01-schema-reconstruction/foreign-key-inference"
DEFAULT_SOURCE = "target"
# Same container as restore_dump.sh and extract_ps.py: all read PS_CONTAINER.
DEFAULT_PSQL = f"docker exec -i {os.environ.get('PS_CONTAINER', 'ps-check')} psql -U postgres -d adempiere"
SCHEMA = "adempiere"

# Reference values for ADempiere 4ae098f (ROADMAP_FK.md, "Valeurs attendues").
EXPECTED_COUNTS = {
    "studied tables": 22,
    "columns": 704,
    "primary keys": 22,
    "declared FKs": 96,
    "internal declared FKs": 36,
    "tables in the database": 992,
    "examined _ID columns": 152,
}
# (heuristic, scope): (guessed, declared, TP, FP, FN)
EXPECTED_EVALUATION = {
    ("H1", "all"): (132, 96, 78, 54, 18),
    ("H1", "internal"): (31, 36, 25, 6, 11),
    ("H2", "all"): (132, 96, 78, 54, 18),
    ("H2", "internal"): (31, 36, 25, 6, 11),
    ("H1b", "all"): (146, 96, 91, 55, 5),
    ("H1b", "internal"): (41, 36, 36, 5, 0),
}
# Manual check of H1 by Louca, 02.12.2026: table -> (TP, FP, FN), scope "all".
EXPECTED_MANUAL_H1 = {
    "A_ASSET_GROUP": (2, 2, 0),
    "A_ASSET_SPLIT": (8, 3, 5),
}

# AD_REFERENCE_ID of the dictionary (table AD_REFERENCE) used by H4.
REF_TABLE, REF_TABLE_DIRECT, REF_SEARCH = 18, 19, 30
FIXED_TYPES = {  # reference type -> target table (its primary key is the target column)
    25: "C_VALIDCOMBINATION",       # Account
    31: "M_LOCATOR",                # Locator (WH)
    35: "M_ATTRIBUTESETINSTANCE",   # Product Attribute
    21: "C_LOCATION",               # Location (Address)
}
H4_TYPES = {REF_TABLE, REF_TABLE_DIRECT, REF_SEARCH} | set(FIXED_TYPES)

# Heuristics written by this script, in the order of evaluation.csv.
OWN_HEURISTICS = ["H1", "H2", "H1b", "H4", "H4_TABLES", "H1b+H4"]
CANDIDATE_FIELDS = ["table", "column", "target_table", "target_column", "rule"]


class CheckError(Exception):
    """A check failed: the output cannot be trusted."""


# --------------------------------------------------------------------------
# A. Inputs
# --------------------------------------------------------------------------

def read_table_names(path):
    """Table names of the studied subset, upper case (same rule as extract_ps.py)."""
    with open(path, encoding="utf-8") as f:
        names = (l.split("#")[0].strip() for l in f)
        return [n.upper() for n in names if n]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Psql:
    """Runs SQL through psql and returns the rows as dicts (psql --csv).
    Same helper as tools/physical_schema/extract_ps.py."""

    def __init__(self, command):
        self.command = shlex.split(command)

    def run(self, sql, tables=()):
        args = self.command + ["-X", "-q", "-v", "ON_ERROR_STOP=1",
                               "-v", "tables=" + ",".join(t.lower() for t in tables),
                               "--csv", "-f", "-"]
        try:
            p = subprocess.run(args, input=sql, capture_output=True, text=True, encoding="utf-8")
        except FileNotFoundError as e:
            raise CheckError(f"cannot run {self.command[0]!r}: {e}") from e
        if p.returncode != 0:
            raise CheckError(f"psql failed (exit {p.returncode}):\n{p.stderr.strip()}")
        return list(csv.DictReader(io.StringIO(p.stdout)))


# Every table of the schema (views excluded: relkind 'r'), its primary key
# columns and, for a one-column primary key, its type.
SQL_ALL_TABLES = f"""
WITH pk AS (
  SELECT r.relname,
         (SELECT string_agg(a.attname, ',' ORDER BY array_position(con.conkey, a.attnum))
          FROM pg_constraint con
          JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = ANY (con.conkey)
          WHERE con.conrelid = r.oid AND con.contype = 'p') AS pk_columns
  FROM pg_class r JOIN pg_namespace n ON n.oid = r.relnamespace AND n.nspname = '{SCHEMA}'
  WHERE r.relkind = 'r'
)
SELECT upper(pk.relname) AS table_name, upper(coalesce(pk.pk_columns, '')) AS pk_columns,
       c.data_type, c.character_maximum_length, c.numeric_precision, c.numeric_scale
FROM pk LEFT JOIN information_schema.columns c
  ON c.table_schema = '{SCHEMA}' AND c.table_name = pk.relname AND c.column_name = pk.pk_columns
ORDER BY 1;
"""

# Dictionary description of every column of the studied tables (H4 and step E).
# AD_REF_TABLE gives, for the types Table and Search, the target table and its
# key column (AD_KEY), which is not always the primary key.
SQL_DICTIONARY = f"""
SELECT upper(t.tablename) AS table_name, upper(c.columnname) AS column_name,
       c.ad_reference_id, r.name AS reference_type, c.ad_reference_value_id,
       upper(rt_table.tablename) AS ref_table, upper(rt_key.columnname) AS ref_key
FROM {SCHEMA}.ad_column c
JOIN {SCHEMA}.ad_table t ON t.ad_table_id = c.ad_table_id
JOIN {SCHEMA}.ad_reference r ON r.ad_reference_id = c.ad_reference_id
LEFT JOIN {SCHEMA}.ad_ref_table rt ON rt.ad_reference_id = c.ad_reference_value_id
LEFT JOIN {SCHEMA}.ad_table rt_table ON rt_table.ad_table_id = rt.ad_table_id
LEFT JOIN {SCHEMA}.ad_column rt_key ON rt_key.ad_column_id = rt.ad_key
WHERE lower(t.tablename) = ANY (string_to_array(:'tables', ','))
ORDER BY 1, 2;
"""


def column_type(row):
    """Comparable type of a column (columns.csv row or catalogue row)."""
    return tuple((row.get(k) or "") for k in
                 ("data_type", "character_maximum_length", "numeric_precision", "numeric_scale"))


def read_inputs(args):
    tables = read_table_names(args.tables)
    if len(set(tables)) != len(tables):
        raise CheckError(f"duplicate table name in {args.tables}")
    studied = set(tables)

    columns = {t: [] for t in tables}          # table -> [column, ...] in ordinal order
    types = {}                                 # (table, column) -> type
    for r in sorted(read_csv(os.path.join(args.ps, "columns.csv")),
                    key=lambda r: (r["table_name"], int(r["ordinal_position"]))):
        if r["table_name"] in studied:
            columns[r["table_name"]].append(r["column_name"])
            types[(r["table_name"], r["column_name"])] = column_type(r)

    primary_key = {}                           # studied table -> [columns]
    for r in read_csv(os.path.join(args.ps, "primary_keys.csv")):
        if r["kind"] == "PRIMARY KEY" and r["table_name"] in studied:
            primary_key.setdefault(r["table_name"], []).append((int(r["position"]), r["column_name"]))
    primary_key = {t: [c for _, c in sorted(v)] for t, v in primary_key.items()}

    truth = []                                 # declared FKs: (table, column, ref_table, ref_column, internal)
    for r in read_csv(os.path.join(args.ps, "foreign_keys.csv")):
        if r["table_name"] in studied:
            if r["position"] != "1":
                raise CheckError(f"multi-column FK {r['constraint_name']}: not handled")
            truth.append((r["table_name"], r["column_name"], r["ref_table"], r["ref_column"],
                          r["internal"] == "true"))

    psql = Psql(args.psql)
    db_pk, db_pk_type = {}, {}                 # every table of the database
    for r in psql.run(SQL_ALL_TABLES):
        cols = r["pk_columns"].split(",") if r["pk_columns"] else []
        db_pk[r["table_name"]] = cols
        if len(cols) == 1:
            db_pk_type[r["table_name"]] = column_type(r)
    dictionary = {(r["table_name"], r["column_name"]): r for r in psql.run(SQL_DICTIONARY, tables)}

    return {"tables": tables, "studied": studied, "columns": columns, "types": types,
            "primary_key": primary_key, "truth": truth, "db_pk": db_pk,
            "db_pk_type": db_pk_type, "dictionary": dictionary, "psql": psql}


def check_inputs(inp, expected):
    tables = inp["tables"]
    missing = [t for t in tables if t not in inp["db_pk"]]
    if missing:
        raise CheckError(f"tables not found in the database: {missing}")
    n = {
        "studied tables": len(tables),
        "columns": sum(len(c) for c in inp["columns"].values()),
        "primary keys": len(inp["primary_key"]),
        "declared FKs": len(inp["truth"]),
        "internal declared FKs": sum(1 for f in inp["truth"] if f[4]),
        "tables in the database": len(inp["db_pk"]),
        "examined _ID columns": sum(len(examined_columns(inp, t)) for t in tables),
    }
    for k, v in n.items():
        print(f"{k:>23}: {v}" + (f"  (expected {EXPECTED_COUNTS[k]})" if expected else ""))
    if expected:
        diff = {k: (n[k], EXPECTED_COUNTS[k]) for k in n if n[k] != EXPECTED_COUNTS[k]}
        if diff:
            raise CheckError(f"counts differ from the reference values (found, expected): {diff}")
    # One source of truth: step 1.3 and the database must agree.
    for t in tables:
        if inp["primary_key"].get(t, []) != inp["db_pk"][t]:
            raise CheckError(f"primary key of {t}: {inp['primary_key'].get(t)} in primary_keys.csv, "
                             f"{inp['db_pk'][t]} in the database")
        if inp["primary_key"][t] != [f"{t}_ID"]:
            print(f"note: primary key of {t} is ({', '.join(inp['primary_key'][t])}), not {t}_ID")


# --------------------------------------------------------------------------
# B. Heuristics based on the schema. A candidate is
#    (table, column, target_table, target_column, rule).
# --------------------------------------------------------------------------

def examined_columns(inp, table):
    """Columns ending with _ID that are not the primary key of their table."""
    pk = inp["primary_key"][table]
    return [c for c in inp["columns"][table] if c.endswith("_ID") and [c] != pk]


def target_column(inp, target):
    """Primary key of the target table, or "" if it has no one-column primary key."""
    pk = inp["db_pk"].get(target, [])
    return pk[0] if len(pk) == 1 else ""


def candidate(inp, table, col, target, rule):
    tc = target_column(inp, target)
    return (table, col, target, tc, rule if tc else rule + "+no_pk")


def heuristic_h1(inp):
    out = []
    for table in inp["tables"]:
        for col in examined_columns(inp, table):
            if col[:-3] in inp["db_pk"]:
                out.append(candidate(inp, table, col, col[:-3], "exact"))
    return out


def heuristic_h2(inp, h1):
    return [c for c in h1 if c[3] and inp["types"][(c[0], c[1])] == inp["db_pk_type"].get(c[2])]


def match_name(core, tables, prefixes):
    """Table referenced by a column name without _ID: (table, rule) or (None, None).
    The rules of ROADMAP_FK.md, B, in their order."""
    if core in tables:
        return core, "exact"

    # Suffix: X_F -> X (one-letter suffix)
    m = re.match(r"^(.+)_[A-Z]$", core)
    if m:
        target, rule = match_name(m.group(1), tables, prefixes)
        if target:
            return target, "suffix+" + rule

    words = core.split("_")

    # Abbreviation: beginning of exactly one table name with the same number of words
    found = [t for t in tables if t.startswith(core) and len(t.split("_")) == len(words)]
    if len(found) == 1:
        return found[0], "abbreviation"

    # Role at the end: longest table name (at least 2 words) that begins the name
    found = [t for t in tables if core.startswith(t) and len(t.split("_")) >= 2]
    if found:
        return max(found, key=lambda t: (len(t), t)), "role-end"

    # Role at the beginning: drop the words in front of a table name, keeping the
    # module prefix if there is one; kept only if exactly one table matches
    module = words[0] if words[0] in prefixes else None
    rest = words[1:] if module else words
    for start in range(1, len(rest)):
        name = "_".join(rest[start:])
        options = [module + "_" + name] if module else [p + "_" + name for p in sorted(prefixes)]
        found = [t for t in options if t in tables]
        if len(found) == 1:
            return found[0], "role-beginning"
    return None, None


def heuristic_h1b(inp):
    tables = set(inp["db_pk"])
    prefixes = {t.split("_")[0] for t in tables}
    out = []
    for table in inp["tables"]:
        for col in examined_columns(inp, table):
            if col == table + "_ID":
                continue  # own identifier: identifies the row (A_ASSET_INFO_OTH), not an FK
            target, rule = match_name(col[:-3], tables, prefixes)
            if target:
                out.append(candidate(inp, table, col, target, rule))
    return out


# --------------------------------------------------------------------------
# C. Heuristic based on the dictionary (H4)
# --------------------------------------------------------------------------

def h4_target(inp, table, col, d):
    """(target_table, target_column, rule) given by the dictionary, or None."""
    ref = int(d["ad_reference_id"])
    if ref in FIXED_TYPES:
        target = FIXED_TYPES[ref]
        return target, target_column(inp, target), d["reference_type"]
    if ref in (REF_TABLE, REF_SEARCH) and d["ad_reference_value_id"]:
        if not d["ref_table"]:
            return None
        return d["ref_table"], d["ref_key"], f"{d['reference_type']} (AD_REF_TABLE)"
    if ref in (REF_TABLE_DIRECT, REF_SEARCH) and col.endswith("_ID"):
        target = col[:-3]
        if target in inp["db_pk"]:
            return target, target_column(inp, target), d["reference_type"]
    return None


def heuristic_h4(inp, types):
    out, notes = [], []
    for table in inp["tables"]:
        pk = inp["primary_key"][table]
        for col in inp["columns"][table]:  # physical columns only: no virtual column
            d = inp["dictionary"].get((table, col))
            if [col] == pk or not d or int(d["ad_reference_id"]) not in types:
                continue
            t = h4_target(inp, table, col, d)
            if t is None:
                notes.append(f"{table}.{col} ({d['reference_type']})")
                continue
            target, tc, rule = t
            if tc and tc != target_column(inp, target):
                rule += f", key {tc}"  # references a code, not the primary key
            out.append((table, col, target, tc, rule))
    return out, notes


def union(*lists):
    """Union of candidate lists on (table, column, target_table); the first list wins."""
    seen, out = set(), []
    for rows in lists:
        for c in rows:
            if c[:3] not in seen:
                seen.add(c[:3])
                out.append(c)
    return out


# --------------------------------------------------------------------------
# D. Evaluation
# --------------------------------------------------------------------------

def evaluate(candidates, truth, studied, scope):
    """TP, FP, FN on keys (table, column, target_table)."""
    if scope == "internal":
        candidates = [c for c in candidates if c[2] in studied]
        truth = [f for f in truth if f[4]]
    guessed = {c[:3] for c in candidates}
    declared = {f[:3] for f in truth}
    return guessed & declared, guessed - declared, declared - guessed


def ratio(a, b):
    return f"{a / b:.2f}" if b else ""


def details(candidates, truth, studied):
    tp, fp, fn = evaluate(candidates, truth, studied, "all")
    by_key = {c[:3]: c for c in candidates}
    declared = {f[:3]: f for f in truth}
    rows = []
    for key in tp | fp | fn:
        label = "TP" if key in tp else "FP" if key in fp else "FN"
        c = by_key.get(key)
        tc = c[3] if c else declared[key][3]
        rows.append(key + (tc, "internal" if key[2] in studied else "external", label, c[4] if c else ""))
    return sorted(rows)


def read_other_candidates(out_dir):
    """candidates_*.csv of out_dir written by another tool (H3 later)."""
    other = {}
    own = {f"candidates_{h}.csv" for h in OWN_HEURISTICS}
    for path in sorted(glob.glob(os.path.join(out_dir, "candidates_*.csv"))):
        name = os.path.basename(path)
        if name in own:
            continue
        rows = read_csv(path)
        if rows and set(CANDIDATE_FIELDS) - set(rows[0]):
            raise CheckError(f"{path}: columns must be {','.join(CANDIDATE_FIELDS)}")
        other[name[len("candidates_"):-len(".csv")]] = [
            tuple(r[k].upper() if k != "rule" else r[k] for k in CANDIDATE_FIELDS) for r in rows]
    return other


def check_expected(evaluation, h1, inp):
    found = {(r[0], r[1]): tuple(r[2:7]) for r in evaluation}
    diff = {k: (found.get(k), v) for k, v in EXPECTED_EVALUATION.items() if found.get(k) != v}
    if diff:
        raise CheckError("evaluation differs from ROADMAP_FK.md (found, expected) as "
                         f"(guessed, declared, TP, FP, FN): {diff}")
    for table, expected in EXPECTED_MANUAL_H1.items():
        tp, fp, fn = evaluate([c for c in h1 if c[0] == table],
                              [f for f in inp["truth"] if f[0] == table], inp["studied"], "all")
        got = (len(tp), len(fp), len(fn))
        print(f"manual check of H1 on {table}: TP/FP/FN = {got[0]}/{got[1]}/{got[2]}"
              f"  (expected {expected[0]}/{expected[1]}/{expected[2]})")
        if got != expected:
            raise CheckError(f"H1 on {table} differs from the manual check: {got} instead of {expected}")


# --------------------------------------------------------------------------
# E. Candidate implicit FKs, with the evidence computed automatically
# --------------------------------------------------------------------------

def family(table, col):
    if col in ("AD_CLIENT_ID", "AD_ORG_ID"):
        return "AD_CLIENT/AD_ORG"
    if col in ("CREATEDBY", "UPDATEDBY"):
        return "CREATEDBY/UPDATEDBY"
    if col.endswith("_ACCT"):
        return "ACCT"
    if table.startswith("A_ASSET_INFO_") and col == "A_ASSET_ID":
        return "A_ASSET_INFO_*.A_ASSET_ID"
    return "other"


def quote(name):
    return '"' + name.lower().replace('"', '""') + '"'


def data_evidence(psql, rows):
    """For each candidate: rows of the table, non-null values, orphan values, and
    the type of the target column. The values are compared as text: the
    dictionary describes some text columns as references to a numeric key
    (A_ASSET_ACCT.A_DISPOSAL_LOSS, type Account)."""
    parts = []
    for i, (table, col, target, tc) in enumerate(rows):
        src = f"{SCHEMA}.{quote(table)}"
        orphans = (f"count(*) FILTER (WHERE s.{quote(col)} IS NOT NULL AND NOT EXISTS "
                   f"(SELECT 1 FROM {SCHEMA}.{quote(target)} t "
                   f"WHERE t.{quote(tc)}::text = s.{quote(col)}::text))"
                   if tc else "NULL")
        target_type = (f"(SELECT data_type FROM information_schema.columns WHERE table_schema = '{SCHEMA}' "
                       f"AND table_name = '{target.lower()}' AND column_name = '{tc.lower()}')"
                       if tc else "NULL")
        parts.append(f"SELECT {i} AS i, count(*) AS n_rows, count(s.{quote(col)}) AS n_values, "
                     f"{orphans} AS n_orphans, {target_type} AS target_type FROM {src} s")
    if not parts:
        return {}
    result = psql.run(" UNION ALL ".join(parts) + " ORDER BY 1;")
    return {int(r["i"]): r for r in result}


def java_files(source):
    """Java files of the ADempiere sources, without the generated X_* and I_* classes."""
    files = []
    for root, _, names in os.walk(source):
        for n in names:
            if n.endswith(".java") and not re.match(r"^[XI]_", n):
                files.append(os.path.join(root, n))
    return sorted(files)


def code_evidence(source, columns):
    """column -> number of non-generated Java files that mention it (case ignored)."""
    files = java_files(source) if os.path.isdir(source) else []
    if not files:
        return None
    patterns = {c: re.compile(r"(?<![A-Za-z0-9])" + re.escape(c) + r"(?![A-Za-z0-9])", re.I) for c in columns}
    counts = dict.fromkeys(columns, 0)
    for path in files:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        for c, p in patterns.items():
            if p.search(text):
                counts[c] += 1
    return counts


def implicit_candidates(inp, h1b, h4, source):
    declared = {f[:3] for f in inp["truth"]}
    declared_cols = {f[:2] for f in inp["truth"]}
    h1b_keys = {c[:3]: c for c in h1b}
    h4_keys = {c[:3]: c for c in h4}
    keys = sorted(k for k in set(h1b_keys) | set(h4_keys) if k not in declared)

    data = data_evidence(inp["psql"], [k + ((h4_keys.get(k) or h1b_keys.get(k))[3],) for k in keys])
    code = code_evidence(source, sorted({k[1] for k in keys}))

    rows = []
    for i, (table, col, target) in enumerate(keys):
        c = h4_keys.get((table, col, target)) or h1b_keys[(table, col, target)]
        d = inp["dictionary"].get((table, col), {})
        dict_target = ""
        if d and int(d["ad_reference_id"]) in H4_TYPES:
            t = h4_target(inp, table, col, d)
            dict_target = t[0] if t else ""
        siblings = sorted({f[0] for f in inp["truth"] if f[1] == col and f[2] == target and f[0] != table})
        found_by = ";".join(h for h, k in (("H1b", h1b_keys), ("H4", h4_keys)) if (table, col, target) in k)
        ev = data.get(i, {})
        same_type = ("" if not ev.get("target_type")
                     else "yes" if inp["types"][(table, col)][0] == ev["target_type"] else "no")
        rows.append((
            family(table, col), table, col, target, c[3], found_by,
            "yes" if (table, col) in declared_cols else "no",   # this column is a declared FK towards another table
            d.get("reference_type", ""), dict_target,
            ";".join(siblings), same_type,
            ev.get("n_rows", ""), ev.get("n_values", ""), ev.get("n_orphans", ""),
            "" if code is None else code[col],
        ))
    return sorted(rows), code is not None


IMPLICIT_FIELDS = ["family", "table", "column", "target_table", "target_column", "found_by",
                   "column_declared_to_other_target", "dict_type", "dict_target", "sibling_tables_declared",
                   "same_type", "n_rows", "n_values", "n_orphans", "code_files"]


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def to_csv(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tables", default=DEFAULT_TABLES, help="list of studied tables (default: %(default)s)")
    ap.add_argument("--ps", default=DEFAULT_PS, help="CSV files of step 1.3 (default: %(default)s)")
    ap.add_argument("--out", default=DEFAULT_OUT, help="output directory (default: %(default)s)")
    ap.add_argument("--psql", default=DEFAULT_PSQL, help="command that runs psql on the restored database (default: %(default)s)")
    ap.add_argument("--source", default=DEFAULT_SOURCE, help="ADempiere sources, for the code evidence of step E (default: %(default)s)")
    ap.add_argument("--no-expected", action="store_true", help="do not compare with the values of 4ae098f")
    args = ap.parse_args()

    try:
        # A. Inputs
        inp = read_inputs(args)
        check_inputs(inp, not args.no_expected)
        studied, truth = inp["studied"], inp["truth"]

        # B and C. Heuristics
        h1 = heuristic_h1(inp)
        h2 = heuristic_h2(inp, h1)
        h1b = heuristic_h1b(inp)
        h4, h4_notes = heuristic_h4(inp, H4_TYPES)
        h4_tables, _ = heuristic_h4(inp, {REF_TABLE, REF_TABLE_DIRECT, REF_SEARCH})
        heuristics = {"H1": h1, "H2": h2, "H1b": h1b, "H4": h4, "H4_TABLES": h4_tables,
                      "H1b+H4": union(h1b, h4)}
        for name, rows in heuristics.items():
            for c in rows:
                if not c[3]:
                    print(f"note: {name}: {c[0]}.{c[1]} -> {c[2]}, which has no one-column primary key")
        for n in h4_notes:
            print(f"note: H4: target not found for {n}")
        other = read_other_candidates(args.out)
        if other:
            print(f"other candidate files evaluated: {', '.join(sorted(other))}")

        # D. Evaluation
        files, evaluation = {}, []
        for name, rows in list(heuristics.items()) + sorted(other.items()):
            if name in heuristics:
                files[f"candidates_{name}.csv"] = to_csv(CANDIDATE_FIELDS, sorted(rows))
            files[f"details_{name}.csv"] = to_csv(
                ["table", "column", "target_table", "target_column", "scope", "label", "rule"],
                details(rows, truth, studied))
            for scope in ("all", "internal"):
                tp, fp, fn = evaluate(rows, truth, studied, scope)
                evaluation.append((name, scope, len(tp) + len(fp), len(tp) + len(fn), len(tp), len(fp),
                                   len(fn), ratio(len(tp), len(tp) + len(fp)), ratio(len(tp), len(tp) + len(fn))))
        files["evaluation.csv"] = to_csv(["heuristic", "scope", "guessed", "declared", "TP", "FP", "FN",
                                          "precision", "recall"], evaluation)

        print(f"\n{'heuristic':10} {'scope':9} {'guessed':>7} {'declared':>8} {'TP':>4} {'FP':>4} {'FN':>4} "
              f"{'precision':>9} {'recall':>6}")
        for r in evaluation:
            print(f"{r[0]:10} {r[1]:9} {r[2]:>7} {r[3]:>8} {r[4]:>4} {r[5]:>4} {r[6]:>4} {r[7]:>9} {r[8]:>6}")
        print()
        if not args.no_expected:
            check_expected(evaluation, h1, inp)

        # E. Candidate implicit FKs
        rows, with_code = implicit_candidates(inp, h1b, h4, args.source)
        files["implicit_candidates.csv"] = to_csv(IMPLICIT_FIELDS, rows)
        fams = {}
        for r in rows:
            fams[r[0]] = fams.get(r[0], 0) + 1
        print(f"implicit candidates: {len(rows)} ("
              + ", ".join(f"{k} {v}" for k, v in sorted(fams.items())) + ")")
        if not with_code:
            print(f"note: no Java file in {args.source}: column code_files left empty")

        # Every check passed: write the files.
        os.makedirs(args.out, exist_ok=True)
        for name, text in files.items():
            with open(os.path.join(args.out, name), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        print(f"written: {len(files)} files in {args.out}")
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
