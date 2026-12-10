"""
Query: turns URL parameters into a validated query and runs it.
Keeping this out of routes.py means the routes stay thin and the same query
logic is shared by the Dashboard and Export.
"""
from dataclasses import dataclass, field

from .validators import validate_filter, validate_page, validate_search, validate_sort


@dataclass
class QueryParams:
    q: str = ""
    column: str = ""
    operator: str = ""
    value: str = ""
    value2: str = ""
    sort: str = ""
    direction: str = "asc" #default sorting order
    page: int = 1
    errors: list = field(default_factory=list)

    @classmethod
    def from_args(cls, args, columns, numeric_columns=None):
        """Read request args, validate each part, drop anything invalid."""
        params = cls()

        search = validate_search(args.get("q", ""))
        if search.ok:
            params.q = search.value
        else:
            params.errors += search.errors

        column, operator, value = args.get("column", ""), args.get("operator", ""), args.get("value", "")
        value2 = args.get("value2", "") if operator == "between" else ""
        if column or operator or value:
            result = validate_filter(column, operator, value, columns, value2, numeric_columns)
            if result.ok:
                params.column, params.operator, params.value, params.value2 = column, operator, value.strip(), value2.strip()
            else:
                params.errors += result.errors

        sort, direction = args.get("sort", ""), args.get("dir", "asc") or "asc"
        if sort:
            result = validate_sort(sort, direction, columns)
            if result.ok:
                params.sort, params.direction = sort, direction
            else:
                params.errors += result.errors

        page = validate_page(args.get("page"))
        params.page = page.value
        params.errors += page.errors
        return params

    @property
    def has_filters(self):
        return bool(self.q or self.column)

    def as_args(self, **override):
        """Non empty parameters as a dict for building URLs."""
        data = {"q": self.q, "column": self.column, "operator": self.operator, "value": self.value, "value2": self.value2,
                "sort": self.sort, "dir": self.direction if self.sort else ""}
        data.update(override)
        return {k: v for k, v in data.items() if v not in ("", None)}


def run_query(handler, params):
    """Apply search, filter and sort to the handler's data."""
    df = handler.df
    if params.q:
        df = handler.search(df, params.q)
    if params.column:
        df = handler.apply_filter(df, params.column, params.operator, params.value, params.value2)
    if params.sort:
        df = handler.sort(df, params.sort, params.direction == "asc")
    return df
