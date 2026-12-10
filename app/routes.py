"""Presentation: thin routes that call validators, queries, analysis and charts."""
import os

from flask import (Blueprint, Response, current_app, flash, redirect,
                   render_template, request, url_for)

from . import analysis
from .charts import CHART_KINDS, ChartError, build_chart, render_chart, suggest_presets
from .dataset_handler import DatasetError, list_datasets
from .queries import QueryParams, run_query
from .validators import validate_dataset_name, validate_upload

bp = Blueprint("main", __name__)


def get_handler():
    return current_app.extensions["datalens_handler"]


def render_home(status=200):
    names = list_datasets(current_app.config["DATASET_DIR"])
    return render_template("home.html", dataset_files=names), status


def load_message(handler):
    """One line success message that also says what the cleaning step did."""
    r = handler.report
    text = f"Loaded '{handler.source_name}': {handler.total_rows} rows, {len(handler.columns)} columns."
    steps = []
    if r.empty_rows_dropped:
        steps.append(f"{r.empty_rows_dropped} empty row(s) removed")
    if r.duplicates_removed:
        steps.append(f"{r.duplicates_removed} duplicate row(s) removed")
    elif r.duplicates_found:
        steps.append(f"{r.duplicates_found} duplicate row(s) kept")
    for col, bad in r.text_to_numeric.items():
        if bad:
            steps.append(f"{bad} invalid value(s) in '{col}' set to missing")
    return text + (" Cleaning: " + "; ".join(steps) + "." if steps else "")


def pick(value, allowed, default, label):
    """Use 'value' if it is allowed, otherwise flash an error and fall back to 'default'."""
    if not value:
        return default
    if value in allowed:
        return value
    flash(f"Unknown {label} '{value}'. Showing the default instead.", "danger")
    return default


@bp.route("/", methods=["GET", "POST"])
def home():
    handler = get_handler()
    if request.method == "POST":
        file = request.files.get("dataset")
        name = file.filename if file else ""
        result = validate_upload(name)
        if not result.ok:
            for message in result.errors:
                flash(message, "danger")
            return render_home(400)
        try:
            handler.load_file(file.stream, name, drop_duplicates="keep_duplicates" not in request.form)
        except DatasetError as error:
            flash(str(error), "danger")
            return render_home(400)
        flash(load_message(handler), "success")
        return redirect(url_for("main.dashboard"))
    return render_home()


@bp.route("/load-dataset", methods=["POST"])
def load_dataset():
    """Load one of the files in the datasets folder (no upload needed)."""
    handler = get_handler()
    folder = current_app.config["DATASET_DIR"]
    name = request.form.get("name", "")
    result = validate_dataset_name(name, list_datasets(folder))
    if not result.ok:
        for message in result.errors:
            flash(message, "danger")
        return render_home(400)
    try:
        handler.load_path(os.path.join(folder, name), drop_duplicates="keep_duplicates" not in request.form)
    except DatasetError as error:
        flash(str(error), "danger")
        return render_home(400)
    flash(load_message(handler), "success")
    return redirect(url_for("main.dashboard"))


@bp.route("/reset", methods=["POST"])
def reset():
    get_handler().use_placeholder()
    flash("Switched back to the built-in placeholder data.", "info")
    return redirect(url_for("main.home"))


@bp.route("/dashboard")
def dashboard():
    handler = get_handler()
    params = QueryParams.from_args(request.args, handler.columns, handler.numeric_columns)
    for message in params.errors:
        flash(message, "danger")

    df = run_query(handler, params)
    if params.has_filters:
        if len(df):
            flash(f"{len(df)} of {handler.total_rows} records match.", "info")
        else:
            flash("No records match your search or filter. Try different values or click Reset.", "warning")

    rows, page, pages = handler.paginate(df, params.page, current_app.config["PER_PAGE"])

    def page_url(number):
        return url_for("main.dashboard", **params.as_args(page=number))

    def sort_url(column):
        direction = "desc" if params.sort == column and params.direction == "asc" else "asc"
        return url_for("main.dashboard", **params.as_args(sort=column, dir=direction))

    return render_template(
        "dashboard.html", columns=handler.columns, rows=rows, stats=handler.summary(df),
        params=params, matches=len(df), page=page, pages=pages,
        page_url=page_url, sort_url=sort_url, export_args=params.as_args())


