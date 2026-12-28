"""Draws the sample: reads a file as plain text, and finds out by itself where the table begins, what separates its cells and how
its letters are encoded.

The text is read before pandas gets a chance to interpret it. Leading zeros, "?", "$1,200" and " NA" are still there."""

from __future__ import annotations

import csv
import errno
import gzip
import io
import json
import re
import warnings
import zipfile
import zlib
from collections import Counter
from importlib.util import find_spec
from pathlib import Path

import numpy as np
import pandas as pd

from .sample import BLANK, DISGUISED, Sample

LOOK = 1 << 18  # bytes that are enough to find out how a file is written
SPACES = r"\s+"
TABLES = "csv, tsv, json, jsonl, xlsx, parquet"

# ---------- how is the text laid out? ----------


def _number(text):
    try:
        return float(text)
    except ValueError:
        return None


def _cells(text, sep, quote='"', most=80):
    """The first rows of a text, blank lines left out: [(how many lines are above it, its cells)]."""
    if sep == SPACES:
        text, sep = re.sub(r" +(?=\r?\n)", "", text.replace("\t", " ")), " "
    out = []
    try:
        for above, row in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=sep, quotechar=quote, skipinitialspace=sep == " ")):
            if len(row) > 1 or row and row[0].strip():
                out.append((above, [x.strip() for x in row]))
            if len(out) == most:
                break
    except csv.Error:
        pass
    return out


def _shape(rows):
    """Returns (how many cells most rows have, which share of the rows that is). None when it is no table."""
    wide = Counter(len(r) for _, r in rows if len(r) > 1)
    if not wide or sum(wide.values()) < 0.5 * len(rows):  # one comma in a title does not make two columns
        return None
    w, k = max(wide.items(), key=lambda x: (x[1], x[0]))
    cells = [r for _, r in rows]
    at = _begin(cells)
    if len(cells[at]) == 1 and k < 0.95 * (len(cells) - at - 1):  # nor do the commas in $1,200 and $900
        return None
    return w, k / len(rows)


def _separator(text, name):
    """Returns (separator, quotation mark, the first rows)."""
    said = re.match(r'"?sep=(.)"?\r?\n', text)  # a line for Excel
    best, score = None, 0.0
    for sep in [said[1]] if said else ["\t", ",", ";", "|"] if ".tsv" in name else [",", ";", "\t", "|"]:
        rows = _cells(text, sep)
        shape, quote = _shape(rows), '"'
        if shape and shape[1] < 0.9 and re.search(rf"(^|{re.escape(sep)})'[^'\n]*{re.escape(sep)}[^'\n]*'", text, re.M):
            other = _cells(text, sep, "'")  # 'Smith, John' is one cell when the rows agree better that way
            if (now := _shape(other)) and now[0] <= shape[0] and now[1] > shape[1]:
                rows, shape, quote = other, now, "'"
        if shape and shape[1] * min(shape[0], 50) ** 0.25 > score:
            best, score = (sep, quote, rows), shape[1] * min(shape[0], 50) ** 0.25
    if best:
        return best
    rows = _cells(text, SPACES)
    table = [r for _, r in rows if not r[0].startswith("#")]
    w = len(table[-1]) if table else 0
    body = [r for r in table[1:] if len(r) == w]
    if (  # and not a single column that holds "3 days 12:00:00"
        w >= 3
        and len(table[0]) in (w, w - 1)
        and len(body) >= 0.95 * (len(table) - 1) > 0
        and any(all(_number(r[i]) is not None or r[i] in BLANK for r in body) for i in range(w))
    ):
        return SPACES, '"', rows
    alone = next((x for x in (",", "\t", "|", ";") if x not in text), "\x1f")  # one column: nothing may cut it
    return alone, '"', _cells(text, alone)


def _has_no_names(first, second) -> bool:
    """Does the first line hold data instead of column names? Rising whole numbers are names: 2019, 2020, 2021."""
    unknown = [x in BLANK or x.casefold() in DISGUISED for x in first]
    if first and first[0] and "?" in first:
        return True
    a, b = [_number(x) for x in first], [_number(x) for x in second]
    numbers = [x for x in a if x is not None]
    if len(a) != len(b) or not numbers or any((x is None) != (y is None) and not u for x, y, u in zip(a, b, unknown)):
        return False
    return not all(x == int(x) for x in numbers if np.isfinite(x)) or any(x >= y for x, y in zip(numbers, numbers[1:]))


def _above_numbers(row, below):
    """Is there a word in this row where the rows below have numbers? Then it holds the names of the columns."""
    return any(
        x and _number(x) is None and len(under) >= 2 and sum(_number(y) is not None for y in under) >= 0.9 * len(under)
        for i, x in enumerate(row)
        for under in [[r[i] for r in below if len(r) > i and r[i] and r[i] not in BLANK]]
    )


