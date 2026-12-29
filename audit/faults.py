"""Faults put into real data on purpose, in a known dose.

Every fault takes a frame of raw text and returns (frame, damaged column), or None when the table has no column it fits.
Column None means that the fault concerns the whole table. Columns that a fault adds are called zz_something. A dose
below 1 is a share of the rows, from 1 on it is a number of rows. The lists at the end say in which doses each fault is
given and which tests are allowed to find it."""

import re

import numpy as np
import pandas as pd

BLANK = {"", "NA", "NaN", "nan", "null", "NULL", "None", "N/A", "n/a"}


def nums(col):
    return pd.to_numeric(col.where(~col.isin(BLANK)), errors="coerce")


def measured(columns):
    """Without the numbers that are names, and without years: nobody can say that the id 101,000 is a slipped decimal point, or that
    the years of a table were cut off at 2012."""
    return [c for c in columns if not re.search(r"(?i)(^|[^a-z])(id|pid|code|no|number|year)$|[a-z](Id|ID)$|^[A-Z]+ID$", str(c))]


def number_columns(d, target=None, distinct=15, positive=False):
    out = []
    for c in d.columns:
        if c == target:
            continue
        x = nums(d[c])
        filled = ~d[c].isin(BLANK)
        if filled.sum() < 50 or x[filled].isna().any() or x.nunique() < distinct:
            continue
        if positive and not (x.min() > 0):
            continue
        if (x.dropna().diff().dropna() == 1).all():
            continue
        out.append(c)
    return out


def text_columns(d, target=None, most=60):
    out = []
    for c in d.columns:
        if c == target:
            continue
        t = d[c][~d[c].isin(BLANK)]
        if len(t) < 50 or not 2 <= t.nunique() <= most or nums(t).notna().mean() > 0.2 or not t.str.contains(r"[A-Za-z]{3}").mean() > 0.8:
            continue
        out.append(c)
    return out


def some(d, r, dose, col=None):
    """dose < 1: a share of the rows. dose >= 1: that many rows."""
    pool = np.arange(len(d)) if col is None else np.flatnonzero(~d[col].isin(BLANK).to_numpy())
    k = int(dose) if dose >= 1 else max(1, round(dose * len(pool)))
    return r.choice(pool, min(k, len(pool)), replace=False)


def put(d, rows, col, value):
    d = d.copy()
    v = d[col].to_numpy(dtype=object).copy()
    v[rows] = value
    d[col] = v
    return d


# ---- whole table
def blank_cells(d, r, dose, **k):
    c = r.choice(d.columns)
    return put(d, some(d, r, dose, c), c, ""), c


def mark_in_numbers(d, r, dose, **k):
    cs = number_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    return put(d, some(d, r, dose, c), c, r.choice(["?", "-", "n.a.", "unknown", "missing", ".", "*", "x", "N.D.", "not recorded"])), c


def mark_in_text(d, r, dose, **k):
    cs = text_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    return put(
        d, some(d, r, dose, c), c, r.choice(["?", "-", "n.a.", "unknown", "missing", ".", "Not Available", "NULL ", "no answer", "(blank)"])
    ), c


def code_999(d, r, dose, **k):
    cs = [c for c in number_columns(d) if nums(d[c]).abs().max() < 300]
    if not cs:
        return
    c = r.choice(cs)
    return put(d, some(d, r, dose, c), c, r.choice(["-999", "999", "9999", "-9999", "-99"])), c


def zero_for_blank(d, r, dose, **k):
    cs = [c for c in number_columns(d, distinct=20, positive=True) if nums(d[c]).min() > 0.25 * nums(d[c]).median()]
    if not cs:
        return
    c = r.choice(cs)
    return put(d, some(d, r, dose, c), c, "0"), c


def copied_rows(d, r, dose, **k):
    if d.duplicated().any():
        return
    e = pd.concat([d, d.iloc[some(d, r, dose)]])
    return e.iloc[r.permutation(len(e))].reset_index(drop=True), None


def one_typo_x100(d, r, dose, **k):
    """The decimal point slipped: 45 became 4500."""
    cs = [c for c in measured(number_columns(d, positive=True)) if (lambda x: x.max() < 5 * x.median())(nums(d[c]))]
    if not cs:
        return
    c = r.choice(cs)
    rows = some(d, r, dose, c)
    v = [f"{float(x) * 100:g}" for x in d[c].to_numpy()[rows]]
    return put(d, rows, c, v), c


