"""Draws the sample: reads a file as plain text, and finds out by itself where the table begins, what separates its cells and how
its letters are encoded.

The text is read before pandas gets a chance to interpret it. Leading zeros, "?", "$1,200" and " NA" are still there."""

from __future__ import annotations

import csv
import errno
import io
import json
import re
import shutil
import unicodedata
import warnings
import zipfile
import zlib
from collections import Counter
from contextlib import contextmanager
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from .letters import unbreak
from .sample import BLANK, DISGUISED, Sample

LOOK = 1 << 18  # bytes that are enough to find out how a file is written
SPACES = r"\s+"
TABLES = "csv, tsv, json, jsonl, xlsx, parquet, arff"

# ---------- how is the text laid out? ----------


def _number(text):
    try:
        return float(text)
    except ValueError:
        return None


@contextmanager
def _long_cells():
    """A cell may hold a whole book. The limit of the csv module is 131,072 letters, and it counts for the whole program."""
    limit = csv.field_size_limit(2**31 - 1)
    try:
        yield
    finally:
        csv.field_size_limit(limit)


@_long_cells()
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


def _comes_again(first, below):
    """Do the words of the first line come again as values, some here and some there? Then it holds data. When they come again all in
    one row, several files were put together."""
    rows = [r for r in below if len(r) == len(first) and sum(a == b for a, b in zip(first, r)) < 0.9 * len(first)]
    words = [i for i, x in enumerate(first) if x]
    return len(words) >= 4 and sum(any(r[i] == first[i] for r in rows) for i in words) >= 0.7 * len(words)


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
    if w > 2 and rows[0] in ([str(i) for i in range(w)], ["", *(str(i) for i in range(w - 1))]) and _above_numbers(rows[1], rows[2:]):
        return 1  # 0, 1, 2, 3: pandas has counted the columns once, and the names became the first row
    at = next((i for i, r in enumerate(rows) if not r[0].startswith("#")), 0)
    if at and len(rows[at - 1]) == w and not _above_numbers(rows[at], rows[at + 1 :]):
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
    if below and (_has_no_names(first, below[0]) or _comes_again(first, below)):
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

# A file that is not UTF-8 says nowhere how it was written. Read the right way, it is full of the most common letters of a language
COMMON = {
    "cp1251": "оеаинтсрвлкм",
    "koi8_r": "оеаинтсрвлкм",
    "cp1253": "αοιετσνηυρπκ",
    "cp1255": "יוהלאתרשבמדנ",
    "cp1256": "اليومنرتبةدس",
    "cp874": "านรอกเงมยลวด่้ีัิ",
    "cp932": "のにはをたがでてとしれさいるもなかっらりこンスートルリアイラクシドレジタフロマバグコプ日本東京大阪府県市区町村山田中川小高木島井上年月人株式会社",
    "euc_jp": "のにはをたがでてとしれさいるもなかっらりこンスートルリアイラクシドレジタフロマバグコプ日本東京大阪府県市区町村山田中川小高木島井上年月人株式会社",
    "cp949": "이다는을의에가고하지한은서로도를자기대사시인그리나어아수있일스보정제부해라전주들장만구니상여원게면소마경우연과조세동안성김박최산울남북시",
    "gb18030": "的一是不了在人有我他这中大来上国个到说们为子和你地出道也时年得就要下以生会自着去之过家学对可里后小心多天能好都日于起还发成事作当看文无开手十用主行方又如前所本见经面公同三老从动两长知民现分将外高意进法实回二理美点月明种全工情部正名定女力机等几业最间新"
    "位因重电四第门相次东政海口使教西平真世气信北少关并内加化由代军产入先山五太水万市王李张刘陈杨赵黄周吴徐孙京广州深圳区县省路号",
    "big5": "的一是不了在人有我他這中大來上國個到說們為子和你地出道也時年得就要下以生會自著去之過家學對可里後小心多天能好都日於起還發成事作當看文無開手十用主行方又如前所本見經面公同三老從動兩長知民現分將外高意進法實回二理美點月明種全工情部正名定女力機等幾業最間新"
    "位因重電四第門相次東政海口使教西平真世氣信北少關並內加化由代軍產入先山五太水萬市林陳黃張李王吳劉蔡楊台灣北高雄中南縣區路號",
}
TWO = {"cp932", "euc_jp", "cp949", "gb18030", "big5"}  # two bytes for one letter. Text of another kind hardly ever fits into pairs
LATIN = re.compile(r"[A-Za-z]")


