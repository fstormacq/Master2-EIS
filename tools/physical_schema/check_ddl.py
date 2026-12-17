"""Step 2.1: check that a DDL file of step 1.3 (default ps_dbmain.sql) has
every column and the primary key of the studied tables, compared with
columns.csv and primary_keys.csv (read from the PostgreSQL catalogue).

Usage: uv run tools/physical_schema/check_ddl.py [path/to/ddl.sql]
Exit code: 0 if every studied table matches, 1 otherwise.

Author: Florian Stormacq; terminal output and review by Claude Opus 5.5
(AI-assisted), 02.12.2026. See AI_USAGE.md.
"""
import csv, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PS = ROOT / "01-schema-reconstruction/physical-schema"

GREEN, RED, DIM = "32", "1;31", "2"


def style(text, code):
    """Colour text for a terminal; plain text when piped or NO_COLOR is set."""
    if sys.stdout.isatty() and not os.environ.get("NO_COLOR"):
        return f"\033[{code}m{text}\033[0m"
    return text


def show_path(path):
    """Path relative to the repository root when possible, for shorter output."""
    try:
        return path.resolve().relative_to(ROOT)
    except ValueError:
        return path


def show_pk(columns):
    return f"({', '.join(columns)})" if columns else "none"

def read_reference():
    """
    Read the reference schema from the CSV files.

    Author:
        Florian Stormacq, refactored by Opus 5.5
    """
    tables = {}
    with open(PS / "columns.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tables.setdefault(row["table_name"], {"columns": set(), "pk": []})["columns"].add(row["column_name"])

    pk = {}
    with open(PS / "primary_keys.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["kind"] == "PRIMARY KEY":
                pk.setdefault(row["table_name"], []).append((int(row["position"]), row["column_name"]))
    for t, cols in pk.items():
        tables.setdefault(t, {"columns": set(), "pk": []})["pk"] = [c for _, c in sorted(cols)]
    return tables

def read_ddl(path):
    tables, current = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if line.startswith("CREATE TABLE"):
            current = line.split()[2]
            tables[current] = {"columns": set(), "pk": []}

        elif current is None :
            pass

        elif line.startswith(")"):
            current = None

        elif line.startswith("CONSTRAINT"):
            if "PRIMARY KEY" in line:
                pk = re.search(r"PRIMARY KEY \(([^)]*)\)", line).group(1)
                tables[current]["pk"] = [c.strip() for c in pk.split(",")]

        else:
            tables[current]["columns"].add(line.split()[0].strip('"'))  # "TEXT" is quoted in ps_dbmain_import.sql
        
    return tables

def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else PS / "ps_dbmain.sql"
    ref, ddl = read_reference(), read_ddl(path)

    print(f"Checking {show_path(path)} against columns.csv and primary_keys.csv\n")

    errors = 0  # number of studied tables with at least one problem
    for table in sorted(ref):
        if table not in ddl:
            errors += 1
            print(f"  {style('FAIL', RED)}  {table:<26} table missing from the DDL")
            continue

        ref_cols, ddl_cols = ref[table]["columns"], ddl[table]["columns"]
        ref_pk, ddl_pk = ref[table]["pk"], ddl[table]["pk"]

        problems = [f"missing column: {c}" for c in sorted(ref_cols - ddl_cols)]
        problems += [f"unexpected column: {c}" for c in sorted(ddl_cols - ref_cols)]
        if ref_pk != ddl_pk:
            problems.append(f"PK: expected {show_pk(ref_pk)}, got {show_pk(ddl_pk)}")

        # The status is padded before colouring, so ANSI codes do not break alignment
        status = style("FAIL", RED) if problems else style("OK  ", GREEN)
        found = f"{len(ref_cols & ddl_cols)}/{len(ref_cols)}"
        print(f"  {status}  {table:<26} {found:>5} columns   PK {show_pk(ddl_pk)}")
        for problem in problems:
            print(f"{'':10}{style('-> ' + problem, RED)}")
        errors += bool(problems)

    extra_tables = ddl.keys() - ref.keys()
    if extra_tables:
        print(style(f"\n  info: {len(extra_tables)} other tables in the DDL "
                    "(stubs, not studied), not checked", DIM))

    summary = f"{len(ref)} studied tables checked, {errors} with errors"
    print("\n" + style(summary, RED if errors else GREEN))
    sys.exit(1 if errors else 0)

def test():
    print("Running tests...")
    ref, ddl = read_reference(), read_ddl(PS / "ps_dbmain.sql")
    assert len(ref) == 22
    assert len(ddl) == 22
    assert ddl["A_ASSET_INFO_OTH"]["pk"] == ["AD_CLIENT_ID"]
    assert len(ddl["A_DEPRECIATION"]["columns"]) == 15
    assert ("CONSTRAINT" not in ddl["A_ASSET"]["columns"])

    print("All tests passed.")

if __name__ == "__main__":
    main()