# ---- columns
def constant(d, r, dose, **k):
    return d.assign(zz_source="web"), "zz_source"


def twin_code(d, r, dose, **k):
    cs = text_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    return d.assign(zz_code=(pd.factorize(d[c])[0] + 100).astype(str)), c


def twin_unit(d, r, dose, **k):
    cs = number_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    x = nums(d[c]) * 2.54
    return d.assign(zz_cm=[("" if np.isnan(v) else repr(round(v, 6))) for v in x]), c


def twin_rounded(d, r, dose, **k):
    """The same number, rounded: 12.3456 and 12.3."""
    cs = [c for c in number_columns(d, distinct=40) if (nums(d[c]) % 1 != 0).mean() > 0.5]
    if not cs:
        return
    c = r.choice(cs)
    x = nums(d[c])
    sd = x.std()
    p = max(0, int(np.ceil(-np.log10(sd / 30))) if sd > 0 else 0)
    y = x.round(p)
    if (y == x).mean() > 0.5:
        return
    return d.assign(zz_round=[("" if np.isnan(v) else f"{v:g}") for v in y]), c


def twin_almost(d, r, dose, **k):
    cs = text_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    e = d.assign(zz_copy=d[c])
    return put(e, some(d, r, dose, c), "zz_copy", r.choice(d[c].unique())), c


def word_in_numbers(d, r, dose, **k):
    cs = measured(number_columns(d))
    if not cs:
        return
    c = r.choice(cs)
    rows = some(d, r, dose, c)
    v = d[c].to_numpy()[rows]
    kind = r.integers(3)
    return put(d, rows, c, [["about ", "", "~"][kind] + x + ["", " kg", ""][kind] for x in v]), c


def money(d, r, dose, **k):
    cs = number_columns(d, positive=True)
    if not cs:
        return
    c = r.choice(cs)
    f = [lambda x: f"${x:,.2f}", lambda x: f"{x:g}%", lambda x: f"{x:g} TL", lambda x: f"{x:.2f}".replace(".", ","), lambda x: f"{x:g} kg"][
        r.integers(5)
    ]
    return d.assign(**{c: ["" if np.isnan(x) else f(x) for x in nums(d[c])]}), c


def spelling(d, r, dose, **k):
    cs = [c for c in text_columns(d) if d[c].str.lower().nunique() == d[c].nunique() and not d[c].str.endswith(" ").any()]
    if not cs:
        return
    c = r.choice(cs)
    rows = some(d, r, dose, c)
    v = d[c].to_numpy()[rows]
    f = [str.upper, lambda s: s + " ", str.swapcase, lambda s: " " + s][r.integers(4)]
    w = [f(x) for x in v]
    if all(a == b for a, b in zip(v, w)):
        return
    return put(d, rows, c, w), c


def misspelling(d, r, dose, **k):
    """Ankara became Ankraa: two letters swapped, always in the same way."""
    cs = [c for c in text_columns(d) if d[c].str.len().median() >= 6]
    if not cs:
        return
    c = r.choice(cs)
    common = d[c][~d[c].isin(BLANK)].value_counts().index[0]
    i = next((i for i in range(1, len(common) - 1) if common[i] != common[i + 1] and common[i : i + 2].isalpha()), None)
    if i is None or len(common) < 5:
        return
    pool = np.flatnonzero((d[c] == common).to_numpy())
    n = int(dose) if dose >= 1 else max(1, round(dose * len(pool)))
    return put(d, r.choice(pool, min(n, len(pool)), replace=False), c, common[:i] + common[i + 1] + common[i] + common[i + 2 :]), c


def broken_letters(d, r, dose, **k):
    cs = text_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    return put(d, some(d, r, dose, c), c, r.choice(["GÃ¼ney", "SÃ£o Paulo", "donâ€™t know", "MuÄŸla", "caf\ufffd"])), c


def lost_zeros(d, r, dose, **k):
    n = len(d)
    v = [f"{x:05d}" for x in r.integers(100, 99999, n)]
    return d.assign(zz_zip=v), "zz_zip"