def _alone(text):
    """Which share of the letters beyond ASCII does not touch a Latin letter? In Müller it does, in Москва it does not."""
    at = [i for i, x in enumerate(text) if x > "\x7f" and (x.isalpha() or unicodedata.category(x) == "Mn")]
    if not at:
        return 0.0, []
    touching = sum(bool(LATIN.search(text[max(0, i - 1) : i + 2])) for i in at)
    return 1 - touching / len(at), [text[i] for i in at]


def _utf8(raw):
    """Is it UTF-8? Returns "strict", "replace" when only a few bytes in it are broken, or None."""
    try:
        raw.decode("utf-8")
        return "strict"
    except UnicodeDecodeError as e:
        if len(raw) >= LOOK and e.start >= len(raw) - 3:  # cut off in the middle of a letter
            return "strict"
    text = raw.decode("utf-8", "replace")
    bad = text.count("\ufffd")
    return "replace" if sum(x > "\x7f" for x in text) - bad >= 5 * bad else None


def _of_a_mac(raw):
    """RodrÕguez is Rodr’guez when an old Mac has written it: capitals and signs do not stand behind a small letter."""

    def odd(enc):
        parts = {unbreak(x) for x in re.findall(r'[^ \t\r\n,;"]*[^\x00-\x7f][^ \t\r\n,;"]*', raw.decode(enc, "replace"))}
        behind = [re.findall(r"(?<=[a-z0-9])[^\x00-\x7f]", x) for x in parts]
        return sum(any(b.isupper() or not b.isalnum() and b not in "’–—\xad\xa0€£¥°™®©‰" for b in x) for x in behind)

    windows = odd("cp1252")
    return windows > 0 and odd("mac_roman") < 0.3 * windows


def _by_letters(raw):
    """The encoding in which the text makes most sense, when it is not written in Latin letters."""
    raw = raw[: raw.rfind(b"\n") + 1] or raw
    latin = _alone(raw.decode("cp1252", "replace").replace("\ufffd", "a"))[0] < 0.5
    best, score = None, 0.45
    for enc, common in COMMON.items():
        if latin and enc not in TWO:
            continue
        try:
            alone, letters = _alone(raw.decode(enc))
        except UnicodeDecodeError:
            continue
        now = alone * sum(x in common for x in letters) / max(len(letters), 1)
        now += 0.3 if enc in TWO else 0
        if len(letters) >= 10 and now > score:
            best, score = enc, now
    return best


def _latin(raw):
    """Which of the encodings of Latin letters? They differ in a few places only."""
    text = raw.decode("cp1252", "replace")
    if len(re.findall(r"[A-Za-z][³¹¿ºª¾][a-z]", text)) >= 3:  # Ma³gorzata is Małgorzata
        return "iso8859_2" if len(re.findall(r"[a-z][±¶]", text)) > len(re.findall(r"[a-z][¹œ]", text)) else "cp1250"
    have = set(text)
    if len(have & set("øšžý")) >= 2 and have & set("ìèù") or "õ" in have and len(have & set("áóúí")) >= 2 and not have & set("ãäçê"):
        return "cp1250"  # Czech, Slovak, Hungarian
    # Turkish Windows differs from Western Windows in six letters. In Western text they are only common in Icelandic, next to æ
    turkish = any(b in raw for b in (0xD0, 0xDD, 0xDE, 0xF0, 0xFD, 0xFE)) and 0xE6 not in raw and 0xC6 not in raw
    return "cp1254" if turkish else "cp1252"


