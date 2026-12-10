"""
Data handler: everything that loads, cleans or manipulates the dataset.
The handler works with ANY tabular dataset, no column names are hard-coded.
On load it cleans the data, works out each column's type, and records what it
did in a LoadReport. The handler starts with clearly labeled PLACEHOLDER
records so the site is never empty.
"""
import math
import os
import re
import warnings
from dataclasses import dataclass, field

import pandas as pd

PLACEHOLDER_SOURCE = "Placeholder sample data"
MAX_COLUMNS = 50
MAX_CATEGORIES = 30          #text column with more distinct values is "text", not "categorical"
LOW_CARDINALITY = 8          #numeric column with this few distinct values can also be grouped
NA_TOKENS = ["NA", "N/A", "n/a", "NaN", "nan", "null", "NULL", "None", "?", "-", "--", "missing", "MISSING"]
DATE_PATTERN = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")
DATASET_EXTENSIONS = (".csv", ".xlsx")


class DatasetError(Exception):
    """A file could not be used. The message is safe to show to the user."""


@dataclass
class LoadReport:
    """What the loader did to the file."""
    rows_read: int = 0
    empty_rows_dropped: int = 0
    duplicates_found: int = 0
    duplicates_removed: int = 0
    rows_final: int = 0
    text_to_numeric: dict = field(default_factory=dict)   
    date_columns: list = field(default_factory=list)

    @property
    def changes(self):
        return bool(self.empty_rows_dropped or self.duplicates_removed or self.text_to_numeric)


def build_placeholder_frame():
    """24 fictional rows so the site works before any file is loaded."""
    categories = ["Alpha", "Beta", "Gamma", "Delta"]
    rows = []
    for n in range(1, 25):
        rows.append({
            "id": n,
            "sample_name": f"Sample {n:02d}",
            "category": categories[(n - 1) % 4],
            "value": None if n % 7 == 0 else round(5 + (n * 37 % 120) / 10, 1),
            "score": None if n % 11 == 0 else 60 + (n * 13 % 40),
        })
    return _tidy_integers(pd.DataFrame(rows))


def _tidy_integers(df):
    """A column of whole numbers with gaps is read as floats (3200 -> 3200.0).
    Convert those back to nullable integers so display and export stay exact."""
    for col in df.select_dtypes("float").columns:
        present = df[col].dropna()
        if len(present) and (present % 1 == 0).all():
            df[col] = df[col].astype("Int64")
    return df


def _is_text(series):
    return pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)


def infer_kind(series):
    """'numeric' | 'datetime' | 'categorical' | 'text' for one column."""
    if pd.api.types.is_bool_dtype(series):
        return "categorical"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    count, unique = int(series.notna().sum()), int(series.nunique())
    if unique <= MAX_CATEGORIES and unique <= max(2, count / 2):
        return "categorical"
    return "text"


def _clean_cell(value):
    """Missing -> None/'N/A'; whole floats -> int; dates -> text."""
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d" if value == value.normalize() else "%Y-%m-%d %H:%M")
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


