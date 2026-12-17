#!/usr/bin/env python3
"""Step 2.4: statistics on the database accesses of the fixed-assets subset.

Reads the access inventories of steps 2.1 and 2.2 and the scope file, checks
their totals, then writes four figures, two CSV tables and a Markdown summary.
Every number (also in titles and annotations) is computed from the inputs.

Usage (from the repository root):
    uv run tools/statistics/access_stats.py

Inputs (read only):
    02-access-analysis/other-accesses/accesses_other.csv          138 accesses
    02-access-analysis/sqlinspect-results/accesses_sqlinspect.csv 641 hotspots
    database-scope/studied-tables.txt                             22 tables
Outputs (02-access-analysis/statistics/):
    figures/{mechanism_operation,accesses_per_table,accesses_per_file,
             sqlinspect_vs_script}.png (200 dpi)
    tables/complexity.csv   T1: regex complexity of the SQL / QUERY_API snippets
    tables/summary.csv      T2: raw counts behind figures F1 to F4
    stats.md                all the tables in Markdown (generated, do not edit)

Counting rules:
    - one row = one call site (not one execution);
    - SAVE stays its own category (INSERT or UPDATE, not decidable statically);
    - an access on several tables counts once per table in the per-table view;
    - read = SELECT; write = SAVE, UPDATE, DELETE, INSERT.

Author: Claude Opus 5.5 (AI-generated), 08.12.2026.
"""
import csv
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# Set before the import: in a Quarto/Jupyter render, MPLBACKEND names a module that is
# not in the project environment, and matplotlib then fails at import.
os.environ["MPLBACKEND"] = "Agg"
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from matplotlib.transforms import blended_transform_factory  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OTHER = ROOT / "02-access-analysis/other-accesses/accesses_other.csv"
SQLI = ROOT / "02-access-analysis/sqlinspect-results/accesses_sqlinspect.csv"
SCOPE = ROOT / "database-scope/studied-tables.txt"
OUT = ROOT / "02-access-analysis/statistics"
FIG, TAB = OUT / "figures", OUT / "tables"

# Expected sizes of the inputs: the script stops if the data changed.
EXPECTED = {"accesses_other.csv": 138, "accesses_sqlinspect.csv": 641,
            "studied-tables.txt": 22}

MECHANISMS = ["PO", "QUERY_API", "SQL", "JDBC_HELPER"]
OPERATIONS = ["SELECT", "SAVE", "UPDATE", "DELETE", "INSERT"]
READ_OPS = {"SELECT"}
WRITE_OPS = {"SAVE", "UPDATE", "DELETE", "INSERT"}
TOP_FILES, TOP_HIGHLIGHT = 15, 5

# Style ---------------------------------------------------------------------
INK, INK2 = "#1D1D1F", "#86868B"
NEUTRAL, NEUTRAL_DARK, GRID = "#D2D2D7", "#A1A1A6", "#E5E5EA"
ACCENT, ACCENT_DARK = "#0071E3", "#004A99"
FONTS = ["SF Pro Display", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
WIDTH, HEIGHT, HEIGHT_TALL = 8.0, 5.0, 8.5          # inches
LEFT, RIGHT, BOTTOM, TOP = 2.9, 0.35, 0.45, 1.0     # margins, inches
TITLE_Y, SUBTITLE_Y, X0 = 0.38, 0.66, 0.3            # inches from top / left
BAR_H = 0.6


def fail(msg):
    sys.exit(f"access_stats.py: {msg}")


def apply_style():
    available = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in FONTS if f in available), "DejaVu Sans")
    plt.rcParams.update({
        "font.family": font, "font.size": 10, "text.color": INK,
        "axes.labelcolor": INK2, "axes.edgecolor": NEUTRAL,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": False, "xtick.color": INK2, "ytick.color": INK2,
        "xtick.labelsize": 9, "ytick.labelsize": 9,
        "xtick.major.size": 0, "ytick.major.size": 0,
        "figure.facecolor": "white", "axes.facecolor": "white",
        "savefig.facecolor": "white",
    })