def encodings(raw: bytes):
    """What to try, the most likely one first: [(encoding, what to do about broken bytes)]."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return [("utf-16", "strict")]
    for start, name in ((1, "utf-16-le"), (0, "utf-16-be")):  # the same without the mark at the beginning
        zeros, others = raw[start:2000:2], raw[1 - start : 2000 : 2]
        if len(raw) > 3 and zeros.count(0) > 0.8 * len(zeros) and not others.count(0):
            return [(name, "strict")]
    how = _utf8(raw)
    first = [("utf-8", how)] if how else [(x, "strict") for x in (_by_letters(raw) or ("mac_roman" if _of_a_mac(raw) else None),) if x]
    return [*first, (_latin(raw), "strict"), ("latin-1", "strict")]


# ---------- reading ----------


def _lines(file, told):
    sep = told.get("sep", ",")
    lines = csv.reader(file, delimiter=" " if sep == SPACES else sep, quotechar=told.get("quotechar", '"'), skipinitialspace=sep == SPACES)
    for _ in range(told.get("skiprows", 0)):
        next(lines)
    return lines


@_long_cells()
def _early_ends(file, told, n, width):
    """{row: how many cells it has} for the few rows that have fewer cells than there are columns. Pandas fills them up and says nothing."""
    cells = [len(row) for row in _lines(file, told) if row][told.get("header", 0) == 0 :]
    short = {i: k for i, k in enumerate(cells) if k < width}
    return short if len(cells) == n and len(short) <= max(3, 0.01 * n) else {}


@_long_cells()
def _uneven(file, told):
    """Some rows have more cells than there are columns. They are left out and counted, not cut to size."""
    lines = _lines(file, told)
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


NOTE = re.compile(
    r"(sources?|notes?|remarks?|kaynak|not|quelle|anmerkung|fuente|nota|fonte|copyright|last updated|generated|data from)\b|[*†‡©¹²³]|\(?\d\)",
    re.I,
)


def _footer(frame):
    """How many lines at the end hold nothing but a note, such as "Source: ...", together with the blank ones above them?"""
    tail = [["" if x is None or x != x else str(x).strip() for x in row] for row in frame.iloc[-30:].itertuples(index=False)]
    k = notes = 0
    for row in reversed(tail):
        if len(row) < 2 or any(row[1:]) or row[0] and not NOTE.match(row[0]) and len(row[0]) < 40:
            break
        k, notes = k + 1, notes + bool(row[0])
    if not notes or len(frame) - k < 5:
        return 0
    first = frame.iloc[: min(len(frame) - k, 1000), 0].astype(str)
    return k if first.str.len().median() < 25 else 0  # where all texts are long, so is the last


def _read_text(file):
    with file.open() as f:
        raw = f.read(LOOK)
    if not raw.strip():
        raise ValueError(f"{file.path.name} is empty, so there is no table in it to examine")
    tries = encodings(raw)
    if b"\0" in raw and not tries[0][0].startswith("utf-16"):
        raise ValueError(f"{file.path.name} is not a table in text form. {READABLE}")
    try:
        return _read_as(file, raw, *tries[0])
    except UnicodeDecodeError:  # the first strange letter comes late in the file
        with file.open() as f:
            tries = encodings(f.read())
    for enc, errors in tries:
        try:
            return _read_as(file, raw, enc, errors)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{file.path.name} is not a table in text form. {READABLE}")


def _read_as(file, raw, enc, errors):
    head = raw.decode(enc, "ignore").removeprefix("\ufeff")
    told = _arff(file, head) or layout(head, file.name)
    told |= {k: v for k, v, usual in (("encoding", enc, "utf-8"), ("encoding_errors", errors, "strict")) if v != usual}
    broken, short = 0, {}
    try:
        with warnings.catch_warnings():  # pandas cuts off cells for which there is no name, and only warns
            warnings.simplefilter("error" if _would_lose(head, told) else "ignore", pd.errors.ParserWarning)
            source = file.open() if file.inside else file.path
            frame = pd.read_csv(source, low_memory=False, dtype=str, keep_default_na=False, index_col=False, **told)
        blank = (frame.iloc[:, -1] == "").sum()
        if blank and (len(frame) <= 300_000 or blank <= 0.05 * len(frame)):  # counting takes a few seconds for a million rows
            with file.open("rt", encoding=enc, errors=errors, newline="") as f:
                short = _early_ends(f, told, *frame.shape)
    except (pd.errors.ParserError, pd.errors.ParserWarning):
        with file.open("rt", encoding=enc, errors=errors, newline="") as f:
            frame, broken = _uneven(f, told)
        if broken > len(frame):
            raise ValueError(
                f"{file.path.name} does not look like a table: {broken} of {len(frame) + broken} rows have more cells than the first one"
            ) from None
        told["on_bad_lines"] = "skip"
    if k := _footer(frame):
        frame, told["nrows"] = frame.iloc[: len(frame) - k], len(frame) - k
    return Sample(
        frame,
        file.path.name,
        raw=True,
        path=file.path,
        reader="read_csv",
        told=told,
        broken=broken,
        inside=file.inside,
        footer=k,
        short={row: cells for row, cells in short.items() if row < len(frame)},
    )


def _arff(file, head):
    """The format of Weka and OpenML: a line for every column, then the rows."""
    if not re.search(r"^\s*@relation\b", head, re.I | re.M):
        return None
    data = re.search(r"^\s*@data\b.*\n", head, re.I | re.M)
    names = [a or b or c for a, b, c in re.findall(r"""^\s*@attribute\s+(?:'([^']*)'|"([^"]*)"|(\S+))""", head, re.I | re.M)]
    if not data or not names or head[data.end() :].lstrip().startswith("{"):
        raise ValueError(f"{file.path.name} is an ARFF file of a kind that cannot be read here. {READABLE}")
    rows = head[data.end() :]
    told = {"skiprows": head[: data.end()].count("\n"), "header": None, "names": names, "skipinitialspace": True, "na_values": "?"}
    told |= {"quotechar": "'"} if re.search(r"(^|,)\s*'", rows, re.M) else {}
    return told | ({"comment": "%"} if re.search(r"^%", rows, re.M) and not re.search(r"[^\n]%", rows) else {})


