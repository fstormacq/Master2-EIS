#!/usr/bin/env python3
"""Step 2.2: find the database accesses that SQLInspect does not detect.

Scan every Java file of target/ (tests and generated I_/X_ classes excluded)
and write one line per candidate access to the 22 studied tables, found by
simple regular expressions:
    QUERY_API    new Query(ctx, <table>, ...)
    JDBC_HELPER  DB.executeUpdate*, DB.getSQLValue*, ... with SQL in the call
    SQL          SQL in a string literal or concatenated with X.Table_Name
    PO           ORM: new M<Class>(ctx, id, trx), save*(), delete*()

Usage (from the repository root), with uv (recommended, uses pyproject.toml):
    uv run tools/access_detection/find_accesses.py
    uv run tools/access_detection/find_accesses.py --target target \
        --scope database-scope/studied-tables.txt \
        --out 02-access-analysis/other-accesses/candidates.csv

or with plain Python (3.9 or later):
    python3 tools/access_detection/find_accesses.py [options]

Output (--out, default 02-access-analysis/other-accesses/candidates.csv):
    file,line,mechanism,operation,tables,snippet,detected_by,note
    One line per candidate, file relative to --target, line = line of the call
    (for SQL: line of the literal). Regenerated on every run: manual
    corrections go to accesses_other.csv, never to this file.
    operation: SELECT, INSERT, UPDATE, DELETE, SAVE (PO save(): INSERT for a
    new object, UPDATE for a loaded one, not decidable statically) or empty
    (unknown, e.g. "other constructor": to be completed by hand).
    note: "in a block comment" marks a line inside /* ... */, which never
    runs. Such a line is kept here and removed during the manual review.

Only the Python standard library is used.

Author: Florian Stormacq, 03.12.2026. Command-line skeleton (argparse, CSV
header) by Claude Opus 5.5 (AI-generated).
AI was also used to refactor and fix issues in the original code.
"""

import argparse
import csv
import re
from collections import Counter
from types import SimpleNamespace
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]  # tools/access_detection/<this_file> -> repository root

CSV_FIELDS = ["file", "line", "mechanism", "operation", "tables",
              "snippet", "detected_by", "note"]

# MAsset extends X_A_Asset -> class MAsset is mapped to table A_ASSET
CLASS_DECL = re.compile(r"\bclass\s+(M\w+)\s+extends\s+X_(A_\w+)")

# MAsset.Table_Name, I_A_Asset.Table_Name, X_A_Asset.Table_Name
TABLE_CONST = re.compile(r"\b(\w+)\.Table_Name\b")

# Table_Name alone (not preceded by a letter or a dot): constant of the current class
TABLE_NAME_ALONE = re.compile(r"(?<![\w.])Table_Name\b")

SQL_KEYWORD = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|FROM|JOIN)\b", re.IGNORECASE)
SQL_OPERATION = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", re.IGNORECASE)
DB_CALL = re.compile(r"\bDB\.\w+\s*\(")
NEW_CLASS = re.compile(r"\bnew\s+(M\w+)\s*\(")
# new MX(ctx, <id>, trx): first argument is a context (ctx, getCtx(), x.getCtx()),
# group 1 = second argument (the record id; "0" for a new record)
CTOR_SECOND_ARG = re.compile(r"\bnew\s+\w+\s*\(\s*[\w.]*(?:ctx|getCtx\(\))\s*,\s*([^,]+?)\s*,")
SAVE_DELETE = re.compile(r"(?:\b(\w+)\.)?\b(saveEx|save|deleteEx|delete)\s*\(")
VAR_DECL = re.compile(r"\b(M\w+)\s+(\w+)\s*[=;]")
# String literals are matched too, so that "/*" inside a string opens no comment
STRING_OR_COMMENT = re.compile(
    r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.DOTALL)
BLOCK_COMMENT_NOTE = "in a block comment"