def placeholder_date(d, r, dose, **k):
    n = len(d)
    day = pd.Timestamp("2016-01-01") + pd.to_timedelta(r.integers(0, 1400, n), unit="D")
    e = d.assign(zz_date=day.strftime("%Y-%m-%d"))
    return put(e, some(d, r, dose), "zz_date", r.choice(["1900-01-01", "1970-01-01", "9999-12-31"])), "zz_date"


def two_date_styles(d, r, dose, **k):
    n = len(d)
    day = pd.Timestamp("2016-01-01") + pd.to_timedelta(r.integers(0, 1400, n), unit="D")
    e = d.assign(zz_date=day.strftime("%Y-%m-%d"))
    rows = some(d, r, dose)
    return put(e, rows, "zz_date", day[rows].strftime(str(r.choice(["%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y"])))), "zz_date"


def capped(d, r, dose, **k):
    """Everything above a limit was written down as the limit, like house prices of 500,001."""
    cs = [c for c in measured(number_columns(d, distinct=60)) if nums(d[c]).value_counts().iloc[0] < 0.02 * len(d) and len(d) >= 300]
    if not cs:
        return
    c = r.choice(cs)
    x = nums(d[c])
    top = x.quantile(1 - dose)
    e = d.copy()
    e[c] = np.where(x > top, f"{top:g}", d[c])
    return e, c


def emails(d, r, dose, **k):
    return d.assign(
        zz_contact=[
            f"{a}.{b}@example.com" for a, b in zip(r.choice(["ada", "kim", "lee", "ana", "ali"], len(d)), r.integers(1, 10**6, len(d)))
        ]
    ), "zz_contact"


def email_in_text(d, r, dose, **k):
    cs = text_columns(d)
    if not cs:
        return
    c = r.choice(cs)
    rows = some(d, r, dose, c)
    return put(d, rows, c, [x + ", write to ada.kim@example.com" for x in d[c].to_numpy()[rows]]), c


def cards(d, r, dose, **k):
    def one():
        x = [4, *r.integers(0, 10, 14)]
        t = sum(sum(divmod(2 * int(v), 10)) if i % 2 == 0 else int(v) for i, v in enumerate(x))
        return "".join(map(str, x)) + str(-t % 10)

    return d.assign(zz_card=[one() for _ in range(len(d))]), "zz_card"


# ---- what a column means, and rules between columns
def impossible(d, r, dose, **k):
    """A value that cannot be, in a column whose name says what it holds: an age of 250, a month 13."""
    wrong = {
        "age": "250",
        "month": "13",
        "lat": "123.4",
        "latitude": "123.4",
        "percent": "140",
        "pct": "140",
        "price": "-12",
        "wage": "-12",
        "weight": "-70",
        "height": "-170",
        "year": "20107",
    }
    cs = [c for c in number_columns(d, distinct=10) if c.lower() in wrong and nums(d[c]).min() >= 0]
    if not cs:
        return
    c = r.choice(cs)
    return put(d, some(d, r, dose, c), c, wrong[c.lower()]), c


def end_before_start(d, r, dose, **k):
    start = pd.Timestamp("2016-01-01") + pd.to_timedelta(r.integers(0, 1400, len(d)), unit="D")
    end = start + pd.to_timedelta(r.integers(1, 60, len(d)), unit="D")
    a, b = start.strftime("%Y-%m-%d").to_numpy(dtype=object), end.strftime("%Y-%m-%d").to_numpy(dtype=object)
    rows = some(d, r, dose)
    a[rows], b[rows] = b[rows], a[rows].copy()
    return d.assign(zz_opened=a, zz_closed=b), "zz_opened"


def wrong_total(d, r, dose, **k):
    """Two digits of the total changed places."""
    net, tax = r.integers(100, 9000, len(d)), r.integers(10, 2000, len(d))
    total = [str(x) for x in net + tax]
    for i in some(d, r, dose):
        j = next((j for j in range(len(total[i]) - 1) if total[i][j] != total[i][j + 1] and total[i][j + 1] != "0"), None)
        if j is None:
            total[i] = str(int(total[i]) + 300)
        else:
            total[i] = total[i][:j] + total[i][j + 1] + total[i][j] + total[i][j + 2 :]
    return d.assign(zz_net=net.astype(str), zz_tax=tax.astype(str), zz_total=total), "zz_total"