def new_figure(title, subtitle, height=HEIGHT):
    """Figure with the common margins, a left-aligned title and subtitle."""
    fig = plt.figure(figsize=(WIDTH, height))
    fig.subplots_adjust(left=LEFT / WIDTH, right=1 - RIGHT / WIDTH,
                        bottom=BOTTOM / height, top=1 - TOP / height)
    ax = fig.add_subplot()
    fig.text(X0 / WIDTH, 1 - TITLE_Y / height, title, fontsize=15,
             fontweight="bold", color=INK, va="baseline")
    fig.text(X0 / WIDTH, 1 - SUBTITLE_Y / height, subtitle, fontsize=10,
             color=INK2, va="baseline")
    return fig, ax


def hbar_axes(ax):
    """Horizontal bars: no left spine, no y ticks, light bottom axis."""
    ax.spines["left"].set_visible(False)
    ax.set_yticks([])
    ax.tick_params(axis="x", colors=INK2, labelsize=8)


def center_horizontally(fig, ax):
    """Shift the axes so that everything drawn in it is centred in the figure."""
    fig.canvas.draw()
    bb = ax.get_tightbbox(fig.canvas.get_renderer())
    dx = (fig.bbox.width / 2 - (bb.x0 + bb.x1) / 2) / fig.bbox.width
    pos = ax.get_position()
    ax.set_position([pos.x0 + dx, pos.y0, pos.width, pos.height])


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=200)
    plt.close(fig)


def brace(ax, x, y0, y1, w, color=INK2, lw=0.8):
    """Vertical curly brace from y0 to y1 at x, pointing right by w (data)."""
    r = min(0.35, abs(y1 - y0) / 4)
    s = 1 if y1 > y0 else -1
    ym, xm = (y0 + y1) / 2, x + w / 2
    verts = [(x, y0), (xm, y0), (xm, y0 + s * r),
             (xm, ym - s * r), (xm, ym), (x + w, ym),
             (xm, ym), (xm, ym + s * r),
             (xm, y1 - s * r), (xm, y1), (x, y1)]
    codes = [MPath.MOVETO, MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CURVE3, MPath.CURVE3,
             MPath.CURVE3, MPath.CURVE3,
             MPath.LINETO, MPath.CURVE3, MPath.CURVE3]
    ax.add_patch(PathPatch(MPath(verts, codes), fill=False, edgecolor=color,
                           lw=lw, capstyle="round", clip_on=False))


def pct(a, b):
    return f"{round(100 * a / b)}%"


# Data ------------------------------------------------------------------------
def read_csv(path):
    if not path.exists():
        fail(f"input not found: {path.relative_to(ROOT)}")
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def read_scope():
    """Tables in file order, their sub-domain (# comment) and the commit."""
    groups, commit, current = [], None, None
    for line in SCOPE.read_text().splitlines():
        line = line.strip()
        m = re.search(r"@\s*([0-9a-f]{7,40})", line)
        if line.startswith("#") and m and commit is None:
            commit = m.group(1)[:7]
        elif line.startswith("#"):
            current = None
            if not re.search(r"validated|@", line, re.I):
                current = (line.lstrip("# ").strip(), [])
                groups.append(current)
        elif line:
            if current is None:
                current = ("(no group)", [])
                groups.append(current)
            current[1].append(line.upper())
    return [(g, t) for g, t in groups if t], commit


def load():
    other, sqli = read_csv(OTHER), read_csv(SQLI)
    groups, commit = read_scope()
    tables = [t for _, ts in groups for t in ts]
    got = {"accesses_other.csv": len(other), "accesses_sqlinspect.csv": len(sqli),
           "studied-tables.txt": len(tables)}
    bad = [f"{k}: {got[k]} rows, expected {v}" for k, v in EXPECTED.items()
           if got[k] != v]
    if bad:
        fail("input totals changed, check the inputs then update EXPECTED:\n  "
             + "\n  ".join(bad))
    if len(set(tables)) != len(tables):
        fail("duplicate table in studied-tables.txt")
    for r in other:
        r["tables_list"] = [t.upper() for t in r["tables"].split(";") if t]
        if r["mechanism"] not in MECHANISMS:
            fail(f"unknown mechanism {r['mechanism']!r} at {r['file']}:{r['line']}")
        if r["operation"] not in OPERATIONS:
            fail(f"unknown operation {r['operation']!r} at {r['file']}:{r['line']}")
        if not r["tables_list"] or set(r["tables_list"]) - set(tables):
            fail(f"table outside the 22 at {r['file']}:{r['line']}: {r['tables']}")
    return other, sqli, groups, tables, commit or "?"


