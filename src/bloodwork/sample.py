"""Draws the sample: reads a file as plain text and turns every column into something the tests can work on.

The text is read before pandas gets a chance to interpret it. Leading zeros, "?", "$1,200" and " NA" are still there."""

from __future__ import annotations

import csv
import errno
import gzip
import json
import re
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from .dates import Dates, looks_like_dates

# What pandas turns into NaN by itself. Anything else that means "no value" is a disguised blank.
BLANK = {
    "",
    "#N/A",
    "#N/A N/A",
    "#NA",
    "-1.#IND",
    "-1.#QNAN",
    "-NaN",
    "-nan",
    "1.#IND",
    "1.#QNAN",
    "<NA>",
    "N/A",
    "NA",
    "NULL",
    "NaN",
    "None",
    "n/a",
    "nan",
    "null",
}
DISGUISED = {
    "?",
    "??",
    "???",
    "-",
    "--",
    "---",
    ".",
    "..",
    "...",
    "*",
    "n.a.",
    "n.a",
    "na",
    "n.d.",
    "n.d",
    "n/d",
    "nil",
    "nan",
    "null",
    "#n/a",
    "#value!",
    "#ref!",
    "#div/0!",
    "#null!",
    "#num!",
    "unknown",
    "unk",
    "unknown/missing",
    "missing",
    "not available",
    "not applicable/missing",
    "not known",
    "not recorded",
    "not reported",
    "not specified",
    "not stated",
    "not provided",
    "not given",
    "unspecified",
    "undefined",
    "no data",
    "nodata",
    "no answer",
    "no response",
    "no value",
    "blank",
    "empty",
    "(blank)",
    "(empty)",
    "(missing)",
    "[missing]",
    "(null)",
    "0000-00-00",
    "0000-00-00 00:00:00",
    "00/00/0000",
    "bilinmiyor",
    "belirtilmemiş",
    "belirtilmedi",
    "veri yok",
    "unbekannt",
    "keine angabe",
    "k.a.",
    "inconnu",
    "non renseigné",
    "desconocido",
    "sin datos",
    "s/d",
    "desconhecido",
    "sconosciuto",
    "неизвестно",
    "нет данных",
    "不明",
    "未知",
}
# Numbers that surveys and devices write when there is no value: 9, 99 and 999, their neighbours for "refused" and "does not know",
# and the same below zero
CODES = {
    float(x) for k in (2, 3, 4, 5, 6, 7) for x in (10**k - 1, 10**k - 2, 10**k - 3, 10**k - 4, 8 * (10**k - 1) // 9, 7 * (10**k - 1) // 9)
}
CODES |= {-x for x in CODES} | {-float(x) for x in range(1, 10)} | {-999.25}
WRITTEN = re.compile(
    r"^\s*(\(?-?)\s*(US\$|USD|EUR|GBP|TRY|TL|Rs\.?|[$€£¥₺₹₽])?\s*(-?\d[\d.,'\u00a0\u202f ]*?)\s*([^\d\s.,'()-][^\d()]{0,9}?)?\s*(\)?)\s*$"
)
ONE = re.compile(r"(?<=\w{2})s$")  # 1 room, 2 rooms
# What stands behind a number when it is a measurement. Other short endings make it a code: 3ar, 2nd, 1_yes
UNITS = set(
    "% ‰ ° °c °f \" ” '' kg g gr gram mg mcg µg lb pound oz ounce t ton tonne mm cm dm m km meter metre in inch inche ft feet foot yd yard mi mile ml cl dl l lt liter litre gal gallon "
    "ms s sec second min minute h hr hour d day week month yr year season kb mb gb tb hz khz mhz ghz w kw kwh mw mwh v mv ma cal kcal j kj hp mph kph kmh km/h m/s sqft sqm m2 m² ft² ha acre "
    "usd eur gbp try tl dollar euro lira px dk dakika sn saniye saat gün hafta ay yıl adet tane kişi".split()
)
MONEY = set("usd eur gbp try tl dollar euro lira".split())
SIZES = {"k", "m", "mn", "mio", "b", "bn", "million", "billion"}  # €1.2M next to €900K
GROUPED = re.compile(r"-?\d{1,3}(['\s\u00a0\u202f]\d{3})+([.,]\d+)?")  # 1'200'000 and 1 200 000, but 5'4 is a height
LABEL = re.compile(
    r"(^|[_\s.\-])(id|ids|key|uuid|guid|code|kod|no|nr|num|number|index|idx|serial|rownames|row_?names?)$|[a-z]I[dD]$|^(unnamed: ?\d+|id|index)",
    re.I,
)
EXACT = 2.0**53  # above this, two different whole numbers can be the same float


class Column:
    """One column, stored as codes into its distinct values, so every test works on the distinct values only."""

    def __init__(self, name, series: pd.Series, raw=False):
        """raw: the texts come straight from a file, so "NA" is a blank. In a finished DataFrame it is a word."""
        self.name = str(name)
        self.n = len(series)
        numeric = (
            pd.api.types.is_numeric_dtype(series.dtype)
            and not pd.api.types.is_bool_dtype(series.dtype)
            and not pd.api.types.is_complex_dtype(series.dtype)
        )
        try:
            codes, uniques = pd.factorize(series)
        except TypeError:  # lists and dicts inside the cells
            codes, uniques = pd.factorize(series.map(str, na_action="ignore"))
        self.typed = numeric
        if numeric:
            values = np.asarray(uniques, dtype=float)
            texts = None
            blank = np.zeros(len(values), bool)
            if len(values) and np.nanmax(np.abs(np.where(np.isfinite(values), values, 0))) >= EXACT:
                texts = np.array([str(u) for u in uniques], dtype=object)
        else:
            texts = np.array(uniques, dtype=object)
            if pd.api.types.infer_dtype(texts, skipna=False) != "string":
                texts = np.array([u if isinstance(u, str) else str(u) for u in uniques], dtype=object)
            values = pd.to_numeric(pd.Series(texts, dtype=object), errors="coerce").to_numpy(float)
            blank = np.zeros(len(texts), bool)
            if raw:
                for i in np.flatnonzero(~np.isfinite(values)):  # a number is never a blank, so only the rest is looked at
                    blank[i] = texts[i] in BLANK
        # blank values lose their code: from here on, -1 always means "empty"
        keep = ~blank
        remap = np.full(len(blank) + 1, -1)
        remap[:-1][keep] = np.arange(keep.sum())
        self.codes = remap[codes]
        self.texts = texts[keep] if texts is not None else None
        self.values = values[keep]
        self.counts = np.bincount(self.codes[self.codes >= 0], minlength=len(self.values))
        self.filled = int(self.counts.sum())
        self.disguised = np.zeros(len(self.values), bool)
        self.written = None  # how numbers were written when not as plain numbers: ("$", "", ".")
        self.strangers = []  # text sitting in a column of numbers
        self.units = []  # [example, how many] for every unit, when a column of numbers mixes them
        self.is_number = numeric and self.filled > 0
        if not numeric and self.filled:
            self._read_texts()
        if self.is_number:
            self._find_codes()

    def _read_texts(self):
        for i in np.flatnonzero(~np.isfinite(self.values)):
            t = self.texts[i].strip()
            self.disguised[i] = not t or t in BLANK or t.casefold() in DISGUISED
        real = self.filled - self.counts[self.disguised].sum()
        plain = np.isfinite(self.values)
        self.is_number = bool(real > 0 and self.counts[plain].sum() >= 0.8 * real)
        if self.is_number:
            odd = np.flatnonzero(~plain & ~self.disguised & ~np.isinf(self.values))
            self.strangers = [str(self.texts[i]) for i in odd[np.argsort(-self.counts[odd])]]
        elif real and not self.dates:
            self._read_written_numbers()
        if self.dates:
            lonely = self.dates.placeholder & (self.counts >= 2)
            for i in np.flatnonzero(lonely):
                rest = self.dates.when[np.isfinite(self.dates.when) & ~self.dates.placeholder]
                self.disguised[i] = len(rest) > 0 and np.abs(rest - self.dates.when[i]).min() > 3 * 372

    @cached_property
    def dates(self):
        """The column as dates, or None when it holds something else."""
        if self.texts is None or self.is_number:
            return None
        real = self.texts[~self.disguised]
        if not looks_like_dates(real):
            return None
        d = Dates(self.texts, self.counts)
        read = self.counts[np.isfinite(d.when)].sum()
        return d if read >= 0.75 * (self.filled - self.counts[self.disguised].sum()) else None

    def _read_written_numbers(self):
        """$1,200 and 45% and 3,14 are numbers to a person. They count as such when the whole column is written the same way."""
        real = np.flatnonzero(~self.disguised)
        look = real[np.argsort(-self.counts[real], kind="stable")[:100]]
        if len(real) < 3 or sum(self.counts[i] for i in look if WRITTEN.match(self.texts[i])) < 0.9 * self.counts[look].sum():
            return
        parts = {i: m.groups() for i in real if (m := WRITTEN.match(self.texts[i]))}
        if self.counts[list(parts)].sum() < 0.9 * self.counts[real].sum():
            return
        signs = {}
        for i, (_, before, _, after, _) in parts.items():
            k = (before or "", ONE.sub("", (after or "").strip().casefold()))
            signs[k] = signs.get(k, 0) + int(self.counts[i])
        (before, after), k = max(signs.items(), key=lambda x: x[1])
        if any(re.search(r"['\s\u00a0\u202f]", p[2]) and not GROUPED.fullmatch(p[2]) for p in parts.values()):
            return
        if k < 0.9 * self.counts[real].sum():
            self._find_units(parts)
            return
        if after and after not in UNITS | SIZES | {"+"} and not re.fullmatch(r"[^\W\d_]{3,}\.?( [^\W\d_]+\.?)*", after):
            return
        digits = {i: re.sub(r"['\s\u00a0\u202f]", "", p[2]) for i, p in parts.items()}
        comma = [d for d in digits.values() if "," in d]
        dot = [d for d in digits.values() if "." in d]
        both = [d for d in comma if "." in d]
        groups = lambda ds, sep: all(re.fullmatch(rf"-?\d{{1,3}}(\{sep}\d{{3}})+", d) for d in ds)
        if both:
            decimal = "," if both[0].rfind(",") > both[0].rfind(".") else "."
        elif comma:
            decimal = "." if groups(comma, ",") else ","
        else:
            decimal = "," if dot and any(d.count(".") > 1 for d in dot) and groups(dot, ".") else "."
        other = "." if decimal == "," else ","
        values = self.values.copy()
        for i, d in digits.items():
            try:
                v = float(d.replace(other, "").replace(decimal, "."))
            except ValueError:
                return  # 3.0.1 is a version, not a number
            values[i] = -v if parts[i][0].startswith(("(", "-")) or parts[i][0].endswith("-") else v
        if not (before or after or comma or decimal == "," or any(re.search(r"[\s'\u00a0]", p[2].strip()) for p in parts.values())):
            return
        self.values, self.is_number, self.written = values, True, (before, after, decimal)
        odd = [i for i in real if not np.isfinite(values[i])]
        self.strangers = [str(self.texts[i]) for i in sorted(odd, key=lambda i: -self.counts[i])]

    def _find_units(self, parts):
        """0.05 next to 5%, kg next to lb. Nobody can average that, and no code can guess what was meant."""
        many, of = {}, {}
        for i, (_, before, _, after, _) in parts.items():
            unit = (before or "", ONE.sub("", (after or "").strip().rstrip(".").casefold()))
            many[unit] = many.get(unit, 0) + int(self.counts[i])
            if self.counts[i] > self.counts[of.get(unit, i)] or unit not in of:
                of[unit] = i
        often = sorted((u for u in many if many[u] >= max(3, 0.01 * self.filled)), key=lambda u: -many[u])
        money = any(before or after in MONEY for before, after in often)
        known = all(not after or after in UNITS or money and after in SIZES for _, after in often)
        clear = any(before or after and not (len(after) == 1 and after.isalpha()) for before, after in often)  # 38 S and 40 M are clothes
        if known and clear and 2 <= len(often) <= 4 and sum(many[u] for u in often) >= 0.9 * self.filled and len(many) <= 8:
            self.units = [[str(self.texts[of[u]]), many[u]] for u in often]

    def _find_codes(self):
        """-999 is a blank when it repeats and stands far away from everything else in the column. So do 98 and 99 side by side."""
        v = self.values
        fine = np.isfinite(v) & ~self.disguised
        whole = fine & (v == np.round(v)) & (self.counts >= 2)
        below = fine & (v < 0)
        known = whole & np.isin(v, list(CODES))
        for sign, mine in ((-1, known & below | whole & below & (below.sum() == 1)), (1, known & ~below)):
            size = np.floor(np.log10(np.maximum(np.abs(v), 1)))
            for k in np.unique(size[mine]):
                group = mine & (size == k)
                rest = fine & ~group & ~(mine & (size > k))  # codes with more digits have had no say yet
                if rest.sum() < 5 or group.sum() > 6:
                    continue
                low, high = v[rest].min(), v[rest].max()
                spread = max(high - low, 1)
                if sign > 0:
                    self.disguised |= group & (v > high + 0.5 * spread) & (v - high >= 3 * np.diff(np.sort(v[rest])).max())
                    continue
                near = np.sort(v[rest])[:5]
                order = np.flatnonzero(group)[np.argsort(-v[group])]
                jump = np.zeros(len(v))  # the widest gap on the way down to this value
                jump[order] = np.maximum.accumulate(-np.diff(np.r_[low, v[order]]))
                far = jump > spread
                if low >= 0:
                    # -1 next to 0, 1, 2 may be a measurement, unless there is a gap or it is far more common than they are
                    usual = np.median(self.counts[rest & (v <= near[-1])])
                    wide = (low - v >= 9) | (group.sum() == 1) & ((spread >= 20) | (v < -1) & (self.counts >= 5))
                    far |= (jump > max(1, 1.5 * np.diff(near).max())) & wide | (spread >= 20) & (self.counts >= 5 * usual) | (v <= -66)
                self.disguised |= group & far

    @property
    def distinct(self):
        return len(self.counts)

    @property
    def missing(self):
        return self.n - self.filled

    def text(self, i):
        return self.texts[i] if self.texts is not None else f"{self.values[i]:.10g}"

    def numbers(self):
        """The column as floats, blanks and disguised blanks as NaN."""
        v = np.where(self.disguised, np.nan, self.values)
        return np.append(v, np.nan)[self.codes]

    def scale(self):
        """Numbers and dates as something that rises, None for words."""
        if self.is_number:
            return self.numbers()
        return np.append(np.where(self.disguised, np.nan, self.dates.when), np.nan)[self.codes] if self.dates else None

    def rows_with(self, which, most=10):
        """The first rows that hold one of the marked distinct values."""
        return [int(i) for i in np.flatnonzero(np.append(which, False)[self.codes])[:most]]

    @cached_property
    def is_whole(self):
        v = self.values[~self.disguised]
        return bool(self.is_number and np.isfinite(v).all() and (v == np.round(v)).all())

    @cached_property
    def is_row_number(self):
        """1, 2, 3 ...: a running number."""
        if self.distinct != self.n or self.n < 10 or not self.is_whole:
            return False
        steps = np.diff(self.values[self.codes])
        return bool((steps == 1).all() or (LABEL.search(self.name) and (steps > 0).all()))

    @cached_property
    def is_label(self):
        """A name for the row, such as a running number or a customer code. It tells rows apart and nothing else."""
        if self.distinct != self.n or self.n < 10:
            return False
        if self.is_row_number:
            return True
        if self.is_number:
            return bool(self.is_whole and LABEL.search(self.name))
        some = self.texts[:200]
        coded = all(re.search(r"\d", t) and not re.search(r"\s", t.strip()) for t in some) and not self.dates
        return bool(coded and (LABEL.search(self.name) or max(map(len, some)) - min(map(len, some)) <= 2))

    def keys(self):
        """A 64-bit fingerprint per row. The same value gives the same fingerprint in another file too."""
        h = np.zeros(self.distinct, np.uint64)
        plain = np.isfinite(self.values) & (np.abs(self.values) < EXACT) & self.is_number
        h[plain] = pd.util.hash_array(self.values[plain] + 0.0)
        if not plain.all():
            texts = [self.text(i).strip() for i in np.flatnonzero(~plain)]
            h[~plain] = pd.util.hash_array(np.array(texts, dtype=object), categorize=False)
        return np.append(h, np.uint64(0x9E3779B97F4A7C15))[self.codes]


class Sample:
    def __init__(self, frame: pd.DataFrame, name="data", raw=False, path=None, reader=None, told=None, broken=0, sheets=1):
        """reader, told: the function of pandas that reads this file properly, and what it has to be told."""
        if not len(frame.columns):
            raise ValueError(f"{name} has no columns")
        self.name = name
        self.path = str(path) if path is not None else None
        self.reader, self.told = reader, told or {}
        self.broken = broken  # rows with too many cells, left out
        self.sheets = sheets  # an Excel file can hold several, the first one is looked at
        self.renamed = not all(isinstance(c, str) for c in frame.columns)
        self.n = len(frame)
        self.columns, seen = [], {}
        for i, c in enumerate(frame.columns):
            c = str(c)
            seen[c] = seen.get(c, 0) + 1
            self.columns.append(Column(c if seen[c] == 1 else f"{c} ({seen[c]})", frame.iloc[:, i], raw))
        self.by_name = {c.name: c for c in self.columns}
        self.notes = {}  # what a person or an assistant said about the columns

    @cached_property
    def rules(self):
        from .rules import find

        return find(self)

    @property
    def unnamed(self):
        return "names" in self.told

    def parts(self, columns):
        """One number per row and column. Their sum is the fingerprint of the row; taking one away leaves the row without that column."""
        out = []
        with np.errstate(over="ignore"):
            for c in columns:
                salt = pd.util.hash_array(np.array([c.name], dtype=object), categorize=False)[0] | np.uint64(1)
                k = c.keys() * salt
                out.append(k ^ (k >> np.uint64(29)))
        return out

    def row_keys(self, columns):
        total = np.zeros(self.n, np.uint64)
        with np.errstate(over="ignore"):
            for p in self.parts(columns):
                total += p
        return total


# ---------- reading files ----------


def _number(text):
    try:
        return float(text)
    except ValueError:
        return None


def _no_names(head: str, delimiter: str) -> bool:
    """Does the first line hold data instead of column names? Rising whole numbers are names: 2019, 2020, 2021."""
    first, second = ([*csv.reader(head.splitlines()[:2], delimiter=delimiter)] + [[], []])[:2]
    unknown = [x.strip() in BLANK or x.strip().casefold() in DISGUISED for x in first]
    if first and first[0] and any(x.strip() == "?" for x in first):
        return True
    a, b = [_number(x) for x in first], [_number(x) for x in second]
    numbers = [x for x in a if x is not None]
    if len(a) != len(b) or not numbers or any((x is None) != (y is None) and not u for x, y, u in zip(a, b, unknown)):
        return False
    return not all(x == int(x) for x in numbers if np.isfinite(x)) or any(x >= y for x, y in zip(numbers, numbers[1:]))


def _read_uneven(path, opener, encoding, delimiter, names):
    """Some rows have more cells than there are columns. They are left out and counted, not cut to size."""
    with opener(path, "rt", encoding=encoding, newline="") as f:
        lines = csv.reader(f, delimiter=delimiter)
        head = next(lines)
        width = len(head)
        rows, broken = [] if names is None else [head], 0
        for row in lines:
            if not row:
                continue
            if len(row) > width and any(x.strip() for x in row[width:]):
                broken += 1
            else:
                rows.append((row + [""] * width)[:width])
    return pd.DataFrame(rows, columns=names or head, dtype=object), broken


def _delimiter(head: str, path: Path) -> str:
    if ".tsv" in path.name.lower():
        return "\t"
    lines = [line for line in head.splitlines()[:50] if line.strip()]
    best, score = ",", 0.0
    for d in ",;\t|":
        try:
            widths = [len(r) for r in csv.reader(lines, delimiter=d)]
        except csv.Error:
            continue
        if not widths or widths[0] < 2:
            continue
        same = sum(w == widths[0] for w in widths) / len(widths)
        if same * min(widths[0], 50) ** 0.25 > score:
            best, score = d, same * min(widths[0], 50) ** 0.25
    return best


def _encodings(raw: bytes):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return ["utf-16"]
    for start, name in ((1, "utf-16-le"), (0, "utf-16-be")):  # the same without the mark at the beginning
        if len(raw) > 3 and raw[start:2000:2].count(0) > 0.8 * len(raw[start:2000:2]):
            return [name]
    # Turkish Windows differs from Western Windows in six letters. In Western text they are only common in Icelandic, next to æ
    turkish = any(b in raw for b in (0xD0, 0xDD, 0xDE, 0xF0, 0xFD, 0xFE)) and 0xE6 not in raw and 0xC6 not in raw
    return ["utf-8", "cp1254" if turkish else "cp1252", "latin-1"]


def _read_json(path, opener, lines):
    """Without pandas, which turns "01234" into 1234 on the way. Many a .json holds one record per line."""
    with opener(path, "rt", encoding="utf-8-sig") as f:
        text = f.read()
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


def read(path) -> Sample:
    path = Path(path)
    if path.is_dir():  # Windows would say "permission denied"
        raise IsADirectoryError(errno.EISDIR, "this is a folder", str(path))
    low = path.name.lower()
    opener = gzip.open if low.endswith(".gz") else open
    low = low.removesuffix(".gz")
    if low.endswith((".parquet", ".pq")):
        return Sample(pd.read_parquet(path), path.name, path=path, reader="read_parquet")
    if low.endswith((".xlsx", ".xls")):
        with pd.ExcelFile(path) as book:
            return Sample(
                book.parse(0, dtype=object, keep_default_na=False),
                path.name,
                raw=True,
                path=path,
                reader="read_excel",
                sheets=len(book.sheet_names),
            )
    if low.endswith((".json", ".jsonl", ".ndjson")):
        return _read_json(path, opener, not low.endswith(".json"))
    with opener(path, "rb") as f:
        raw = f.read(1 << 18)
    if not raw.strip():
        raise ValueError(f"{path.name} is empty")
    encodings = _encodings(raw)
    if b"\0" in raw and not encodings[0].startswith("utf-16"):
        raise ValueError(f"{path.name} is not a table in text form. What can be read: csv, tsv, json, jsonl, xlsx, parquet")
    for i, enc in enumerate(encodings):
        try:
            head = raw.decode(enc, errors="strict" if len(raw) < 1 << 18 else "ignore").removeprefix("\ufeff")
            sep = _delimiter(head, path)
            names = None
            if _no_names(head, sep):
                names = [f"column_{i + 1}" for i in range(len(next(csv.reader(head.splitlines()[:1], delimiter=sep))))]
            told = {k: v for k, v, plain in (("sep", sep, ","), ("encoding", enc, "utf-8")) if v != plain}
            if names:
                told |= {"header": None, "names": names}
            try:
                frame = pd.read_csv(
                    path,
                    low_memory=False,
                    sep=sep,
                    dtype=str,
                    keep_default_na=False,
                    encoding=enc,
                    index_col=False,
                    names=names,
                    header=None if names else 0,
                )
                broken = 0
            except pd.errors.ParserError:
                frame, broken = _read_uneven(path, opener, enc, sep, names)
                told["on_bad_lines"] = "skip"
            return Sample(frame, path.name, raw=True, path=path, reader="read_csv", told=told, broken=broken)
        except UnicodeDecodeError:
            if i == len(encodings) - 1:
                raise
    raise ValueError(f"cannot read {path.name}")