def wrong_product(d, r, dose, **k):
    """A sum of money that is not price times pieces."""
    price, pieces = r.gamma(3, 8, len(d)).round(2) + 1, r.integers(1, 40, len(d))
    paid = (price * pieces).round(2)
    rows = some(d, r, dose)
    paid[rows] = (paid[rows] * r.choice([0.5, 0.8, 1.2, 1.5, 2, 10], len(rows))).round(2)
    return d.assign(zz_each=[f"{x:.2f}" for x in price], zz_pieces=pieces.astype(str), zz_paid=[f"{x:.2f}" for x in paid]), "zz_paid"


def wrong_group(d, r, dose, **k):
    """Every city lies in one region, except in a few rows."""
    cs = [c for c in text_columns(d, most=200) if (d[c].value_counts() >= 5).sum() >= 8 and d[c].value_counts().iloc[0] < 0.5 * len(d)]
    if not cs:
        return
    c = r.choice(cs)
    names = d[c].unique()
    region = dict(zip(names, r.choice(["North", "South", "East", "West", "Coast"], len(names))))
    v = np.array([region[x] for x in d[c]], dtype=object)
    often = np.flatnonzero(d[c].map(d[c].value_counts()).to_numpy() >= 11)
    if len(often) < 20:
        return
    rows = r.choice(often, min(len(often), int(dose) if dose >= 1 else max(1, round(dose * len(often)))), replace=False)
    v[rows] = [r.choice([x for x in ("North", "South", "East", "West", "Coast") if x != y]) for y in v[rows]]
    return d.assign(zz_region=v), "zz_region"


# ---- answer column (t is its name)
def flip(y, r, share):
    y = y.copy()
    k = r.random(len(y)) < share
    y[k] = r.permutation(y)[k]
    return y


def leak_copy(d, r, dose, t, kind):
    if kind == "class":
        y = pd.factorize(d[t])[0]
        return d.assign(zz_status=(flip(y, r, dose) * 7 + 3).astype(str)), "zz_status"
    x = nums(d[t])
    return d.assign(zz_status=[f"{v:.6g}" for v in x * 1.18 + r.normal(0, x.std() * dose, len(x))]), "zz_status"


def leak_after(d, r, dose, t, kind):
    """Filled in after the outcome: a number above zero for one class, zero for all others."""
    if kind != "class":
        return
    y = d[t].to_numpy()
    one = y == pd.Series(y).value_counts().index[-1]
    if one.sum() < 20:
        return
    one = flip(one, r, dose)
    return d.assign(zz_days=np.where(one, r.integers(1, 400, len(d)), 0).astype(str)), "zz_days"


def leak_blank(d, r, dose, t, kind):
    """The column says nothing, but it is only filled in for one class."""
    if kind != "class":
        return
    y = d[t].to_numpy()
    one = y == pd.Series(y).value_counts().index[-1]
    if one.sum() < 20:
        return
    one = flip(one, r, dose)
    return d.assign(zz_note=np.where(one, r.integers(1, 10**6, len(d)).astype(str), "")), "zz_note"


def leak_sum(d, r, dose, t, kind):
    """casual + registered = total."""
    if kind == "class":
        return
    x = nums(d[t])
    a = r.uniform(0.1, 0.9, len(x))
    return d.assign(zz_a=[repr(float(v)) for v in a * x], zz_b=[repr(float(v)) for v in (1 - a) * x]), "zz_a"


def leak_product(d, r, dose, t, kind):
    if kind == "class":
        return
    x = nums(d[t])
    if x.min() <= 0:
        return
    a = np.exp(r.normal(0, 1, len(x)))
    return d.assign(zz_price=[repr(float(v)) for v in x / a], zz_pieces=[repr(float(v)) for v in a]), "zz_price"


def leak_two_flags(d, r, dose, t, kind):
    """Neither of the two says anything alone. Together they are the answer."""
    if kind != "class":
        return
    y = pd.factorize(d[t])[0]
    if y.max() != 1:
        return
    a = r.integers(0, 2, len(y))
    return d.assign(zz_a=a.astype(str), zz_b=(a ^ flip(y, r, dose)).astype(str)), "zz_a"