def short_package(path):
    """org/compiere/asset/model/X.java -> asset.model; base module -> base.*"""
    m = re.search(r"/(?:org|com)/(.*)/[^/]+\.java$", path)
    pkg = m.group(1).replace("/", ".") if m else "?"
    pkg = re.sub(r"^(org\.)?compiere\.|^adempiere\.", "", pkg)
    if path.split("/", 1)[0] == "base":
        pkg = "base." + pkg
    return pkg


# Statistics ------------------------------------------------------------------
def compute(other, sqli, groups, tables):
    s = {"n": len(other), "n_tables": len(tables)}
    ops_seen = {r["operation"] for r in other}
    s["ops"] = [o for o in OPERATIONS if o in ops_seen or o != "INSERT"]
    mo = Counter((r["mechanism"], r["operation"]) for r in other)
    mech_tot = Counter(r["mechanism"] for r in other)
    s["mo"], s["mech_tot"] = mo, mech_tot
    s["op_tot"] = Counter(r["operation"] for r in other)
    s["mechs"] = sorted(MECHANISMS, key=lambda m: (-mech_tot[m], MECHANISMS.index(m)))

    rw = {t: Counter() for t in tables}
    for r in other:
        kind = "read" if r["operation"] in READ_OPS else "write"
        for t in r["tables_list"]:
            rw[t][kind] += 1
    s["rw"] = rw
    s["multi"] = [r for r in other if len(r["tables_list"]) > 1]
    s["table_uses"] = sum(len(r["tables_list"]) for r in other)
    s["zero_tables"] = [t for t in tables if sum(rw[t].values()) == 0]
    s["top_table"] = max(tables, key=lambda t: (sum(rw[t].values()), -tables.index(t)))

    per_file = Counter(r["file"] for r in other)
    s["files"] = sorted(per_file.items(), key=lambda kv: (-kv[1], Path(kv[0]).stem))
    s["modules"] = Counter(r["file"].split("/", 1)[0] for r in other).most_common()
    s["packages"] = Counter(short_package(r["file"]) for r in other).most_common()

    def resolved(r):
        return r["sql"].strip() not in ("", "{{na}}")
    pattern = re.compile(r"\b(" + "|".join(map(re.escape, tables)) + r")\b", re.I)
    s["sqli"] = {
        "hotspots": len(sqli),
        "resolved": sum(map(resolved, sqli)),
        "in_scope": sum(r["in_scope"].strip().lower() == "yes" for r in sqli),
        "mention": sum(bool(pattern.search(r["sql"])) for r in sqli if resolved(r)),
        "mechanisms": Counter(r["mechanism"] for r in sqli),
    }
    if s["sqli"]["in_scope"] != s["sqli"]["mention"]:
        print(f"warning: in_scope column says {s['sqli']['in_scope']}, regex on the "
              f"resolved SQL finds {s['sqli']['mention']} queries on the 22 tables")
    s["complexity"] = complexity(other)
    return s


RX = {
    "joins": re.compile(r"\bJOIN\b", re.I),
    "subqueries": re.compile(r"\(\s*SELECT\b", re.I),
    "aggregates": re.compile(r"\b(COUNT|SUM|AVG|MIN|MAX)\s*\(", re.I),
    "group_by": re.compile(r"\bGROUP\s+BY\b", re.I),
}


