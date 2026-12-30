"""
Draw the simplified conceptual schema of the report.

Written with Claude Opus 5.6 (AI-generated), 30.12.2026.

The full CS (01-schema-reconstruction/conceptual-schema/) shows every attribute
and cannot be read on an A4 page. This figure keeps the 22 entity types and the
40 relationship types only. A_ASSET is drawn as a tall column, because 14 other
entity types belong to an asset: each of these links is then one short line.

The position of the boxes and of the lines is written by hand. The relationship
types are read from the CSV files of step 1, and the script stops if the lines
drawn are not exactly these relationship types.

Inputs:  01-schema-reconstruction/physical-schema/{columns,foreign_keys}.csv
         01-schema-reconstruction/foreign-key-inference/implicit_fks.csv
Output:  report/figures/simplified_cs.png

Usage:   uv run tools/report/simplified_cs.py
"""

import csv
import os
import sys
from collections import Counter
from pathlib import Path

# Quarto runs this script from Jupyter, which sets MPLBACKEND to a module that is
# not in the project environment: matplotlib would then fail at import.
os.environ["MPLBACKEND"] = "Agg"

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

ROOT = Path(__file__).resolve().parents[2]
STEP1 = ROOT / "01-schema-reconstruction"
OUT = ROOT / "report/figures/simplified_cs.png"

# Same colours as the figures of step 2; blue only means "not declared"
INK, INK2, PANEL, BORDER = "#1D1D1F", "#6E6E73", "#F2F2F5", "#A1A1A6"
ACCENT = "#0071E3"
DASHED = (0, (3.2, 2.2))

# One unit is one millimetre on the page, so font sizes are the printed ones
WIDTH, HEIGHT = 160, 114
W, H = 22, 8.4                               # size of a box
HEAD = 1.7                                   # length of an arrow head
X1, X2, X3, X4, X5 = 12.5, 47, 80, 113, 147  # centres of the five columns

POS = {
    "A_DEPRECIATION": (X1, 100), "A_DEPRECIATION_METHOD": (X1, 89.5),
    "A_DEPRECIATION_CONVENTION": (X1, 79),
    "A_ASSET_GROUP_ACCT": (X2, 100), "A_ASSET_ACCT": (X2, 82),
    "A_ASSET_INFO_FIN": (X2, 62), "A_ASSET_INFO_INS": (X2, 52),
    "A_ASSET_INFO_LIC": (X2, 42), "A_ASSET_INFO_OTH": (X2, 32),
    "A_ASSET_INFO_TAX": (X2, 22), "A_ASSET_PRODUCT": (X2, 5.5),
    "A_ASSET_GROUP": (X3, 100), "A_ASSET": (X3, 44.5),
    "A_ASSET_CLASS": (X4, 100), "A_ASSET_TYPE": (X5, 100),
    "A_ASSET_CHANGE": (X4, 69), "A_ASSET_ADDITION": (X4, 55.5),
    "A_ASSET_DISPOSED": (X4, 36.5), "A_ASSET_SPLIT": (X4, 24.5),
    "A_ASSET_DELIVERY": (X4, 5.5),
    "A_DEPRECIATION_EXP": (X5, 46), "A_DEPRECIATION_WORKFILE": (X5, 15),
}
ASSET_BOTTOM, ASSET_TOP = 1.3, 88.0
# Edges of the columns
L2, R2 = X2 - W / 2, X2 + W / 2
L3, R3 = X3 - W / 2, X3 + W / 2
L4, R4 = X4 - W / 2, X4 + W / 2
L5, R1 = X5 - W / 2, X1 + W / 2
FRAME = L2 - 2  # left edge of the accounting frame


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def relationship_types():
    """Return a Counter {(table, target, mandatory, implicit): number}."""
    nullable = {(r["table_name"], r["column_name"]): r["is_nullable"] == "true"
                for r in read(STEP1 / "physical-schema/columns.csv")}
    fks = [(r["table_name"], r["column_name"], r["ref_table"], False)
           for r in read(STEP1 / "physical-schema/foreign_keys.csv")
           if r["internal"] == "true"]
    fks += [(r["table"], r["column"], r["target_table"], True)
            for r in read(STEP1 / "foreign-key-inference/implicit_fks.csv")
            if r["target_table"] in POS]
    return Counter((t, ref, not nullable[t, c], imp) for t, c, ref, imp in fks)


