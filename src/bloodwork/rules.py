"""Rules that a table keeps by itself: a start that is never after the end, a total that is the sum of its parts, a price
that is pieces times price per piece, a city that lies in one country.

Nobody has to write them down. A rule counts when nearly every row keeps it, and then the few rows that do not are worth a look."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from .names import is_naming, words

MOST = 40  # columns that are compared with each other
SOME = 600  # rows that are enough to suspect a sum or a product. All rows are asked before it counts
MANY = 20_000  # the same for a column that decides another
CLOCK = re.compile(r"\d{1,4}:\d\d(:\d\d([.,]\d+)?)?(\s*[ap]\.?m\.?)?", re.IGNORECASE)
LESS = [
    ("min", "max"),
    ("minimum", "maximum"),
    ("lowest", "highest"),
    ("low", "high"),
    ("lower", "upper"),
    ("start", "end"),
    ("begin", "end"),
    ("start", "finish"),
    ("starts", "ends"),
    ("started", "ended"),
    ("from", "to"),
    ("first", "last"),
    ("birth", "death"),
    ("born", "died"),
    ("won", "played"),
    ("wins", "games"),
    ("diastolic", "systolic"),
    ("min", "mean"),
    ("mean", "max"),
    ("min", "avg"),
    ("avg", "max"),
    ("min", "median"),
    ("median", "max"),
    ("başlangıç", "bitiş"),
    ("ilk", "son"),
    ("doğum", "ölüm"),
    ("alt", "üst"),
    ("düşük", "yüksek"),
]
# Names that say which of two dates comes first. A birth comes before everything
BIRTH, FIRST, LAST = (
    ("birth", "born", "dob", "doğum"),
    ("start", "begin", "open", "admi", "order", "hire", "başla", "giriş"),
    ("end", "finish", "clos", "discharg", "deliver", "death", "died", "exit", "return", "bitiş", "ölüm", "çıkış"),
)


@dataclass
class Rule:
    """order:   the first column is never above the second
    sum:     the first is the sum of the others
    product: the first is front times the others, each to its power in weights
    decides: whoever knows the first knows the others"""

    kind: str
    columns: list
    of: int  # rows that could be asked
    broken: np.ndarray  # the rows that do not keep it
    weights: list = field(default_factory=list)
    front: float = 1.0
    dates: bool = False

    def should(self, s, i):
        """What this row would hold if it kept the rule: the total, the product, or what the rest of its group says."""
        x = [s.by_name[c].numbers()[i] for c in self.columns] if self.kind in ("sum", "product") else ()
        if self.kind == "sum":
            return float(sum(x[1:]))
        if self.kind == "product":
            return float(self.front * np.prod([v**p for v, p in zip(x[1:], self.weights)]))
        if self.kind == "decides":
            a, b = s.by_name[self.columns[0]], s.by_name[self.columns[1]]
            mine = b.codes[a.codes == a.codes[i]]
            return str(b.text(np.bincount(mine[mine >= 0]).argmax()))
        return None


def broken_rules(s, answer=None):
    """Rows that break a rule which nearly all others keep. The rule with the fewest exceptions comes first. Where the answer is not
    what a column says, that is a matter for wrong_answers."""
    rules = [r for r in s.rules if len(r.broken) and not (r.kind == "decides" and answer in r.columns[1:])]
    found = sorted(rules, key=lambda r: len(r.broken) / r.of)
    rows = np.unique(np.concatenate([r.broken for r in found])) if found else []
    return len(rows), {
        "rules": [
            {
                "kind": r.kind,
                "columns": r.columns,
                "weights": r.weights,
                "front": r.front,
                "dates": r.dates,
                "of": r.of,
                "rows": len(r.broken),
                "at": [int(i) for i in r.broken[:20]],
                "says": [str(s.by_name[c].text(s.by_name[c].codes[r.broken[0]])) for c in r.columns],
                "should": r.should(s, r.broken[0]),
            }
            for r in found
        ],
        "kept": [
            {"kind": r.kind, "columns": r.columns, "weights": r.weights, "front": r.front, "dates": r.dates, "of": r.of}
            for r in s.rules
            if not len(r.broken)
        ],
    }


def find(s) -> list[Rule]:
    return [*_orders(s), *_sums(s), *_products(s), *_decides(s)] if s.n >= 30 else []


def _few(broken, n):
    """A handful of rows, not a habit."""
    return broken <= max(1, 0.02 * n)


# ---------- one never above the other ----------


def _orders(s):
    found = []
    dates = [(c, c.scale()) for c in s.columns if c.dates and c.distinct > 5][:MOST]
    for i, (a, x) in enumerate(dates):
        for b, y in dates[i + 1 :]:
            if a.dates.monthly or b.dates.monthly:  # one of them has no day, so nobody can say what came first within a month
                p, q = np.floor((x - 32) / 31), np.floor((y - 32) / 31)
            elif not (x[np.isfinite(x)] % 1).any() or not (y[np.isfinite(y)] % 1).any():  # one of them has no time of day
                p, q = np.floor(x), np.floor(y)
            else:
                p, q = x, y
            there = np.isfinite(p) & np.isfinite(q)
            more, less = there & (p > q), there & (p < q)
            broken, first, last = (more, a, b) if more.sum() < less.sum() else (less, b, a)
            if (
                there.sum() >= 30
                and max(more.sum(), less.sum()) >= 0.2 * there.sum()
                and _few(broken.sum(), there.sum())
                and (_named(first, last) or _bound(p, q, there, broken, first is a))
            ):
                found.append(Rule("order", [first.name, last.name], int(there.sum()), np.flatnonzero(broken), dates=True))
    by = {}
    for c in s.columns:
        if c.is_number and c.distinct > 2 and not c.is_label:
            by.setdefault(tuple(words(c.name)), c)
    for w, a in by.items():
        for low, high in LESS:
            b = by.get(tuple(high if x == low else x for x in w)) if low in w else None
            if b is None or w == ("from",):  # year_from and year_to, but not how often a text says "from" and "to"
                continue
            x, y = a.numbers(), b.numbers()
            there = np.isfinite(x) & np.isfinite(y)
            broken = there & (x > y)
            if there.sum() >= 30 and (there & (x < y)).sum() >= 0.2 * there.sum() and _few(broken.sum(), there.sum()):
                found.append(Rule("order", [a.name, b.name], int(there.sum()), np.flatnonzero(broken)))
    return _merged(found)


def _named(first, last):
    a, b = words(first.name), words(last.name)
    return any(w.startswith(BIRTH) for w in a) or any(w.startswith(FIRST) for w in a) and any(w.startswith(LAST) for w in b)


def _bound(p, q, there, broken, in_order):
    """Two dates that have nothing to do with each other are in order too, when one column is simply older. Then rows drawn at random
    would break the order as rarely as the real ones do."""
    early, late = (p[there], q[there]) if in_order else (q[there], p[there])
    chance = np.searchsorted(np.sort(late), early, side="left").mean()  # so many rows would break it
    return chance >= 5 and broken.sum() <= 0.2 * chance


def _merged(rules):
    """The same rows break it, and one side is the same column: one rule is enough."""
    out, seen = [], set()
    for r in rules:
        keys = {(r.broken.tobytes(), side, r.columns[side]) for side in (0, 1)} if len(r.broken) else set()
        if not keys & seen:
            out.append(r)
        seen |= keys
    return out


# ---------- one made of the others ----------


def _digits(text):
    """How many digits stand behind the point: 2 in 3.14, 6 in 1.5e-5. Computers write 0.009 as 0.009000000000000001 at times."""
    if len(text) > 12:
        try:
            v = float(text)
            text = f"{v:.7g}" if float(np.float32(v)) == v else f"{v:.12g}"
        except ValueError:
            pass
    number, _, power = text.lower().partition("e")
    behind = len(number.partition(".")[2].rstrip("%$€£₺ "))
    return max(0, behind - int(power)) if power.lstrip("+-").isdigit() else behind


def _decimals(c):
    if c.is_whole:  # 12.0 is 12
        return 0
    return max((_digits(c.text(i)) for i in np.flatnonzero(np.isfinite(c.values))[:80]), default=0)


def _blur(c, rows, usual):
    """Half of the last digit of each value: 3.1 stands for anything from 3.05 to 3.15. A value may have fewer digits than the column has."""
    return np.array([0.5 * 10.0 ** -min(usual, _digits(c.text(c.codes[i]))) for i in rows])


def _candidates(s, fewest):
    return [c for c in s.columns if c.is_number and not c.is_label and c.distinct > fewest and c.filled >= 0.5 * s.n][:MOST]


def _weights(A, b, rounds=4):
    """Least squares without the rows that fit worst, so that a few errors do not hide a rule."""
    size = np.maximum(np.abs(A).max(0), 1e-12)
    keep = np.ones(len(b), bool)
    for _ in range(rounds):
        w = np.linalg.lstsq(A[keep] / size, b[keep], rcond=1e-9)[0] / size
        off = np.abs(A @ w - b)
        keep = off <= np.quantile(off, 0.9) + 1e-12
    return w


def _sums(s):
    cols = _candidates(s, 5)
    if len(cols) < 3:
        return []
    X = np.array([c.numbers() for c in cols]).T
    digits = [_decimals(c) for c in cols]
    whole = np.flatnonzero(np.isfinite(X).all(1))
    if len(whole) < 30:
        return []
    look = whole if len(whole) <= SOME else np.sort(np.random.default_rng(0).choice(whole, SOME, replace=False))
    found, totals = [], set()
    for j in np.argsort(-np.nanmean(np.abs(X), 0), kind="stable"):  # the largest first: a total is larger than its parts
        others = [i for i in range(len(cols)) if i != j and i not in totals]
        if len(others) < 2 or len(look) < 3 * len(others):
            continue
        w = np.round(_weights(X[look][:, others], X[look, j]))
        used = [i for i, k in zip(others, w) if k]
        if not 2 <= len(used) <= 12 or (w[w != 0] != 1).any():
            continue
        there, broken = _against(X, digits, j, used)
        if not there.any() or broken.sum() > 0.2 * there.sum():
            continue
        if len(used) < 12 and broken.any():  # a part that is nearly always 0 has not been noticed yet
            more = [c for c in s.columns if c.is_number and 2 <= c.distinct and c.name not in [cols[i].name for i in [j, *used]]][:MOST]
            more = [(c, c.numbers()) for c in more]
            more = [(c, x) for c, x in more if (x[broken] != 0).mean() >= 0.5 and np.nanmean(x[there & ~broken] != 0) <= 0.05]
            for some in [more] * (1 < len(more) <= 12 - len(used)) + [[m] for m in more]:  # all of them at once, or one after the other
                Y = np.c_[X, np.array([x for _, x in some]).T]
                now = _against(Y, digits + [_decimals(c) for c, _ in some], j, [*used, *range(X.shape[1], Y.shape[1])])
                if broken.any() and now[1].sum() <= 0.5 * broken.sum():
                    used, there, broken = [*used, *range(X.shape[1], Y.shape[1])], *now
                    X, cols, digits = Y, [*cols, *(c for c, _ in some)], digits + [_decimals(c) for c, _ in some]
                    if len(some) > 1:
                        break
        if (
            any(digits[i] for i in [j, *used]) and _few(broken.sum() / 5, there.sum()) and broken.sum() <= MANY
        ):  # 42 among numbers like 41.5 was rounded
            for i in np.flatnonzero(broken):
                room = sum(_blur(cols[k], [i], digits[k])[0] for k in (j, *used))
                broken[i] = abs(X[i, used].sum() - X[i, j]) > 1.02 * room
        matter = ((X[:, used] != 0) & there[:, None]).sum(0)
        if there.sum() >= 30 and np.sort(matter)[-2:].min() >= 20 and _few(broken.sum(), there.sum()):
            totals.add(j)
            found.append(
                Rule("sum", [cols[j].name, *(cols[i].name for i in used)], int(there.sum()), np.flatnonzero(broken), [1] * len(used))
            )
    return found


def _against(X, digits, j, used):
    """Which rows could be asked, and which of them have a total that is not the sum of its parts?"""
    parts, total = X[:, used], X[:, j]
    there = np.isfinite(parts).all(1) & np.isfinite(total) & (parts != 0).any(1)
    off = parts.sum(1) - total
    behind = [digits[i] for i in [j, *used] if digits[i]]
    unit = 10.0 ** -min(behind) if behind else 1.0  # as exact as the roughest of them
    size = np.maximum(np.abs(total), np.abs(np.where(np.isfinite(parts), parts, 0)).max(1))
    slack = 0.51 * (len(used) + 1) * unit + 1e-5 * size if behind else 1e-9 * size
    broken = there & (np.abs(off) > slack)
    near = broken & (np.abs(off) <= 0.51 * (len(used) + 1))
    if (
        not behind and near.sum() >= 3 and (off[near] > 0).any() and (off[near] < 0).any()
    ):  # one too many here, one too few there: rounded one by one
        broken &= ~near
    return there, broken


def _products(s):
    """total = price × pieces, bmi = 10,000 × weight / height². A product is a sum of logarithms."""
    cols = [c for c in _candidates(s, 10) if (c.values[np.isfinite(c.values) & ~c.disguised] >= 0).all()]
    cols = [
        c for c in cols if c.counts[c.values > 0].sum() >= 0.7 * c.filled and np.nanmax(c.values) > 1.05 * np.nanmin(c.values[c.values > 0])
    ]
    if len(cols) < 3:
        return []
    X = np.array([c.numbers() for c in cols]).T
    with np.errstate(divide="ignore", invalid="ignore"):
        L = np.where(X > 0, np.log(X), np.nan)
    digits = [_decimals(c) for c in cols]
    rng, found, seen = np.random.default_rng(0), [], set()
    for j in range(len(cols)):
        for pair in _pairs(L, j, rng):
            key = frozenset([j, *pair])
            rows = np.flatnonzero(np.isfinite(L[:, [j, *pair]]).all(1))
            if key in seen or len(rows) < 50:
                continue
            look = rows if len(rows) <= SOME else rng.choice(rows, SOME, replace=False)
            w = _weights(np.c_[L[look][:, pair], np.ones(len(look))], L[look, j])[:2]
            power = np.round(w)
            if (np.abs(w - power) > 0.03).any() or (power == 0).any() or np.abs(power).max() > 2 or power.max() < 1:
                continue
            front = float(np.exp(np.median(L[look, j] - L[look][:, pair] @ power)))
            nice = float(f"{front:.2g}")  # 1.0003 is 1, and 9998 is 10,000
            front = nice if abs(front / nice - 1) < 0.004 else front
            full, half = front * np.exp(L[np.ix_(rows, pair)] @ power), [0.5 * 10.0 ** -digits[i] for i in (j, *pair)]
            loose = np.median(half[0] / X[rows, j] + sum(abs(p) * h / X[rows, i] for i, p, h in zip(pair, power, half[1:])))
            off = np.abs(np.log(full) - L[rows, j])
            alone = [np.subtract(*np.quantile(L[rows, j] - np.sign(p) * L[rows, i], (0.9, 0.1))) for i, p in zip(pair, power)]
            # a formula is right to the last digit. Columns that hardly differ, such as the same number in three years, only look like one
            if (
                loose > 0.1
                or np.median(off) > 1.5 * loose + 1e-6
                or min(alone) < 6 * loose
                or not _few((off > 0.02 + 2 * loose).sum(), len(rows))
            ):
                continue
            broken = []
            for i in rows[off > 0.02 + 2 * loose]:  # every number is only as exact as its last digit
                blur = [_blur(cols[k], [i], digits[k])[0] / X[i, k] for k in (j, *pair)]
                room = 0.02 + sum(abs(p) * (-np.log(1 - b) if b < 0.9 else np.inf) for p, b in zip((1, *power), blur))
                if abs(np.log(front) + L[i, pair] @ power - L[i, j]) > room:
                    broken.append(i)
            if _few(len(broken), len(rows)):
                seen.add(key)
                fine = np.setdiff1d(rows, broken)
                first, others, power, front = _made(X[fine], L[fine], digits, j, pair, power, front)
                found.append(
                    Rule(
                        "product",
                        [cols[first].name, *(cols[i].name for i in others)],
                        len(rows),
                        np.array(broken, int),
                        [int(p) for p in power],
                        front,
                    )
                )
    return found


def _made(X, L, digits, j, pair, power, front):
    """bmi = weight / height² can be turned into weight = bmi × height². The column that was calculated is right to its last digit
    in every row. When two fit, a product is more natural than a quotient, and calculated columns come later."""
    ways = [(j, pair, power, front)]
    for one, other in ((0, 1), (1, 0)):
        if abs(power[one]) == 1:
            p = power[one]
            ways.append((pair[one], [j, pair[other]], np.array([p, -p * power[other]]), front**-p))

    def off(way):
        i, others, p, k = way
        return np.quantile(np.abs(k * np.exp(L[:, others] @ p) - X[:, i]) / (0.5 * 10.0 ** -digits[i]), 0.9)

    return min(ways, key=lambda w: (max(off(w), 1.1), (np.array(w[2]) < 0).sum(), -w[0]))


def _pairs(L, j, rng, tries=6, rows=40, most=6):
    """Which two columns explain this one together? All pairs at once, on a few rows, and that a few times: a handful of
    broken rows cannot be in every draw."""
    there = np.flatnonzero(np.isfinite(L[:, j]))
    if len(there) < 50:
        return []
    best = {}
    for _ in range(tries):
        look = there if len(there) <= rows else rng.choice(there, rows, replace=False)
        Z, y = L[look], L[look, j] - L[look, j].mean()
        M = np.isfinite(Z).astype(float)
        M[:, j] = 0
        Z = np.where(M > 0, Z, 0.0)
        Z = np.where(M > 0, Z - Z.sum(0) / np.maximum(M.sum(0), 1), 0.0)
        # sums over the rows that have both columns, for every pair of columns
        n = M.T @ M
        with np.errstate(all="ignore"):
            a, b, c = Z.T @ M / n, M.T @ Z / n, (M * y[:, None]).T @ M / n
            aa, bb, ab = (Z**2).T @ M / n - a**2, M.T @ (Z**2) / n - b**2, Z.T @ Z / n - a * b
            ya, yb, yy = (Z * y[:, None]).T @ M / n - a * c, (M * y[:, None]).T @ Z / n - b * c, (M * y[:, None] ** 2).T @ M / n - c**2
            area = aa * bb - ab**2
            first, second = (ya * bb - yb * ab) / area, (yb * aa - ya * ab) / area
            left = 1 - (first * ya + second * yb) / yy
            fits = (n >= 25) & (area > 1e-6 * aa * bb) & (np.minimum(aa, bb) > 0.0025) & (left < 0.005)
            for w in (first, second):
                fits &= (np.abs(w - np.round(w)) < 0.1) & (np.round(w) != 0) & (np.abs(w) < 2.1)
        for i, k in zip(*np.nonzero(np.triu(fits, 1))):
            best[int(i), int(k)] = min(best.get((int(i), int(k)), 1.0), float(left[i, k]))
        if len(there) <= rows:
            break
    return [list(pair) for pair, _ in sorted(best.items(), key=lambda x: x[1])[:most]]


# ---------- one that decides the other ----------


def _decides(s):
    """The city decides the country. A row that says otherwise is rare in its own group: 1 of 40, not 3 of 8."""
    if s.n < 50:
        return []

    def coded(c):
        return c.is_number and is_naming(c.name) and c.counts[c.values == np.round(c.values)].sum() >= 0.9 * c.filled

    cols = [c for c in s.columns if 2 <= c.distinct <= 0.7 * s.n and not c.is_label]
    left = [c for c in cols if not c.dates and (coded(c) if c.is_number else not _clock(c))][:MOST]
    right = [c for c in cols if not c.is_number or c.distinct <= 20 or coded(c)][:MOST]
    every = np.arange(s.n)
    some = every if s.n <= MANY else np.sort(np.random.default_rng(0).choice(s.n, MANY, replace=False))
    found = {}
    for a in left:
        size = np.bincount(a.codes[some] + 1, minlength=a.distinct + 1)[1:]
        if (size >= 5).sum() < 8 or size[size >= 5].sum() < 0.5 * len(some):
            continue
        for b in right:
            r = _disagree(a, b, some) if a is not b else None
            if r and len(some) < s.n:
                r = _disagree(a, b, every)
            if r:
                rows, n = r
                found.setdefault(
                    (a.name, rows.tobytes()) if len(rows) else (a.name, b.name), Rule("decides", [a.name], n, rows)
                ).columns.append(b.name)
    seen, out = set(), []
    for r in found.values():
        key = tuple(r.broken)
        if not key or not any((key, c) in seen for c in r.columns[1:]):  # the airport and its code decide the same country
            seen |= {(key, c) for c in r.columns[1:]}
            out.append(r)
    return out


def _clock(c):
    """17:11:40 or 9:45 pm. Two things that happen at the same second need not have more in common."""
    return np.mean([bool(CLOCK.fullmatch(str(t).strip())) for t in c.texts[:: max(1, c.distinct // 50)]]) >= 0.9


def _disagree(a, b, pick):
    """The rows that disagree with their group, or None when the first column does not decide the second."""
    ca, cb = (np.where(np.append(c.disguised, False)[c.codes[pick]], -1, c.codes[pick]) for c in (a, b))  # "unknown" is no other region
    ok = np.flatnonzero((ca >= 0) & (cb >= 0))
    if len(ok) < 50 or np.bincount(cb[ok]).max() > 0.8 * len(ok):  # nearly always the same value: no wonder that groups agree
        return None
    pairs, inverse, k = np.unique(ca[ok].astype(np.int64) * b.distinct + cb[ok], return_inverse=True, return_counts=True)
    of = pairs // b.distinct
    start = np.flatnonzero(np.r_[True, of[1:] != of[:-1]])
    group = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(pairs)]))
    total, usual = np.add.reduceat(k, start), np.maximum.reduceat(k, start)
    big = total >= 5
    n, off = total[big].sum(), np.where(big, total - usual, 0)
    if big.sum() < 8 or n < 50 or off.sum() > 0.05 * n:
        return None
    rare = big[group] & (k <= np.maximum(1, 0.1 * total[group])) & (k < usual[group])
    fine = np.bincount(group[rare], k[rare], len(start)) == off
    if (off > 0).any() and fine[off > 0].mean() < 0.8:
        return None
    again = k[rare & (k >= 2)].sum() >= 0.5 * k[rare].sum()
    if again and b.distinct >= 20 and (off > 0).sum() >= 8:  # slips do not agree with each other: a patient was seen on a second day
        return None
    once = b.counts[pairs[rare] % b.distinct] <= 2  # a value that occurs nowhere else is a slip, not another truth
    if k[rare].sum() > (0.05 if (once * k[rare]).sum() >= 0.8 * k[rare].sum() else 0.02) * n:
        return None
    return pick[ok[rare[inverse]]], int(n)