def complexity(other):
    """T1: regex measures on the snippet of the SQL and QUERY_API accesses.

    concat_or_dynamic: the text is built at run time (string concatenation
    with '+', or a Query whose where clause is a Java variable, not a literal).
    complete: the snippet ends the statement (';'); otherwise it is only the
    first line or a fragment of a multi-line query.
    """
    rows = []
    for r in other:
        if r["mechanism"] not in ("SQL", "QUERY_API") or not r["snippet"].strip():
            continue
        sn = r["snippet"]
        row = {"file": r["file"], "line": r["line"], "mechanism": r["mechanism"],
               "operation": r["operation"], "tables": r["tables"]}
        for k, rx in RX.items():
            row[k] = len(rx.findall(sn))
        code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', sn)   # strip string literals
        if r["mechanism"] == "QUERY_API":
            m = re.search(r"new\s+Query\s*\(([^,]*),([^,]*),\s*([^,]+)", code)
            dyn = bool(m and not m.group(3).strip().startswith('""')) or "+" in code
        else:
            dyn = "+" in code
        row["concat_or_dynamic"] = "yes" if dyn else "no"
        row["complete"] = "yes" if sn.rstrip().endswith(";") else "no"
        row["snippet"] = sn
        rows.append(row)
    return rows


# Figures ---------------------------------------------------------------------
def fig_mechanism_operation(s, commit):
    mechs, ops, mo = s["mechs"], s["ops"], s["mo"]
    po = s["mech_tot"]["PO"]
    fig, ax = new_figure(
        f"{pct(po, s['n'])} of the accesses go through the ORM (PO)",
        f"{s['n']} call sites to the {s['n_tables']} tables, by mechanism and "
        f"operation, commit {commit}")
    vmax = max(mo.values())
    cmap = LinearSegmentedColormap.from_list("accent", ["#E6F0FC", ACCENT])
    for i, m in enumerate(mechs):
        for j, o in enumerate(ops):
            v = mo[(m, o)]
            if v == 0:
                ax.text(j, i, "–", ha="center", va="center", color=INK2, fontsize=11)
                continue
            f = v / vmax
            ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fc=cmap(f), ec="white", lw=2))
            ax.text(j, i, str(v), ha="center", va="center", fontsize=12,
                    color="white" if f > .45 else INK)
    for i, m in enumerate(mechs):
        ax.text(len(ops) - .5 + .35, i, str(s["mech_tot"][m]), va="center", color=INK2)
        ax.text(-.5 - .15, i, m, ha="right", va="center", color=INK, fontsize=10)
    for j, o in enumerate(ops):
        ax.text(j, len(mechs) - .5 + .35, str(s["op_tot"][o]), ha="center",
                va="top", color=INK2)
        ax.text(j, -.5 - .12, o, ha="center", va="bottom", color=INK2, fontsize=9)
    ax.text(len(ops) - .5 + .35, -.5 - .12, "total", va="bottom", color=INK2, fontsize=9)
    ax.text(-.5 - .15, len(mechs) - .5 + .35, "total", ha="right", va="top",
            color=INK2, fontsize=9)
    # Highlight the largest cell.
    (mi, oi), vm = max(mo.items(), key=lambda kv: kv[1])
    i, j = mechs.index(mi), ops.index(oi)
    ax.add_patch(Rectangle((j - .5 + .03, i - .5 + .03), .94, .94, fill=False,
                           ec=ACCENT_DARK, lw=1.6))
    note = ("saves through the ORM:\ninvisible to SQLInspect"
            if (mi, oi) == ("PO", "SAVE") else f"{mi} × {oi}")
    xl = j + .38
    ax.add_line(Line2D([xl, xl], [i - .5, -1.05], color=ACCENT, lw=.8))
    ax.text(xl + .05, -1.08, f"{vm} {note}", color=ACCENT, va="bottom", fontsize=9.5)
    ax.set_xlim(-.5, len(ops) + .3)
    ax.set_ylim(len(mechs) + .1, -1.35)
    ax.axis("off")
    center_horizontally(fig, ax)
    save(fig, "mechanism_operation")