def same_person(d, r, dose, t, kind):
    """Several rows per person, and a person keeps the answer. A random split then puts everybody in both halves."""
    if kind != "class" or len(d) < 200:
        return
    y = pd.factorize(d[t])[0]
    who = np.zeros(len(y), int)
    n = 0
    for k in range(y.max() + 1):
        rows = r.permutation(np.flatnonzero(y == k))
        g = np.arange(len(rows)) // int(dose)
        who[rows] = g + n
        n += g.max() + 1 if len(g) else 0
    code = r.permutation(n) + 10000
    return d.assign(zz_patient=[f"P{code[w]}" for w in who]), "zz_patient"


def contradicting(d, r, dose, t, kind):
    if kind != "class":
        return
    rows = some(d, r, dose)
    e = d.iloc[rows].copy()
    values = d[t].unique()
    e[t] = [r.choice(values[values != v]) for v in e[t]]
    e = pd.concat([d, e])
    return e.iloc[r.permutation(len(e))].reset_index(drop=True), None


def rare_class(d, r, dose, t, kind):
    if kind != "class":
        return
    c = d[t].value_counts()
    if len(c) != 2:
        return
    keep = max(3, round(dose * c.iloc[0]))
    few = np.flatnonzero((d[t] == c.index[1]).to_numpy())
    if len(few) <= keep:
        return
    out = r.choice(few, len(few) - keep, replace=False)
    return d.drop(index=out).reset_index(drop=True), None


def sorted_file(d, r, dose, t, kind):
    d = d.iloc[r.permutation(len(d))]
    key = nums(d[t]) if kind != "class" else pd.Series(pd.factorize(d[t])[0], index=d.index)
    return d.iloc[np.argsort(key.to_numpy(), kind="stable")].reset_index(drop=True), None


def few_rows(d, r, dose, t, kind):
    k = int(dose * (d.shape[1] - 1))
    if k >= len(d) or k < 40:
        return
    e = d.iloc[r.choice(len(d), k, replace=False)].reset_index(drop=True)
    return (e, None) if e[t].nunique() > 1 else None


def no_answer(d, r, dose, t, kind):
    return put(d, some(d, r, dose, t), t, r.choice(["", "?", "NA"])), None


def known_late(d, r, dose, t, kind):
    """Written down with the outcome, and only partly right: too weak to look like a copy of the answer, but its name gives it away."""
    if kind != "class":
        return
    y = pd.factorize(d[t])[0]
    return d.assign(zz_closing_reason=[f"r{v}" for v in flip(y, r, dose)]), "zz_closing_reason"


def wrong_numbers(d, r, dose, t, kind):
    """The answer is a number, and some rows got the number of another row."""
    if kind == "class":
        return
    rows = some(d, r, dose, t)
    return put(d, rows, t, r.choice(d[t].to_numpy(), len(rows))), None


def slipped_point(d, r, dose, t, kind):
    """The answer is a number, and in some rows the decimal point slipped."""
    if kind == "class" or nums(d[t]).min() < 0:
        return
    rows = some(d, r, dose, t)
    return put(d, rows, t, [f"{v * r.choice([10, 0.1]):.6g}" for v in nums(d[t]).to_numpy()[rows]]), None


def wrong_answers(d, r, dose, t, kind):
    if kind != "class":
        return
    rows = some(d, r, dose)
    values = d[t].unique()
    return put(d, rows, t, [r.choice(values[values != v]) for v in d[t].to_numpy()[rows]]), None


def time_order(d, r, dose, t, kind):
    """There is a date, and the answer drifts along with it."""
    x = nums(d[t]) if kind != "class" else pd.Series(pd.factorize(d[t])[0]).astype(float)
    order = np.argsort(np.argsort(x.rank().to_numpy() / len(x) + r.normal(0, dose, len(x))))
    day = pd.Timestamp("2018-01-01") + pd.to_timedelta(order * 3, unit="h")
    return d.assign(zz_when=day.strftime("%Y-%m-%d %H:%M")), "zz_when"


# ---- two files: (train, test) after a fair split
def shared(a, b, r, dose, t):
    rows = some(b, r, dose)
    b = b.reset_index(drop=True)
    e = a.iloc[r.choice(len(a), len(rows), replace=len(rows) > len(a))].reset_index(drop=True)
    b = b.drop(index=rows)
    return a, pd.concat([b, e]).reset_index(drop=True), None


