"""Takes one cell out of a row, so that all that follows stands one column too far left. Is the row noticed, and is the place right?

usage: python audit/run_shifted.py"""

import csv
import tempfile
import warnings
from pathlib import Path

import numpy as np
from corpus import pick

import bloodwork

warnings.simplefilter("ignore")


def damaged(d, row, col, folder):
    """The table as a file in which one row has a cell less than the others."""
    path = Path(folder) / "t.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(d.columns)
        for i, cells in enumerate(d.itertuples(index=False)):
            out.writerow(cells if i != row else [*cells[:col], *cells[col + 1 :]])
    return path


if __name__ == "__main__":
    rng = np.random.default_rng(5)
    tables = [t["frame"] for t in pick(2027)[0] if t["frame"].shape[1] >= 4]
    runs = noticed = named = right = wrongly = 0
    for d in tables:
        clean = bloodwork.check(d)["mixed_columns"].details["columns"]
        wrongly += any(f[1] in ("shifted", "short") for f in clean)
        for _ in range(3):
            row, col = int(rng.integers(len(d))), int(rng.integers(d.shape[1] - 1))
            with tempfile.TemporaryDirectory() as folder:
                found = bloodwork.check(damaged(d, row, col, folder))["mixed_columns"].details["columns"]
            mine = [f for f in found if f[1] in ("shifted", "short") and row in f[2]]
            runs += 1
            noticed += bool(mine)
            if mine and mine[0][1] == "shifted":
                named += 1
                right += mine[0][0] == str(d.columns[col])
    print(
        f"{runs} rows in {len(tables)} tables. Noticed: {noticed / runs:.0%}. The column is named in {named}, and it is right in {right} of them."
    )
    print(f"Untouched tables with such a row: {wrongly}")
