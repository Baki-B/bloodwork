"""Tests on the table and its columns. Each returns (value, details). Nothing here says whether a value is good."""

from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pandas as pd

from .dates import MONTHS
from .letters import unbreak
from .meaning import impossible_values, kind_of
from .names import is_naming, is_time, words
from .nodata import blank_rows, names_again, own_name, totals
from .personal import EMAIL
from .personal import kind_of as personal_kind
from .rules import broken_rules
from .sample import EXACT, Column, Sample, is_bare

# between two words only: "B-" is not "B". And between two digits a point or a hyphen says something: 1.5 is not 1-5
SEPARATORS = re.compile(r"(?<=[^\W\d])[\s_\-.]+(?=\w)|(?<=\d)[\s_\-.]+(?=[^\W\d])|(?<=\d)\s+(?=\d)")
RANGE = re.compile(r"(?<=\d)\s*[-–]\s*(?=\d)")  # 1800 - 2000 is 1800-2000
MOST = 20_000  # rows that are enough to compare columns with each other


def share(part, whole):
    return float(part) / whole if whole else 0.0


def empty_cells(s: Sample):
    return share(sum(c.missing for c in s.columns), s.n * len(s.columns)), {"rows": int(blank_rows(s).sum())}


def emptiest_column(s):
    gone = int(blank_rows(s).sum())  # they say nothing about a single column
    found = sorted((c for c in s.columns if c.missing > gone), key=lambda c: -c.missing)
    part = lambda c: share(c.missing - gone, s.n - gone)
    return max(map(part, found), default=0.0), {"columns": [[c.name, part(c)] for c in found]}


def disguised_blanks(s):
    found = []
    for c in s.columns:
        k = int(c.counts[c.disguised].sum())
        if k and k < c.filled:
            marks = sorted(np.flatnonzero(c.disguised), key=lambda i: -c.counts[i])
            polluted = sum(c.counts[i] for i in marks if np.isfinite(c.values[i])) >= 0.05 * c.filled  # -999 in every average
            most = np.max(c.values[~c.disguised & np.isfinite(c.values)], initial=0)
            # 99999 next to 41310 may be the largest number that fits: "as much or more". 999 next to 87 is none, nor are 98 and 99
            codes = [i for i in marks if np.isfinite(c.values[i])]
            alone = len(codes) == 1 and not is_time(c.name)  # but there is no day 99
            limit = [str(c.text(i)) for i in codes if alone and 9 < c.values[i] == 10 ** len(f"{most:.0f}") - 1]
            found.append([c.name, str(c.text(marks[0])), k, [str(c.text(i)) for i in marks], bool(polluted), limit])
    found.sort(key=lambda f: -f[2])
    return share(sum(f[2] for f in found), s.n * len(s.columns)), {"columns": found}


def zero_blanks(s):
    """A blood pressure of 0. Every other value starts far above zero, so the zeros were probably never measured."""
    found = []
    for c in s.columns:
        if not c.is_number or c.is_label or "lowest" in s.notes.get(c.name, {}):  # notes say whether a zero is possible
            continue
        v, k = c.values, c.counts
        ok = np.isfinite(v) & ~c.disguised
        zero, plus = ok & (v == 0), ok & (v > 0)
        if not zero.any() or plus.sum() < 15 or (ok & (v < 0)).any():
            continue
        zeros = int(k[zero].sum())
        order = np.argsort(v[plus])
        up, many = v[plus][order], k[plus][order]
        median = up[np.searchsorted(np.cumsum(many), many.sum() / 2)]
        lower = up[up <= median]
        step = np.diff(lower).max() if len(lower) > 1 else median
        usual = np.median(np.diff(up[:11]))  # years of school go 0, 2, 3, 4, 5: no gap worth a question
        kind = (kind_of(c) or [None])[0]
        year = kind == "year" and up[0] >= 1000 and up[-1] <= 2100  # renovated in the year 0: never
        far = up[0] > max((0.05 if kind == "money" else 0.1) * median, step) and up[0] >= 4 * usual
        lone = (
            up[0] > max(0.02 * median, step) and up[0] >= 30 * usual > 0 and zeros < 0.3 * c.filled
        )  # behind it one value after the other
        if zeros >= 2 and (year or far and zeros < 0.6 * c.filled or lone):
            found.append([c.name, zeros, float(up[0])])
    found.sort(key=lambda f: -f[1])
    return share(sum(f[1] for f in found), s.n * len(s.columns)), {"columns": found}


# ---------- equal rows ----------


def _pairs(keys):
    k = np.unique(keys, return_counts=True)[1].astype(float)
    return (k * (k - 1) / 2).sum()