def fig_accesses_per_table(s, groups, commit):
    rw, top = s["rw"], s["top_table"]
    total = lambda t: rw[t]["read"] + rw[t]["write"]  # noqa: E731
    zeros = s["zero_tables"]
    fig, ax = new_figure(
        f"{top} gets {pct(total(top), s['n'])} of the accesses; "
        f"{len(zeros)} tables are never used",
        f"{s['n']} call sites give {s['table_uses']} table uses "
        f"({len(s['multi'])} access spans {len(s['multi'][0]['tables_list']) if s['multi'] else 0} "
        f"tables), commit {commit}", height=HEIGHT_TALL)
    hbar_axes(ax)
    labels = blended_transform_factory(fig.transFigure, ax.transData)
    y, ys = 0.0, {}
    for g, ts in groups:
        ax.text(X0 / WIDTH, y, g.upper(), transform=labels, fontsize=7.5,
                color=INK2, va="center")
        y += .95
        for t in sorted(ts, key=lambda t: (-total(t), ts.index(t))):
            ys[t] = y
            y += 1
        y += .45
    vmax = max(total(t) for t in ys)
    gap = vmax * .006   # ~2 px of white between the segments
    for t, yy in ys.items():
        hi = t == top
        r, w = rw[t]["read"], rw[t]["write"]
        ax.text(X0 / WIDTH, yy, t, transform=labels, va="center", fontsize=9,
                color=INK)
        ax.barh(yy, r, height=BAR_H, color=ACCENT if hi else NEUTRAL, lw=0)
        ax.barh(yy, w, left=r + (gap if r and w else 0), height=BAR_H,
                color=ACCENT_DARK if hi else NEUTRAL_DARK, lw=0)
        end = r + w + (gap if r and w else 0)
        lab = f"{r + w}" + (f"   {r} read · {w} write" if hi else "")
        ax.text(end + vmax * .012, yy, lab, va="center", fontsize=9,
                color=INK if hi else INK2)
    if zeros:
        y0, y1 = min(ys[t] for t in zeros), max(ys[t] for t in zeros)
        bx = vmax * .05
        brace(ax, bx, y0 - .3, y1 + .3, vmax * .025)
        ax.text(bx + vmax * .04, (y0 + y1) / 2,
                f"{len(zeros)} tables never accessed → removed from the LSS (2.5)",
                va="center", fontsize=9, color=INK2)
    ax.set_ylim(y - .3, -.6)
    ax.set_xlim(0, vmax * 1.5)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    handles = [Rectangle((0, 0), 1, 1, color=NEUTRAL), Rectangle((0, 0), 1, 1, color=NEUTRAL_DARK)]
    ax.legend(handles, ["read", "write"], loc="upper right", frameon=False, ncol=2,
              fontsize=8.5, handlelength=.9, handleheight=.9, labelcolor=INK2,
              bbox_to_anchor=(1, 1.02), borderaxespad=0, columnspacing=1)
    save(fig, "accesses_per_table")


def fig_accesses_per_file(s, commit):
    files = s["files"]
    top, rest = files[:TOP_FILES], files[TOP_FILES:]
    n_top = sum(v for _, v in files[:TOP_HIGHLIGHT])
    mods = ", ".join(f"{m} {v}" for m, v in s["modules"])
    fig, ax = new_figure(
        f"{TOP_HIGHLIGHT} files hold {pct(n_top, s['n'])} of the accesses",
        f"{s['n']} call sites in {len(files)} files; by module: {mods}")
    hbar_axes(ax)
    labels = blended_transform_factory(fig.transFigure, ax.transData)
    rows = [(Path(f).stem, short_package(f), v) for f, v in top]
    if rest:
        rows.append((f"{len(rest)} other files", "", sum(v for _, v in rest)))
    vmax = max(v for *_, v in rows)
    for i, (name, pkg, v) in enumerate(rows):
        hi, other = i < TOP_HIGHLIGHT, rest and i == len(rows) - 1
        ax.barh(i, v, height=BAR_H, lw=0,
                color=ACCENT if hi else NEUTRAL, alpha=.55 if other else 1)
        ax.text(v + vmax * .012, i, str(v), va="center", fontsize=9,
                color=INK if hi else INK2)
        ax.text(X0 / WIDTH, i, name, transform=labels, va="center", fontsize=9,
                color=INK2 if other else INK)
        ax.text(-vmax * .015, i, pkg, va="center", ha="right", fontsize=7.5, color=INK2)
    bx = vmax * 1.1
    brace(ax, bx, -.35, TOP_HIGHLIGHT - 1 + .35, vmax * .04, color=ACCENT)
    ax.text(bx + vmax * .07, (TOP_HIGHLIGHT - 1) / 2,
            f"{TOP_HIGHLIGHT} files of {len(files)}\n= {pct(n_top, s['n'])} of the accesses",
            va="center", fontsize=9.5, color=ACCENT)
    ax.set_ylim(len(rows) - .5, -.6)
    ax.set_xlim(0, vmax * 1.6)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    save(fig, "accesses_per_file")


