"""The line of pandas that repairs a finding, and a script with all of them."""

from __future__ import annotations

import re
from dataclasses import replace
from inspect import getsource

import numpy as np
import pandas as pd

from .files import stem
from .letters import unbreak
from .meaning import never_zero, outside
from .names import is_naming
from .nodata import blank_rows, names_again
from .personal import EMAIL
from .words import visible

# The order in which the steps make sense: first what is a value at all, then how it is written, then rows, then columns
ORDER = [
    "shifted",  # a part of mixed_columns, but nothing else makes sense before it
    "empty_cells",
    "disguised_blanks",
    "broken_letters",
    "mixed_columns",
    "date_trouble",
    "zero_blanks",
    "impossible_values",
    "spelling_variants",
    "duplicate_rows",
    "unanswered_rows",
    "answer_leak",
    "formula_leak",
    "known_too_late",
    "constant_columns",
    "twin_columns",
    "emptiest_column",
    "capped_values",
    "personal_data",
    "untidy_names",
]
LOOK = ["disguised_blanks", "zero_blanks", "known_too_late", "stray_values", "broken_rules", "contradictions", "wrong_answers"]
TRAIN = ["class_balance", "same_group", "time_order", "sorted_answers", "new_categories"]


PLACES = ("namibia", "america")  # what NA stands for among codes of countries and continents


def _plain(v):
    return int(v) if float(v).is_integer() else float(v)


def _as_numbers(c):
    """Does pandas read this column as numbers? Only when there is no word in it."""
    return bool(c.is_number and not c.written and not c.strangers and np.isfinite(c.values[c.disguised]).all())


def _each(columns, line, short=()):
    """One line for one column, a loop for several."""
    if len(columns) == 1:
        return line.replace("COLUMN", f"df[{columns[0]!r}]")
    names, more = _listed(columns, short)
    return f"for c in {names}:{more}\n    " + line.replace("COLUMN", "df[c]")


def _listed(names, short):
    """A list of columns, and a comment when a report has no room for all of them."""
    if short and len(names) > short[0] + 3:
        return repr(names[: short[0]]), f"  # {short[1].format(n=len(names) - short[0])}"
    return repr(names), ""


def reading(sample, codes=(), name=None):
    """The call that reads the file properly."""
    names = {
        "text": "df.columns = [str(c) for c in df.columns]",  # years, for example
        "new": f"df.columns = {list(sample.by_name)!r}",  # the same name twice
        None: "",
    }[sample.names]
    if sample.path is None:
        return names
    told = {**sample.told, **({"dtype": dict.fromkeys(codes, "str")} if codes else {})}
    file = repr(name or sample.name)
    file = f"ZipFile({file}).open({sample.inside!r})" if sample.inside else file  # pandas opens a zip file when nothing else is in it
    call = f"df = pd.{sample.reader}({file}" + "".join(f", {k}={v!r}" for k, v in told.items()) + ")"
    return "\n".join(x for x in (call, names) if x)


def _straight(s):
    """Puts the cells of shifted rows under their own names. These rows had words among the numbers, so all columns are text meanwhile."""
    names = [c.name for c in s.columns]
    starts = [(row, first + min(by, 0), by) for row, first, by in s.shifted]
    at = [row for row, _, _ in starts]
    called = at if s.index is None else [x.item() if isinstance(x, np.generic) else x for x in s.index[at]]
    named = s.index is None or s.index.is_unique and all(isinstance(x, (int, str)) for x in called)
    rows = [(label if named else row, names[k] if named else k, by) for label, (row, k, by) in zip(called, starts)]
    numbers = [c.name for c in s.columns[min(k for _, k, _ in starts) :] if c.typed or _as_numbers(c)]
    way = "loc" if named else "iloc"
    return "\n".join(
        [
            "df = df.astype(object)",
            f"for row, first, by in {rows!r}:",
            f"    df.{way}[row, first:] = df.{way}[row, first:].shift(by).to_numpy()",
            *([_each(numbers, "COLUMN = pd.to_numeric(COLUMN)")] if numbers else []),
            "df = df.infer_objects()",
        ]
    )


def _codes(r):
    """Columns that have to be read as text."""
    return [f[0] for f in r.details["columns"] if f[3] not in PLACES]


def _namibia(r, sample):
    """When every blank of the column was an NA, the letters can come back."""
    lands = [f[0] for f in r.details["columns"] if f[3] in PLACES and sample.by_name[f[0]].na == sample.by_name[f[0]].missing]
    return [_each(lands, "COLUMN = COLUMN.fillna('NA')")] if lands else []


