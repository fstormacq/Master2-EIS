#!/usr/bin/env python3
"""Step 2.5: figures on the columns used by the code.

Usage (from the repository root), after column_usage.py:
    uv run tools/column_usage/usage_figures.py

Reads used_columns.csv, used_tables.csv and column_usages.csv, and writes three
PNG files in 02-access-analysis/logical-subschema/figures/. The style is the one
of step 2.4 (tools/statistics/access_stats.py).
"""

import csv
import sys
from collections import Counter
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.append(str(REPOSITORY / "tools/statistics"))

import access_stats as style

RESULTS = REPOSITORY / "02-access-analysis/logical-subschema"
FIGURES = RESULTS / "figures"
TOP_COLUMNS = 15
HIGHLIGHTED_COLUMNS = 1

STATUS_GROUPS = {"used by the code": ["used"],
                 "key or technical": ["key", "technical"],
                 "only copied": ["copied"],
                 "unused": ["ambiguous", "unused"]}
STATUS_COLORS = {"used by the code": style.ACCENT,
                 "key or technical": style.ACCENT_DARK,
                 "only copied": style.NEUTRAL_DARK,
                 "unused": style.NEUTRAL}
KIND_GROUPS = {"getters and setters": ["ACCESSOR", "NAMED_ACCESSOR"],
               "COLUMNNAME_ constants": ["CONSTANT"],
               "SQL text": ["SQL", "QUERY"]}


