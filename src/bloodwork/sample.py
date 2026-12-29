"""The sample: a table in which every column has been turned into something the tests can work on."""

from __future__ import annotations

import re
from functools import cached_property

import numpy as np
import pandas as pd

from .dates import Dates, looks_like_dates
from .meaning import KINDS
from .names import is_naming, is_time, words
from .shifted import shifted_rows, straighten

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
    "–",
    "—",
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
CODES |= {float(10**k - 1) for k in (8, 9, 10)}
CODES |= {-x for x in CODES} | {-float(x) for x in range(1, 10)} | {-999.25}
POINT = {-0.99, -9.99, -99.9, -99.99, -999.9, -999.99, -9999.9, -9999.99}  # the same where the column has a decimal point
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
GROUPED = re.compile(r"-?\d{1,3}(['\s\u00a0\u202f]\d{3})+([.,]\d+)?")
# 1,200 and 12,345,678, but not 0,123. In India 12,34,567
THOUSANDS = {
    ",": re.compile(r"-?(?:[1-9]\d{0,2}(?:,\d{2,3})*,\d{3}|0(?:,000)+)"),
    ".": re.compile(r"-?(?:[1-9]\d{0,2}(?:\.\d{3})+|0(?:\.000)+)"),
}
BARE = re.compile(r"-?(?:\d+\.?\d*|\.\d+)")
NAMES_TOO = ["Na", "Nan", "None", "Null", "Nil"]  # a host from Seoul, a province of Thailand
BOAT = re.compile(r"(?!.{9})(?:\d{1,3}|[A-Za-z])(?:[ /-]?(?:\d{1,3}|[A-Za-z])(?![A-Za-z]))*")
MEASURED = {w for announced, *_ in KINDS.values() for w in announced.split()}
CODED = re.compile(r"(?=.*\d)[^\W_]{0,6}[-_./ ]?[\w.\-/]{1,12}")  # A12, 16b, v1, 2.x, 1.2.3
CAPITALS = re.compile(r"[A-Z0-9]{2,5}")
EXACT = 2.0**53  # above this, two different whole numbers can be the same float


def is_bare(texts):
    """Numbers without any sign, as pandas and the repair both read them. 1e-05 is none of these."""
    return np.array([bool(BARE.fullmatch(t.strip())) for t in texts], dtype=bool)


def _sign(parts):
    """What stands before and behind a number: "$" and "kg"."""
    return parts[1] or "", ONE.sub("", (parts[3] or "").strip().casefold())


def _spaced(parts):
    """5'4 is a height and 3, 26 are two pages. In 1'200'000 and 1 200 000 the gaps stand where they should."""
    return any(re.search(r"['\s\u00a0\u202f]", p[2]) and not GROUPED.fullmatch(p[2]) for p in parts.values())


def _known(after):
    return not after or after in UNITS | SIZES | {"+"} or re.fullmatch(r"[^\W\d_]{3,}\.?( [^\W\d_]+\.?)*", after)


def _digits(parts):
    return re.sub(r"['\s\u00a0\u202f]", "", parts[2])