def _tells(c, blank):
    """Does this column say already where another one is blank or cut off? Whoever does not smoke has no number of cigarettes."""
    both = np.array([np.bincount(c.codes[w] + 1, minlength=c.distinct + 1) for w in (blank, ~blank)])
    return both.min(0).sum() <= 0.01 * min(blank.sum(), (~blank).sum())


def _unseen(d, sample):
    """Would pandas miss some of the copies, because one says "Oslo" and the other "Oslo "?"""
    same = pd.DataFrame({i: c.codes for i, c in enumerate(sample.columns) if c.name not in d["ignored"]}).duplicated().to_numpy()
    return (same & ~blank_rows(sample) & ~names_again(sample)).sum() < d["rows"]


def _respell(name, changes, short):
    """Every change is written out, so that a reader can take out the one that he does not want."""
    pairs, x = [f"{a!r}: {b!r}" for a, b, *_ in changes], f"df[{name!r}]"
    line = f"{x} = {x}.replace({{{', '.join(pairs)}}})"
    if len(line) <= 120 or len(pairs) == 1:
        return line
    rows = [f"    {p}," for p in pairs]
    if short and len(rows) > short[0] + 3:
        rows[short[0] :] = [f"    # {short[1].format(n=len(rows) - short[0])}"]
    return "\n".join([f"{x} = {x}.replace({{", *rows, "})"])