def analysis_choices(handler, args):
    """Read and validate the column choices of the Analysis page (shared by page and download)."""
    groups, numerics = handler.group_columns, handler.numeric_columns
    cat = pick(args.get("cat"), handler.columns, (groups or handler.columns)[0], "column")
    grp = pick(args.get("grp"), groups, groups[0] if groups else "", "group column")
    val = pick(args.get("val"), numerics, numerics[0] if numerics else "", "value column")
    pfc = pick(args.get("pfc"), numerics, numerics[-1] if numerics else "", "pass/fail column")
    raw = args.get("pfm", "60").strip() or "60"
    try:
        pfm = float(raw)
    except ValueError:
        flash(f"The pass mark '{raw}' is not a number. Using 60 instead.", "danger")
        pfm, raw = 60.0, "60"
    return cat, grp, val, pfc, pfm, raw


def try_summary(func, *args):
    """Run one summary; show its message instead of failing when it cannot be produced."""
    try:
        return func(*args)
    except analysis.AnalysisError as error:
        flash(str(error), "warning")
        return None


@bp.route("/analysis")
def analysis_page():
    handler, df, types = get_handler(), get_handler().df, get_handler().types
    groups, numerics = handler.group_columns, handler.numeric_columns
    cat, grp, val, pfc, pfm, pfm_text = analysis_choices(handler, request.args)
    counts = try_summary(analysis.category_counts, df, cat)
    group = try_summary(analysis.group_summary, df, grp, val) if grp and val else None
    split = try_summary(analysis.pass_fail, df, pfc, pfm) if pfc else None

    return render_template(
        "analysis.html", overview=analysis.overview(df, types), profile=analysis.column_profile(df, types),
        numeric=analysis.numeric_summary(df, numerics), correlations=analysis.top_correlations(df, numerics),
        report=handler.report, columns=handler.columns, groups=groups, numerics=numerics,
        cat=cat, grp=grp, val=val, counts=counts, group=group, split=split, pfc=pfc, pfm=pfm_text,
        download_args={"grp": grp, "val": val, "pfc": pfc, "pfm": pfm_text})


@bp.route("/analysis/download")
def analysis_download():
    """Download every summary on the Analysis page as one CSV file."""
    handler, df = get_handler(), get_handler().df
    _, grp, val, pfc, pfm, _ = analysis_choices(handler, request.args)
    group = try_summary(analysis.group_summary, df, grp, val) if grp and val else None
    split = try_summary(analysis.pass_fail, df, pfc, pfm) if pfc else None
    text = analysis.statistics_csv(df, handler.types, handler.numeric_columns, group, split)
    return Response(text, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=datalens_statistics.csv"})


@bp.route("/charts")
def charts():
    handler = get_handler()
    kind, x, y, hue = (request.args.get(k, "") for k in ("kind", "x", "y", "hue"))
    title = image = None
    if kind:
        try:
            title, image = build_chart(handler.df, handler.types, kind, x, y, hue)
        except ChartError as error:
            flash(str(error), "danger")
        except Exception:                    # never let a plotting problem crash the page
            flash("The chart could not be drawn for these columns. Try different choices.", "danger")
    return render_template("charts.html", columns=handler.columns, kinds=CHART_KINDS,
                           kind=kind, x=x, y=y, hue=hue, title=title, image=image,
                           presets=suggest_presets(handler.df, handler.types))


@bp.route("/charts/download")
def charts_download():
    """Save the chart for the current choices as a PNG image."""
    handler = get_handler()
    kind, x, y, hue = (request.args.get(k, "") for k in ("kind", "x", "y", "hue"))
    try:
        _, png = render_chart(handler.df, handler.types, kind, x, y, hue)
    except ChartError as error:
        flash(str(error), "danger")
        return redirect(url_for("main.charts", kind=kind, x=x, y=y, hue=hue))
    return Response(png, mimetype="image/png", headers={"Content-Disposition": "attachment; filename=datalens_chart.png"})


@bp.route("/export")
def export():
    handler = get_handler()
    params = QueryParams.from_args(request.args, handler.columns, handler.numeric_columns)
    count = len(run_query(handler, params))
    return render_template("export.html", count=count, total=handler.total_rows,
                           export_args=params.as_args(), filtered=params.has_filters)


@bp.route("/export/download")
def export_download():
    handler = get_handler()
    params = QueryParams.from_args(request.args, handler.columns, handler.numeric_columns)
    csv_text = handler.to_csv(run_query(handler, params))
    return Response(csv_text, mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=datalens_export.csv"})


@bp.app_errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


@bp.app_errorhandler(413)
def too_large(_):
    flash("That file is too large. The upload limit is 10 MB.", "danger")
    return render_home(413)


@bp.app_errorhandler(500)
def server_error(_):
    return render_template("500.html"), 500