def fig_sqlinspect_vs_script(s, commit):
    q = s["sqli"]
    fig, ax = new_figure(
        f"SQLInspect finds {'no' if q['in_scope'] == 0 else q['in_scope']} access"
        f"{'es' if q['in_scope'] > 1 else ''} to our tables; the script finds {s['n']}",
        f"Same scale: what each method reports, commit {commit}")
    hbar_axes(ax)
    labels = blended_transform_factory(fig.transFigure, ax.transData)
    rows = [("SQLINSPECT", None),
            ("JDBC hotspots", q["hotspots"]),
            ("SQL resolved (not {{na}})", q["resolved"]),
            (f"on the {s['n_tables']} tables", q["in_scope"]),
            ("OUR SCRIPT", None),
            (f"accesses to the {s['n_tables']} tables", s["n"])]
    vmax = max(v for _, v in rows if v is not None)
    y = 0.0
    for name, v in rows:
        if v is None:
            if y:
                y += .5
            ax.text(X0 / WIDTH, y, name, transform=labels, fontsize=7.5,
                    color=INK2, va="center")
            y += .95
            continue
        script = name.startswith("accesses")
        ax.text(X0 / WIDTH, y, name, transform=labels, va="center", fontsize=9.5)
        ax.barh(y, v, height=BAR_H, lw=0, color=ACCENT if script else NEUTRAL)
        if v == 0:
            ax.text(vmax * .008, y, "0", va="center", fontsize=24, color=ACCENT)
            yz = y
        else:
            ax.text(v + vmax * .01, y, str(v), va="center", fontsize=9,
                    color=INK if script else INK2)
        ys = y
        y += 1
    ax.text(s["n"] + vmax * .08, ys,
            "SQLInspect follows JDBC calls only;\nADempiere reaches these tables "
            "through the ORM (PO)\nand the Query API", va="center", fontsize=9, color=INK2)
    if q["in_scope"] == 0:
        ax.add_line(Line2D([vmax * .06, vmax * .3], [yz, yz], color=ACCENT, lw=.8))
        ax.text(vmax * .31, yz, "no query of SQLInspect mentions the studied tables",
                va="center", fontsize=9, color=ACCENT)
    ax.set_ylim(y - .3, -.6)
    ax.set_xlim(0, vmax * 1.1)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    save(fig, "sqlinspect_vs_script")