def code(r, sample, target=None, gone=None, converted=False, short=()):
    """gone: columns that an earlier step already drops, so that all steps can be run one after the other.
    converted: an earlier step already turned "$0" into 0.
    short: how many lines are enough for a long list, and what to say about the others."""
    gone = set() if gone is None else gone
    d, t = r.details, r.test
    column = sample.by_name

    def drop(names):
        left = [c for c in dict.fromkeys(names) if c not in gone and c != target]
        gone.update(left)
        names, more = _listed(left, short)
        return f"df = df.drop(columns={names}){more}" if left else ""

    def look(at, names=None):
        how = sample.rows(at)
        if names is None:
            return f"df.{how}]"
        return f"df.{how}, {names!r}]" if how.startswith("loc") else f"df[{names!r}].{how}]"

    if t == "empty_cells":
        return "df = df.dropna(how='all')" if d["rows"] else ""
    if t == "emptiest_column":
        bad = [(c, v) for c, v in d["columns"] if v > r.limit and c not in gone and c != target]
        keep, blank, few = [], {c: column[c].codes < 0 for c, _ in bad}, [o for o in sample.columns if 2 <= o.distinct <= 10]
        for c, v in bad:  # blank in nearly the same rows as another one: one note is enough
            if v < 1 and not any((blank[k] & blank[c]).sum() >= 0.95 * max(blank[k].sum(), blank[c].sum()) for k in keep):
                if not any(o.name not in blank and o.name not in gone and _tells(o, blank[c]) for o in few):
                    keep.append(c)
        first = (
            ""
            if not keep
            else f"df[{keep[0] + '_known'!r}] = df[{keep[0]!r}].notna()"
            if len(keep) == 1
            else _each(keep, "df[c + '_known'] = COLUMN.notna()", short)
        )
        return "\n".join(x for x in (first, drop([c for c, _ in bad])) if x)
    if t == "disguised_blanks":
        groups = {}
        for f in d["columns"]:
            c = column[f[0]]
            as_number, numbers = c.is_number and not c.written, _as_numbers(c)
            marks = tuple(_plain(float(x)) for x in f[3]) if numbers else tuple(f[3])
            groups.setdefault((marks, as_number and not numbers and not c.strangers), []).append(c.name)
        return "\n".join(
            _each(names, f"COLUMN = {'pd.to_numeric(' * convert}COLUMN.mask(COLUMN.isin({list(marks)!r})){')' * convert}", short)
            for (marks, convert), names in groups.items()
        )
    if t == "zero_blanks":
        plain = [f[0] for f in d["columns"] if converted or _as_numbers(column[f[0]])]
        texts = [
            f"df[{f[0]!r}] = df[{f[0]!r}].mask(df[{f[0]!r}].isin({[c.text(i) for i in np.flatnonzero(c.values == 0)]!r}))"
            for f in d["columns"]
            if f[0] not in plain
            for c in [column[f[0]]]
        ]
        return "\n".join(([_each(plain, "COLUMN = COLUMN.mask(COLUMN == 0)", short)] if plain else []) + texts)
    if t == "impossible_values":
        out = []
        for name, kind, low, high, _, _, at, many in d["columns"]:
            c, x = column[name], f"df[{name!r}]"
            if many:
                continue
            if kind in ("count", "money"):  # -1 pieces may have been sent back
                out.append(look(at[:8], [name]))
                continue
            if kind == "future":
                now = "pd.Timestamp.now('UTC')" if c.dates.zoned else "pd.Timestamp.now()"
                out.append(f"{x} = {x}.mask(pd.to_datetime({x}, {c.dates.told}) > {now})")
                continue
            v = x if converted or _as_numbers(c) else f"pd.to_numeric({x}, errors='coerce')"
            fine = c.values[np.isfinite(c.values) & ~c.disguised & ~outside(c, low, high)]  # 100.0001 was let through as a rounding error
            low, high = None if low is None else min(low, fine.min()), None if high is None else max(high, fine.max())
            tests = ([f"({v} < {_plain(low)})"] if low is not None else []) + ([f"({v} > {_plain(high)})"] if high is not None else [])
            out.append(f"{x} = {x}.mask({' | '.join(tests) if len(tests) > 1 else tests[0][1:-1]})")
        return "\n".join(out)
    if t == "broken_rules":
        return "\n".join(look(x["at"][:8], x["columns"][:6]) for x in d["rules"][:3])
    if t == "known_too_late":
        return drop(d["found"] or d["asked"])
    if t == "duplicate_rows":
        those = f"subset=df.columns.difference({d['ignored']!r})" if d["ignored"] else ""
        if any(c.nested for c in sample.columns):  # pandas cannot compare lists
            return f"df = df[~df.astype(str).duplicated({those})]"
        if any(c.texts is not None and any(t != t.strip() for t in c.texts) for c in sample.columns) and _unseen(d, sample):
            tidy = "tidy = df.apply(lambda c: c.map(lambda x: x.strip() if isinstance(x, str) else x))"
            return f"{tidy}\ndf = df[~tidy.duplicated({those})]"
        return f"df = df.drop_duplicates({those})"
    if t == "constant_columns":
        return drop(d["columns"])
    if t == "twin_columns":
        twins = []
        for g in d["groups"]:
            left = [x for x in g if x not in gone and x != target]
            keep = [] if target in g else [x for x in left if not is_naming(x)][:1] or left[:1]  # the name of a drink, not its number
            twins += [x for x in left if x not in keep]
        return drop(twins)
    if t == "mixed_columns":
        out = [_straight(sample)] if any(f[1] == "shifted" for f in d["columns"]) else []
        out += [look(f[2]) for f in d["columns"] if f[1] == "short"]
        out += [f"df = df[df[{f[0]!r}].astype(str).str.strip() != {f[0].strip()!r}]" for f in d["columns"] if f[1] == "header"]
        plain, styles = [], {}
        for c in dict.fromkeys(column[f[0]] for f in d["columns"] if f[1] not in ("shifted", "short", "header", "units")):
            if c.written:
                brackets = any(str(x).lstrip().startswith("(") for x in c.texts[:2000])
                styles.setdefault((c.written, brackets, bool(c.strangers), c.strings), []).append(c.name)
            else:
                plain.append(c.name)
        if plain:
            out.append(_each(plain, "COLUMN = pd.to_numeric(COLUMN, errors='coerce')", short))
        for ((before, after, decimal), brackets, odd, strings), names in styles.items():
            x = "COLUMN" if strings else "COLUMN.astype(str)"
            if odd:  # "1 hr 34 min" among minutes holds two numbers and would become 134, and 12 lbs among kilograms would become 12
                signs = [f"(?:{re.escape(u)})?{s}" if u else "" for u, s in ((before, ""), (after, r"s?\.?"))]
                alike = r"(?i)[\s(-]*" + signs[0] + r"[\s-]*\d[\d.,'\s]*" + signs[1] + r"[\s)]*"
                alike = repr(alike) if '"' in alike else f'r"{alike}"'  # the signs are known units or plain words
                x += f".where({x}.str.fullmatch({alike}))"
            x += ".str.replace(r'^\\s*\\((.*)\\)', r'-\\1', regex=True)" if brackets else ""
            for unit in (before, after):
                x += f".str.replace({unit!r}, '', case=False, regex=False)" if "." in unit or "," in unit else ""
            x += f".str.replace(r'[^\\d{decimal}\\-]', '', regex=True)" + (".str.replace(',', '.')" if decimal == "," else "")
            out.append(_each(names, f"COLUMN = pd.to_numeric({x}, errors='coerce')", short))
        return "\n".join(out)
    if t == "codes_as_numbers":
        names = _codes(r)
        lines = [reading(sample, names)] if names and sample.path is not None else []
        return "\n".join(lines + _namibia(r, sample))
    if t == "date_trouble":
        names = [
            c
            for c in dict.fromkeys(f[0] for f in d["columns"] if f[1] != "excel")
            if len(column[c].dates.styles) == 1 or "Dec-24" not in column[c].dates.styles
        ]
        out = []
        for x, dates in ((f"df[{c!r}]", column[c].dates) for c in names):
            out.append(f"{x} = pd.to_datetime({x}, {dates.told})")
            if dates.century:
                out.append(f"{x} = {x}.mask({x} > pd.Timestamp.now(), {x} - pd.DateOffset(years=100))")
        return "\n".join(out)
    if t == "spelling_variants":
        short = (max(3, short[0] // len(d["columns"])), short[1]) if short else ()
        return "\n".join(_respell(name, changes, short) for name, changes, *_ in d["columns"])
    if t == "broken_letters":
        few = [_respell(f[0], list(f[4].items()), short) for f in d["columns"] if f[4]]
        many = [f[0] for f in d["columns"] if f[2] and not f[4]]
        if many:
            few += ["import re\n\n", getsource(unbreak), "", _each(many, "COLUMN = COLUMN.map(unbreak)")]
        return "\n".join(few)
    if t == "untidy_names":
        return "df.columns = [' '.join(c.split()) for c in df.columns]"
    if t == "stray_values":
        out = [f"df = df[df[{c!r}] != {text!r}]" for c, text, *_ in d["totals"]]
        out += [
            f"df.loc[df[{c!r}] {'<' if low else '>'} {float(f'{edge:.3g}'):g}, {c!r}] {'*' if low else '/'}= {factor:g}"
            for c, _, factor, low, edge, *_ in d["scales"]
        ]
        rows = sorted({i for f in d["columns"][:4] for i in f[4][:4]})
        return "\n".join(out + ([look(rows, [f[0] for f in d["columns"][:4]])] if rows else []))
    if t == "capped_values":
        out, others = [], [o for o in sample.columns if 2 <= o.distinct <= 10 and o.name not in gone]
        for c, v, _, end in d["columns"]:
            at = column[c].numbers() == v
            if c in gone or any(o.name != c and _tells(o, at) for o in others):
                continue
            x = f"df[{c!r}]" if converted or _as_numbers(column[c]) else f"pd.to_numeric(df[{c!r}], errors='coerce')"
            out.append(f"df[{c + '_cut'!r}] = {x} {'>=' if end == 'top' else '<='} {_plain(v)!r}")
        if short and len(out) > short[0] + 3:
            out[short[0] :] = [f"# {short[1].format(n=len(out) - short[0])}"]
        return "\n".join(out)
    if t == "personal_data":
        whole, inside = (
            [f[0] for f in d["columns"] if (f[1] == "inside") == x and f[0] not in gone and f[0] != target] for x in (False, True)
        )
        return "\n".join(
            ([_each(whole, "COLUMN = pd.factorize(COLUMN)[0]")] if whole else [])
            + ([_each(inside, f"COLUMN = COLUMN.str.replace(r'{EMAIL}', '(e-mail)', regex=True)")] if inside else [])
        )
    if t in ("answer_leak", "formula_leak"):
        return drop(d["found"])
    if t == "same_group":
        return (
            f"from sklearn.model_selection import GroupShuffleSplit\nlearn, exam = next(GroupShuffleSplit(test_size=0.2, random_state=0).split(df, groups=df[{d['column']!r}]))\n"
            "train, test = df.iloc[learn], df.iloc[exam]"
        )
    if t == "time_order":
        c = column[d["column"]]
        key = f", key=lambda x: pd.to_datetime(x, {c.dates.told})" if c.dates and not c.dates.rises else ""
        return f"df = df.sort_values({d['column']!r}{key})\ntrain, test = df[: int(0.8 * len(df))], df[int(0.8 * len(df)):]"
    if t == "sorted_answers":
        return "df = df.sample(frac=1, random_state=0)"
    if t in ("contradictions", "wrong_answers"):
        return look(d["at"][: 8 if t == "contradictions" else 20]) if d["at"] else ""
    if t == "class_balance":
        return "train_test_split(X, y, stratify=y)\nbalanced_accuracy_score(y_test, prediction)" if r.value >= 0.9 else ""
    if t == "unanswered_rows":
        c = column[target]
        marks = [_plain(v) for v in c.values[c.disguised]] if _as_numbers(c) else [str(c.text(i)) for i in np.flatnonzero(c.disguised)]
        return (f"df = df[~df[{target!r}].isin({marks!r})]\n" if marks else "") + f"df = df.dropna(subset=[{target!r}])"
    if t == "shared_rows":
        return (
            f"both = [c for c in train if c in test{f' and c != {target!r}' if target and not d['answered'] else ''}]\n"
            "test = test[~test[both].apply(tuple, axis=1).isin(train[both].apply(tuple, axis=1))]"
        )
    if t == "shared_groups":
        return f"train = train[~train[{d['column']!r}].isin(test[{d['column']!r}])]"
    if t == "time_overlap":
        c = d["column"]
        look = "pd.to_datetime({}[" + repr(c) + "]" + (f", {column[c].dates.told}" if column[c].dates else "") + ")"
        look = look if column[c].dates else "{}[" + repr(c) + "]"
        return f"train = train[{look.format('train')} < {look.format('test')}.min()]"
    if t == "new_categories":
        return "OneHotEncoder(handle_unknown='ignore')"
    return ""


def _apart(findings, sample):
    """(what the script does, what it leaves to the reader). A blood pressure of 0 was never measured. Whether a fare of 0 was, or
    whether 99999 means "unknown" or "as much or more", no program can say."""
    now, later = ({r.test: r for r in findings} for _ in range(2))
    for part, open_ in ((now, False), (later, True)):
        if "zero_blanks" in part:
            columns = [f for f in part["zero_blanks"].details["columns"] if never_zero(f[0]) != open_]
            part["zero_blanks"] = replace(part["zero_blanks"], details={"columns": columns})
        if "disguised_blanks" in part:
            columns = []
            for name, _, _, marks, much, limit in part["disguised_blanks"].details["columns"]:
                c, marks = sample.by_name[name], [m for m in marks if (m in limit) == open_]
                many = sum(int(c.counts[i]) for i in np.flatnonzero(c.disguised) if str(c.text(i)) in marks)
                if marks:
                    columns.append([name, marks[0], many, marks, much, limit if open_ else []])
            part["disguised_blanks"] = replace(part["disguised_blanks"], details={"columns": columns})
    if sample.shifted:
        r = now.pop("mixed_columns")
        for t, columns in (
            ("shifted", [f for f in r.details["columns"] if f[1] == "shifted"]),
            ("mixed_columns", [f for f in r.details["columns"] if f[1] != "shifted"]),
        ):
            if columns:
                now[t] = replace(r, details={"columns": columns})
    return now, later


def script(report, ui, tell):
    """All repairs in one file, in an order that works, each with the reason above it."""
    s, target = report.sample, report.target if report.usable else None
    found, later = _apart(report.findings, s)
    codes = _codes(found["codes_as_numbers"]) if "codes_as_numbers" in found else []

    def note(text):  # a name with a line break in it must not become a line of code
        return [f"# {visible(line)}" for line in _wrap(text)]

    libraries = ["from zipfile import ZipFile", ""] * bool(s.inside) + ["import pandas as pd", ""]
    out, gone = [*note(ui["script"].format(name=s.name)), *libraries], set()

    if "codes_as_numbers" in found:
        out += note(tell(found["codes_as_numbers"]))
    out += [reading(s, codes, s.path) or "# df is the table that was looked at"]
    out += [*(_namibia(found["codes_as_numbers"], s) if "codes_as_numbers" in found else []), ""]
    asked = (
        {"known_too_late"} if "known_too_late" in found and not found["known_too_late"].details["found"] else set()
    )  # a question is no reason to drop a column
    for t in ORDER:
        lines = code(found[t], s, target, gone, converted=True) if t in found and t not in asked else ""
        if lines:
            looks = ("df.loc[", "df.iloc[", "df[[")
            out += [*note(tell(found[t])), *(f"print({x})" if x.startswith(looks) else x for x in lines.split("\n")), ""]
    out += [f"df.to_csv({stem(s.name) + '.clean.csv'!r}, index=False)", ""]
    for tests, title in ((LOOK, ui["look"]), (TRAIN, ui["training"])):
        blocks = [
            (later[t], lines)
            for t in tests
            if t in later and (t != "known_too_late" or t in asked) and (lines := code(later[t], s, target, set(gone), converted=True))
        ]
        if blocks:
            out += [f"# {title}"] + [
                f"#   {x}".rstrip()
                for r, lines in blocks
                for x in [*map(visible, _wrap(tell(r))), *("    " + y for y in lines.split("\n")), ""]
            ]
    return "\n".join(out).rstrip("# \n") + "\n"


def _wrap(text, width=110):
    line, out = "", []
    for word in text.split():
        if line and len(line) + len(word) + 1 > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*out, line]