def _read_json(file):
    """Without pandas, which turns "01234" into 1234 on the way. Many a .json holds one record per line."""
    name, lines = file.path.name, not file.name.endswith(".json")
    with file.open() as f:
        raw = f.read()
    for enc, errors in encodings(raw):
        try:
            text = raw.decode(enc, errors).removeprefix("\ufeff")
            break
        except UnicodeDecodeError:
            continue
    if not text.strip():
        raise ValueError(f"{name} is empty, so there is no table in it to examine")
    if not lines:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            lines = e.msg == "Extra data"
            if not lines:
                raise ValueError(f"{name} is no valid JSON: {e}") from None
    if lines:
        data = []
        for i, line in enumerate(text.split("\n"), 1):  # splitlines() would also cut at strange marks inside of a text
            try:
                data += [json.loads(line)] if line.strip() else []
            except json.JSONDecodeError as e:
                raise ValueError(f"{name} is no valid JSON: line {i}, {e.msg}") from None
    deep = {k: v for k, v in data.items() if isinstance(v, list) and v and isinstance(v[0], dict)} if isinstance(data, dict) else {}
    if deep and not (len(data) > 1 and len({len(v) if isinstance(v, list) else -1 for v in data.values()}) == 1):
        key = max(deep, key=lambda k: len(deep[k]))
        raise ValueError(f"{name} holds its table under {key!r}. In Python: check(pd.json_normalize(json.load(open({name!r}))[{key!r}]))")
    if not isinstance(data, (list, dict)) or isinstance(data, dict) and not all(isinstance(v, (list, dict)) for v in data.values()):
        raise ValueError(f"{name} does not hold a table, such as a list of records")
    try:
        frame, told = pd.DataFrame(data), {"lines": True} if lines else {}
    except (ValueError, TypeError) as e:
        raise ValueError(f"{name} does not hold a table: {e}") from None
    if all(re.match(r"\s*[-+.]?\d", str(c)) for c in frame.columns):  # pandas would make numbers of the names 2019, 2020 and 2021
        told["convert_axes"] = False
    return Sample(frame, name, path=file.path, reader="read_json", told=told, inside=file.inside)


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
        raise ValueError(f"{path.name} cannot be opened as an Excel workbook: {e}. Is it protected by a password?") from None
    with book:
        sheet = _sheet(book)
        told = {} if sheet == book.sheet_names[0] else {"sheet_name": sheet}
        top = pd.read_excel(book, sheet_name=sheet, header=None, dtype=object, keep_default_na=False, nrows=80)
        cells = [["" if x is None or x != x else str(x).strip() for x in row] for row in top.itertuples(index=False)]
        full = [i for i, row in enumerate(cells) if any(row)]
        skip = full[_begin([cells[i] for i in full])] if full else 0
        if skip:
            told["skiprows"] = skip
        frame = pd.read_excel(book, sheet_name=sheet, skiprows=skip, dtype=object, keep_default_na=False)
        if k := _footer(frame):
            frame, told["nrows"] = frame.iloc[: len(frame) - k], len(frame) - k
        return Sample(frame, path.name, raw=True, path=path, reader="read_excel", told=told, sheets=len(book.sheet_names), footer=k)


def stem(name):
    """The name of a file without its ending: sales.2024 for sales.2024.csv.gz."""
    name = re.sub(r"\.(gz|bz2|xz|zip)$", "", name, flags=re.I)
    return re.sub(r"\.(csv|tsv|tab|txt|data|dat|arff|json|jsonl|ndjson|xlsx|xlsm|xls|parquet|pq)$", "", name, flags=re.I) or "table"


