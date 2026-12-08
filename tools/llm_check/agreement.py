#!/usr/bin/env python3
"""Step 2.2: compare the runs of run_llm.sh and list the rows to check by hand.

A row is one (file, line). For each other field, the majority value and how
many runs agree with it ("4/5"). The quote of each run is checked against the
source: a run whose quote is not on that line of target/ is wrong.

A row is to be checked by hand (to_check = yes) when the runs disagree, when a
quote does not match, or when it falls in a random sample of the unanimous rows
(--sample, fixed --seed): the sample estimates the error rate of unanimous rows.

Usage (from the repository root):
    uv run tools/llm_check/agreement.py 02-access-analysis/other-accesses/llm-runs/classify

Output: agreement.csv in the same folder, and a summary on stdout.
Only the Python standard library is used.

Author: Claude Opus 5.5 (AI-generated), 08.12.2026.
"""

import argparse
import csv
import random
from collections import Counter
from pathlib import Path


def read_run(path):
    """Rows of the CSV in a raw answer: from the header line, fences skipped."""
    lines = path.read_text().splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("file,line,"))
    body = [l for l in lines[start:] if l.strip() and not l.startswith("```")]
    return list(csv.DictReader(body))


def norm(field, value):
    value = (value or "").strip()
    if field == "tables":
        return ";".join(sorted(t.strip().upper() for t in value.split(";") if t.strip()))
    return value.upper() if field != "quote" else value


def quote_ok(target, file, line, quote):
    try:
        code = (target / file).read_text(errors="ignore").splitlines()[int(line) - 1]
    except (OSError, IndexError, ValueError):
        return False
    return " ".join(quote.split()) in " ".join(code.split())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("runs_dir", type=Path)
    p.add_argument("--target", type=Path, default=Path("target"))
    p.add_argument("--sample", type=int, default=20)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    runs = [read_run(f) for f in sorted(a.runs_dir.glob("run*.txt"))]
    n = len(runs)
    fields = [f for f in runs[0][0] if f not in ("file", "line", "quote")]

    by_key = {}  # (file, line) -> one row per run that reports it
    for run in runs:
        for r in run:
            key = (r["file"].strip().removeprefix("target/"), r["line"].strip())
            by_key.setdefault(key, []).append(r)

    out = []
    for (file, line), rows in sorted(by_key.items()):
        o = {"file": file, "line": line, "found_in": f"{len(rows)}/{n}"}
        unanimous = len(rows) == n
        for f in fields:
            value, count = Counter(norm(f, r.get(f)) for r in rows).most_common(1)[0]
            o[f], o[f + "_agree"] = value, f"{count}/{n}"
            unanimous &= count == n
        good = sum(quote_ok(a.target, file, line, r.get("quote") or "") for r in rows)
        o["quote_ok"] = f"{good}/{len(rows)}"
        o["unanimous"] = "yes" if unanimous and good == len(rows) else "no"
        out.append(o)

    unanimous = [o for o in out if o["unanimous"] == "yes"]
    sample = random.Random(a.seed).sample(unanimous, min(a.sample, len(unanimous)))
    for o in out:
        o["to_check"] = "yes" if o["unanimous"] == "no" or o in sample else "no"

    with open(a.runs_dir / "agreement.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]) + ["checked_ok", "note"])
        w.writeheader()
        w.writerows(out)

    print(f"{n} runs, {len(out)} rows, {len(unanimous)} unanimous, "
          f"{sum(o['to_check'] == 'yes' for o in out)} to check by hand")
    for f in fields:
        print(f"  {f}: all runs agree on {sum(o[f + '_agree'] == f'{n}/{n}' for o in out)} rows")
    print(f"  quote wrong in at least one run: {sum(o['quote_ok'].split('/')[0] != o['quote_ok'].split('/')[1] for o in out)} rows")


if __name__ == "__main__":
    main()