# Tables ----------------------------------------------------------------------
def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def md(header, rows):
    num = [all(re.fullmatch(r"[\d.]+%?", str(r[i])) for r in rows)
           for i in range(len(header))]
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---:" if n else "---" for n in num) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def write_tables(s, groups, commit):
    n, q = s["n"], s["sqli"]
    summary, sections = [], []

    # F1
    hdr = ["mechanism"] + s["ops"] + ["total", "share"]
    rows = [[m] + [s["mo"][(m, o)] for o in s["ops"]]
            + [s["mech_tot"][m], pct(s["mech_tot"][m], n)] for m in s["mechs"]]
    rows.append(["total"] + [s["op_tot"][o] for o in s["ops"]] + [n, "100%"])
    sections.append(("F1. Mechanism × operation", md(hdr, rows)))
    for m in s["mechs"]:
        for o in s["ops"]:
            summary.append(["F1", "mechanism_operation", f"{m}/{o}", s["mo"][(m, o)]])
    # F2
    rows = []
    for g, ts in groups:
        for t in ts:
            r, w = s["rw"][t]["read"], s["rw"][t]["write"]
            rows.append([g, t, r, w, r + w, pct(r + w, n)])
            summary += [["F2", "table_read", t, r], ["F2", "table_write", t, w]]
    sections.append(("F2. Accesses per table (an access counts once per table)",
                     md(["sub-domain", "table", "read", "write", "total",
                         "share of accesses"], rows)))
    # F3
    rows, cum = [], 0
    for i, (f, v) in enumerate(s["files"], 1):
        cum += v
        rows.append([i, Path(f).stem, short_package(f), f.split("/", 1)[0], v, pct(cum, n)])
        summary.append(["F3", "file", f, v])
    sections.append(("F3. Accesses per file", md(
        ["rank", "class", "package", "module", "accesses", "cumulative"], rows)))
    sections.append(("F3. Accesses per module", md(
        ["module", "accesses", "share"], [[m, v, pct(v, n)] for m, v in s["modules"]])))
    sections.append(("F3. Accesses per package", md(
        ["package", "accesses", "share"], [[p, v, pct(v, n)] for p, v in s["packages"]])))
    summary += [["F3", "module", m, v] for m, v in s["modules"]]
    summary += [["F3", "package", p, v] for p, v in s["packages"]]
    # F4
    f4 = [("SQLInspect", "JDBC hotspots", q["hotspots"]),
          ("SQLInspect", "SQL resolved (not {{na}}, not empty)", q["resolved"]),
          ("SQLInspect", f"on the {s['n_tables']} tables (in_scope = yes)", q["in_scope"]),
          ("SQLInspect", f"resolved SQL naming one of the {s['n_tables']} tables (regex check)",
           q["mention"]),
          ("script", f"accesses to the {s['n_tables']} tables", n)]
    sections.append(("F4. SQLInspect vs script", md(["method", "measure", "count"], f4)))
    summary += [["F4", meth, meas, v] for meth, meas, v in f4]
    summary += [["F2", "zero_tables", t, 0] for t in s["zero_tables"]]
    summary += [["F2", "multi_table_access", f"{r['file']}:{r['line']}", r["tables"]]
                for r in s["multi"]]
    write_csv(TAB / "summary.csv", ["figure", "measure", "key", "value"], summary)

    # T1
    cx = s["complexity"]
    cols = ["file", "line", "mechanism", "operation", "tables", "joins",
            "subqueries", "aggregates", "group_by", "concat_or_dynamic", "complete",
            "snippet"]
    write_csv(TAB / "complexity.csv", cols, [[r[c] for c in cols] for r in cx])
    agg = []
    for mech in ("SQL", "QUERY_API"):
        sub = [r for r in cx if r["mechanism"] == mech]
        agg.append([mech, len(sub)]
                   + [sum(r[k] > 0 for r in sub) for k in RX]
                   + [sum(r["concat_or_dynamic"] == "yes" for r in sub),
                      sum(r["complete"] == "no" for r in sub)])
    agg.append(["total"] + [sum(a[i] for a in agg) for i in range(1, len(agg[0]))])
    t1_sum = md(["mechanism", "accesses", "with join", "with subquery",
                 "with aggregate", "with GROUP BY", "concatenated or dynamic",
                 "fragment only"], agg)
    t1_rows = md(["access", "mech.", "op.", "joins", "subq.", "aggr.", "group by",
                  "concat/dyn.", "complete"],
                 [[f"{Path(r['file']).name}:{r['line']}", r["mechanism"], r["operation"],
                   r["joins"], r["subqueries"], r["aggregates"], r["group_by"],
                   r["concat_or_dynamic"], r["complete"]] for r in cx])
    sections.insert(0, ("T1. Complexity of the SQL and QUERY_API snippets (counts of accesses)",
                        t1_sum))
    sections.append(("T1. Complexity per access", t1_rows))

    text = ["# Step 2.4: statistics (generated)", "",
            "Generated by `uv run tools/statistics/access_stats.py` "
            f"(commit {commit}). Do not edit by hand.", ""]
    for title, body in sections:
        text += [f"## {title}", "", body, ""]
    (OUT / "stats.md").write_text("\n".join(text))


def main():
    apply_style()
    other, sqli, groups, tables, commit = load()
    s = compute(other, sqli, groups, tables)
    fig_mechanism_operation(s, commit)
    fig_accesses_per_table(s, groups, commit)
    fig_accesses_per_file(s, commit)
    fig_sqlinspect_vs_script(s, commit)
    write_tables(s, groups, commit)
    print(f"{s['n']} accesses, {s['sqli']['hotspots']} SQLInspect hotspots, "
          f"{s['n_tables']} tables: 4 figures, 2 tables and stats.md written "
          f"to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
