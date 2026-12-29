"""Tests on the answer column: the one a model is supposed to predict."""

from __future__ import annotations

import re
from functools import cached_property, partial

import numpy as np
import pandas as pd

from .forest import grid, points, votes
from .meaning import known_too_late
from .names import is_naming, words
from .sample import Column, Sample
from .suspect import class_doubt, class_evidence, number_evidence, pointed, score
from .table import share

ROWS = 3000  # rows and trees of the test model
TREES = 80
CLOSE = 2  # times as many when single rows are looked at. The judge in judge.json learnt from 160
QUICK = 30_000  # rows that are enough to try every column alone
SURE = 0.98  # a column that alone says so much of the answer is more than a strong one
BLIND, DIM = (
    10,
    60,
)  # points: a test model below the first cannot tell a wrong answer from a right one, and below the second it misses most of them
WHO = re.compile(
    r"patient|customer|client|user|person|subject|player|student|pupil|member|account|household|family|employee|worker|driver|author|artist|seller|buyer|"
    r"owner|animal|company|store|shop|school|hospital|device|sensor|machine_?no|hasta|müşteri|musteri|kullanıcı|kullanici|öğrenci|ogrenci|kişi|kisi|üye|hesap",
    re.I,
)
TARGET_NAMES = ["target", "label", "labels", "class", "y", "outcome", "survived", "churn", "is_fraud", "default"]


def guess_target(s: Sample):
    """Only a column that is called what an answer is called, and only when there is one such column."""
    names = {c.name.strip().casefold(): c.name for c in s.columns}
    found = [n for low, n in names.items() if low in TARGET_NAMES and not (low == "y" and "x" in names)]  # x and y are a place on a map
    return found[0] if len(found) == 1 else None


def _one_spelling(c):
    """The answers row by row, where "ckd " counts as "ckd" and yes as Yes. A single a may well be another letter than A."""
    if c.texts is None or c.is_number:
        return c.codes
    first, same = {}, np.arange(c.distinct + 1)
    same[-1] = -1
    for i in np.argsort(-c.counts, kind="stable"):
        text = " ".join(c.texts[i].split())
        same[i] = first.setdefault(text.casefold() if len(text) > 1 else text, i)
    return same[c.codes]