def _begin(rows):
    """Which of the first rows holds the names of the columns? Above it may stand comments, a title or the date of the export."""
    if len(rows) < 3:
        return 0
    w = Counter(map(len, rows)).most_common(1)[0][0]
    at = next((i for i, r in enumerate(rows) if not r[0].startswith("#")), 0)
    if at and len(rows[at - 1]) == w and w > 1 and not _above_numbers(rows[at], rows[at + 1 :]):
        return at - 1  # "#id,name": the last comment is the line with the names
    first = at
    while at < min(len(rows) - 2, first + 20) and sum(map(bool, rows[at])) <= max(1, w / 3 if len(rows[at]) == w else w / 2):
        at += 1
    names = rows[at]
    fine = (
        w > 1
        and sum(map(bool, names)) >= 0.6 * w
        and len(set(names)) == len(names)
        and not _has_no_names(names, rows[at + 1])
        and (w > 2 and not rows[first][0] == "" or _above_numbers(names, rows[at + 1 :]))
    )
    return at if fine else first


def layout(text, name):
    """What pd.read_csv has to be told to read this text properly."""
    sep, quote, rows = _separator(text, name)
    told = {k: v for k, v, usual in (("sep", sep, ","), ("quotechar", quote, '"')) if v != usual}
    above, cells = [a for a, _ in rows], [r for _, r in rows]
    if re.match(r'"?sep=.', text) and len(cells) > 1:
        above, cells = above[1:], cells[1:]
    at = _begin(cells)
    if above and (at or above[0] and above[at] > at):
        told["skiprows"] = above[at]
    first, below = cells[at] if cells else [], cells[at + 1 :]
    if below and _has_no_names(first, below[0]):
        return told | {"header": None, "names": [f"column_{i + 1}" for i in range(max(len(first), len(below[0])))]}
    w, k = Counter(map(len, below)).most_common(1)[0] if below else (0, 0)
    more = w - len(first)
    lost = any(any(r[len(first) :]) for r in below)  # or are there only separators at the end of the lines?
    if more > 0 and k >= 0.95 * len(below) and lost:
        # R writes the names of the rows into a first column without a name. Whatever else has no name stands at the end
        rownames = more == 1 and len({r[0] for r in below}) == len(below)
        first = ["Unnamed: 0", *first] if rownames else first + [f"Unnamed: {i}" for i in range(len(first), w)]
        return told | {"header": 0, "names": first}
    return told


def _would_lose(text, told):
    """Are there cells beyond the last name that hold something?"""
    rows = [r for a, r in _cells(text, told.get("sep", ","), told.get("quotechar", '"')) if a >= told.get("skiprows", 0)]
    width = len(told.get("names") or rows[0]) if rows else 0
    return any(any(r[width:]) for r in rows)


# ---------- how is it encoded? ----------


def _encodings(raw: bytes):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return ["utf-16"]
    for start, name in ((1, "utf-16-le"), (0, "utf-16-be")):  # the same without the mark at the beginning
        if len(raw) > 3 and raw[start:2000:2].count(0) > 0.8 * len(raw[start:2000:2]):
            return [name]
    # Turkish Windows differs from Western Windows in six letters. In Western text they are only common in Icelandic, next to æ
    turkish = any(b in raw for b in (0xD0, 0xDD, 0xDE, 0xF0, 0xFD, 0xFE)) and 0xE6 not in raw and 0xC6 not in raw
    return ["utf-8", "cp1254" if turkish else "cp1252", "latin-1"]


# ---------- reading ----------


def _uneven(file, told):
    """Some rows have more cells than there are columns. They are left out and counted, not cut to size."""
    sep = told.get("sep", ",")
    lines = csv.reader(file, delimiter=" " if sep == SPACES else sep, quotechar=told.get("quotechar", '"'), skipinitialspace=sep == SPACES)
    for _ in range(told.get("skiprows", 0)):
        next(lines)
    names, rows, broken = told.get("names"), [], 0
    if told.get("header", 0) == 0:
        first = next(lines)
        names = names or first
    width = len(names)
    for row in lines:
        if not row:
            continue
        if len(row) > width and any(x.strip() for x in row[width:]):
            broken += 1
        else:
            rows.append((row + [""] * width)[:width])
    return pd.DataFrame(rows, columns=names, dtype=object), broken


def _read_text(path, opener, name):
    with opener(path, "rb") as f:
        raw = f.read(LOOK)
    if not raw.strip():
        raise ValueError(f"{path.name} is empty")
    encodings = _encodings(raw)
    if b"\0" in raw and not encodings[0].startswith("utf-16"):
        raise ValueError(f"{path.name} is not a table in text form. What can be read: {TABLES}, and in Python every DataFrame")
    for i, enc in enumerate(encodings):
        try:
            head = raw.decode(enc, errors="strict" if len(raw) < LOOK else "ignore").removeprefix("\ufeff")
            told = layout(head, name) | ({"encoding": enc} if enc != "utf-8" else {})
            broken = 0
            try:
                with warnings.catch_warnings():  # pandas cuts off cells for which there is no name, and only warns
                    warnings.simplefilter("error" if _would_lose(head, told) else "ignore", pd.errors.ParserWarning)
                    frame = pd.read_csv(path, low_memory=False, dtype=str, keep_default_na=False, index_col=False, **told)
            except (pd.errors.ParserError, pd.errors.ParserWarning):
                with opener(path, "rt", encoding=enc, newline="") as f:
                    frame, broken = _uneven(f, told)
                if broken > len(frame):
                    raise ValueError(
                        f"{path.name} does not look like a table: {broken} of {len(frame) + broken} rows have more cells than the first one"
                    ) from None
                told["on_bad_lines"] = "skip"
            return Sample(frame, path.name, raw=True, path=path, reader="read_csv", told=told, broken=broken)
        except UnicodeDecodeError:
            if i == len(encodings) - 1:
                raise


