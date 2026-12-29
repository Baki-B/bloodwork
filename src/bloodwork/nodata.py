"""Rows that are no data: completely blank ones, the names of the columns once more, and rows that sum up the others."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .names import is_naming, is_time

CERTAIN = (
    "grand total",
    "sub total",
    "sub-total",
    "subtotal",
    "total general",
    "total général",
    "gesamtsumme",
    "genel toplam",
    "ara toplam",
)
SUM = ("total", "totals", "sum", "all", "overall", "both", "both sexes", "all ages", "toplam", "gesamt", "summe", "insgesamt", "suma")
SUM += ("totale", "totaal", "ensemble", "tous", "alle", "todos", "tutti", "tümü", "hepsi")
MEAN = ("average", "avg", "mean", "median", "ortalama", "medyan", "durchschnitt", "mittelwert", "promedio", "moyenne")
LABELS = {
    write(word) + end: kind
    for kind, texts in (("sum", CERTAIN + SUM), ("mean", MEAN))
    for word in texts
    for write in (str, str.upper, str.title, str.capitalize, lambda t: t.replace("i", "İ").upper())
    for end in ("", ":")
}


def blank_rows(s):
    return np.logical_and.reduce([c.codes < 0 for c in s.columns]) if len(s.columns) > 1 else np.zeros(s.n, bool)


def own_name(c):
    """The rows in which a column holds its own name."""
    return np.append(pd.Index(c.texts).isin([c.name, c.name.strip()]), False)[c.codes]


def names_again(s):
    """Rows that hold the names of the columns. That happens when files are put together."""
    hits = np.zeros(s.n, int)
    for c in s.columns:
        if c.texts is not None:
            hits += own_name(c)
    return hits >= max(2, 0.5 * len(s.columns))


def totals(s):
    """Rows such as the last line of a spreadsheet, and "Total" next to "Female" and "Male". The name alone proves nothing: Total is
    also an oil company. So at least half of the numbers have to be the sum, or the average, of the other rows of the same kind.

    Returns the columns with such a word, [name, word, how many, "sum" or "mean", rows], and a mark for each row of the table."""
    found, all_ = [], np.zeros(s.n, bool)
    numbers = [c for c in s.columns if c.is_number and not c.is_label and not is_naming(c.name) and not is_time(c.name)][:40]
    if s.n < 4 or not numbers:
        return found, all_
    keys = [k for k in s.columns if not k.is_label and k not in numbers]
    for c in s.columns:
        if c.texts is None or c.is_number or c.dates:
            continue
        hit = np.flatnonzero(pd.Index(c.texts).isin(list(LABELS)))
        others, sums = ~np.isin(c.codes, hit), []
        for i in hit if len(hit) < c.distinct else ():
            text, at = str(c.texts[i]), np.flatnonzero(c.codes == i)
            certain = text.rstrip(":").lower() in CERTAIN and len(at) <= max(1, 0.2 * s.n)
            if certain or _sums_up(s, c, at, others, numbers, keys, LABELS[text]):
                sums.append((text, at, LABELS[text]))
        if not sums and 3 <= c.distinct <= 60 and 30 <= s.n <= 300_000:
            sums = [(str(c.texts[i]), np.flatnonzero(c.codes == i), "sum") for i in _unnamed(s, c, numbers[:12], keys)]
        for text, at, kind in sums:
            found.append([c.name, text, len(at), kind, [int(r) for r in at[:10]]])
            all_[at] = True
    return found, all_


def _unnamed(s, c, numbers, keys):
    """All races, the World, 16 years and over: a value whose rows are the sum of the other values in group after group."""
    keys = [k for k in keys if k is not c]
    keys = [k for k in keys if len(np.unique(c.codes.astype(np.int64) * (k.distinct + 1) + k.codes)) > 1.1 * c.distinct]  # no twins of it
    if not keys:
        return []
    group = s.row_keys(keys)
    rows = np.flatnonzero(group % np.uint64(-(-s.n // 50_000)) == 0)  # whole groups, but not all of them when there are many
    group, codes = pd.factorize(group[rows])[0], c.codes[rows]
    counts = np.bincount(codes[codes >= 0], minlength=c.distinct)
    asked, right = np.zeros(c.distinct), np.zeros(c.distinct)
    for x in numbers:
        v = x.numbers()[rows]
        there = np.isfinite(v) & (codes >= 0)
        full = np.where(there, v, 0)
        rest, parts = np.bincount(group, full)[group] - full, np.bincount(group, full != 0)[group] - (full != 0)
        can = there & (v != 0) & (parts >= 2)
        fits = can & (np.abs(rest - full) <= 0.01 * np.abs(full))
        can, fits = (np.bincount(codes[w], minlength=c.distinct) for w in (can, fits))
        enough = can >= np.maximum(5, 0.5 * counts)
        asked += enough
        right += enough & (fits >= 0.8 * can)
    return np.flatnonzero((right >= 1) & (right >= 0.5 * asked))


def _sums_up(s, c, at, others, numbers, keys, kind):
    """Are the numbers in these rows the sum of the others that have the same year, the same country and so on?"""
    keys = [k for k in keys if k is not c]
    look = at[:: max(1, len(at) // max(5, min(50, 20_000_000 // (s.n * (len(keys) + 1)))))]
    values, right = [x.numbers() for x in numbers], 0
    for r in look:
        same = others
        for k in keys:
            if k.codes[r] >= 0:
                now = same & (k.codes == k.codes[r])
                same = now if now.sum() >= 2 else same  # a key that only the total has, such as a code of its own, says nothing
        fits = [_fits(x[r], x[same], kind) for x in values]
        fits = [f for f in fits if f is not None]
        right += len(fits) > 0 and np.mean(fits) >= 0.5
    return right >= 0.8 * len(look)


def _fits(total, parts, kind):
    """None when it would say nothing: the sum of a single number, or the average of numbers that are all alike."""
    parts = parts[np.isfinite(parts)]
    if not np.isfinite(total) or total == 0 or (parts != 0).sum() < 2:
        return None
    if kind == "sum":
        return abs(parts.sum() - total) <= 0.01 * abs(total)
    wide = parts.std()
    return min(abs(parts.mean() - total), abs(np.median(parts) - total)) <= 0.05 * wide if wide > 0.02 * abs(total) else None