class Target:
    def __init__(self, s: Sample, name: str):
        self.s, self.name, self.perhaps = s, name, []  # perhaps: leaks that may be nothing but strong columns
        self.column = c = s.by_name[name]
        self.rows = np.flatnonzero((c.codes >= 0) & ~np.append(c.disguised, False)[c.codes])
        self.is_class = (
            (not c.is_number) or c.distinct <= 2 or (c.is_whole and c.distinct <= 20 and c.distinct < 0.2 * c.n and not _hill(c))
        )
        if self.is_class:
            y, codes = pd.factorize(_one_spelling(c)[self.rows])
            self.y, self.k = y, len(codes)
            self.labels = [c.text(i) for i in codes]
        else:
            x = c.numbers()[self.rows]
            self.rows = self.rows[np.isfinite(x)]
            self.values = x[np.isfinite(x)]
            self.y = pd.Series(self.values).rank().to_numpy() / max(len(self.rows), 1)
            self.k = 0
        self._plain_exams = {}
        # columns that know the answer; the test model does without them from the moment they are found
        self.leaks = [c for c, note in s.notes.items() if note.get("known") == "after" and c != name]
        self.quick = self._choose(QUICK, 0)
        self.half = np.zeros(len(self.quick), int)
        self.half[np.random.default_rng(0).permutation(len(self.quick))[: len(self.quick) // 2]] = 1

    @property
    def usable(self):
        return len(self.rows) >= 30 and (2 <= self.k <= 100 if self.is_class else self.column.distinct > 2)

    @cached_property
    def others(self):
        return [c for c in self.s.columns if c.name != self.name and c.distinct and not c.is_row_number]

    # ---- the test model

    def _choose(self, most, seed):
        """Up to so many rows, as positions in self.rows. Rare classes are taken whole."""
        n, rng = len(self.rows), np.random.default_rng(seed)
        if n <= most:
            return np.arange(n)
        if not self.is_class:
            return np.sort(rng.choice(n, most, replace=False))
        many, left, out = np.bincount(self.y, minlength=self.k), most, []
        for i, k in enumerate(np.argsort(many, kind="stable")):
            rows = np.flatnonzero(self.y == k)
            take = min(len(rows), left // (self.k - i))
            left -= take
            out.append(rows if take == len(rows) else rng.choice(rows, take, replace=False))
        return np.sort(np.concatenate(out))

    @cached_property
    def pick(self):
        """The rows the test model works with."""
        return self._choose(ROWS, 1)

    @cached_property
    def weight(self):
        """How many real rows each row of the test model stands for."""
        if not self.is_class:
            return np.full(len(self.pick), len(self.rows) / len(self.pick))
        return (np.bincount(self.y, minlength=self.k) / np.maximum(np.bincount(self.y[self.pick], minlength=self.k), 1))[self.y[self.pick]]

    @cached_property
    def _grid(self):
        cols = [c for c in self.others if not c.is_label or self.told[c.name] >= 0.85]  # a number of the file may give all away
        if len(cols) > 80:
            told = self.told
            cols = sorted(cols, key=lambda c: -told.get(c.name, 0))[:80]
        at = self.rows[self.pick]
        X, category = grid(cols, at)
        # energy depends on the hour and sales on the day of the week: a date is more than a point in time
        parts = [((c.name, "part"), np.append(p, 0)[c.codes[at]]) for c in cols if c.dates for p in c.dates.parts()]
        X = np.vstack([X, *(p.astype(np.int16) for _, p in parts)])
        return [c.name for c in cols] + [n for n, _ in parts], X, np.append(category, np.zeros(len(parts), bool))

    def exam(self, without=(), together=None, order=None, seeing=()):
        """Lets the test model take an exam and returns its votes and which rows were asked.

        without:  columns it may not see, besides the leaks
        together: rows with the same number go into the same half, so that nobody is asked about a person he has met
        order:    learn from the first 80% in this order, answer the last 20%
        seeing:   leaks it may see all the same, and (column, "part") for the hour, the weekday and the month of a date"""
        gone = self._unseen(without) - frozenset([*seeing, *((n, "part") for n in seeing)])
        if together is None and order is None:
            if gone not in self._plain_exams:
                self._plain_exams[gone] = self._exam(gone)
            return self._plain_exams[gone]
        return self._exam(gone, together, order)

    def _unseen(self, without=()):
        gone = {*without, *self.leaks}
        return frozenset(gone | {(n, "part") for n in gone})

    def _exam(self, gone, together=None, order=None, trees=TREES, seed=2):
        names, X, category = self._grid
        keep = [i for i, n in enumerate(names) if n not in gone]
        rng, n = np.random.default_rng(seed), len(self.pick)
        if not keep:
            return np.zeros((n, max(self.k, 1))), np.ones(n, bool)
        if order is not None:
            first = np.zeros(n, bool)
            first[np.argsort(order[self.pick], kind="stable")[: int(0.8 * n)]] = True
            lessons = [first] * (trees // 2)
        elif together is not None:
            who = pd.factorize(together[self.pick])[0]
            lessons = [rng.random(who.max() + 1)[who] < 0.65 for _ in range(trees)]
        else:
            lessons = [rng.random(n) < 0.65 for _ in range(trees)]
        lessons = [m for m in lessons if m.any()]
        return votes(X[keep], category[keep], self.y[self.pick], self.k, lessons, rng)

    def score(self, **how):
        said, seen = self.exam(**how)
        return points(said, seen, self.y[self.pick], self.k) if seen.sum() >= 10 else 0.0

    @cached_property
    def opinion(self):
        """The plain exam with twice as many trees, for a look at single rows. Rows that no tree was asked about are left out."""
        said, seen = self.exam()
        more, also = self._exam(self._unseen(), trees=(CLOSE - 1) * TREES, seed=5)
        both = seen & also
        return (said / CLOSE + more * (1 - 1 / CLOSE))[both], np.flatnonzero(both)

    # ---- one column alone

    @cached_property
    def told(self):
        """How well each column alone gives away the answer: 0 is guessing, 1 is knowing."""
        out = {}
        for c in self.others:
            out[c.name] = self.tell(*self._bins(c))
            x = c.scale() if self.is_class and self.k <= 20 and c.distinct > 2 else None
            if x is not None:
                x = np.where(np.isfinite(x), x, -np.inf)[self.rows]
                if self.k > 2 and _stretches(x, self.y, self.k):
                    out[c.name] = 1.0
                else:
                    x = x[self.quick]
                    out[c.name] = max(out[c.name], self.tell(partial(_cut_by_answer, x, self.y[self.quick], self.k), 9))
        return out

    def _bins(self, c: Column, most=64):
        at = self.rows[self.quick]
        codes = c.codes[at]
        x = c.scale() if c.distinct > most else None
        if x is not None:
            x = x[at]
            ok = np.isfinite(x)
            if not ok.any():
                return np.zeros(len(x), int), 1
            return _cut(x, ok, min(most, max(4, len(x) // 25)))
        return codes + 1, c.distinct + 1

    def tell(self, b, size):
        """Learnt on one half of the rows, tried on the other. b: a small whole number per row, or how to make it from one half."""
        scores, make, y = [], b if callable(b) else None, self.y[self.quick]
        for learn in (0, 1):
            a, z = self.half == learn, self.half != learn
            b = make(a) if make else b
            if self.is_class:
                table = np.bincount(b[a] * self.k + y[a], minlength=size * self.k).reshape(size, self.k).astype(float)
                guess = np.where(table.sum(1) > 0, (table / np.maximum(table.sum(0), 1)).argmax(1), -1)[b[z]]
                right = np.where(guess < 0, 1 / self.k, guess == y[z])
                seen = np.bincount(y[z], minlength=self.k)
                use = seen >= min(5, seen.max())
                recall = np.bincount(y[z], weights=right, minlength=self.k)[use] / seen[use]
                k = use.sum()
                scores.append((recall.mean() - 1 / k) / (1 - 1 / k) if k > 1 else 0.0)
            else:
                count = np.bincount(b[a], minlength=size)
                mean = np.where(count > 0, np.bincount(b[a], weights=y[a], minlength=size) / np.maximum(count, 1), y[a].mean())
                scores.append(1 - ((y[z] - mean[b[z]]) ** 2).sum() / max(((y[z] - y[z].mean()) ** 2).sum(), 1e-12))
        return float(np.clip(np.mean(scores), 0, 1))

    @cached_property
    def afterwards(self):
        """Columns that are blank, zero or always the same outside one class, and filled inside it, or the other way round: written down
        after the outcome.

        {column: (class, how exactly the two agree, is it the usual value that belongs to the class)}"""
        out = {}
        if not self.is_class:
            return out
        sizes = np.bincount(self.y, minlength=self.k)
        for c in self.others:
            codes = c.codes[self.rows]
            usual = np.bincount(codes + 1).argmax() - 1
            same = codes == usual
            inside = np.bincount(self.y, weights=same, minlength=self.k)
            for k in np.flatnonzero((sizes >= 20) & (sizes >= 0.01 * len(self.y))):
                rest = (inside.sum() - inside[k]) / max(len(self.y) - sizes[k], 1)
                fit = abs(inside[k] / sizes[k] - rest)
                if fit > out.get(c.name, (0, 0))[1]:
                    out[c.name] = (int(k), float(fit), bool(inside[k] / sizes[k] > rest))
        return out


def _hill(c):
    """Grades from 0 to 20 are a number: 11 is about as common as 12. The numbers of 15 classes have nothing to do with their neighbours."""
    ok = np.isfinite(c.values) & ~c.disguised
    k = c.counts[ok][np.argsort(c.values[ok])].astype(float)
    return len(k) > 10 and k[1:].std() > 0 and k[:-1].std() > 0 and np.corrcoef(k[1:], k[:-1])[0, 1] >= 0.5


def _cut(x, ok, parts):
    cuts = np.unique(np.quantile(x[ok], np.linspace(0, 1, parts + 1)[1:-1]))
    return np.where(ok, np.searchsorted(cuts, x, side="left"), len(cuts) + 1), len(cuts) + 2


def _stretches(x, y, k):
    """Is every class one stretch of this number, such as a grade that was cut from the points?"""
    order = np.argsort(x, kind="stable")
    x, y = x[order], y[order]
    new = y[1:] != y[:-1]
    return bool(new.sum() == k - 1 and not (x[1:] == x[:-1])[new].any() and np.bincount(y, minlength=k).min() >= 3)


def _cut_by_answer(x, y, k, learn, depth=3):
    """Cuts a number where the answer changes, such as a birth weight of 2500 grams. Up to eight parts."""
    order = np.flatnonzero(learn)[np.argsort(x[learn], kind="stable")]
    v, each = x[order], np.eye(k)[y[order]] / np.maximum(np.bincount(y[order], minlength=k), 1)
    cuts, parts = [], [(0, len(v))]
    for _ in range(depth):
        after = []
        for i, j in parts:
            if j - i < 6:
                continue
            left = np.cumsum(each[i:j], 0)[:-1]
            total = left[-1] + each[j - 1]
            right = total - left
            free = v[i + 1 : j] > v[i : j - 1]
            if not free.any():
                continue
            gain = (left**2).sum(1) / np.maximum(left.sum(1), 1e-12) + (right**2).sum(1) / np.maximum(right.sum(1), 1e-12)
            at = np.where(free, gain, -1).argmax()
            if gain[at] <= (total**2).sum() / max(total.sum(), 1e-12) + 1e-9:
                continue
            m = i + int(at) + 1
            with np.errstate(invalid="ignore"):
                middle = (v[m - 1] + v[m]) / 2
            cuts.append(middle if np.isfinite(middle) else v[m - 1])
            after += [(i, m), (m, j)]
        parts = after
    return np.searchsorted(np.sort(cuts), x, side="left") if cuts else np.zeros(len(x), int)


# ---------- the tests ----------


def answer_leak(t: Target):
    """Columns that know the answer. Strong is not enough: one of them has to stand out from all the others, or to be filled in for
    one answer only."""
    everything = sorted(((c, v) for c, v in t.told.items() if c not in t.leaks), key=lambda x: -x[1])
    if not everything:
        return None
    # strong and honest: what the notes say is known before, and the date itself when the answer grows with the years
    honest = {c.name for c in t.others if c.filled == c.n and not c.disguised.any() and dates_of(c) is not None}
    ranked = [(c, v) for c, v in everything if t.s.notes.get(c, {}).get("known") != "before" and (v >= SURE or c not in honest)]
    level, strong = 0, []
    scores = [v for _, v in ranked] + [0.0]
    for m in range(1, min(4, len(scores))):  # a leak may come with its own twins
        if scores[m - 1] < (0.85 if m == 1 else 0.95):
            break
        if 1 - scores[m] >= 4 * max(1 - scores[m - 1], 1e-3):
            level, strong = max(level, 2 if scores[m - 1] >= SURE else 1), [n for n, _ in ranked[:m]]
    # written down after the outcome: the lifeboat on the Titanic, and the number of the body
    filled = {c: k for c, _ in ranked if (k := _filled_for(t, c)) is not None}
    along = [c for c, _ in ranked if c not in filled and c not in strong and any(_changes_with(t, c, x) for x in filled)]
    groups = []
    for k in dict.fromkeys(filled.values()):
        names = [c for c in filled if filled[c] == k and c not in strong]
        groups += [[t.labels[k], all((t.y[_there(t, c)] == k).all() for c in names), names]] if names else []
    late = [
        (c, k, turned)
        for c, (k, v, turned) in t.afterwards.items()
        if t.k > 2 and v >= 0.9 and c in dict(ranked) and c not in [*strong, *filled, *along]
    ]
    late = late if len(late) <= 3 else []
    found = [*strong, *(c for *_, names in groups for c in names), *along, *(c for c, _, _ in late)]
    details = {
        "columns": [list(r) for r in everything[:3]],
        "found": found,
        "strong": strong,
        "filled": groups,
        "along": along,
        "late": None,
        "next": next(([c, v] for c, v in ranked if c not in found and v >= 0.7), None) if found else None,
        "maybe": [c for c in strong if t.told[c] < SURE and not (t.is_class and t.s.by_name[c].distinct <= t.k or _amount(t, c))]
        + [c for c, _, _ in late if _usual(t, c) >= 0 and not _amount(t, c)],
    }
    if late:
        c, k, turned = late[0]
        usual = _usual(t, c)
        same = [a for a, b, other in late if (b, other) == (k, turned) and (_usual(t, a) < 0) == (usual < 0)]
        text = None if usual < 0 else str(t.s.by_name[c].text(usual))
        details["late"] = {"class": t.labels[k], "turned": turned, "usual": text, "same": same}
    if found:
        details |= {"blank": len(strong) == 1 and strong[0] in filled, "with": t.score(), "without": t.score(without=found)}
        cost = details["with"] - details["without"]
        empty = filled or late and details["late"]["usual"] is None
        sure = empty and cost >= 10 or filled and max(t.told[c] for c in filled) >= 0.85
        level = 2 if sure else max(level, 1)
    return everything[0][1], details | {"level": level}


def _amount(t, name):
    """Nothing in nearly all rows, and an amount for one of the answers: the refund, the days in hospital afterwards."""
    c = t.s.by_name[name]
    return c.distinct > 10 and t.afterwards.get(name, (0, 0.0))[1] >= 0.85


def _there(t, name):
    c = t.s.by_name[name]
    return ~np.append(c.disguised, True)[c.codes[t.rows]]


def _usual(t, name):
    """The most common value among the rows with an answer. -1 is a blank."""
    return int(np.bincount(t.s.by_name[name].codes[t.rows] + 1).argmax()) - 1


def _filled_for(t, name):
    """The answer that this column is filled in for, when it is blank for nearly all the others."""
    there = _there(t, name)
    if not t.is_class or there.all() or there.sum() < 20:
        return None
    many = np.bincount(t.y[there], minlength=t.k)
    k = int(many.argmax())
    chance = there.sum() * (t.y != k).mean()  # so many of the others would be among them if it had nothing to do with the answer
    return k if chance >= 10 and there.sum() - many[k] <= 0.2 * chance else None


def _changes_with(t, name, other):
    """Has this column its usual value exactly where the other one is blank?"""
    return ((t.s.by_name[name].codes[t.rows] != _usual(t, name)) == _there(t, other)).mean() >= 0.99


def formula_leak(t: Target):
    """casual + registered = total. No column knows the answer alone, together they add up to it."""
    if t.is_class:
        return _any_of(t) or _pair_leak(t)
    cols = [c for c in t.others if c.is_number and not c.is_label and c.distinct > 2]
    cols = sorted(cols, key=lambda c: -t.told[c.name])
    # a strong part belongs to the sum, but a copy of the answer would hide it
    rest = [c for c in cols if c.name not in t.leaks]
    found = _formula(t, cols[:60]) if len(rest) < len(cols) else None
    return found if found and found[0] else _formula(t, rest[:60])


def _formula(t, cols):
    if len(cols) < 2:
        return None
    y, at = t.values[t.quick], t.rows[t.quick]
    for logs in (False, True):
        X = np.array([c.numbers()[at] for c in cols])
        there = np.isfinite(X).mean(1) >= 0.9
        if logs:
            there &= np.array([np.nanmin(x) > 0 if np.isfinite(x).any() else False for x in X])
        use = np.flatnonzero(there)
        if len(use) < 2 or logs and y.min() <= 0:
            continue
        ok = np.isfinite(X[use]).all(0)
        if ok.sum() < 30 + 3 * len(use):
            continue
        A, b = X[use][:, ok].T, y[ok]
        if logs:
            A, b = np.log(A), np.log(b)
        half = t.half[ok].astype(bool)
        if _fit(A, b, half)[0] < 0.999:
            continue
        kept = list(range(len(use)))  # take away what is not needed
        while len(kept) > 1:
            _, w = _fit(A[:, kept], b, half)
            size = np.abs(w[:-1]) * A[:, kept].std(0)
            fewer = [k for i, k in enumerate(kept) if i != size.argmin()]
            if _fit(A[:, fewer], b, half)[0] < 0.999:
                break
            kept = fewer
        if len(kept) < 2:
            return 0, {"columns": []}
        _, w = _fit(A[:, kept], b, None)
        names = [cols[use[k]].name for k in kept]
        return 1, {
            "columns": names,
            "found": names,
            "weights": [float(v) for v in w[:-1]],
            "rest": float(w[-1]),
            "logs": logs,
            "with": t.score(seeing=names),
            "without": t.score(without=names),
        }
    return 0, {"columns": []}


def _fit(A, b, half):
    """Least squares on one half; how much of the other half it explains, and the weights."""
    size, tall = np.maximum(np.abs(A).max(0), 1e-300), max(np.abs(b).max(), 1e-300)  # 1e300 squared is too much for a computer
    A, b = A / size, b / tall
    if half is None:
        half = np.ones(len(b), bool)
        z = half
    else:
        z = ~half
    mean, sd = A[half].mean(0), np.maximum(A[half].std(0), 1e-300)
    w = np.linalg.lstsq(np.c_[(A[half] - mean) / sd, np.ones(half.sum())], b[half], rcond=None)[0]
    guess = (A[z] - mean) / sd @ w[:-1] + w[-1]
    # judged without the worst rows: a few typing errors do not make a sum less of a sum
    off = np.sort((b[z] - guess) ** 2)[: max(1, int(0.98 * z.sum()))].sum()
    with np.errstate(over="ignore"):
        weights = np.r_[w[:-1] / sd / size, w[-1] - (mean / sd * w[:-1]).sum()] * tall
    return 1 - off / max(((b[z] - b[z].mean()) ** 2).sum(), 1e-300), weights


def _any_of(t):
    """A machine has failed as soon as one of the kinds of failure is set. Such flags are the answer taken apart, and none of them says
    much alone."""
    if t.k != 2:
        return None
    k = int(np.bincount(t.y).argmin())
    mine, sets = t.y == k, {}
    for c in t.others:
        if c.name in t.leaks or c.is_label or c.distinct > 20:
            continue
        on = t.s.by_name[c.name].codes[t.rows] != _usual(t, c.name)
        if on.sum() >= 5 and on.mean() <= 0.5 and mine[on].mean() >= 0.95:
            sets[c.name] = on
    names, covered = [], np.zeros(len(mine), bool)
    while sets:  # the one that adds most comes first
        best = max(sets, key=lambda c: (sets[c] & ~covered).sum())
        if (sets[best] & ~covered).sum() < 0.01 * mine.sum():
            break
        covered |= sets.pop(best)
        names.append(best)
    if len(names) < 2 or covered[mine].mean() < 0.9 or mine[covered].mean() < 0.95:
        return None
    exact = bool((covered <= mine).all())
    more = {"with": t.score(), "without": t.score(without=names)}
    return 1, {"columns": names, "found": names, "how": "any", "answer": t.labels[k], "exact": exact} | more


def _pair_leak(t):
    """paid = owed, or one flag against the other: two columns that only know the answer together."""
    cols = sorted((c for c in t.others if c.name not in t.leaks and not c.is_label), key=lambda c: -t.told[c.name])
    cols = cols[:40] + [c for c in cols[40:] if c.distinct <= 10][:40]  # two flags may say nothing at all when alone
    best = (0.0, None)
    at = t.rows[t.quick]
    X = {c.name: c.numbers()[at] for c in cols[:40] if c.is_number}
    for i, a in enumerate(cols):
        for b in cols[i + 1 :]:
            tries = []
            if a.name in X and b.name in X and a.distinct > 2 and b.distinct > 2:
                x, z = X[a.name], X[b.name]
                with np.errstate(invalid="ignore"):
                    tries.append((np.where(np.isfinite(x + z), np.sign(x - z) + 2, 0).astype(int), 4, "compare"))
            if (a.distinct + 1) * (b.distinct + 1) <= min(400, len(at) / 10):
                tries.append(((a.codes[at] + 1) * (b.distinct + 1) + b.codes[at] + 1, (a.distinct + 1) * (b.distinct + 1), "combine"))
            for code, size, how in tries:
                v = t.tell(code, size)
                if v > best[0] and 1 - max(t.told[a.name], t.told[b.name]) >= 5 * max(1 - v, 1e-3):
                    best = (v, (a.name, b.name, how))
    if best[0] < 0.97:
        return 0, {"columns": []}
    names = list(best[1][:2])
    return 1, {"columns": names, "found": names, "how": best[1][2], "score": best[0], "with": t.score(), "without": t.score(without=names)}


def _sameness(t, order):
    """Do neighbours in this order share the answer more often than chance? 0 is not at all, 1 is always."""
    y = t.y[order]
    if t.is_class:
        p = np.bincount(y) / len(y)
        chance = (p**2).sum()
        return float(max(0, ((y[1:] == y[:-1]).mean() - chance) / (1 - chance))) if chance < 0.999 else None
    return float(max(0, np.corrcoef(y[1:], y[:-1])[0, 1])) if y.std() > 0 else None


def sorted_answers(t):
    """Is the file sorted by the answer? Then the last 20% is not a fair exam. In the order of time it is the only fair one."""
    v = _sameness(t, np.arange(len(t.y)))
    if v is None:
        return None
    if v <= 0.3:
        return v, {}
    for c in t.others:
        when = dates_of(c)
        if when is not None and np.isfinite(when[t.rows]).mean() >= 0.95 and len(np.unique(when[t.rows])) >= 5:
            if abs(pd.Series(when[t.rows]).rank().corr(pd.Series(np.arange(len(t.y), dtype=float)))) >= 0.98:
                return v, {"along": c.name}
    return v, {"fair": t.score(), "cut": t.score(order=np.arange(len(t.y), dtype=float)), "number": not t.is_class}


def dates_of(c: Column):
    """The column as time: dates, years such as 2019 or 82, days written as 20240131, and seconds since 1970."""
    if c.dates:
        return c.scale()
    if not c.is_whole or c.distinct < 3:
        return None
    v = c.values[~c.disguised]
    if v.min() >= 19000101 and v.max() <= 21001231:
        day = (v % 100 >= 1) & (v % 100 <= 31) & (v // 100 % 100 >= 1) & (v // 100 % 100 <= 12)
        return c.numbers() if day.all() else None
    if any(3e8 * k <= v.min() and v.max() <= 4.2e9 * k for k in (1, 1000)) and SECONDS & set(words(c.name)):
        return c.numbers()
    long, short = v.min() >= 1500 and v.max() <= 2200, v.min() >= 40 and v.max() <= 99
    named = short and "year" in words(c.name) or long and any(x in c.name.casefold() for x in YEAR)
    return c.numbers() if named else None


SECONDS = {"timestamp", "time", "datetime", "date", "ts", "epoch", "unix", "utc", "created"}
YEAR = ("year", "yr", "yıl", "jahr", "año", "ano", "année")


def time_order(t):
    """The answer drifts with the date. Shuffled, a model learns from the future and is asked about the past."""
    best = None
    for c in t.others:
        when = dates_of(c)
        if when is None:
            continue
        when = when[t.rows]
        if np.isfinite(when).mean() < 0.8 or len(np.unique(when[np.isfinite(when)])) < 5:
            continue
        when = np.where(np.isfinite(when), when, np.nanmin(when))
        mix = np.random.default_rng(3).permutation(len(when))  # rows of the same day in random order
        v = _sameness(t, mix[np.argsort(when[mix], kind="stable")])
        if v is not None and (best is None or v > best[0]):
            best = (v, c.name, when)
    if best is None:
        return None
    if best[0] < 0.1:
        return 0.0, {"column": best[1]}
    chance = np.random.default_rng(4).random(len(t.rows))
    how = {"without": [best[1]], "seeing": [(best[1], "part")]}  # it may know the hour and the weekday, but not the day itself
    mixed, later = t.score(order=chance, **how), t.score(order=best[2], **how)
    c = t.s.by_name[best[1]]
    years = bool(
        c.dates is None and np.nanmax(c.values) <= 2200
    )  # the year in which a car was built is a part of the car, and no date of the sale
    return max(0.0, mixed - later), {"column": best[1], "mixed": mixed, "later": later, "years": years}


def same_group(t):
    """Several rows about the same patient. In a shuffled exam the model has already met everybody."""
    n, best = len(t.rows), None
    for c in t.others:
        if c.is_label or c.dates or c.distinct < 20 or c.is_number and not (c.is_whole and _is_id(c)):
            continue
        codes = c.codes[t.rows]
        g, size = np.unique(codes[codes >= 0], return_counts=True)
        if len(g) < 20 or size.sum() < 0.8 * n or not 1.3 <= size.mean() <= 100:
            continue
        frame = pd.DataFrame({"g": codes, "y": t.y})[codes >= 0]
        if t.is_class:
            same = frame.groupby(["g", "y"]).size()
            pairs = (size * (size - 1)).sum()
            chance = ((np.bincount(t.y) / n) ** 2).sum()
            alike = ((same * (same - 1)).sum() / max(pairs, 1) - chance) / max(1 - chance, 1e-9)
        else:
            alike = (
                1
                - frame.groupby("g").y.transform(lambda v: v - v.mean()).pow(2).sum() / max(((t.y - t.y.mean()) ** 2).sum(), 1e-12)
                - (len(g) - 1) / (n - 1)
            )
        if alike >= 0.15 and (best is None or alike > best[0]):
            best = (float(alike), c, len(g))
    if best is None:
        return None
    alike, c, groups = best
    who = c.codes[t.rows].astype(np.int64)
    who[who < 0] = c.distinct + np.arange((who < 0).sum())  # nobody knows who that was: each of them stands alone
    # what a model reaches that remembers whom it has met, against one that is only asked about new ones
    met, new = max(t.score(), 100 * t.told[c.name]), t.score(together=who, without=[c.name])
    return max(0.0, met - new), {"column": c.name, "groups": groups, "each": n / groups, "met": met, "new": new}


def _is_id(c):
    """A number that names somebody. Other numbers are measurements: rows of the same age are not the same person."""
    return bool(is_naming(c.name) or WHO.search(c.name))


def contradictions(t):
    """Rows that are equal in every column but have another answer. No model can get these right. A table with only a few different
    rows, such as treatment and sex, is a summary of groups and no exam with two solutions."""
    cols = [c for c in t.others if (c.name not in t.leaks or c.name in t.perhaps) and not c.is_label]
    if not cols:
        return None
    _, g = np.unique(t.s.row_keys(cols)[t.rows], return_inverse=True)
    n = len(t.rows)
    if n >= 10 * (g.max() + 1):
        return None
    if t.is_class:
        pairs = pd.Series(g.astype(np.int64) * t.k + t.y).value_counts()
        best = pairs.groupby(pairs.index // t.k).max().sum()
        value = 1 - share(best, n)
    else:
        rest = ((t.y - t.y.mean()) ** 2).sum()
        value = float(((t.y - (np.bincount(g, weights=t.y) / np.bincount(g))[g]) ** 2).sum() / rest) if rest else 0.0
        best = n - (pd.Series(t.y).groupby(g).transform("nunique") > 1).sum()
    clash = pd.Series(t.y).groupby(g).transform("nunique").to_numpy() > 1
    at = np.flatnonzero(clash)
    at = at[np.argsort(g[at], kind="stable")][:6]
    return value, {"rows": int(n - best), "ceiling": 1 - value, "at": [int(t.rows[i]) for i in at], "number": not t.is_class}


def wrong_answers(t):
    """Rows whose answer goes against everything the test model learnt from the other rows. suspect.py says when these are too many
    to be natural. A model that knows next to nothing has no say here."""
    if t.k > 30:
        return None
    said, seen = t.opinion
    y = t.y[t.pick][seen]
    known = points(said, np.ones(len(y), bool), y, t.k) if len(y) >= 30 else 0.0
    if known < BLIND:
        return 0.0, {"rows": 0, "of": len(y), "at": [], "says": [], "sees": "nothing"}
    if t.is_class:
        said = said / np.maximum(said.sum(1, keepdims=True), 1e-9)
        doubt, total = class_doubt(said, y), score(class_evidence(said, y, t.k), "class")
    else:
        doubt, total = np.abs(y - said[:, 0]), score(number_evidence(said[:, 0], y), "number")
    found = total > 0
    at = pointed(doubt, total, "class" if t.is_class else "number") if found else np.argsort(-doubt, kind="stable")[:10]
    at = at if found else at[doubt[at] >= (0.6 if t.is_class else 0.5)]
    rows = t.rows[t.pick[seen[at]]]

    def expected(i):
        if t.is_class:
            return t.labels[int(np.where(np.arange(t.k) == y[i], -1, said[i]).argmax())]
        return float(f"{np.quantile(t.values, np.clip(said[i, 0], 0, 1)):.3g}")

    details = {
        "rows": len(at) if found else 0,
        "of": len(y),
        "at": [int(i) for i in rows[:50]],
        "sees": "well" if known >= DIM else "little",
        "says": [[str(t.column.text(t.column.codes[r])), expected(i)] for i, r in zip(at[:3], rows[:3])],
    }
    return (share(t.weight[seen[at]].sum(), len(t.rows)) if found and len(at) else 0.0), details


def class_balance(t):
    """How far does a model get that always gives the same answer?"""
    if not t.is_class:
        return None
    many = np.bincount(t.y, minlength=t.k)
    top, low = int(many.argmax()), int(many.argmin())
    lazy, few = share(many[top], many.sum()), int(many[low])
    level = 2 if lazy >= 0.98 else 1 if lazy >= 0.9 or few < 10 else 0
    return lazy, {
        "usual": t.labels[top],
        "smallest": t.labels[low],
        "rows": few,
        "classes": t.k,
        "level": level,
        "rare": int((many < 10).sum()),
    }


def rows_per_column(t):
    cols = [c for c in t.others if not c.is_label]
    return (len(t.rows) / len(cols), {"rows": len(t.rows), "columns": len(cols)}) if cols else None


def unanswered_rows(t):
    k = int(t.s.n - len(t.rows))
    return share(k, t.s.n), {"rows": k, "at": [int(i) for i in np.setdiff1d(np.arange(t.s.n), t.rows)[:6]]}


def signal(t):
    """What the test model reaches. Near zero, the columns say nothing about the answer, unless they hold sentences: it cannot read those."""
    if all(c.is_label for c in t.others):  # nothing to learn from
        return None
    return t.score(), {"without": list(t.leaks), "prose": any(c.is_prose and c.name not in t.leaks for c in t.others)}


ANSWER = [
    answer_leak,
    formula_leak,
    known_too_late,
    same_group,
    time_order,
    sorted_answers,
    contradictions,
    wrong_answers,
    class_balance,
    rows_per_column,
    unanswered_rows,
    signal,
]