def _read_json(path, opener, lines):
    """Without pandas, which turns "01234" into 1234 on the way. Many a .json holds one record per line."""
    with opener(path, "rb") as f:
        raw = f.read()
    for enc in _encodings(raw[:LOOK]):
        try:
            text = raw.decode(enc).removeprefix("\ufeff")
            break
        except UnicodeDecodeError:
            continue
    if not text.strip():
        raise ValueError(f"{path.name} is empty")
    if not lines:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            lines = e.msg == "Extra data"
            if not lines:
                raise ValueError(f"{path.name} is no valid JSON: {e}") from None
    if lines:
        data = [json.loads(x) for x in text.splitlines() if x.strip()]
    if not isinstance(data, (list, dict)) or isinstance(data, dict) and not all(isinstance(v, (list, dict)) for v in data.values()):
        raise ValueError(f"{path.name} does not hold a table, such as a list of records")
    return Sample(pd.DataFrame(data), path.name, path=path, reader="read_json", told={"lines": True} if lines else None)


def _sheet(book):
    """The first sheet, unless it is only a cover: ten times smaller than the largest."""

    def size(name):
        if hasattr(book.book, "sheet_by_name"):  # xls
            sheet = book.book.sheet_by_name(name)
            return sheet.nrows * sheet.ncols
        if not hasattr(book.book, "sheetnames"):  # some other library
            return 0
        sheet = book.book[name]  # a sheet that only holds a chart has no rows
        return (getattr(sheet, "max_row", 0) or 0) * (getattr(sheet, "max_column", 0) or 0)

    names = book.sheet_names
    if len(names) == 1:
        return names[0]
    largest = max(names, key=size)
    return largest if size(largest) >= 10 * size(names[0]) else names[0]


def _read_excel(path):
    try:
        engine = "openpyxl" if path.suffix.lower() != ".xls" and find_spec("openpyxl") else None  # what the extra "excel" brings along
        book = pd.ExcelFile(path, engine=engine)
    except (ValueError, KeyError, zipfile.BadZipFile) as e:
        raise ValueError(f"{path.name} cannot be opened as an Excel workbook: {e}") from None
    with book:
        sheet = _sheet(book)
        told = {} if sheet == book.sheet_names[0] else {"sheet_name": sheet}
        top = book.parse(sheet, header=None, dtype=object, keep_default_na=False, nrows=80)
        cells = [["" if x is None or x != x else str(x).strip() for x in row] for row in top.itertuples(index=False)]
        full = [i for i, row in enumerate(cells) if any(row)]
        skip = full[_begin([cells[i] for i in full])] if full else 0
        if skip:
            told["skiprows"] = skip
        frame = book.parse(sheet, skiprows=skip, dtype=object, keep_default_na=False)
        return Sample(frame, path.name, raw=True, path=path, reader="read_excel", told=told, sheets=len(book.sheet_names))


def stem(name):
    """The name of a file without its ending: sales.2024 for sales.2024.csv.gz."""
    name = re.sub(r"\.(gz|zip)$", "", name, flags=re.I)
    return re.sub(r"\.(csv|tsv|tab|txt|data|dat|json|jsonl|ndjson|xlsx|xlsm|xls|parquet|pq)$", "", name, flags=re.I) or "table"


def _opener(path):
    """Returns (how to open the file, the name of what is packed in it)."""
    low = path.name.lower()
    if low.endswith(".gz"):
        return gzip.open, low[:-3]
    if low.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            inside = z.namelist()
        if len(inside) != 1:
            raise ValueError(f"{path.name} holds {len(inside)} files. Unpack it and choose one of them")

        def unzip(path, mode, **how):
            file = zipfile.ZipFile(path).open(inside[0])
            return file if mode == "rb" else io.TextIOWrapper(file, **how)

        return unzip, inside[0].lower()
    return open, low


def read(path) -> Sample:
    try:
        return _read(Path(path))
    except (EOFError, zlib.error, gzip.BadGzipFile, zipfile.BadZipFile) as e:
        raise ValueError(f"{Path(path).name} is damaged: {e}") from None


def _read(path):
    if path.is_dir():  # Windows would say "permission denied"
        raise IsADirectoryError(errno.EISDIR, "this is a folder", str(path))
    if path.name.lower().endswith((".parquet", ".pq")):
        return Sample(pd.read_parquet(path), path.name, path=path, reader="read_parquet")
    if path.name.lower().endswith((".xlsx", ".xlsm", ".xls")):
        return _read_excel(path)
    opener, name = _opener(path)
    if name.endswith((".json", ".jsonl", ".ndjson")):
        return _read_json(path, opener, not name.endswith(".json"))
    return _read_text(path, opener, name)