def new_category(a, b, r, dose, t):
    cs = text_columns(a, t)
    if not cs:
        return
    c = r.choice(cs)
    return a, put(b, some(b, r, dose, c), c, "Brandnew"), c


def moved(a, b, r, dose, t):
    cs = number_columns(a, t)
    if not cs:
        return
    c = r.choice(cs)
    x = nums(b[c])
    sd = nums(a[c]).std()
    return a, b.assign(**{c: ["" if np.isnan(v) else f"{v:g}" for v in x + dose * sd]}), c


def other_unit(a, b, r, dose, t):
    cs = number_columns(a, t, positive=True)
    if not cs:
        return
    c = r.choice(cs)
    return a, b.assign(**{c: ["" if np.isnan(v) else f"{v:g}" for v in nums(b[c]) * 1000]}), c


def blank_in_test(a, b, r, dose, t):
    c = r.choice([c for c in a.columns if c != t])
    return a, put(b, some(b, r, dose, c), c, ""), c


def missing_column(a, b, r, dose, t):
    c = r.choice([c for c in a.columns if c != t])
    return a, b.drop(columns=c), c


def other_type(a, b, r, dose, t):
    cs = number_columns(a, t)
    if not cs:
        return
    c = r.choice(cs)
    return a, b.assign(**{c: "v" + b[c]}), c


def same_people(a, b, r, dose, t):
    """Several rows per person, and the split puts them on both sides."""
    if t is None or a[t].nunique() > 20:
        return
    d = pd.concat([a, b]).reset_index(drop=True)
    got = same_person(d, r, dose, t, "class")
    return None if got is None else (got[0][: len(a)], got[0][len(a) :].reset_index(drop=True), "zz_patient")


def the_future(a, b, r, dose, t):
    """The answer drifts with the date, and the split ignores the date."""
    if t is None:
        return
    d = pd.concat([a, b]).reset_index(drop=True)
    e, c = time_order(d, r, dose, t, "class" if d[t].nunique() <= 20 else "number")
    return e[: len(a)], e[len(a) :].reset_index(drop=True), c


def small_shifts(a, b, r, dose, t):
    """Every number column moves a little."""
    cs = [c for c in number_columns(a, t) if not (nums(a[c]) % 1 == 0).all()]
    if len(cs) < 4:
        return
    return a, b.assign(**{c: ["" if np.isnan(v) else f"{v:g}" for v in nums(b[c]) + dose * nums(a[c]).std()] for c in cs}), None