class Diagram:
    """The axes, and the relationship types drawn so far."""

    def __init__(self):
        self.fig, self.ax = plt.subplots(figsize=(WIDTH / 25.4, HEIGHT / 25.4))
        self.fig.subplots_adjust(0, 0, 1, 1)
        self.ax.set(xlim=(0, WIDTH), ylim=(0, HEIGHT))
        self.ax.axis("off")
        self.drawn = Counter()

    def panel(self, x0, y0, x1, y1, title="", edge="none"):
        self.ax.add_patch(FancyBboxPatch(
            (x0, y0), x1 - x0, y1 - y0, facecolor=PANEL, edgecolor=edge, lw=0.7,
            boxstyle="round,pad=0,rounding_size=1.2", zorder=0))
        if title:
            self.ax.text(x0 + 1.6, y1 - 1.6, title, fontsize=5.4, color=INK2,
                         va="top", linespacing=1.15, zorder=1)

    def box(self, name):
        """Draw an entity type: common prefix in grey, own name below it."""
        x, y = POS[name]
        if name == "A_ASSET":
            y0, y1 = ASSET_BOTTOM, ASSET_TOP
        else:
            y0, y1 = y - H / 2, y + H / 2
        self.ax.add_patch(FancyBboxPatch(
            (x - W / 2, y0), W, y1 - y0, zorder=4,
            facecolor="#E3E3E8" if name == "A_ASSET" else "white",
            edgecolor=INK if name == "A_ASSET" else BORDER,
            lw=1.2 if name == "A_ASSET" else 0.7,
            boxstyle="round,pad=0,rounding_size=0.8"))
        style = dict(ha="center", va="center", zorder=5)
        for prefix in ("A_ASSET_", "A_DEPRECIATION_", "A_"):
            if name.startswith(prefix) and name != "A_ASSET":
                self.ax.text(x, y + 1.9, prefix, fontsize=5.4, color=INK2, **style)
                self.ax.text(x, y - 1.4, name[len(prefix):], fontsize=7.4,
                             color=INK, **style)
                return
        self.ax.text(x, y, name, fontsize=10, color=INK, fontweight="bold", **style)

    def arrow(self, points, color, linestyle):
        """Draw the line, then a solid head (a dashed head is hard to read)."""
        (xa, ya), (xb, yb) = points[-2:]
        length = abs(xb - xa) + abs(yb - ya)  # the last segment is straight
        ux, uy = (xb - xa) / length, (yb - ya) / length
        base = (xb - HEAD * ux, yb - HEAD * uy)
        xs, ys = zip(*points[:-1], base)
        self.ax.plot(xs, ys, color=color, lw=0.9, linestyle=linestyle, zorder=3,
                     solid_capstyle="butt", dash_capstyle="butt",
                     solid_joinstyle="miter", dash_joinstyle="miter")
        half = HEAD * 0.42
        self.ax.add_patch(Polygon(
            [(xb, yb), (base[0] - half * uy, base[1] + half * ux),
             (base[0] + half * uy, base[1] - half * ux)],
            closed=True, facecolor=color, lw=0, zorder=3))

    def link(self, tables, target, points, optional=False, implicit=False,
             number=1, role=None):
        """Draw one arrow along points; it stands for number relationship types
        from each of the tables to the target."""
        for table in tables.split():
            self.drawn[table, target, not optional, implicit] += number
        color = ACCENT if implicit else INK
        self.arrow(points, color, DASHED if optional else "-")
        (xa, ya), (xb, yb) = points[0], points[1]
        if number > 1:
            self.ax.text((xa + xb) / 2 + 0.8, ya + 0.7, f"×{number}", fontsize=6.4,
                         color=INK, ha="center", va="bottom", zorder=5)
        if role:
            self.ax.text((xa + xb) / 2, ya - 0.6, role, fontsize=5.4,
                         color=INK2, ha="center", va="top", zorder=5)

    def legend(self, x, y):
        self.ax.text(x, y, "How to read an arrow", fontsize=6.4, color=INK,
                     fontweight="bold", va="center")
        rows = [("-", INK, "exactly one\ntarget (1-1)"),
                (DASHED, INK, "at most one\ntarget (0-1)"),
                ("-", ACCENT, "not declared in\nthe database")]
        for i, (style, color, text) in enumerate(rows):
            yi = y - 7.5 - 8 * i
            self.arrow([(x, yi), (x + 8, yi)], color, style)
            self.ax.text(x + 10, yi, text, fontsize=6, color=INK, va="center",
                         linespacing=1.2)
        self.ax.text(x, y - 32, "×2: two relationship\ntypes per table", fontsize=6,
                     color=INK, va="center", linespacing=1.2)
        self.ax.text(x, y - 41, "From the accounting\nframe: from both of\nits tables",
                     fontsize=6, color=INK, va="center", linespacing=1.2)


