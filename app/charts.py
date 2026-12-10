"""
Visualization: draws charts of ANY dataset with Matplotlib.
Charts are drawn on the server with Matplotlib's Figure object (no global
pyplot state), then returned as a base64 PNG that the page embeds.
"""
import base64
import io

import pandas as pd
from matplotlib.figure import Figure

CHART_KINDS = {
    "histogram": "Histogram",
    "bar": "Bar chart ",
    "pie": "Pie chart",
    "scatter": "Scatter plot",
    "box": "Box plot",
    "line": "Line chart",
}
MAX_BARS = 30
MAX_SLICES = 8
COLORS = ["#2f6fdb", "#e8833a", "#3aa675", "#c94f7c", "#8a63d2", "#9c8a2e", "#2fa6b8", "#7a7a7a"]


class ChartError(Exception):
    """The chart cannot be drawn with these choices. The message is safe to show."""


def _need(condition, message):
    if not condition:
        raise ChartError(message)


def _numeric(df, col):
    return pd.to_numeric(df[col], errors="coerce")


def _style(ax, title, xlabel=None, ylabel=None):
    ax.set_title(title, fontsize=12, fontweight="bold")
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    if ylabel is not None:
        ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=.25)
    ax.spines[["top", "right"]].set_visible(False)


def build_chart(df, types, kind, x="", y="", hue=""):
    """Return (title, base64_png). Raises ChartError with a user friendly message."""
    title, png = render_chart(df, types, kind, x, y, hue)
    return title, base64.b64encode(png).decode("ascii")


def render_chart(df, types, kind, x="", y="", hue=""):
    """Return (title, png_bytes). Used by the page and by the Save chart download."""
    _need(kind in CHART_KINDS, "Please choose a chart type.")
    for name, col in (("X", x), ("Y", y), ("Group", hue)):
        _need(not col or col in df.columns, f"Unknown {name} column '{col}'.")
    fig = Figure(figsize=(7.4, 4.2), dpi=110)
    ax = fig.subplots()
    title = {"histogram": _histogram, "bar": _bar, "pie": _pie, "scatter": _scatter,
             "box": _box, "line": _line}[kind](ax, df, types, x, y, hue)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    return title, buf.getvalue()


def _histogram(ax, df, types, x, y, hue):
    _need(x and types[x] == "numeric", "A histogram needs a numeric X column.")
    values = _numeric(df, x).dropna()
    _need(len(values), f"Column '{x}' has no values to plot.")
    bins = min(20, max(5, int(len(values) ** 0.5) + 1))
    if hue:
        _need(types[hue] in {"categorical", "numeric"} and df[hue].nunique() <= MAX_SLICES,
              f"Group column '{hue}' has too many distinct values (limit {MAX_SLICES}).")
        for i, (g, part) in enumerate(df.assign(_v=_numeric(df, x)).dropna(subset=["_v"]).groupby(hue)):
            ax.hist(part["_v"], bins=bins, alpha=.6, label=str(g), color=COLORS[i % len(COLORS)])
        ax.legend(title=hue, frameon=False)
    else:
        ax.hist(values, bins=bins, color=COLORS[0], edgecolor="white")
    title = f"Distribution of {x}"
    _style(ax, title, x, "Number of records")
    return title


def _bar(ax, df, types, x, y, hue):
    _need(x, "A bar chart needs an X column.")
    _need(types[x] != "datetime", "Bar charts need a category column, not dates. Try a line chart.")
    _need(df[x].nunique() <= MAX_BARS,
          f"Column '{x}' has {df[x].nunique()} distinct values; a bar chart is limited to {MAX_BARS}. Pick a column with fewer categories.")
    if y:
        _need(types[y] == "numeric", "The Y column for a bar chart must be numeric.")
        data = df.assign(_v=_numeric(df, y)).dropna(subset=[x, "_v"]).groupby(x)["_v"].mean().sort_values(ascending=False)
        _need(len(data), "No rows have both X and Y values.")
        title, ylabel = f"Average {y} by {x}", f"Average {y}"
    else:
        data = df[x].dropna().astype(str).value_counts()
        _need(len(data), f"Column '{x}' has no values to plot.")
        title, ylabel = f"Number of records by {x}", "Number of records"
    bars = ax.bar([str(i) for i in data.index], data.values, color=COLORS[0])
    ax.bar_label(bars, fmt="%.4g", fontsize=8, padding=2)
    ax.tick_params(axis="x", rotation=30 if len(data) > 4 else 0)
    for tick in ax.get_xticklabels():
        tick.set_ha("right" if len(data) > 4 else "center")
    _style(ax, title, x, ylabel)
    return title


