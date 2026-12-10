"""Validation: pure functions, no Flask imports, easy to unit test."""
from dataclasses import dataclass, field

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
FILTER_OPERATORS = {"contains", "equals", "gt", "lt", "between"}
NUMERIC_OPERATORS = {"gt", "lt", "between"}
MAX_SEARCH_LENGTH = 100


@dataclass
class ValidationResult:
    ok: bool = True
    errors: list = field(default_factory=list)
    value: object = None

    def add(self, message):
        self.ok = False
        self.errors.append(message)


def validate_upload(filename):
    """A file must be chosen and have a supported type."""
    result = ValidationResult()
    if not filename:
        result.add("No file selected. Please choose a CSV or Excel (.xlsx) file.")
        return result
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        result.add(f"Unsupported file type '{ext or 'none'}'. Use .csv or .xlsx.")
    return result


def validate_search(text):
    """Search text is optional but limited in length."""
    result = ValidationResult(value=text.strip())
    if len(text.strip()) > MAX_SEARCH_LENGTH:
        result.add(f"Search text is too long (maximum {MAX_SEARCH_LENGTH} characters).")
    return result


def validate_filter(column, operator, value, known_columns, value2="", numeric_columns=None):
    """Filter inputs must be complete and consistent."""
    result = ValidationResult()
    if column not in known_columns:
        result.add("Please choose a valid column.")
    if operator not in FILTER_OPERATORS:
        result.add("Please choose a valid operator.")
    if not value.strip():
        result.add("Filter value cannot be empty.")
    if operator in NUMERIC_OPERATORS:
        if numeric_columns is not None and column in known_columns and column not in numeric_columns:
            result.add(f"Column '{column}' is not numeric. Use 'contains' or 'equals' for it.")
        for label, text in (("value", value), ("second value", value2)):
            if label == "second value" and operator != "between":
                continue
            if not text.strip():
                if label == "second value":
                    result.add("A range filter needs both a lower and an upper value.")
                continue
            try:
                float(text)
            except ValueError:
                result.add("Greater-than, less-than and range filters need numeric values.")
                break
    return result


def validate_sort(column, direction, known_columns):
    result = ValidationResult()
    if column and column not in known_columns:
        result.add(f"Cannot sort by unknown column '{column}'.")
    if direction not in {"asc", "desc"}:
        result.add("Sort direction must be ascending or descending.")
    return result


def validate_page(raw):
    """Page must be a positive whole number, otherwise fall back to page 1."""
    result = ValidationResult(value=1)
    try:
        number = int(raw)
        if number < 1:
            raise ValueError
        result.value = number
    except (TypeError, ValueError):
        if raw not in (None, ""):
            result.add("Page must be a positive whole number. Showing page 1.")
    return result


def validate_chart_column(column, known_columns):
    """The chart column must exist in the current dataset."""
    result = ValidationResult()
    if column not in known_columns:
        result.add(f"Unknown column '{column}'. Please pick a column from the list.")
    return result


def validate_dataset_name(name, available):
    """A dataset picked from the datasets folder must be one of the listed files."""
    result = ValidationResult()
    if not name:
        result.add("Please choose a dataset from the list.")
    elif name not in available:
        result.add(f"'{name}' is not in the datasets folder.")
    return result