def read_csv(name):
    """
    Read a result of column_usage.py.

    Parameters
    ----------
    name : str
        File name in RESULTS.

    Return
    ------
    list of dict
    """
    with (RESULTS / name).open(newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def save_figure(figure, name):
    """
    Write a figure as a PNG file.

    Parameters
    ----------
    figure : matplotlib.figure.Figure
    name : str
        File name without extension.

    Return
    ------
    None
    """
    FIGURES.mkdir(exist_ok=True)
    figure.savefig(FIGURES / f"{name}.png", dpi=200)
    style.plt.close(figure)


def finish_bars(axes, last_position, maximum):
    """
    Set the limits of a bar chart and remove its horizontal axis.

    Parameters
    ----------
    axes : matplotlib.axes.Axes
    last_position, maximum : float
        Lowest vertical position and largest horizontal value to show.

    Return
    ------
    None
    """
    axes.set_ylim(last_position, -0.6)
    axes.set_xlim(0, maximum)
    axes.spines["bottom"].set_visible(False)
    axes.set_xticks([])


def draw_name(figure, axes, position, name, size=9, color=style.INK):
    """
    Write the name of a row at the left margin of the figure.

    Parameters
    ----------
    figure : matplotlib.figure.Figure
    axes : matplotlib.axes.Axes
    position : float
        Vertical position of the row.
    name : str
    size : float
    color : str

    Return
    ------
    None
    """
    transform = style.blended_transform_factory(figure.transFigure, axes.transData)
    axes.text(style.X0 / style.WIDTH, position, name, transform=transform,
              va="center", fontsize=size, color=color)


def draw_stacked_bar(axes, position, values, colors, gap):
    """
    Draw a horizontal bar made of several segments.

    Parameters
    ----------
    axes : matplotlib.axes.Axes
    position : float
        Vertical position of the bar.
    values : list of int
    colors : list of str
    gap : float
        White space between two segments.

    Return
    ------
    float
        Horizontal position of the end of the bar.
    """
    start = 0
    for value, color in zip(values, colors):
        if value > 0:
            axes.barh(position, value, left=start, height=style.BAR_H, color=color, lw=0)
            start += value + gap
    return start - gap


def draw_legend(axes, colors):
    """
    Draw a legend above the chart, on the right.

    Parameters
    ----------
    axes : matplotlib.axes.Axes
    colors : dict
        Label -> color.

    Return
    ------
    None
    """
    handles = []
    for color in colors.values():
        handles.append(style.Rectangle((0, 0), 1, 1, color=color))
    axes.legend(handles, colors.keys(), loc="lower right", frameon=False, ncol=len(colors),
                fontsize=8.5, handlelength=0.9, handleheight=0.9, labelcolor=style.INK2,
                bbox_to_anchor=(1, 1), borderaxespad=0, columnspacing=1)


def draw_subschema_per_table(column_rows, table_rows, commit):
    """
    Draw the columns of each table by status.

    Parameters
    ----------
    column_rows, table_rows : list of dict
        Rows of used_columns.csv and used_tables.csv.
    commit : str

    Return
    ------
    None
    """
    tables = {}
    in_lss = 0
    for row in table_rows:
        tables[row["table"]] = row
        in_lss += int(row["in_lss"])
    figure, axes = style.new_figure(
        f"{style.pct(in_lss, len(column_rows))} of the columns are in the used subschema",
        f"{in_lss} of {len(column_rows)} columns (blue), number in the LSS / number of "
        f"columns per table, commit {commit}", height=style.HEIGHT_TALL)
    style.hbar_axes(axes)
    maximum = max(int(row["columns"]) for row in table_rows)
    position = 0.0
    unused_positions = []
    groups, scope_commit = style.read_scope()
    for group, group_tables in groups:
        draw_name(figure, axes, position, group.upper(), size=7.5, color=style.INK2)
        position += 0.95
        for table in sorted(group_tables, key=lambda name: -int(tables[name]["columns"])):
            row = tables[table]
            values = []
            for statuses in STATUS_GROUPS.values():
                values.append(sum(int(row[status]) for status in statuses))
            draw_name(figure, axes, position, table)
            end = draw_stacked_bar(axes, position, values, STATUS_COLORS.values(),
                                   maximum * 0.006)
            axes.text(end + maximum * 0.012, position, f"{row['in_lss']} / {row['columns']}",
                      va="center", fontsize=9, color=style.INK2)
            if row["in_lss"] == "0":
                unused_positions.append(position)
            position += 1
        position += 0.45
    brace_position = maximum * 0.47
    style.brace(axes, brace_position, min(unused_positions) - 0.3,
                max(unused_positions) + 0.3, maximum * 0.025)
    axes.text(brace_position + maximum * 0.04, sum(unused_positions) / len(unused_positions),
              f"{len(unused_positions)} tables outside the LSS", va="center", fontsize=9,
              color=style.INK2)
    draw_legend(axes, STATUS_COLORS)
    finish_bars(axes, position - 0.3, maximum * 1.15)
    save_figure(figure, "subschema_per_table")


def draw_most_used_columns(usage_rows, commit):
    """
    Draw the columns with the most uses in the code.

    Parameters
    ----------
    usage_rows : list of dict
        Certain uses, without the copies.
    commit : str

    Return
    ------
    None
    """
    totals = Counter()
    operations = Counter()
    for row in usage_rows:
        name = f"{row['table']}.{row['column']}"
        totals[name] += 1
        operations[(name, row["operation"])] += 1
    ranking = sorted(totals, key=lambda name: (-totals[name], name))[:TOP_COLUMNS]
    highlighted_uses = sum(totals[name] for name in ranking)
    figure, axes = style.new_figure(
        f"{ranking[0].split('.')[1]} is the most used column",
        f"{TOP_COLUMNS} columns of {len(totals)} hold {style.pct(highlighted_uses, len(usage_rows))} "
        f"of the {len(usage_rows)} uses, commit {commit}", height=5.6)
    style.hbar_axes(axes)
    axes.set_position([0.46, axes.get_position().y0, 0.5, axes.get_position().height - 0.03])
    maximum = totals[ranking[0]]
    for position, name in enumerate(ranking):
        is_highlighted = position < HIGHLIGHTED_COLUMNS
        colors = [style.NEUTRAL, style.NEUTRAL_DARK, style.GRID]
        if is_highlighted:
            colors = [style.ACCENT, style.ACCENT_DARK, style.GRID]
        values = []
        for operation in ("READ", "WRITE", "REFERENCE"):
            values.append(operations[(name, operation)])
        end = draw_stacked_bar(axes, position, values, colors, maximum * 0.006)
        draw_name(figure, axes, position, name, size=8.5)
        label = str(totals[name])
        if position == 0:
            label += f"   {values[0]} read · {values[1]} write"
        axes.text(end + maximum * 0.012, position, label, va="center", fontsize=9,
                  color=style.INK if is_highlighted else style.INK2)
    draw_legend(axes, {"read": style.NEUTRAL, "write": style.NEUTRAL_DARK,
                       "name only (constant)": style.GRID})
    finish_bars(axes, len(ranking) - 0.5, maximum * 1.5)
    save_figure(figure, "most_used_columns")


def draw_columns_per_kind(usage_rows, commit):
    """
    Draw how many used columns each kind of search finds.

    Parameters
    ----------
    usage_rows : list of dict
        Certain uses, without the copies.
    commit : str

    Return
    ------
    None
    """
    all_columns = set()
    columns_per_kind = {}
    for group in KIND_GROUPS:
        columns_per_kind[group] = set()
    for row in usage_rows:
        column = (row["table"], row["column"])
        all_columns.add(column)
        for group, kinds in KIND_GROUPS.items():
            if row["kind"] in kinds:
                columns_per_kind[group].add(column)
    total = len(all_columns)
    sql_columns = columns_per_kind["SQL text"]
    other_columns = columns_per_kind["getters and setters"] | columns_per_kind["COLUMNNAME_ constants"]
    figure, axes = style.new_figure(
        f"The SQL text alone reveals {style.pct(len(sql_columns), total)} of the used columns",
        f"{total} columns with a certain use; a column can be found in several ways, "
        f"commit {commit}", height=3.4)
    style.hbar_axes(axes)
    rows = [("all searches together", total)]
    for group, columns in columns_per_kind.items():
        rows.append((group, len(columns)))
    for position, (name, number) in enumerate(rows):
        is_sql = name == "SQL text"
        draw_name(figure, axes, position, name, size=9.5)
        axes.barh(position, number, height=style.BAR_H, lw=0,
                  color=style.ACCENT if is_sql else style.NEUTRAL)
        axes.text(number + total * 0.012, position, str(number), va="center", fontsize=9,
                  color=style.INK if is_sql else style.INK2)
        if is_sql:
            axes.text(number + total * 0.1, position,
                      f"{len(sql_columns - other_columns)} of them are found in no other way",
                      va="center", fontsize=9, color=style.ACCENT)
    finish_bars(axes, len(rows) - 0.4, total * 1.1)
    save_figure(figure, "columns_per_kind")


def main():
    """
    Draw the three figures.

    Return
    ------
    None
    """
    style.apply_style()
    groups, commit = style.read_scope()
    usage_rows = []
    for row in read_csv("column_usages.csv"):
        if row["confidence"] == "certain" and row["operation"] != "COPY":
            usage_rows.append(row)
    draw_subschema_per_table(read_csv("used_columns.csv"), read_csv("used_tables.csv"), commit)
    draw_most_used_columns(usage_rows, commit)
    draw_columns_per_kind(usage_rows, commit)
    print(f"written: 3 figures in {FIGURES.relative_to(REPOSITORY)}")


if __name__ == "__main__":
    main()