def _pie(ax, df, types, x, y, hue):
    _need(x, "A pie chart needs an X column.")
    counts = df[x].dropna().astype(str).value_counts()
    _need(len(counts), f"Column '{x}' has no values to plot.")
    _need(len(counts) <= MAX_SLICES,
          f"Column '{x}' has {len(counts)} distinct values; a pie chart is limited to {MAX_SLICES}. Use a bar chart instead.")
    ax.pie(counts.values, labels=None, colors=COLORS[:len(counts)], startangle=90, counterclock=False,
           autopct=lambda p: f"{p:.1f}%" if p >= 4 else "", wedgeprops={"edgecolor": "white"}, textprops={"color": "white", "fontsize": 9})
    ax.legend([f"{k} ({v})" for k, v in counts.items()], title=x, loc="center left", bbox_to_anchor=(1, .5), frameon=False)
    title = f"Share of records by {x}"
    ax.set_title(title, fontsize=12, fontweight="bold")
    return title


def _scatter(ax, df, types, x, y, hue):
    _need(x and y and types[x] == "numeric" and types[y] == "numeric", "A scatter plot needs numeric X and Y columns.")
    data = df.assign(_x=_numeric(df, x), _y=_numeric(df, y)).dropna(subset=["_x", "_y"])
    _need(len(data), "No rows have both X and Y values.")
    if hue:
        _need(data[hue].nunique() <= MAX_SLICES, f"Group column '{hue}' has too many distinct values (limit {MAX_SLICES}).")
        for i, (g, part) in enumerate(data.dropna(subset=[hue]).groupby(hue)):
            ax.scatter(part["_x"], part["_y"], s=28, alpha=.8, label=str(g), color=COLORS[i % len(COLORS)])
        ax.legend(title=hue, frameon=False)
    else:
        ax.scatter(data["_x"], data["_y"], s=28, alpha=.8, color=COLORS[0])
    title = f"{y} vs {x}"
    _style(ax, title, x, y)
    ax.grid(alpha=.25)
    return title


def _box(ax, df, types, x, y, hue):
    value = y or x
    _need(value and types[value] == "numeric", "A box plot needs a numeric column (use Y, or X if no group).")
    group = x if y else ""
    data = df.assign(_v=_numeric(df, value)).dropna(subset=["_v"])
    _need(len(data), f"Column '{value}' has no values to plot.")
    if group:
        _need(data[group].nunique() <= MAX_BARS, f"Column '{group}' has too many distinct values (limit {MAX_BARS}).")
        parts = {str(g): p["_v"].values for g, p in data.dropna(subset=[group]).groupby(group)}
        _need(parts, f"Column '{group}' has no values.")
        ax.boxplot(list(parts.values()), tick_labels=list(parts.keys()), patch_artist=True,
                   boxprops={"facecolor": "#cfe0fb"}, medianprops={"color": COLORS[1], "linewidth": 2})
        ax.tick_params(axis="x", rotation=30 if len(parts) > 4 else 0)
        title = f"Distribution of {value} by {group}"
        _style(ax, title, group, value)
    else:
        ax.boxplot([data["_v"].values], tick_labels=[value], patch_artist=True,
                   boxprops={"facecolor": "#cfe0fb"}, medianprops={"color": COLORS[1], "linewidth": 2})
        title = f"Distribution of {value}"
        _style(ax, title, None, value)
    return title


def _line(ax, df, types, x, y, hue):
    _need(x and y, "A line chart needs X and Y columns.")
    _need(types[x] in {"datetime", "numeric"}, "The X column of a line chart must be dates or numbers.")
    _need(types[y] == "numeric", "The Y column of a line chart must be numeric.")
    data = df.assign(_y=_numeric(df, y)).dropna(subset=[x, "_y"])
    _need(len(data), "No rows have both X and Y values.")
    series = data.groupby(x)["_y"].mean().sort_index()
    ax.plot(series.index, series.values, marker="o", markersize=3.5, linewidth=1.4, color=COLORS[0])
    title = f"{y} over {x}" + (" (average per value)" if len(series) < len(data) else "")
    _style(ax, title, x, y)
    if types[x] == "datetime":
        fig = ax.get_figure()
        fig.autofmt_xdate()
    return title


def suggest_presets(df, types):
    """
    Ready made charts chosen from the column types.
    Average of the last numeric column per first category, counts of the last category
    column, and the first numeric column with more than 8 distinct values against the last numeric column.
    """
    columns = list(df.columns)
    cats = [c for c in columns if types.get(c) == "categorical"]
    nums = [c for c in columns if types.get(c) == "numeric"]
    presets = []
    if cats and nums:
        presets.append({"label": f"Average {nums[-1]} by {cats[0]}", "kind": "bar", "x": cats[0], "y": nums[-1], "hue": ""})
    if cats:
        presets.append({"label": f"{cats[-1]} distribution", "kind": "bar", "x": cats[-1], "y": "", "hue": ""})
    if len(nums) >= 2:
        wide = [n for n in nums[:-1] if df[n].nunique() > 8]         
        x = wide[0] if wide else nums[0]
        presets.append({"label": f"{x} vs {nums[-1]}", "kind": "scatter", "x": x, "y": nums[-1], "hue": cats[0] if cats else ""})
    return presets