PLAIN = [
    ("blank_cells", blank_cells, [0.6, 0.95], {"emptiest_column"}),
    ("mark_in_numbers", mark_in_numbers, [1, 0.01, 0.1], {"disguised_blanks", "mixed_columns"}),
    ("mark_in_text", mark_in_text, [1, 0.01, 0.1], {"disguised_blanks"}),
    ("code_999", code_999, [1, 2, 0.01, 0.1], {"disguised_blanks", "stray_values", "impossible_values"}),
    ("zero_for_blank", zero_for_blank, [2, 0.01, 0.1], {"zero_blanks", "impossible_values"}),
    ("copied_rows", copied_rows, [0.01, 0.05, 0.2], {"duplicate_rows"}),
    ("one_typo_x100", one_typo_x100, [1, 3, 0.02], {"stray_values", "impossible_values", "broken_rules"}),
    ("constant", constant, [1], {"constant_columns"}),
    ("twin_code", twin_code, [1], {"twin_columns"}),
    ("twin_unit", twin_unit, [1], {"twin_columns"}),
    ("twin_rounded", twin_rounded, [1], {"twin_columns"}),
    ("twin_almost", twin_almost, [1, 0.01], {"twin_columns"}),
    ("word_in_numbers", word_in_numbers, [1, 0.05], {"mixed_columns"}),
    ("money", money, [1], {"mixed_columns"}),
    ("spelling", spelling, [1, 0.01, 0.1], {"spelling_variants"}),
    ("misspelling", misspelling, [1, 0.02], {"spelling_variants"}),
    ("broken_letters", broken_letters, [1, 0.05], {"broken_letters"}),
    ("lost_zeros", lost_zeros, [1], {"codes_as_numbers"}),
    ("placeholder_date", placeholder_date, [3, 0.05], {"disguised_blanks", "date_trouble"}),
    ("two_date_styles", two_date_styles, [3, 0.2], {"date_trouble", "mixed_columns"}),
    ("capped", capped, [0.03, 0.1], {"capped_values"}),
    ("emails", emails, [1], {"personal_data"}),
    ("email_in_text", email_in_text, [1, 0.05], {"personal_data"}),
    ("cards", cards, [1], {"personal_data"}),
    ("impossible", impossible, [1, 0.01], {"impossible_values", "disguised_blanks", "stray_values"}),
    ("end_before_start", end_before_start, [1, 0.01], {"broken_rules"}),
    ("wrong_total", wrong_total, [1, 0.01], {"broken_rules"}),
    ("wrong_product", wrong_product, [1, 0.01], {"broken_rules"}),
    ("wrong_group", wrong_group, [1, 0.01], {"broken_rules"}),
]
ANSWER = [
    ("leak_copy", leak_copy, [0, 0.02, 0.1], {"answer_leak"}),
    ("leak_after", leak_after, [0, 0.02, 0.1], {"answer_leak"}),
    ("leak_blank", leak_blank, [0, 0.02, 0.1], {"answer_leak"}),
    ("leak_sum", leak_sum, [0], {"answer_leak", "formula_leak"}),
    ("leak_product", leak_product, [0], {"answer_leak", "formula_leak"}),
    ("leak_two_flags", leak_two_flags, [0], {"answer_leak", "formula_leak"}),
    ("same_person", same_person, [3, 10], {"answer_leak", "same_group"}),
    ("contradicting", contradicting, [0.01, 0.1], {"contradictions"}),
    ("rare_class", rare_class, [0.05, 0.01], {"class_balance"}),
    ("sorted_file", sorted_file, [1], {"sorted_answers"}),
    ("few_rows", few_rows, [8, 4], {"rows_per_column"}),
    ("no_answer", no_answer, [1, 0.05], {"unanswered_rows"}),
    ("wrong_answers", wrong_answers, [0.02, 0.05, 0.1], {"wrong_answers"}),
    ("wrong_numbers", wrong_numbers, [0.02, 0.05, 0.1], {"wrong_answers"}),
    ("slipped_point", slipped_point, [0.02, 0.05], {"wrong_answers", "stray_values"}),
    ("known_late", known_late, [0.3, 0.5], {"known_too_late", "answer_leak"}),
    ("time_order", time_order, [0.1, 0.5], {"time_order", "answer_leak"}),
]
PAIR = [
    ("shared", shared, [1, 0.05], {"shared_rows"}),
    ("new_category", new_category, [1, 0.05], {"new_categories"}),
    ("moved", moved, [0.3, 1], {"drift"}),
    ("other_unit", other_unit, [1], {"drift"}),
    ("blank_in_test", blank_in_test, [0.5], {"drift"}),
    ("missing_column", missing_column, [1], {"unmatched_columns"}),
    ("other_type", other_type, [1], {"unmatched_columns"}),
    ("same_people", same_people, [3, 10], {"shared_groups"}),
    ("the_future", the_future, [0.1, 0.5], {"time_overlap"}),
    ("small_shifts", small_shifts, [0.25, 0.5], {"told_apart", "drift"}),
]
# What a fault brings along by its nature. These flags are neither a hit nor a false alarm.
CONSEQUENCES = {
    "blank_cells": {"empty_cells"},
    "twin_almost": {"broken_rules"},  # the copy goes with its original, except in a few rows
    "spelling": {"broken_rules"},  # the town goes with its region, except where the region is misspelt
    "misspelling": {"broken_rules"},
    "wrong_product": {"stray_values"},  # ten times too much
    "leak_copy": {"wrong_answers"},  # its noise stands against the answer
    "leak_after": {"wrong_answers"},
    "leak_blank": {"emptiest_column", "empty_cells", "wrong_answers"},
    "known_late": {"wrong_answers"},
    "contradicting": {"wrong_answers"},
    "rare_class": {"signal", "constant_columns"},
    "few_rows": {"class_balance", "signal", "constant_columns", "zero_blanks"},
    "no_answer": {"disguised_blanks"},
    "same_people": {"same_group", "answer_leak", "new_categories"},
    "the_future": {"time_order", "answer_leak"},
    "moved": {"told_apart"},
}
