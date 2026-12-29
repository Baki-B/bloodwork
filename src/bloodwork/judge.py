"""Decides which results get a flag, and where each one stands among the public datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

import numpy as np

NORMAL, HIGH, CRITICAL = 0, 1, 2

PANELS = {
    "table": ["empty_cells", "emptiest_column", "disguised_blanks", "zero_blanks", "duplicate_rows"],
    "columns": [
        "constant_columns",
        "twin_columns",
        "mixed_columns",
        "codes_as_numbers",
        "date_trouble",
        "spelling_variants",
        "broken_letters",
        "untidy_names",
        "impossible_values",
        "broken_rules",
        "stray_values",
        "capped_values",
        "personal_data",
    ],
    "answer": [
        "answer_leak",
        "formula_leak",
        "known_too_late",
        "same_group",
        "time_order",
        "sorted_answers",
        "contradictions",
        "wrong_answers",
        "class_balance",
        "rows_per_column",
        "unanswered_rows",
        "signal",
    ],
    "pair": ["shared_rows", "shared_groups", "time_overlap", "new_categories", "drift", "told_apart", "unmatched_columns"],
}
# What to read first when two results are equally bad
WEIGHT = [
    "answer_leak",
    "formula_leak",
    "known_too_late",
    "shared_rows",
    "unmatched_columns",
    "shared_groups",
    "time_overlap",
    "same_group",
    "time_order",
    "sorted_answers",
    "class_balance",
    "duplicate_rows",
    "wrong_answers",
    "contradictions",
    "impossible_values",
    "broken_rules",
    "disguised_blanks",
    "mixed_columns",
    "codes_as_numbers",
    "date_trouble",
    "broken_letters",
    "zero_blanks",
    "stray_values",
    "capped_values",
    "drift",
    "told_apart",
    "personal_data",
    "signal",
    "unanswered_rows",
    "emptiest_column",
    "spelling_variants",
    "twin_columns",
    "new_categories",
    "rows_per_column",
    "constant_columns",
    "empty_cells",
    "untidy_names",
]
FOUND = {
    "disguised_blanks",
    "zero_blanks",
    "constant_columns",
    "twin_columns",
    "mixed_columns",
    "codes_as_numbers",
    "date_trouble",
    "spelling_variants",
    "broken_letters",
    "untidy_names",
    "impossible_values",
    "broken_rules",
    "stray_values",
    "capped_values",
    "personal_data",
    "formula_leak",
    "unanswered_rows",
    "new_categories",
    "unmatched_columns",
    "wrong_answers",
}
LOW = {"rows_per_column", "signal"}  # here a low value is the bad one


@lru_cache
def reference():
    return json.loads(files("bloodwork").joinpath("reference.json").read_text())


@dataclass
class Result:
    test: str
    panel: str
    value: float
    details: dict
    level: int
    limit: float | None = None
    below: float | None = None  # share of the public datasets with a lower value
    normal: tuple = (0.0, 1.0)  # on the same scale: where normal begins and ends
    found_in: float | None = None  # share of the public datasets in which this was found at all
    accepted: bool = False  # out of range, but somebody has looked at it and it is fine

    @property
    def low(self):
        return self.test in LOW


def _steps(value, high, critical):
    return CRITICAL if critical is not None and value >= critical else HIGH if value > high else NORMAL


def _judge(test, v, d, p90):
    """Returns (level, limit). The reasons for the limits are in docs/reference.md."""
    if test == "empty_cells":
        return HIGH if d["rows"] else _steps(v, p90, None), p90
    if test == "emptiest_column":
        return _steps(v, 0.5, None), 0.5
    if test == "disguised_blanks":
        return (CRITICAL if any(f[4] for f in d["columns"]) else HIGH) if v else NORMAL, None
    if test == "known_too_late":
        return (CRITICAL if d["found"] and d["with"] - d["without"] >= 10 else HIGH) if v else NORMAL, None
    if test == "formula_leak":
        return CRITICAL if v else NORMAL, None
    if test == "unmatched_columns":
        return (CRITICAL if any(f[1] != "extra" for f in d["columns"]) else HIGH) if v else NORMAL, None
    if test in FOUND:
        return HIGH if v else NORMAL, None
    if test in ("duplicate_rows", "shared_rows"):
        # rows that only differ in their number may be two things that look alike, such as two postcodes of one town
        numbered = bool(d.get("ignored")) and "met" not in d
        return (CRITICAL if v >= 0.05 and not numbered else HIGH) if d["copies"] else NORMAL, None
    if test in ("answer_leak", "class_balance"):
        return d["level"], 0.9 if test == "class_balance" else None
    if test in ("same_group", "time_order"):  # points lost in an honest exam
        return _steps(v, 10, None if d.get("years") else 25), 10
    if test in ("shared_groups", "time_overlap"):  # as bad as the points it hides
        return (CRITICAL if d["loss"] >= 25 and v >= 0.2 else HIGH) if v > 0.05 else NORMAL, 0.05
    if test == "told_apart":
        return _steps(v, d["limit"], max(50, d["limit"])), d["limit"]
    if test == "sorted_answers":
        return _steps(d["fair"] - d["cut"], 10, None) if "cut" in d else NORMAL, None  # shuffling cures it
    if test == "contradictions":  # two houses of the same size have different prices: that is no contradiction, only a limit
        return _steps(v, 0.05, None if d["number"] else 0.2), 0.05
    if test == "drift":
        return _steps(v, 0.1, 0.3), 0.1
    if test == "rows_per_column":
        return CRITICAL if v < 1 else HIGH if v < 10 else NORMAL, 10
    if test == "signal":
        return HIGH if v < 5 and not d["prose"] else NORMAL, 5
    raise KeyError(test)


def _place(grid, v, side):
    """Which share of the public datasets lies below this value?"""
    return float(np.searchsorted(grid, v, side=side) / len(grid))


def judge(measured: dict) -> list[Result]:
    out = []
    for panel, tests in PANELS.items():
        for test in tests:
            if test not in measured:
                continue
            value, details = measured[test]
            entry = reference()["tests"].get(test, {})
            grid = entry.get("quantiles")
            level, limit = _judge(test, value, details, grid[180] if grid else 1.0)
            r = Result(test, panel, value, details, level, limit, found_in=entry.get("found_in"))
            if grid and entry["datasets"] >= 50 and test not in FOUND:
                r.below = _place(grid, value, "left")
                if limit is not None:
                    r.normal = (_place(grid, limit, "left"), 1.0) if r.low else (0.0, _place(grid, limit, "right"))
            out.append(r)
    return out


def findings(results):
    return sorted((r for r in results if r.level), key=lambda r: (-r.level, WEIGHT.index(r.test)))