def draw(d):
    # Sub-domains
    d.panel(0.5, 72.8, 24.5, 113, "DEPRECIATION\nCATALOGUES")
    d.panel(FRAME, 75.8, R2 + 2, 113, "ACCOUNTING", edge=BORDER)
    d.panel(L2 - 2, 15.8, R2 + 2, 71.5, "INFORMATION RECORDS")
    d.panel(L3 - 2, 0, R3 + 2, 113, "ASSET AND CLASSIFICATION")
    d.panel(R3 - 2, 93.8, 159.5, 113)
    d.panel(L2 - 2, 0, L3 + 2, 11.2)
    d.panel(L4 - 2, 0, R4 + 2, 78.5, "ASSET MOVEMENTS")
    d.panel(L5 - 2, 9.3, 159.5, 55.5, "DEPRECIATION")
    for name in POS:
        d.box(name)

    def y(name):
        return POS["A_" + name][1]

    # One asset owns every record around it: left side, then right side
    for name in ("ASSET_ACCT", "ASSET_INFO_FIN", "ASSET_INFO_LIC", "ASSET_PRODUCT"):
        d.link("A_" + name, "A_ASSET", [(R2, y(name)), (L3, y(name))])
    for name in ("ASSET_INFO_INS", "ASSET_INFO_OTH", "ASSET_INFO_TAX"):
        d.link("A_" + name, "A_ASSET", [(R2, y(name)), (L3, y(name))], implicit=True)
    for name in ("ASSET_ADDITION", "ASSET_DELIVERY"):
        d.link("A_" + name, "A_ASSET", [(L4, y(name)), (R3, y(name))])
    for name in ("DEPRECIATION_EXP", "DEPRECIATION_WORKFILE"):
        d.link("A_" + name, "A_ASSET", [(L5, y(name)), (R3, y(name))])
    for name, role in (("ASSET_CHANGE", "parent"), ("ASSET_DISPOSED", "trade")):
        up, down = y(name) + 2, y(name) - 1.2
        d.link("A_" + name, "A_ASSET", [(L4, up), (R3, up)])
        d.link("A_" + name, "A_ASSET", [(L4, down), (R3, down)], optional=True, role=role)
    up, down = y("ASSET_SPLIT") + 2, y("ASSET_SPLIT") - 1.2
    d.link("A_ASSET_SPLIT", "A_ASSET", [(L4, up), (R3, up)])
    d.link("A_ASSET", "A_ASSET_SPLIT", [(R3, down), (L4, down)], optional=True, role="split")
    d.link("A_ASSET", "A_ASSET", [(L3, 76), (L3 - 5.5, 76), (L3 - 5.5, 71.5), (L3, 71.5)],
           optional=True)
    d.ax.text(L3 - 6.2, 73.7, "parent", fontsize=5.4, color=INK2, ha="right", va="center")

    # Classification
    top = POS["A_ASSET_GROUP"][1]
    d.link("A_ASSET", "A_ASSET_GROUP", [(X3, ASSET_TOP), (X3, top - H / 2)])
    d.link("A_ASSET_GROUP", "A_ASSET_CLASS", [(R3, top), (L4, top)], optional=True)
    d.link("A_ASSET_GROUP", "A_ASSET_TYPE",
           [(X3 + 7, top + H / 2), (X3 + 7, 107.4), (X5, 107.4), (X5, top + H / 2)],
           optional=True)
    d.link("A_ASSET", "A_ASSET_CLASS", [(R3, 86), (X4, 86), (X4, top - H / 2)], optional=True)
    d.link("A_ASSET", "A_ASSET_TYPE", [(R3, 82), (X5, 82), (X5, top - H / 2)], optional=True)

    # Accounting
    d.link("A_ASSET_GROUP_ACCT", "A_ASSET_GROUP", [(R2, top), (L3, top)])
    for name in ("DEPRECIATION", "DEPRECIATION_METHOD", "DEPRECIATION_CONVENTION"):
        d.link("A_ASSET_ACCT A_ASSET_GROUP_ACCT", "A_" + name,
               [(FRAME, y(name)), (R1, y(name))], number=2, optional=name != "DEPRECIATION")

    # Between movements and depreciation
    d.link("A_ASSET_CHANGE", "A_ASSET_ADDITION",
           [(X4, y("ASSET_CHANGE") - H / 2), (X4, y("ASSET_ADDITION") + H / 2)], optional=True)
    exp, work = y("DEPRECIATION_EXP"), y("DEPRECIATION_WORKFILE")
    d.link("A_DEPRECIATION_EXP", "A_ASSET_ADDITION",
           [(X5 + 7, exp + H / 2), (X5 + 7, y("ASSET_ADDITION")), (R4, y("ASSET_ADDITION"))],
           optional=True)
    d.link("A_DEPRECIATION_EXP", "A_ASSET_DISPOSED",
           [(X5 + 7, exp - H / 2), (X5 + 7, y("ASSET_DISPOSED")), (R4, y("ASSET_DISPOSED"))],
           optional=True)
    d.link("A_ASSET_SPLIT", "A_DEPRECIATION_WORKFILE",
           [(R4, y("ASSET_SPLIT")), (X5, y("ASSET_SPLIT")), (X5, work + H / 2)], implicit=True)
    d.legend(1.5, 60)


def main():
    expected = relationship_types()
    d = Diagram()
    draw(d)
    if d.drawn != expected:
        sys.exit("simplified_cs.py: the lines drawn differ from the CSV files\n"
                 f"  missing: {dict(expected - d.drawn)}\n"
                 f"  too many: {dict(d.drawn - expected)}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(OUT, dpi=400, facecolor="white")
    print(f"{len(POS)} entity types, {sum(d.drawn.values())} relationship types: "
          f"{OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