def by_coincidence(parts, chance, equal):
    """How many pairs of equal rows are to be expected without any copying? Returns (pairs there are, pairs expected).

    The clue are near misses: pairs that are equal in every column but one. Where rows look alike by nature there are
    plenty of them, in several columns, and how often the last column happens to agree too can be read off. Copies leave
    none. When only one column has near misses, the same thing was measured again, and that is no coincidence either.
    equal(keys) counts equal pairs, chance[i] is how often two rows agree in column i."""
    total = np.zeros_like(parts[0])
    with np.errstate(over="ignore"):
        for p in parts:
            total += p
        exact = equal(total)
        if not exact:
            return 0.0, 0.0
        near = np.array([equal(total - p) - exact for p in parts])
        odds = np.array([m * q / (1 - q) for m, q in zip(near, np.clip(chance, 0, 0.999))])
        for i in np.argsort(-odds)[:4]:
            one = both = 0.0
            for j in np.argsort(-near)[:25]:
                if j != i and near[j]:
                    one += near[j]  # column i agrees
                    both += max(0.0, equal(total - parts[i] - parts[j]) - exact - near[i] - near[j])  # it does not
            odds[i] = max(odds[i], near[i] * one / (both + 1))
    first, second = np.sort(odds)[::-1][:2]
    return float(exact), float(np.sqrt(first * second))


def unlikely(exact, expected):
    """More than twice as many as coincidence explains, and not by a lucky draw. Or far fewer: then rows of this table avoid being
    equal, as they do when day and place never come twice, and the few that are equal were copied."""
    if exact < expected / 8:
        return True
    if exact <= 2 * expected:
        return False
    if exact > 100:
        return True
    term = below = np.exp(-expected)
    for i in range(1, int(exact)):
        term *= expected / i
        below += term
    return bool(1 - below < 0.05)


def agree(c: Column):
    """How often do two rows have the same value in this column?"""
    k = np.append(c.counts, c.missing).astype(float)
    return (k * (k - 1)).sum() / max(c.n * (c.n - 1), 1)