class DatasetHandler:
    """Owns the current dataset and all operations on it."""

    def __init__(self):
        self.use_placeholder()

    #loading
    def use_placeholder(self):
        self._set_data(build_placeholder_frame(), PLACEHOLDER_SOURCE, True, LoadReport())
        self.report.rows_read = self.report.rows_final = len(self.df)

    def _set_data(self, df, source, is_placeholder, report):
        self.df, self.source_name, self.is_placeholder, self.report = df, source, is_placeholder, report
        self.types = {c: infer_kind(df[c]) for c in df.columns}

    def load_path(self, path, drop_duplicates=True):
        """Load a file from the datasets folder. Missing file -> DatasetError."""
        try:
            with open(path, "rb") as stream:
                self.load_file(stream, os.path.basename(path), drop_duplicates)
        except FileNotFoundError:
            raise DatasetError(f"The dataset file '{os.path.basename(path)}' was not found. "
                               "It may have been moved or deleted.")

    def load_file(self, stream, filename, drop_duplicates=True):
        """Parse, clean and validate a .csv/.xlsx. Raises DatasetError with a clear message.
        The current data is replaced only after every step has succeeded."""
        ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        try:
            if ext == ".csv":
                df = pd.read_csv(stream, na_values=NA_TOKENS, skipinitialspace=True)
            else:
                df = pd.read_excel(stream, na_values=NA_TOKENS)
        except pd.errors.EmptyDataError:
            raise DatasetError("The file is empty. Please upload a file that contains data.")
        except pd.errors.ParserError:
            raise DatasetError("The file could not be read as a table. Check for broken rows or quotes.")
        except UnicodeDecodeError:
            raise DatasetError("The file is not valid text. Try saving it as a UTF-8 CSV.")
        except Exception:
            raise DatasetError("The file could not be read. Make sure it is a valid CSV or Excel (.xlsx) file.")

        df, report = self._clean(df, drop_duplicates)
        self._set_data(df, filename, False, report)

    def _clean(self, df, drop_duplicates):
        report = LoadReport(rows_read=len(df))
        if len(df.columns) > MAX_COLUMNS:
            raise DatasetError(f"The file has {len(df.columns)} columns; the limit is {MAX_COLUMNS}.")
        df = df.copy()
        df.columns = [str(c).strip() or f"column_{i + 1}" for i, c in enumerate(df.columns)]

        for col in df.columns:                      #trim spaces
            if _is_text(df[col]):
                df[col] = df[col].map(lambda v: v.strip() if isinstance(v, str) else v)
                df[col] = df[col].mask(df[col].astype(str) == "")

        before = len(df)                            #drop empty rows
        df = df.dropna(how="all").reset_index(drop=True)
        report.empty_rows_dropped = before - len(df)

        for col in df.columns:                     
            if not _is_text(df[col]):
                continue
            present = df[col].dropna()
            if present.empty:
                continue
            nums = pd.to_numeric(present.astype(str).str.replace(",", "", regex=False), errors="coerce")
            if nums.notna().mean() >= 0.9:
                df[col] = pd.to_numeric(df[col].astype(object).where(df[col].notna(), None)
                                        .map(lambda v: v.replace(",", "") if isinstance(v, str) else v), errors="coerce")
                report.text_to_numeric[col] = int(nums.isna().sum())
            elif present.astype(str).str.match(DATE_PATTERN).mean() >= 0.9:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    dates = pd.to_datetime(df[col], errors="coerce", format="mixed")
                if dates.notna().sum() >= 0.9 * len(present):
                    df[col] = dates
                    report.date_columns.append(col)

        if df.empty:
            raise DatasetError("The file has column headers but no data rows.")

        report.duplicates_found = int(df.duplicated().sum())    #duplicate
        if drop_duplicates and report.duplicates_found:
            df = df.drop_duplicates().reset_index(drop=True)
            report.duplicates_removed = report.duplicates_found

        report.rows_final = len(df)
        return _tidy_integers(df), report

    # basic info
    @property
    def columns(self):
        return list(self.df.columns)

    @property
    def total_rows(self):
        return len(self.df)

    def columns_of(self, kind):
        return [c for c, k in self.types.items() if k == kind]

    @property
    def numeric_columns(self):
        return self.columns_of("numeric")

    @property
    def group_columns(self):
        """Columns that make sense to group by. categorical, plus numeric codes with few values."""
        low = [c for c in self.numeric_columns if self.df[c].nunique() <= LOW_CARDINALITY]
        return [c for c in self.columns if self.types[c] == "categorical" or c in low]

    def is_numeric(self, column):
        return self.types.get(column) == "numeric"

    #querying,each step takes and returns a DataFrame
    def search(self, df, text):
        """Case-insensitive substring search across every column."""
        substr = text.strip().lower()
        if not substr:
            return df
        as_text = df.astype(object).where(df.notna(), "").astype(str)
        mask = as_text.apply(lambda col: col.str.lower().str.contains(substr, regex=False)).any(axis=1)
        return df[mask]

    def apply_filter(self, df, column, operator, value, value2=""):
        series = df[column]
        if operator in {"contains", "equals"}:
            text = series.astype(str).str.lower()
            hit = text.str.contains(value.lower(), regex=False) if operator == "contains" else text == value.lower()
            return df[series.notna() & hit]
        numbers = pd.to_numeric(series, errors="coerce")
        if operator == "between":
            low, high = sorted((float(value), float(value2)))
            hit = (numbers >= low) & (numbers <= high)
        else:
            hit = (numbers > float(value)) if operator == "gt" else (numbers < float(value))
        return df[hit.fillna(False).astype(bool)]

    def sort(self, df, column, ascending=True):
        return df.sort_values(column, ascending=ascending, na_position="last", kind="stable")

    def paginate(self, df, page, per_page):
        """Return (rows, page, pages); the page number is clamped to a valid one."""
        pages = max(1, math.ceil(len(df) / per_page))
        page = min(max(page, 1), pages)
        chunk = df.iloc[(page - 1) * per_page: page * per_page]
        return self.records(chunk), page, pages

    #presentation
    def records(self, df):
        return [{c: _clean_cell(v) for c, v in row.items()} for row in df.to_dict("records")]

    def summary(self, df):
        """Per column type, missing count, and mean or std for numeric columns."""
        out = []
        for col in df.columns:
            numeric = self.types.get(col) == "numeric"
            present = df[col].dropna()
            out.append({
                "column": col,
                "dtype": self.types.get(col, "text"),
                "missing": int(df[col].isna().sum()),
                "mean": round(float(present.mean()), 2) if numeric and len(present) else None,
                "std": round(float(present.std()), 2) if numeric and len(present) > 1 else None,
            })
        return out

    def to_csv(self, df=None):
        df = self.df if df is None else df
        return df.to_csv(index=False)


def list_datasets(folder):
    """Names of .csv/.xlsx files directly inside the datasets folder."""
    try:
        return sorted(n for n in os.listdir(folder)
                      if n.lower().endswith(DATASET_EXTENSIONS) and os.path.isfile(os.path.join(folder, n)))
    except OSError:
        return []
