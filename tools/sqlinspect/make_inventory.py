#!/usr/bin/env python3
"""Step 2.3: write accesses_sqlinspect.csv, the SQLInspect queries in the same
columns as accesses_other.csv, plus in_scope and sql.

Usage (from the repository root): uv run tools/sqlinspect/make_inventory.py
Author: Florian Stormacq, 08.12.2026.
"""
import csv
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "02-access-analysis" / "sqlinspect-results"
INPUTS = [RESULTS / "filtered" / "asset-schema-queries.csv",
          RESULTS / "filtered" / "base-schema-queries.csv"]
OUTPUT = RESULTS / "accesses_sqlinspect.csv"
FIELDS = ["file", "line", "mechanism", "operation", "tables",
          "snippet", "detected_by", "note", "in_scope", "sql"]


def to_access(q: dict) -> dict:
    """One SQLInspect query (row of *-queries.csv) -> one row of the inventory."""
    return {
        "file": q["file"].removeprefix("target/"),
        "line": q["line"],
        "mechanism": "JDBC",
        "operation": q["operation"],
        "tables": q["tables_in_scope"],
        "snippet": q["exec_string"],
        "detected_by": "SQLInspect",
        "note": "run=" + q["run"],
        "in_scope": "yes" if q["tables_in_scope"] else "no",
        "sql": q["sql"],
    }


def main():
    rows = []
    for path in INPUTS:
        with path.open(encoding="utf-8") as f:
            rows += [to_access(q) for q in csv.DictReader(f)]

    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} queries -> {OUTPUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