def duplicate_rows(s):
    cols = [c for c in s.columns if not c.is_label]
    if len(cols) < 2 or s.n < 2:
        return None
    parts = s.parts(cols)
    keys = np.zeros(s.n, np.uint64)
    with np.errstate(over="ignore"):
        for p in parts:
            keys += p
    odd = blank_rows(s) | names_again(s)  # no copies of a row, see empty_cells and mixed_columns
    again = pd.Series(keys).duplicated().to_numpy() & ~odd
    k = int(again.sum())
    details = {"rows": k, "ignored": [c.name for c in s.columns if c.is_label], "copies": False, "at": []}
    if k:
        rows = np.flatnonzero(~odd)
        if s.n > 200_000:  # a sample of the values keeps all equal rows together
            kept = np.unique(keys)
            rows = np.flatnonzero(np.isin(keys, kept[:: max(1, len(kept) // 200_000)]) & ~odd)
        exact, expected = by_coincidence([p[rows] for p in parts], [agree(c) for c in cols], _pairs) if k < 0.9 * s.n else (1, 1)
        first = np.flatnonzero(again)[:3]
        details |= {
            "copies": unlikely(exact, expected),
            "explained": min(1.0, expected / exact) if exact else 0.0,
            "at": sorted({int(i) for j in first for i in np.flatnonzero(keys == keys[j])[:2]}),
        }
    return share(k, s.n), details


# ---------- the columns ----------


def constant_columns(s):
    found = [c.name for c in s.columns if c.distinct <= 1] if s.n >= 10 else []
    return len(found), {"columns": found}


def _same_kind(a, b):
    """The groups are the same, but is the meaning? A ward and its code: yes. The latitude and the longitude of ten towns: no."""
    if not a.is_number and not b.is_number:
        return bool(a.dates) == bool(b.dates)  # a drink and the day on which its recipe was changed
    if a.is_number and b.is_number:  # the one has to rise with the other, or fall
        if is_naming(a.name) and is_naming(b.name):
            return True
        x, y = a.numbers(), b.numbers()
        there = np.isfinite(x) & np.isfinite(y)
        x, y = (pd.Series(v[there]).rank().to_numpy() for v in (x, y))
        return bool(len(x) > 2 and x.std() > 0 and y.std() > 0 and abs(np.corrcoef(x, y)[0, 1]) >= 0.95)
    number, word = (a, b) if a.is_number else (b, a)
    high = np.abs(number.values[np.isfinite(number.values)]).max(initial=0)
    return bool(not word.dates and (number.distinct <= 2 or number.is_whole and (is_naming(number.name) or high < 1000)))


def twin_columns(s):
    """Columns that say the same thing: equal, renamed, in other units, rounded, or equal in nearly every row."""
    # two columns with two filled cells agree easily, and so do two that are 0 in all rows but two
    cols = [
        c
        for c in s.columns
        if c.distinct > 1 and c.filled >= min(10, 0.5 * s.n) and s.n - max(c.counts.max(), c.missing) >= min(5, 0.1 * s.n)
    ]
    pick = np.arange(s.n) if s.n <= MOST else np.sort(np.random.default_rng(0).choice(s.n, MOST, replace=False))
    rows = len(np.unique(s.row_keys(s.columns)[pick]))
    leader = {c.name: c.name for c in cols}
    exact = {}

    def root(name):
        while leader[name] != name:
            name = leader[name]
        return name

    def join(a, b, same):
        a, b = root(a), root(b)
        if a != b:
            leader[b] = a
            exact[a] = exact.get(a, True) and exact.get(b, True) and same

    # The same rows are equal in both columns. Codes in order of appearance make that one comparison. When nearly every row
    # has a value of its own, any two columns pass, so there only equal text counts, and numbers are compared below.
    groups = {}
    for c in cols:
        if c.distinct <= 0.5 * min(rows, c.filled):
            groups.setdefault(("same", pd.factorize(c.codes)[0].astype(np.int32).tobytes()), []).append(c.name)
        elif not c.is_number:
            groups.setdefault(("text", c.keys().tobytes()), []).append(c.name)
    for g in groups.values():
        for b in g[1:]:
            a = next((a for a in g[: g.index(b)] if _same_kind(s.by_name[a], s.by_name[b])), None)
            if a:
                join(a, b, True)

    numbers = [c for c in cols if c.is_number and c.distinct > 10 and not c.is_label and not is_time(c.name)][:400]  # what grows is no year
    if len(numbers) > 1:
        ranks = np.array([pd.Series(c.numbers()[pick]).rank().to_numpy() for c in numbers])
        there = np.isfinite(ranks)
        z = np.where(there, ranks - np.nanmean(ranks, 1, keepdims=True), 0.0)
        m = there.astype(float)
        up, both = z @ z.T, m @ m.T
        size = (z**2) @ m.T
        with np.errstate(all="ignore"):
            r = np.abs(up / np.sqrt(size * size.T))
        ok = (both >= 30) & (both >= 0.5 * np.maximum(m.sum(1)[:, None], m.sum(1)[None])) & (r >= 0.997)
        for i, j in zip(*np.nonzero(np.triu(ok, 1))):
            join(numbers[i].name, numbers[j].name, bool(r[i, j] > 0.999999))

    few = [c for c in cols if c.distinct <= (50 if c.is_number else 1000) and c.distinct <= 0.5 * rows][:80]
    codes = {c.name: c.codes[pick] + 1 for c in few}
    for i, a in enumerate(few):
        for b in few[i + 1 :]:
            if abs(a.distinct - b.distinct) > max(2, 0.2 * max(a.distinct, b.distinct)) or root(a.name) == root(b.name):
                continue
            table = np.bincount(codes[a.name] * (b.distinct + 1) + codes[b.name], minlength=(a.distinct + 1) * (b.distinct + 1)).reshape(
                a.distinct + 1, -1
            )
            n = table.sum()
            if all(
                (table.max(k).sum() - table.sum(k).max()) >= 0.95 * (n - table.sum(k).max()) and n - table.sum(k).max() >= 20
                for k in (0, 1)
            ) and _same_kind(a, b):
                join(a.name, b.name, False)
    found = {}
    for c in cols:
        found.setdefault(root(c.name), []).append(c.name)
    found = {k: g for k, g in found.items() if len(g) > 1}
    return sum(len(g) - 1 for g in found.values()), {"groups": list(found.values()), "exact": [exact.get(k, True) for k in found]}


def mixed_columns(s):
    found, names, groups = [], names_again(s), {}
    for row, first, by in s.shifted:
        groups.setdefault((first, by), []).append(row)
    found += [[s.columns[first].name, "shifted", rows[:10], len(rows), by] for (first, by), rows in groups.items()]
    if short := [r for r in s.short if r not in {row for row, _, _ in s.shifted}]:
        found.append([s.columns[-1].name, "short", short[:10], len(short), s.short[short[0]], len(s.columns)])
    if again := int(names.sum()):  # the column that tells these rows from all others, for the repair
        here = min((c for c in s.columns if c.texts is not None), key=lambda c: (own_name(c) != names).sum())
        found.append([here.name, "header", [], again])
    for c in s.columns:
        odd = [t for t in c.strangers if not again or t.strip() != c.name.strip()]
        few = []
        if c.written:  # the most common text that shows why pandas sees no number
            marked = np.where(np.isfinite(c.values) & ~c.disguised & ~is_bare(c.texts), c.counts, 0)
            few = [str(c.texts[marked.argmax()])]
            if marked.sum() >= 0.5 * c.filled:
                found.append([c.name, "written", few, list(c.written)])
                few = []
        if c.strangers or few:
            found.append([c.name, "strangers" if odd or few else "number", (odd[: 3 - len(few)] + few), len(odd) + len(few)])
    found += [[c.name, "units", [u for u, _ in c.units], [k for _, k in c.units]] for c in s.columns if c.units]
    return len({f[0] for f in found}), {"columns": found}


def spelling_variants(s):
    """Male, male and "MALE " are three categories to a computer. So are Ankara and Ankraa."""
    found, total = [], Counter()
    cols = [
        c
        for c in s.columns
        if not (c.is_number or c.texts is None or c.dates or not 2 <= c.distinct <= 5000 or c.distinct > 0.5 * c.filled)
    ]
    for c in cols:  # columns that share their words are to share their spelling
        total.update(dict(zip(c.texts, c.counts.tolist())))
    for c in cols:
        groups = {}
        exact = {"unit", "units", "uom", "symbol", "einheit", "birim"} & set(words(c.name))  # S and s are siemens and seconds
        for i, (t, k) in enumerate(zip(c.texts, c.counts)):
            if not c.disguised[i]:
                key = SEPARATORS.sub(" ", RANGE.sub("-", t.strip())).rstrip(".")
                groups.setdefault(key if exact else key.casefold(), []).append((int(k), t))
        for keys in _tight(groups if not exact else ()):  # Crypto Currency and CryptoCurrency
            first = max(keys, key=lambda key: sum(n for n, _ in groups[key]))
            groups[first] += [x for key in keys if key != first for x in groups.pop(key)]
        styles, best, change = np.bincount([_style(t) for t in c.texts], c.counts, 3), {}, {}
        for key, g in groups.items():
            best[key] = _winner(c, g, total, styles) if len(g) > 1 else g[0][1]
            change |= {t: best[key] for _, t in g if t != best[key]}
        typos = _typos({key: (sum(k for k, _ in g), best[key]) for key, g in groups.items()})
        slips = {t: typos[key] for key, g in groups.items() if key in typos for _, t in g}
        change |= slips
        change |= {t: best[long] for key, long in (_initials(groups) | _short(groups)).items() for _, t in groups[key]}
        for t in _two_things(s, c, change) if change else ():
            del change[t]
        if change:
            counts = dict(zip(c.texts, c.counts))
            order = sorted(change, key=lambda t: -counts[t])
            found.append(
                [
                    c.name,
                    [[t, change[t], *(["typo"] if t in slips else [])] for t in order],
                    int(sum(counts[t] for t in change)),
                    bool(typos),
                ]
            )
    found.sort(key=lambda f: -f[2])
    return len(found), {"columns": found}


HUMP = re.compile(r"(?<=[a-z]{2})(?<!\bMac)(?<!\bVan)[A-Z]")  # DesMoines


def _style(t):
    """like this, Like this or LIKE THIS"""
    return 0 if t[:1].islower() else 2 if t.isupper() and len(t) > 3 else 1


def _winner(c, g, total, styles):
    """The spelling that the others get: the most common one, in this column and in all that share its words, without spaces that nobody
    sees. Of two equals the one that looks like the rest of the column. g holds pairs of (how many, text)."""
    often = {t: total[t] if len(t) > 3 else k for k, t in g}  # an m may be a man here and a metre there
    if len({RANGE.sub("-", t) for t in often}) == 1:  # 14-16 and 14–16: the dash that this column uses most
        often = {t: sum(int(k) for x, k in zip(c.texts, c.counts) if set(x) & set(t) & set("-–")) for t in often}
    return _tidy(max(often, key=lambda t: (often[t], not HUMP.search(t), styles[_style(t)], t)))


def _tidy(t):
    return re.sub(" {2,}", " ", t.strip())


def _two_things(s, c, change):
    """George Town and Georgetown are two cities when the countries differ, and a TC and a tC two cars. So another column is asked, one
    that follows from this one for nearly all of its values. Capitals and spaces in longer names need no such question."""
    place, two = {_tidy(t): i for i, t in enumerate(c.texts)} | {t: i for i, t in enumerate(c.texts)}, set()
    alike = lambda t: " ".join(RANGE.sub("-", t).split()).casefold()
    change = {t: best for t, best in change.items() if alike(t) != alike(best) or len(best) <= 3}
    for o in s.columns if change else ():
        if o is c or o.texts is None or o.is_number or not 5 <= o.distinct <= 0.5 * c.distinct:
            continue
        both = (c.codes >= 0) & (o.codes >= 0)
        pairs, k = np.unique(c.codes[both].astype(np.int64) * o.distinct + o.codes[both], return_counts=True)
        of, there, rows = pairs // o.distinct, pairs % o.distinct, np.bincount(c.codes[both], minlength=c.distinct)
        order = np.lexsort((k, of))  # the most common one of each comes last
        most, main = np.zeros(c.distinct, int), np.full(c.distinct, -1)
        most[of[order]], main[of[order]] = k[order], there[order]
        several = rows >= 3
        if several.sum() < 10 or most[several].sum() < 0.95 * rows[several].sum():
            continue
        for t, best in change.items():
            a, b = main[place[t]], main[place[best]]
            if a >= 0 and b >= 0 and alike(o.texts[a]) != alike(o.texts[b]):
                two.add(t)
    return two


def _tight(known):
    """Longer texts that only differ in a space, a hyphen or a point between their words. But stage III is not stage I-II."""
    same = {}
    for w in known:
        short = w.replace(" ", "")
        if len(short) >= 8 and short.isalpha() and not re.search(r"\b[ivx]+\b", w):
            same.setdefault(short, []).append(w)
    return [keys for keys in same.values() if len(keys) > 1]


def _initials(known):
    """M and F next to Male and Female, Y and N next to Yes and No. Every single letter has to stand for exactly one longer word."""
    letters, longer = [w for w in known if len(w) == 1 and w.isalpha()], [w for w in known if len(w) > 1]
    if len(letters) < 2 or len(known) > 20 or max(map(len, longer), default=0) < 3:
        return {}
    means = {a: [w for w in longer if w[0] == a] for a in letters}
    return {a: w[0] for a, w in means.items()} if all(len(w) == 1 for w in means.values()) else {}


def _short(known):
    """LF and reg next to Low Fat and Regular. The beginning of a word alone is not enough: Spice and Spiceworld are two albums."""
    out, sure = {}, False
    for s in known if len(known) <= 20 else ():
        if s.isalpha() and 2 <= len(s) <= 5:
            parts = {w: [p for p in re.split(r"[\s/-]+", w) if p and p not in ("of", "and", "the")] for w in known if w != s}
            first = [w for w, p in parts.items() if len(p) >= 2 and "".join(x[0] for x in p) == s]
            begins = [w for w in parts if 3 <= len(s) <= len(w) - 3 and w.isalpha() and w.startswith(s)]
            if len(first) + len(begins) == 1:
                out[s] = (first + begins)[0]
                sure |= bool(first)
    return out if sure or len(out) >= 2 else {}


def _typos(groups):
    """Rare words that are one slip away from a common one. Two swapped letters are hardly ever another word. One letter
    more, less or different may well be (county and country, inland and island), so that takes more evidence."""
    out = {}
    if len(groups) > 200:
        return out
    parts = {w: re.split(r"([^\W\d_]+)", w) for w in groups}  # what lies between the words, then a word, and so on
    common = [(w, k, best) for w, (k, best) in groups.items() if k >= 5 and len(w) >= 5]
    for w, (k, _) in groups.items():
        near = []
        for v, n, best in common:
            if n < 5 * k or abs(len(v) - len(w)) > 1:
                continue
            slip, size = _slip(parts[w], parts[v])
            rare = k <= 2 or n >= 100 * k or size >= 7 and k <= 5 and n >= 50 * k  # divored
            if (
                slip == "swapped"
                and (size >= 5 or size == 4 and n >= 30 * k)
                or size >= 5
                and n >= max(20, 30 * k)
                and (slip == "neighbour" or slip == "missing" and rare or slip == "changed" and k <= 2 and n >= 100 * k)
            ):
                near.append(best)
        if len(near) == 1:
            out[w] = near[0]
    return out


def _slip(a, b):
    """How two texts differ, when it is in one word only, and how long that word is."""
    tight = lambda parts: re.sub(r"(?<!\d) | (?!\d)", "", "".join(parts))
    if a[1::2] and tight(a) == tight(b):
        return "swapped", len("".join(a))  # a space is missing
    if len(a) != len(b) or a[::2] != b[::2]:
        return None, 0
    different = [(x, y) for x, y in zip(a[1::2], b[1::2]) if x != y]
    if len(different) != 1:
        return None, 0
    x, y = different[0]
    i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
    if len(x) == len(y):
        kind = (
            ("neighbour" if _next_to(x[i], y[i]) else "changed")
            if x[i + 1 :] == y[i + 1 :]
            else "swapped"
            if x[i : i + 2] == y[i : i + 2][::-1] and x[i + 2 :] == y[i + 2 :]
            else None
        )
    else:
        long, short = (x, y) if len(x) > len(y) else (y, x)
        kind = "missing" if long[i + 1 :] == short[i:] and i < len(short) else None  # "customer" and "customers" are no slip
    return kind, min(len(x), len(y))


KEYS = {
    ch: (row, i + shift)
    for row, (line, shift) in enumerate((("qwertyuiop", 0), ("asdfghjkl", 0.25), ("zxcvbnm", 0.75)))
    for i, ch in enumerate(line)
}


def _next_to(a, b):
    """Do these two letters lie side by side on the keyboard?"""
    return a in KEYS and b in KEYS and (KEYS[a][0] - KEYS[b][0]) ** 2 + (KEYS[a][1] - KEYS[b][1]) ** 2 < 1.7


def broken_letters(s):
    found = []
    for c in s.columns:
        if c.texts is None or c.is_number:
            continue
        hit = []
        for t, k in zip(c.texts, c.counts):
            fixed = t if t.isascii() else unbreak(t)
            if "\ufffd" in fixed:  # the letter was already gone when the file was written
                hit.append((int(k), t, None))
            elif fixed != t:
                hit.append((int(k), t, fixed))
        if hit:
            hit.sort(key=lambda h: (h[2] is None, -h[0]))
            few = {t: fixed for _, t, fixed in hit if fixed} if len(hit) <= 12 and max(len(t) for _, t, _ in hit) <= 80 else {}
            found.append([c.name, hit[0][1], hit[0][2], sum(h[0] for h in hit), few])
    found.sort(key=lambda f: -f[3])
    return len(found), {"columns": found}


def codes_as_numbers(s):
    """06100 becomes 6100 and a 19-digit number loses its last digits. Only the text shows it, so this looks at the text."""
    found = []
    for c in s.columns:
        if not c.is_whole or c.typed or c.written or c.strangers or not np.isfinite(c.values[c.disguised]).all():
            continue  # with a word in it, pandas keeps the column as text
        led = [i for i, t in enumerate(c.texts) if t[:1] == "0" and len(t) > 1 and t.isdigit()]
        zeros = str(c.texts[led[0]]) if led else None
        if led and c.values.max() < 60 and is_time(c.name):
            continue  # month 01 is no other month than 1
        if led and c.counts[led].sum() <= max(1, 0.01 * c.filled) and {str(int(c.texts[i])) for i in led} <= set(c.texts):
            continue  # a single 01 among many 1: somebody typed a number
        plus = None if zeros else next((t for t in c.texts if t[:1] == "+" and len(t) > 7 and t[1:].isdigit()), None)
        if zeros or plus:
            t = zeros or plus
            found.append([c.name, t, str(int(t)), "zeros" if zeros else "plus"])
        elif c.missing and np.abs(c.values[np.isfinite(c.values)]).max(initial=0) >= EXACT:
            t = next(t for t, v in zip(c.texts, c.values) if abs(v) >= EXACT)
            if re.fullmatch(r"-?\d+", t) and int(float(t)) != int(t):
                found.append([c.name, t, str(int(float(t))), "long"])
    land = [c for c in s.columns if c.na]  # unless NA is what stands for a blank all over the table
    found += [[c.name, "NA", "", _place(c)] for c in land if all(map(_place, land))]
    return len(found), {"columns": found}


def _place(c):
    """What the letters NA stand for in this column: Namibia among codes of countries, North America among those of continents."""
    if c.is_number or c.texts is None:
        return None
    if {"AF", "AS", "EU"} <= set(c.texts) <= {"AF", "AN", "AS", "EU", "OC", "SA"}:
        return "america"
    codes = sum(k for t, k in zip(c.texts, c.counts) if re.fullmatch("[A-Z]{2}", t))
    # and not those of the United States or Canada
    return "namibia" if c.distinct >= 25 and codes >= 0.95 * c.filled and {"NG", "ZA", "NO"} & set(c.texts) else None


_MONTH = "|".join(m for m in MONTHS if len(m) == 3)
BY_EXCEL = re.compile(rf"\d{{1,2}}[-.](?:{_MONTH})|(?:{_MONTH})[-.]\d{{2}}", re.I)


def date_trouble(s):
    found = []
    for c in s.columns:
        d = c.dates
        if not d:
            if c.texts is not None and not c.is_number:  # sizes such as 6-25 and genes such as SEPT2 do not survive Excel
                real = np.flatnonzero(~c.disguised)
                at = [i for i in real if 5 <= len(c.texts[i]) <= 8 and BY_EXCEL.fullmatch(c.texts[i].strip())]
                if at and c.counts[at].sum() < 0.5 * c.counts[real].sum():
                    first = max(at, key=lambda i: c.counts[i])
                    found.append([c.name, "excel", str(c.texts[first]), int(c.counts[at].sum()), None])
            continue
        styles = sorted(d.styles.items(), key=lambda x: -x[1])
        if d.impossible:
            found.append([c.name, "impossible", c.texts[d.impossible[0]], len(d.impossible), d.day_first])
        if d.both_orders:
            found.append([c.name, "order", d.both_orders[0], 0, d.day_first])
        if d.century:
            i = max(d.century, key=lambda i: c.counts[i])
            found.append([c.name, "century", c.texts[i], int(c.counts[d.century].sum()), int((d.when[i] - 32) // 372) + 100])
        if len(styles) > 1:
            found.append([c.name, "styles", [a for a, _ in styles], styles[1][1], d.day_first])
    return len({f[0] for f in found}), {"columns": found}


def untidy_names(s):
    found = [c.name for c in s.columns if c.name != " ".join(c.name.split()) and not re.search(r" \(\d+\)$", c.name)]
    return len(found), {"columns": found}


def personal_data(s):
    """E-mail addresses, card numbers and the like: columns made of them, and e-mail addresses inside longer texts."""
    found = []
    for c in s.columns:
        kind = personal_kind(c)
        if kind:
            found.append([c.name, kind, int(c.counts[~c.disguised].sum())])
        elif c.texts is not None and not c.is_number:
            k = sum(int(n) for t, n in zip(c.texts, c.counts) if "@" in t and re.search(EMAIL, t))
            if k:
                found.append([c.name, "inside", k])
    found.sort(key=lambda f: -f[2])
    return len(found), {"columns": found}


# ---------- numbers that stand out ----------


def _tail(v, k, most):
    """The far end of a sorted column: how many distinct values are cut off from the rest by an unnatural gap?

    In a natural tail the steps between the largest values, each times its rank, are alike on average, whether the tail
    is short (on the plain scale) or long as with incomes and town sizes (on the scale of ratios). A gap counts when it
    is far too wide for that on both scales, and wide against the column as a whole. Where most apps cost nothing, the prices of the
    others are compared with each other."""
    paid = v != 0
    if k[paid].sum() < 0.5 * k.sum():
        if v[-1] == 0 or k[paid].sum() < 30 or paid.sum() < 12:
            return 0
        v, k = v[paid], k[paid]
        most = max(3, int(0.025 * k.sum()))
    n = int(k.sum())
    cum = np.cumsum(k)
    wide = v[min(np.searchsorted(cum, 0.95 * n), len(v) - 1)] - v[np.searchsorted(cum, 0.05 * n)]
    step = np.diff(v)
    above = n - cum[:-1]  # rows beyond each step
    usual = np.r_[0, np.maximum.accumulate(step)[:-1]]  # the widest step before it
    if wide <= 0:
        return 0
    for i in np.flatnonzero((step >= 0.75 * wide) & (step >= 3 * usual) & (above <= most) & (np.arange(len(step)) >= 10)):
        far = int(above[i])
        m = min(50, (n - far) // 4)
        low = np.searchsorted(cum, n - far - m - 1, side="right")
        rest = np.repeat(v[low : i + 1], k[low : i + 1])[-(m + 1) :][::-1]  # the next m + 1 rows, largest first
        rank = far + np.arange(1, len(rest))
        chances = [_too_wide(far * step[i], rank * -np.diff(rest))]
        if rest[-1] > 0:
            chances.append(_too_wide(far * np.log(v[i + 1] / v[i]), rank * -np.diff(np.log(rest))))
        if max(chances) < (0.005 if far <= 3 else 0.0005):
            return len(v) - 1 - int(i)
    return 0


def _too_wide(gap, steps):
    """The chance of a step this wide where the others are of this size (exponential spacings)."""
    total = steps.sum()
    return float((1 + gap / total) ** -len(steps)) if total > 0 else 0.0


# How many times one unit is larger than another: glucose, cholesterol and creatinine in mg/dl and mmol/l, inches and mm, ounces and
# grams, feet and cm, pounds and grams, hours and minutes, metres and cm, kilograms and grams, a sum in thousands or in millions
FACTORS = np.array([18.016, 38.67, 88.42, 10, 12, 24, 25.4, 28.35, 30.48, 453.6, 60, 100, 1000, 3600, 1e6])


UNIT = {
    "unit",
    "units",
    "uom",
    "measure",
    "metric",
    "parameter",
    "param",
    "indicator",
    "variable",
    "currency",
    "birim",
    "einheit",
    "unidad",
}


def _scale(s, c):
    """Do some of the values look like the others in another unit? A gap parts the two groups, and beyond it the same distribution
    comes again. Returns None or [name, how many, factor, are they the smaller ones, a value in the gap, rows, of how many, the group
    that all of them belong to, such as one hospital]."""
    ok = np.isfinite(c.values) & ~c.disguised & (c.values != 0)
    at = np.flatnonzero(ok)[np.argsort(c.values[ok])]
    if len(at) < 20 or c.values[at[0]] < 0:
        return None
    x, k = np.log(c.values[at]), c.counts[at]
    n, below, gap = k.sum(), np.cumsum(k)[:-1], np.diff(x)
    each = np.arange(1, len(x))
    fair = (np.minimum(below, n - below) >= max(8, 0.01 * n)) & (np.minimum(each, len(x) - each) >= 4)
    if n < 50 or not fair.any():
        return None
    i = int(np.where(fair, gap, -1).argmax()) + 1
    (a, ka), (b, kb) = (x[:i], k[:i]), (x[i:], k[i:])
    middle = lambda v, w: np.interp(0.5 * w.sum(), np.cumsum(w) - w / 2, v)
    move = middle(b, kb) - middle(a, ka)
    f = FACTORS[np.abs(np.log(FACTORS) - move).argmin()]
    if abs(np.log(f) - move) > 0.1 or gap[i - 1] < 0.2 * np.log(f):
        return None
    if f in FACTORS[:3] and (v := c.values[at[:i]]).tolist() == np.round(v).tolist():  # mmol/l are written with a decimal point
        return None
    points, up = np.sort(np.r_[a + np.log(f), b]), lambda v, w: np.interp(points, v, np.cumsum(w) / w.sum(), left=0)
    apart, few = np.abs(up(a + np.log(f), ka) - up(b, kb)).max(), 1 / ka.sum() + 1 / kb.sum()
    if apart > min(0.35, max(0.1, 1.4 * np.sqrt(few))):
        return None
    small = ka.sum() < kb.sum()
    mark, there = np.zeros(c.distinct, bool), np.append(ok, False)[c.codes]
    mark[at[:i] if small else at[i:]] = True
    rows = np.append(mark, False)[c.codes]
    where = None
    for o in s.columns:
        if o is not c and 2 <= o.distinct <= 60:
            in_, all_ = (np.bincount(o.codes[w] + 1, minlength=o.distinct + 1) for w in (rows, there))
            same = np.minimum(in_, all_ - in_).sum() <= 0.15 * rows.sum()  # this column tells the two groups apart
            if same and (n < 500 or UNIT & set(words(o.name))):  # coincidence, or no secret: the unit stands next to it
                return None
            k = int(in_.argmax())
            if k and in_[k] == rows.sum() and all_[k] <= 0.5 * n and (where is None or same):
                where = [o.name, str(o.text(k - 1))]
    return [c.name, int(rows.sum()), float(f), bool(small), float(np.exp((x[i - 1] + x[i]) / 2)), c.rows_with(mark), int(n), where]


def _slips(s, c, mark, following, up):
    """These values without those of whole groups, such as all years of China and India, which are large and no slips. When a group has
    only one value, as a person has one birthday in all of his rows, it may be a slip that was copied. Returns the values that are left
    and the next one."""
    rows, there = np.append(mark, False)[c.codes], c.codes >= 0
    for o in s.columns:
        if o is c or o.is_number and not is_naming(o.name) or not 2 <= o.distinct <= s.n / 3:
            continue
        in_, all_ = (np.bincount(o.codes[w] + 1, minlength=o.distinct + 1)[1:] for w in (rows, there))
        whole = (in_ >= 3) & (in_ >= 0.9 * all_)
        large = rows & np.append(whole, False)[o.codes]
        known = c.values[np.unique(c.codes[large])]
        if whole.any() and len(known) >= 2 * whole.sum():
            end = known.max() if up else known.min()
            return mark & (np.abs(c.values - end) > np.ptp(known)) & ((c.values > end) == up), end
    return mark, following


def stray_values(s):
    """A price of 5400 where the next one is 510. Judged by the gap, so that columns with a long tail are left alone."""
    found, scales = [], []
    sums, summed = totals(s)
    for c in s.columns:
        if not c.is_number or c.is_label or c.distinct < 12 or c.is_whole and is_naming(c.name):  # a number that is a name
            continue
        if scale := _scale(s, c):
            scales.append(scale)
            continue
        counts = np.bincount(c.codes[~summed & (c.codes >= 0)], minlength=c.distinct) if summed.any() else c.counts
        ok = np.isfinite(c.values) & ~c.disguised & (counts > 0)
        order = np.argsort(c.values[ok])
        at = np.flatnonzero(ok)[order]
        v, k = c.values[at], counts[at]
        if k.sum() < 30 or len(v) < 12:
            continue
        most = max(3, int(0.025 * k.sum()))
        high, low = _tail(v, k, most), _tail(-v[::-1], k[::-1], most)
        ends = (high, at[len(at) - high :][::-1], v[len(v) - high - 1]), (low, at[:low], v[min(low, len(v) - 1)])
        for up, (m, picked, following) in zip((True, False), ends):
            if m == 1 and c.values[picked[0]] == 0 and counts[picked[0]] > 1:
                continue  # several zeros are a matter for zero_blanks
            if m:
                mark = np.zeros(c.distinct, bool)
                mark[picked] = True
                mark, following = _slips(s, c, mark, following, up)
                rows = np.flatnonzero(np.append(mark, False)[c.codes] & ~summed)
                if len(rows) and len(rows) < 30 * mark.sum():  # a value that comes thirty times is no slip
                    far, show = picked[mark[picked]][0], [int(i) for i in rows[:10]]
                    found.append([c.name, len(rows), float(c.values[far]), float(following), show, c.text(far)])
    found.sort(key=lambda f: -abs(f[2] - f[3]) / (abs(f[3]) or 1))
    k = int(summed.sum())
    return sum(f[1] for f in found + scales) + k, {"columns": found, "scales": scales, "totals": sums, "rows": k}


def capped_values(s):
    """House prices of exactly 500,001, a thousand times. Whatever was above the limit was written down as the limit."""
    found = []
    for c in s.columns:
        if not c.is_number or c.is_label or c.is_whole and (is_naming(c.name) or is_time(c.name)):
            continue  # every country starts in 1700: that is where the records begin
        ok = np.isfinite(c.values) & ~c.disguised
        if ok.sum() < 40:
            continue
        order = np.argsort(c.values[ok])
        v, k = c.values[ok][order], c.counts[ok][order]
        n = k.sum()
        for end, count, beside in ((v[-1], k[-1], k[-11:-1]), (v[0], k[0], k[1:11])):
            natural = end in (0, 1, 5, 10, 100, 1000, -1, -100) or abs(end) < 1e-12
            many = count >= 5 and (count >= 0.005 * n and count >= 3 * beside.max() or count >= 10 * beside.max())
            if not natural and many:
                found.append([c.name, float(end), int(count), "top" if end == v[-1] else "bottom"])
    found.sort(key=lambda f: -f[2])
    return len({f[0] for f in found}), {"columns": found}


TABLE = [empty_cells, emptiest_column, disguised_blanks, zero_blanks, duplicate_rows]
COLUMNS = [
    constant_columns,
    twin_columns,
    mixed_columns,
    codes_as_numbers,
    date_trouble,
    spelling_variants,
    broken_letters,
    untidy_names,
    impossible_values,
    broken_rules,
    stray_values,
    capped_values,
    personal_data,
]