def _value(parts, digits, decimal):
    v = float(digits.replace("." if decimal == "," else ",", "").replace(decimal, "."))
    return -v if parts[0].startswith(("(", "-")) else v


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
        self.nested = False  # are there lists or dicts inside the cells?
        self.na = 0  # how many cells hold the letters NA. Among country codes that is Namibia
        try:
            codes, uniques = pd.factorize(series)
        except (TypeError, NotImplementedError):
            self.nested = True
            codes, uniques = pd.factorize(series.astype(object).map(str, na_action="ignore"))
        self.typed = numeric
        self.strings = False  # nothing but texts? A sheet may hold 5 and "$5" in one column
        if numeric:
            values = np.asarray(uniques, dtype=float)
            texts = None
            blank = np.zeros(len(values), bool)
            if len(values) and np.nanmax(np.abs(np.where(np.isfinite(values), values, 0))) >= EXACT:
                texts = np.array([str(u) for u in uniques], dtype=object)
        else:
            texts = np.array(uniques, dtype=object)
            self.strings = pd.api.types.infer_dtype(texts, skipna=False) == "string"
            if not self.strings:
                texts = np.array([u if isinstance(u, str) else str(u) for u in uniques], dtype=object)
            values = pd.to_numeric(pd.Series(texts, dtype=object), errors="coerce").to_numpy(float)
            blank = np.zeros(len(texts), bool)
            if raw:
                for i in np.flatnonzero(~np.isfinite(values)):  # a number is never a blank, so only the rest is looked at
                    blank[i] = texts[i] in BLANK
                    if texts[i] == "NA":
                        self.na = int(np.count_nonzero(codes == i))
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
            self.disguised[i] = not t or t in BLANK or t.casefold() in DISGUISED or t.casefold().strip("()[]") in DISGUISED
        some = self.texts[:: max(1, self.distinct // 200)][:200]
        titles = self.distinct > 0.3 * self.filled and sum(bool(re.search(r"[^\W\d_]{3}", t)) for t in some) >= 0.7 * len(some)
        if titles:  # among thousands of songs one may well be called "Empty" or "?", and Nan is a province
            for i in np.flatnonzero(self.disguised & (self.counts <= max(1, 0.0005 * self.filled))):
                t = self.texts[i].strip()
                self.disguised[i] = t.casefold() not in ("missing", "blank", "empty", "unk", "?") and t not in NAMES_TOO
        elif self.distinct >= 100 and sum(bool(re.search(r"[^\W\d_]{4}", t)) for t in some) >= 0.7 * len(some):
            self.disguised &= ~((self.counts <= max(1, 0.0005 * self.filled)) & np.isin(self.texts.astype(str), NAMES_TOO))
        if self.distinct >= 100 and sum(bool(CAPITALS.fullmatch(t)) for t in some) >= 0.75 * len(some):
            for i in np.flatnonzero(self.disguised & (self.counts <= 3)):  # NAN is the airport of Nadi, and UNK that of Unalakleet
                self.disguised[i] = not CAPITALS.fullmatch(self.texts[i])
        real = self.filled - self.counts[self.disguised].sum()
        plain = np.isfinite(self.values)
        self.is_number = bool(real > 0 and self.counts[plain].sum() >= 0.8 * real)
        odd = np.flatnonzero(~plain & ~self.disguised & ~np.isinf(self.values))
        naming = is_naming(self.name) or re.search(r"version|release|sku", self.name, re.I) and not is_time(self.name)
        if self.is_number and len(odd) and naming:
            # A12 among the numbers of a column "code" is a code like the others, and no number at all
            self.is_number = sum(bool(CODED.fullmatch(self.texts[i])) for i in odd) < 0.5 * len(odd)
        elif (
            self.is_number
            and len(odd) >= 3
            and plain.sum() <= 60
            and not (self.values[plain] % 1).any()
            and not MEASURED & set(words(self.name))
        ):
            # the lifeboats 1 to 16 and A to D: no numbers either. But in an age, M is a slip
            self.is_number = sum(bool(BOAT.fullmatch(self.texts[i])) for i in odd) < 0.8 * len(odd)
        if self.is_number:
            self._read_signs(odd)
            odd = odd[~np.isfinite(self.values[odd])]
            self.strangers = [str(self.texts[i]) for i in odd[np.argsort(-self.counts[odd], kind="stable")]]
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

    def _read_signs(self, odd):
        """$4.99 among many 0, 1,250 where most are below 1,000, 72 kg where the others have no unit: these are numbers as well. A sign
        that could change the number, such as 5% among 0.05 or 3.0M, is left alone, and so are 72 kg and 150 lb side by side."""
        parts = {i: m.groups() for i in odd if (m := WRITTEN.match(self.texts[i]))}
        plain = np.isfinite(self.values)
        if not parts or _spaced(parts) or not is_bare(self.texts[plain]).all():
            return
        signs = [{x for p in parts.values() if (x := _sign(p)[k])} for k in (0, 1)]
        if max(map(len, signs)) > 1:
            return
        before, after = ("".join(x) for x in signs)
        if not self.values[plain].any():  # 0 is 0 in every unit
            clear = _known(after)
        elif MEASURED & set(words(self.name)):
            clear = after in UNITS - {"s"} and not is_time(self.name)  # but "4 years" is no year, and 30s no age
        else:  # a single "2019 dollars" may come from a heading, and 12d may be a flat
            clear = after in UNITS and len(parts) >= 3 and not (len(after) == 1 and after.isalpha())
        if after and (not clear or after == "%" and 0 < np.abs(self.values[plain]).max() <= 1):
            return
        digits = {i: _digits(p) for i, p in parts.items()}
        decimal = "."
        if not all(THOUSANDS[","].fullmatch(d.partition(".")[0]) for d in digits.values() if "," in d):
            # 3,5 among 3.5 is a slip, and 35 would be another one. And 1,2 among 1, 2 and 3 may be two answers
            if any("." in t for t in [*self.texts[plain], *digits.values()]) or not all(
                re.fullmatch(r"-?\d+(,\d\d)?", d) for d in digits.values()
            ):
                return
            decimal = ","
        values = self.values.copy()
        for i, d in digits.items():
            try:
                values[i] = _value(parts[i], d, decimal)
            except ValueError:  # 3.0.1 is a version
                return
        self.values, self.written = values, (before, after, decimal)

    def _read_written_numbers(self):
        """$1,200 and 45% and 3,14 are numbers to a person. They count as such when the whole column is written the same way."""
        real = np.flatnonzero(~self.disguised)
        look = real[np.argsort(-self.counts[real], kind="stable")[:100]]
        if len(real) < 3 or sum(self.counts[i] for i in look if WRITTEN.match(self.texts[i])) < 0.9 * self.counts[look].sum():
            return
        parts = {i: m.groups() for i in real if (m := WRITTEN.match(self.texts[i]))}
        if self.counts[list(parts)].sum() < 0.9 * self.counts[real].sum():
            return
        signs, zeros = {}, 0
        for i, p in parts.items():
            if self.values[i] == 0:  # 0 next to $4.99 needs no sign
                zeros += int(self.counts[i])
            else:
                signs[_sign(p)] = signs.get(_sign(p), 0) + int(self.counts[i])
        if not signs:
            return
        (before, after), k = max(signs.items(), key=lambda x: x[1])
        k += zeros
        if _spaced(parts):
            return
        # 12 lbs among kilograms, or € among $: another unit, not another way of writing. A missing unit says nothing
        other = {u for u in signs if u[1] in UNITS and after in UNITS and u[1] != after or u[0] and before and u[0] != before}
        if k < 0.9 * self.counts[real].sum() or sum(signs[u] for u in other) >= max(3, 0.01 * self.filled):
            self._find_units(parts)
            if self.units or k < 0.9 * self.counts[real].sum():
                return
        if not _known(after):
            return
        digits = {i: _digits(p) for i, p in parts.items()}
        comma = [d for d in digits.values() if "," in d]
        dot = [d for d in digits.values() if "." in d]
        both = [d for d in comma if "." in d]
        groups = lambda ds, sep: all(THOUSANDS[sep].fullmatch(d) for d in ds)
        if both:
            decimal = "," if both[0].rfind(",") > both[0].rfind(".") else "."
        elif comma:
            decimal = "." if groups(comma, ",") else ","
        else:
            decimal = "," if dot and any(d.count(".") > 1 for d in dot) and groups(dot, ".") else "."
        values = self.values.copy()
        for i, d in digits.items():
            if _sign(parts[i]) in other:
                values[i] = np.nan  # nobody may take 12 lbs for 12 kg
                continue
            try:
                values[i] = _value(parts[i], d, decimal)
            except ValueError:
                return  # 3.0.1 is a version, not a number
        if not (before or after or comma or decimal == "," or any(re.search(r"[\s'\u00a0]", p[2].strip()) for p in parts.values())):
            return
        self.values, self.is_number, self.written = values, True, (before, after, decimal)
        odd = [i for i in real if not np.isfinite(values[i])]
        self.strangers = [str(self.texts[i]) for i in sorted(odd, key=lambda i: -self.counts[i])]

    def _find_units(self, parts):
        """0.05 next to 5%, kg next to lb. Nobody can average that, and no code can guess what was meant."""
        many, of, zeros = {}, {}, 0
        for i, (_, before, _, after, _) in parts.items():
            if self.values[i] == 0:
                zeros += int(self.counts[i])
                continue
            unit = (before or "", ONE.sub("", (after or "").strip().rstrip(".").casefold()))
            many[unit] = many.get(unit, 0) + int(self.counts[i])
            if self.counts[i] > self.counts[of.get(unit, i)] or unit not in of:
                of[unit] = i
        often = sorted((u for u in many if many[u] >= max(3, 0.01 * self.filled)), key=lambda u: -many[u])
        money = any(before or after in MONEY for before, after in often)
        known = all(not after or after in UNITS or money and after in SIZES for _, after in often)
        clear = any(before or after and not (len(after) == 1 and after.isalpha()) for before, after in often)  # 38 S and 40 M are clothes
        if known and clear and 2 <= len(often) <= 4 and sum(many[u] for u in often) >= 0.9 * (self.filled - zeros) and len(many) <= 8:
            self.units = [[str(self.texts[of[u]]), many[u]] for u in often]

    def _find_codes(self):
        """-999 is a blank when it repeats and stands far away from everything else in the column. So do 98 and 99 side by side."""
        v = self.values
        fine = np.isfinite(v) & ~self.disguised
        point = np.isin(v, list(POINT))
        whole = fine & ((v == np.round(v)) | point) & (self.counts >= 2)
        below = fine & (v < 0)
        w = set(words(self.name))
        if w & {"day", "days"} and not w & {"number", "count", "num"} or self.name.endswith("DY"):
            whole &= v != -1  # day -1 is the one before the treatment began. But there is no number of days below zero
        known = whole & (np.isin(v, list(CODES)) | point)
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
                    wide = (low - v >= 9) | (group.sum() == 1) & ((spread >= 20) | ((v < -1) | point) & (self.counts >= 5))
                    far |= (
                        (jump > np.maximum(np.where(point, 0.9, 1), 1.5 * np.diff(near).max())) & wide
                        | (spread >= 20) & (self.counts >= 5 * usual)
                        | (v <= -66)
                    )
                self.disguised |= group & far
        # 1 to 5, and 9 for "no answer", often with 7 or 8 for "refused" beside it
        ok = np.isfinite(v) & ~self.disguised
        choice, nine = ok & (v <= 6), ok & np.isin(v, (7, 8, 9))
        if 2 <= choice.sum() <= 6 and (choice | nine)[ok].all() and not is_naming(self.name):
            some, k = np.sort(v[choice]), self.counts
            row = (some == np.arange(1, len(some) + 1)).all()
            if (
                row
                and k[ok & (v == 9)].sum() >= 2
                and v[nine].min() - some[-1] >= 3
                and k[nine].sum() <= 0.3 * k[ok].sum()
                and k[ok].sum() >= 50
            ):
                self.disguised |= nine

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
        return bool((steps == 1).all() or (is_naming(self.name) and (steps > 0).all()))

    @cached_property
    def is_label(self):
        """A name for the row, such as a running number or a customer code. It tells rows apart and nothing else."""
        if self.distinct != self.n or self.n < 10:
            return False
        if self.is_row_number:
            return True
        if self.is_number:
            return bool(self.is_whole and is_naming(self.name))
        some = self.texts[:200]
        coded = all(re.search(r"\d", t) and not re.search(r"\s", t.strip()) for t in some) and not self.dates
        return bool(coded and (is_naming(self.name) or max(map(len, some)) - min(map(len, some)) <= 2))

    @cached_property
    def is_prose(self):
        """Sentences, one for every row. They hold more than a name, and nothing here can read them."""
        if self.is_number or self.texts is None or self.dates or self.distinct < max(10, 0.5 * self.filled):
            return False
        some = self.texts[:: max(1, self.distinct // 200)][:200]
        return float(np.mean([str(t).count(" ") for t in some])) >= 5

    def keys(self):
        """A 64-bit fingerprint per row. The same value gives the same fingerprint in another file too."""
        h = np.zeros(self.distinct, np.uint64)
        plain = np.isfinite(self.values) & (np.abs(self.values) < EXACT) & self.is_number
        h[plain] = pd.util.hash_array(self.values[plain] + 0.0)
        if not plain.all():
            texts = [self.text(i).strip() for i in np.flatnonzero(~plain)]
            h[~plain] = pd.util.hash_array(np.array(texts, dtype=object), categorize=False)
        return np.append(h, np.uint64(0x9E3779B97F4A7C15))[self.codes]


def _columns(frame, raw):
    columns, seen = [], {}
    for i, c in enumerate(frame.columns):
        c = str(c)
        seen[c] = seen.get(c, 0) + 1
        columns.append(Column(c if seen[c] == 1 else f"{c} ({seen[c]})", frame.iloc[:, i], raw))
    return columns


class Sample:
    def __init__(
        self,
        frame: pd.DataFrame,
        name="data",
        raw=False,
        path=None,
        reader=None,
        told=None,
        broken=0,
        sheets=1,
        inside=None,
        footer=0,
        short=None,
    ):
        """reader, told: the function of pandas that reads this file properly, and what it has to be told. inside: which file of a zip.
        short: {row: how many cells it has} for rows that end before the others."""
        if not len(frame.columns):
            raise ValueError(f"{name} has no columns, so there is nothing to examine")
        if not len(frame):
            raise ValueError(f"{name} has no rows, so there is nothing to examine")
        self.name = name
        self.path = str(path) if path is not None else None
        self.reader, self.told, self.inside = reader, told or {}, inside
        self.broken, self.footer = broken, footer  # rows with too many cells and notes at the end, left out
        self.sheets = sheets  # an Excel file can hold several, the first one is looked at
        self.n = len(frame)
        self.columns = _columns(frame, raw)
        self.short = short or {}
        self.shifted = shifted_rows(self)  # everything else is measured on the table as it was meant
        if self.shifted:
            self.columns = _columns(straighten(frame, self.columns, self.shifted), raw)
        self.by_name = {c.name: c for c in self.columns}
        given = list(frame.columns)
        self.names = None if given == list(self.by_name) else "text" if [str(c) for c in given] == list(self.by_name) else "new"
        usual = isinstance(frame.index, pd.RangeIndex) and frame.index.start == 0 and frame.index.step == 1
        self.index = None if usual else frame.index  # how the rows are called when they are not simply counted
        self.notes = {}  # what a person or an assistant said about the columns

    def rows(self, at):
        """How pandas finds these rows: by their names, or by their places when two rows have the same name."""
        if self.index is None:
            return f"loc[{list(at)!r}"
        names = [x.item() if isinstance(x, np.generic) else x for x in self.index[list(at)]]
        if self.index.is_unique and all(isinstance(x, (int, str)) for x in names):
            return f"loc[{names!r}"
        return f"iloc[{list(at)!r}"

    @cached_property
    def rules(self):
        from .rules import find

        return find(self)

    @property
    def headless(self):
        """Does the first line hold data?"""
        return self.told.get("header", 0) is None

    @property
    def unnamed(self):
        return self.headless and self.told["names"][0] == "column_1"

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