def write_csv(rows, out_path):
    """Write the candidates (list of dicts with the CSV_FIELDS keys) to out_path."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def load_scope(scope_path):
    """Load the list of studied tables from scope_path (one table per line)."""
    scope = set()
    with scope_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                scope.add(line.upper())
    return scope


def iter_java_files(target_path) -> list[Path]:
    """
    Iterate over all Java files in target_path, excluding tests and generated I_/X_ classes.
    """
    java_files = []

    for java_file in target_path.rglob("*.java"):

        relative_path = java_file.relative_to(target_path).as_posix()

        parts = relative_path.split("/")
        if "test" in parts or "tests" in parts:
            continue
        if "/domains/models/" in relative_path:
            continue

        java_files.append(java_file)

    return sorted(java_files)


def build_class_map(java_files, scope) -> dict[str, str]:
    """
    Map each ORM class to its table: {"MAsset": "A_ASSET", ...}.

    A class M<Name> declared as `class M<Name> extends X_<Table>` is mapped to
    <Table> (upper case). Only the tables of `scope` are kept. Only files whose
    name starts with "M" are read (the M* classes), to keep the scan fast.
    """
    class_map = {}
    for java_file in java_files:
        if not java_file.name.startswith("M"):
            continue
        text = java_file.read_text(encoding="utf-8", errors="replace")
        match = CLASS_DECL.search(text)
        if match:
            table = match.group(2).upper()
            if table in scope:
                class_map[match.group(1)] = table
    return class_map

def build_table_regex(scope):
    """
    Regex matching a studied table name written in full, any case.

    Longest names first, so that A_ASSET_GROUP_ACCT is tried before A_ASSET.
    The word boundaries reject column names such as A_Asset_ID ("_" is a word
    character). Built once in main(), not on every call of find_tables.
    """
    names = sorted(scope, key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b",
                      re.IGNORECASE)


def find_tables(text, scope, scope_re, class_map, current_table) -> set[str]:
    """
    Find the studied tables mentioned in the text.

    scope_re is build_table_regex(scope); current_table is the table of the
    class of the scanned file (None if the class is not mapped).
    Returns a set of table names (upper case) found in the text.
    """
    tables = set()

    # 1. Hardcoded names (regex provided by Opus 5.5)
    tables.update(name.upper() for name in scope_re.findall(text))

    # 2. Use Table_Name constants (e.g., X_A_Asset.Table_Name)
    for match in TABLE_CONST.findall(text):
        if match.startswith("X_") or match.startswith("I_"):
            table = match[2:].upper()  # Remove X_/I_ prefix
            if table in scope:
                tables.add(table)
        else :
            # Check if it's an ORM class
            table = class_map.get(match)
            if table in scope:
                tables.add(table)

    # 3. Use Table_Name alone: the constant of the class of the file
    if current_table and TABLE_NAME_ALONE.search(text):
        tables.add(current_table)

    return tables

def is_comment(line) -> bool:
    """Return True if the line is a comment (// or /* ... */)."""
    line = line.strip()
    return line.startswith("//") or line.startswith("/*") or line.startswith("*")

def lines_in_block_comments(text) -> set[int]:
    """
    Return the indexes (from 0) of the lines whose code is all inside /* ... */.

    is_comment only sees one line at a time: it misses a line of commented-out
    code when the "/*" is a few lines above.
    """
    def hide(match):
        if match.group().startswith("/*"):
            return re.sub(r"\S", " ", match.group())
        return match.group()

    visible = STRING_OR_COMMENT.sub(hide, text).splitlines()
    return {i for i, raw in enumerate(text.splitlines())
            if raw.strip() and not visible[i].strip()}


def first_sql_operation(code) -> str:
    """
    Return the first SQL operation (SELECT, INSERT, UPDATE, DELETE) found in code,
    or "" if none is found. Case-insensitive.
    """
    match = SQL_OPERATION.search(code)
    if match:
        return match.group(1).upper()
    return ""


def make_row(file, line_no, mechanism, operation, tables, raw, note="") -> dict:
    """
    Create a row for the CSV output.

    file: relative path to the Java file
    line_no: line number of the access
    mechanism: one of QUERY_API, JDBC_HELPER, SQL, PO
    operation: SELECT, INSERT, UPDATE, DELETE, SAVE or empty string
    tables: set of table names (upper case), written sorted and ";"-separated
    raw: the source line (stripped and cut to 120 characters)
    note: optional note (string)
    """
    return {
        "file": file,
        "line": line_no,
        "mechanism": mechanism,
        "operation": operation,
        "tables": ";".join(sorted(tables)),
        "snippet": raw.strip()[:120],
        "detected_by": "script",
        "note": note,
    }


# --- Rules -----------------------------------------------------------------
# Every rule takes (raw, lines, i, scan_context): the source line, all the lines
# of the file, the index of the line, and the per-file context built by scan_file
# (tables_of, class_map, current_table, declared). It returns:
#   None                                 the rule does not apply: try the next one
#   SKIP                                 the rule applies but the line is no access
#   (mechanism, operation, tables, note) one candidate access
# Refactored by Opus 5.5

SKIP = "skip"

def rule_query(raw, lines, i, scan_context):
    """1. Query API: new Query(ctx, <table>, ...), table on this line or one of the next 2."""
    if "new Query(" not in raw:
        return None
    tables = scan_context.tables_of("\n".join(lines[i:i + 3]))
    return ("QUERY_API", "SELECT", tables, "") if tables else None


def rule_jdbc(raw, lines, i, scan_context):
    """2. JDBC helper with the SQL in the call: DB.executeUpdateEx("UPDATE A_Asset ...")."""
    if not DB_CALL.search(raw):
        return None
    tables = scan_context.tables_of(raw)
    return ("JDBC_HELPER", first_sql_operation(raw), tables, "") if tables else None


def rule_sql(raw, lines, i, scan_context):
    """3. SQL in a string literal, or concatenated with X.Table_Name."""
    if '"' not in raw or not SQL_KEYWORD.search(raw):
        return None
    tables = scan_context.tables_of(raw)
    if not tables:
        return None
    operation = first_sql_operation(raw)
    note = ""
    if not operation:
        operation = operation_above(lines, i)
        note = "operation found on a previous line" if operation else ""
    return ("SQL", operation, tables, note)


def operation_above(lines, i, max_lines=5) -> str:
    """SQL split over several lines: look for the operation in the previous lines
    of the same statement (stop at a line ending with ';', '{' or '}')."""
    for j in range(i - 1, max(i - 1 - max_lines, -1), -1):
        previous = lines[j].strip()
        if previous.endswith((";", "{", "}")):
            return ""
        operation = first_sql_operation(previous)
        if operation:
            return operation
    return ""


def rule_constructor(raw, lines, i, scan_context):
    """4. PO constructor: new M<Class>(ctx, id, trx) loads the record (SELECT).

    new M<Class>(ctx, 0, trx) creates an empty object: no access here, the
    access is its later save(). Any other signature builds the object from
    another one: kept with an unknown operation, to be checked by hand.
    """
    match = NEW_CLASS.search(raw)
    if not match or match.group(1) not in scan_context.class_map:
        return None
    tables = {scan_context.class_map[match.group(1)]}
    arg = CTOR_SECOND_ARG.search(raw)
    if arg and arg.group(1).strip() == "0":
        return SKIP
    if arg:
        return ("PO", "SELECT", tables, "")
    return ("PO", "", tables, "other constructor")


def rule_save_delete(raw, lines, i, scan_context):
    """5. PO save*() / delete*() on this object or on a variable declared with a mapped class."""
    match = SAVE_DELETE.search(raw)
    if not match:
        return None
    receiver, method = match.group(1), match.group(2)
    if receiver is None or receiver == "this":
        table = scan_context.current_table
    else:
        table = scan_context.declared.get(receiver)
    if not table:
        return None
    if method.startswith("delete"):
        return ("PO", "DELETE", {table}, "")
    return ("PO", "SAVE", {table}, "INSERT or UPDATE")


RULES = [rule_query, rule_jdbc, rule_sql, rule_constructor, rule_save_delete]


def scan_file(path, target, scope, scope_re, class_map) -> list[dict]:
    """
    Scan a Java file for candidate accesses to the studied tables.

    The RULES are tried in order on every non-comment line; the first one that
    applies wins, so a line gives at most one row. A row inside a block comment
    is kept, with BLOCK_COMMENT_NOTE in its note.
    Returns a list of rows (dicts) for the CSV output.
    """
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    relative_path = path.relative_to(target).as_posix()
    current_table = class_map.get(path.stem)  # MAsset.java -> A_ASSET
    commented = lines_in_block_comments(text)

    scan_context = SimpleNamespace(
        class_map=class_map,
        current_table=current_table,
        tables_of=lambda code: find_tables(code, scope, scope_re, class_map, current_table),
        # Variables declared in this file with a mapped class: MAssetAcct acct = ...
        # (local to the file: class_map itself must not be modified)
        declared={var: class_map[cls] for cls, var in VAR_DECL.findall(text)
                  if cls in class_map},
    )

    rows = []
    for i, raw in enumerate(lines):
        if is_comment(raw):
            continue
        for rule in RULES:
            result = rule(raw, lines, i, scan_context)
            if result is None:
                continue
            if result is not SKIP:
                mechanism, operation, tables, note = result
                if i in commented:
                    note = f"{note}; {BLOCK_COMMENT_NOTE}" if note else BLOCK_COMMENT_NOTE
                rows.append(make_row(relative_path, i + 1, mechanism, operation,
                                     tables, raw, note))
            break

    return rows


def print_table(title, counts, total):
    """Print one count table: value, number, share of the total, sorted by number."""
    print(f"\n{title}")
    width = max(len(str(v)) for v in counts) if counts else 0
    for value, n in counts.most_common():
        print(f"  {str(value):<{width}}  {n:>4}  {100 * n / total:5.1f} %")


def print_summary(rows, scope):
    """Print the candidates per mechanism, operation, module and table."""
    total = len(rows)
    if not total:
        print("No candidate found.")
        return
    print_table("By mechanism", Counter(r["mechanism"] for r in rows), total)
    print_table("By operation", Counter(r["operation"] or "(unknown)" for r in rows), total)
    print_table("By module", Counter(r["file"].split("/")[0] for r in rows), total)

    # A row may name several tables: shares are per row, so they may exceed 100 % in all
    per_table = Counter(t for r in rows for t in r["tables"].split(";"))
    print_table("By table (rows naming the table)", per_table, total)
    never = sorted(scope - set(per_table))
    print(f"\nTables never found ({len(never)}/{len(scope)}): "
          + (", ".join(never) if never else "none"))


def main(args):
    scope = load_scope(args.scope)
    scope_re = build_table_regex(scope)
    java_files = iter_java_files(args.target)
    class_map = build_class_map(java_files, scope)

    print("Step 2.2: candidate accesses not detected by SQLInspect")
    print(f"  studied tables      {len(scope):>5}")
    print(f"  Java files scanned  {len(java_files):>5}  (tests and generated I_/X_ classes excluded)")
    print(f"  ORM classes mapped  {len(class_map):>5}  (class M* -> studied table)")

    rows = []
    for java_file in java_files:
        rows.extend(scan_file(java_file, args.target, scope, scope_re, class_map))

    write_csv(rows, args.out)
    try:
        shown = args.out.resolve().relative_to(REPO)
    except ValueError:
        shown = args.out
    print(f"  candidates          {len(rows):>5}  -> {shown}")
    print_summary(rows, scope)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--target", type=Path, default=REPO / "target",
                        help="root of the analysed sources (default: target/)")
    parser.add_argument("--scope", type=Path,
                        default=REPO / "database-scope" / "studied-tables.txt",
                        help="list of the studied tables, one per line")
    parser.add_argument("--out", type=Path,
                        default=REPO / "02-access-analysis" / "other-accesses" / "candidates.csv",
                        help="output CSV")
    args = parser.parse_args()

    target = args.target.resolve()
    if not target.is_dir():
        parser.error(f"--target: not a directory: {target}")
    if not args.scope.is_file():
        parser.error(f"--scope: file not found: {args.scope}")

    args.target = target
    return args


if __name__ == "__main__":
    args = parse_args()
    main(args)