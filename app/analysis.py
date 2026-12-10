"""
Analysis, statistical summaries for ANY dataset.
Every function takes a DataFrame (plus column names chosen by the user) and
returns plain Python data, so the templates only have to display it.
"""
import csv
import io

import pandas as pd


class AnalysisError(Exception):
    """The requested summary cannot be produced. The message is safe to show."""


def _r(value, digits=2):
    return None if pd.isna(value) else round(float(value), digits)


def overview(df, types):
    cells = df.shape[0] * df.shape[1]
    missing = int(df.isna().sum().sum())
    kinds = list(types.values())
    return {
        "records": len(df), "columns": df.shape[1],
        "numeric": kinds.count("numeric"), "categorical": kinds.count("categorical"),
        "datetime": kinds.count("datetime"), "text": kinds.count("text"),
        "missing_cells": missing, "missing_pct": round(100 * missing / cells, 1) if cells else 0.0,
        "complete_rows": int(df.dropna().shape[0]),
    }


def column_profile(df, types):
    """ Dataset structure: one row per column (type, missing, distinct, examples)."""
    out = []
    for col in df.columns:
        present = df[col].dropna()
        examples = ", ".join(str(v)[:18] for v in present.astype(str).drop_duplicates().head(3))
        out.append({"column": col, "type": types[col], "non_null": len(present),
                    "missing": len(df) - len(present),
                    "missing_pct": round(100 * (len(df) - len(present)) / len(df), 1) if len(df) else 0.0,
                    "unique": int(present.nunique()), "examples": examples})
    return out


def numeric_summary(df, numeric_columns):
    """Count, mean, std, min, quartiles, max for each numeric column."""
    out = []
    for col in numeric_columns:
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if s.empty:
            continue
        out.append({"column": col, "count": len(s), "mean": _r(s.mean()), "std": _r(s.std()),
                    "min": _r(s.min()), "q1": _r(s.quantile(.25)), "median": _r(s.median()),
                    "q3": _r(s.quantile(.75)), "max": _r(s.max())})
    return out


def category_counts(df, column, top=10):
    """Record count and percentage for each value of one column (most frequent first)."""
    if column not in df.columns:
        raise AnalysisError(f"Unknown column '{column}'.")
    present = df[column].dropna()
    if present.empty:
        raise AnalysisError(f"Column '{column}' has no values to count.")
    counts = present.astype(str).value_counts()
    rows = [{"value": v, "count": int(n), "pct": round(100 * n / len(present), 1)} for v, n in counts.head(top).items()]
    return {"rows": rows, "distinct": int(counts.size), "shown": len(rows), "missing": len(df) - len(present)}


def group_summary(df, group_column, value_column, max_groups=20):
    """Count, mean, median, min and max of a numeric column within each group."""
    for col in (group_column, value_column):
        if col not in df.columns:
            raise AnalysisError(f"Unknown column '{col}'.")
    data = pd.DataFrame({"g": df[group_column].astype(object).where(df[group_column].notna(), None),
                         "v": pd.to_numeric(df[value_column], errors="coerce")}).dropna()
    if data.empty:
        raise AnalysisError(f"No rows have both '{group_column}' and '{value_column}'.")
    stats = data.groupby("g")["v"].agg(["count", "mean", "median", "min", "max"]).sort_values("mean", ascending=False)
    rows = [{"group": str(g), "count": int(r["count"]), "mean": _r(r["mean"]), "median": _r(r["median"]),
             "min": _r(r["min"]), "max": _r(r["max"])} for g, r in stats.head(max_groups).iterrows()]
    return {"rows": rows, "groups": int(stats.shape[0]), "overall_mean": _r(data["v"].mean())}


def _strength(r):
    a = abs(r)
    return "very strong" if a >= .8 else "strong" if a >= .6 else "moderate" if a >= .4 else "weak" if a >= .2 else "negligible"


def top_correlations(df, numeric_columns, top=5):
    """Strongest pairwise correlations between numeric columns, with a plain English note."""
    cols = [c for c in numeric_columns if pd.to_numeric(df[c], errors="coerce").nunique() > 1]
    if len(cols) < 2 or len(df) < 3:
        return []
    corr = df[cols].apply(pd.to_numeric, errors="coerce").corr()
    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r):
                pairs.append({"a": a, "b": b, "r": round(float(r), 2), "strength": _strength(r),
                              "direction": "positive" if r > 0 else "negative"})
    pairs.sort(key=lambda p: abs(p["r"]), reverse=True)
    for p in pairs:
        p["note"] = (f"{p['a']} and {p['b']} have a {p['strength']} {p['direction']} relationship (r = {p['r']}): "
                     + ("as one rises, the other tends to rise." if p["r"] > 0 else "as one rises, the other tends to fall.")
                     if p["strength"] != "negligible" else f"{p['a']} and {p['b']} show almost no linear relationship (r = {p['r']}).")
    return pairs[:top]


def pass_fail(df, column, threshold):
    """Pass or fail split of a numeric column: values at or above threshold pass."""
    if column not in df.columns:
        raise AnalysisError(f"Unknown column '{column}'.")
    scores = pd.to_numeric(df[column], errors="coerce").dropna()
    if scores.empty:
        raise AnalysisError(f"Column '{column}' has no numeric values.")
    passed = int((scores >= threshold).sum())
    failed = len(scores) - passed
    return {"column": column, "threshold": threshold, "total": len(scores), "passed": passed, "failed": failed,
            "pass_pct": round(100 * passed / len(scores), 1), "fail_pct": round(100 * failed / len(scores), 1)}


def statistics_csv(df, types, numeric_columns, group=None, split=None):
    """All summaries on the Analysis page as one CSV text."""
    out = io.StringIO()
    w = csv.writer(out)
    ov = overview(df, types)
    w.writerow(["Overview"]); w.writerow(["metric", "value"])
    for key, label in (("records", "Total records"), ("columns", "Columns"), ("missing_cells", "Missing cells"),
                       ("complete_rows", "Complete rows")):
        w.writerow([label, ov[key]])
    w.writerow([])
    w.writerow(["Numeric summary"]); w.writerow(["column", "count", "mean", "std", "min", "q1", "median", "q3", "max"])
    for n in numeric_summary(df, numeric_columns):
        w.writerow([n["column"], n["count"], n["mean"], n["std"], n["min"], n["q1"], n["median"], n["q3"], n["max"]])
    if group:
        w.writerow([]); w.writerow(["Group summary"])
        w.writerow(["group", "count", "mean", "median", "min", "max"])
        for r in group["rows"]:
            w.writerow([r["group"], r["count"], r["mean"], r["median"], r["min"], r["max"]])
    if split:
        w.writerow([]); w.writerow(["Pass / fail"])
        w.writerow(["column", "threshold", "passed", "failed", "pass_pct", "fail_pct"])
        w.writerow([split["column"], split["threshold"], split["passed"], split["failed"], split["pass_pct"], split["fail_pct"]])
    return out.getvalue()