class _File:
    """A file on the disk, packed or not."""

    def __init__(self, path):
        self.path, self.name, self.inside = path, path.name.lower(), None  # inside: the one table in a zip file with other things in it
        end = self.name.rpartition(".")[2]
        if end == "zip":
            with zipfile.ZipFile(path) as z:
                everything = z.namelist()
            files = [x for x in everything if not re.search(r"(^|/)(__MACOSX/|\.[^/]*$|$)", x)]  # what a Mac adds, and folders
            if not files:
                raise ValueError(f"{path.name} is empty, so there is no table in it to examine")
            if len(files) > 1:
                names = ", ".join(files[:5]) + (" …" if len(files) > 5 else "")
                raise ValueError(f"{path.name} holds {len(files)} files: {names}. Unpack it and choose one of them")
            self.zipped, self.inside = files[0], files[0] if len(everything) > 1 else None
            self.open, self.name = self._unzip, files[0].lower()
        elif end in PACKED:
            self.open, self.name = lambda mode="rb", **how: import_module(PACKED[end]).open(path, mode, **how), self.name[: -len(end) - 1]

    def open(self, mode="rb", **how):
        return open(self.path, mode, **how)

    def _unzip(self, mode="rb", **how):
        file = zipfile.ZipFile(self.path).open(self.zipped)
        return file if mode == "rb" else io.TextIOWrapper(file, **how)


PACKED = {"gz": "gzip", "bz2": "bz2", "xz": "lzma"}
READABLE = f"What can be read: {TABLES}, and in Python every DataFrame"
# Files that are no tables, whatever their names say
OTHERS = {
    r"\s*(<!doctype html|<html)": ("a web page", "Where you got it, look for a button that downloads the file itself"),
    r"\s*<\?xml": ("an XML file", READABLE),
    r"%PDF": ("a PDF", READABLE),
    r"\{\\rtf": ("a text document", READABLE),
    r"SQLite format 3": ("a database", READABLE),
    r"\x89HDF": ("an HDF5 file", READABLE),
    r"ARROW1": ("an Arrow file", READABLE),
    r"\x93NUMPY": ("a NumPy array", READABLE),
    r"\x80[\2-\5]": ("a pickle", READABLE),
    r"version https://git-lfs": ("only a note of git", "`git lfs pull` brings the file itself"),
}


def read(path) -> Sample:
    """Reads a file, or the address of one on the web."""
    if re.match(r"https?://", str(path), re.I):
        return _from_the_web(str(path))
    path = Path(path).expanduser()  # ~/data.csv, where no shell has taken care of it
    try:
        return _read(path)
    except (EOFError, zlib.error, zipfile.BadZipFile) as e:
        raise ValueError(f"{path.name} is damaged: {e}") from None
    except Exception as e:
        if type(e).__name__ in ("BadGzipFile", "LZMAError") or type(e) is OSError and e.errno is None:
            raise ValueError(f"{path.name} is damaged: {e}") from None
        if isinstance(e, RuntimeError):  # a password, or a way of packing that Python does not know
            raise ValueError(f"{path.name} cannot be unpacked: {e}") from None
        raise


def _from_the_web(url):
    url = re.sub(r"^(https?://github\.com/[^/]+/[^/]+)/blob/", r"\1/raw/", url)  # the page that shows a file, and the file itself
    name = re.sub(r'[\\/:*?"<>|\0-\x1f]', "_", unquote(urlsplit(url).path).rstrip("/").rpartition("/")[2]).strip(". ") or "table"
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        file = Path(folder, name)
        try:
            with urlopen(Request(url, headers={"User-Agent": "bloodwork"}), timeout=60) as far, open(file, "wb") as near:  # noqa: S310
                shutil.copyfileobj(far, near)
        except (OSError, ValueError) as e:
            raise ValueError(f"{url} could not be fetched: {e}") from None
        sample = read(file)
    sample.path = name if sample.inside else url  # pandas does not reach into a zip file on the web
    return sample


def _read(path):
    if path.is_dir():  # Windows would say "permission denied"
        raise IsADirectoryError(errno.EISDIR, "this is a folder", str(path))
    file = _File(path)
    with file.open() as f:
        start = f.read(200)
    if start.startswith(b"PAR1") and file.path.name.lower() == file.name:
        return Sample(pd.read_parquet(path), path.name, path=path, reader="read_parquet")
    if start.startswith((b"PK\3\4", b"\xd0\xcf\x11\xe0")) and file.path.name.lower() == file.name:
        return _read_excel(path)
    for mark, (what, hint) in OTHERS.items():
        if re.match(mark, start.removeprefix(b"\xef\xbb\xbf").decode("latin-1"), re.I):
            raise ValueError(f"{path.name} is {what}, not a table. {hint}")
    if file.name.endswith((".json", ".jsonl", ".ndjson")):
        return _read_json(file)
    return _read_text(file)
