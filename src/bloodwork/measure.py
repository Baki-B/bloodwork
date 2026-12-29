"""Runs every test that applies to the sample."""

from __future__ import annotations

import numpy as np

from .answer import ANSWER, SURE, Target, answer_leak, formula_leak
from .pair import PAIR
from .rules import broken_rules
from .sample import Sample
from .table import COLUMNS, TABLE, share


def measure(s: Sample, target=None, other: Sample | None = None):
    """Returns {test: (value, details)}."""
    out = {f.__name__: f(s) for f in TABLE + COLUMNS}
    said = {(f[0], v) for f in out["impossible_values"][1]["columns"] for v in f[5]}  # one finding for one value
    stray = [f for f in out["stray_values"][1]["columns"] if (f[0], f[5]) not in said]
    strays = out["stray_values"][1] | {"columns": stray}
    out["stray_values"] = sum(f[1] for f in stray + strays["scales"]) + strays["rows"], strays
    never = {f[0] for f in out["impossible_values"][1]["columns"] if (f[2] or 0) > 0}  # a year 0 is no year, whether left out or not
    zeros = [f for f in out["zero_blanks"][1]["columns"] if f[0] not in never]
    out["zero_blanks"] = share(sum(f[1] for f in zeros), s.n * len(s.columns)), {"columns": zeros}
    if target is not None:
        t = Target(s, target)
        if t.usable:
            for f in ANSWER:
                out[f.__name__] = found = f(t)
                if f in (answer_leak, formula_leak) and found:
                    t.leaks += [c for c in found[1].get("found", []) if c not in t.leaks]
                    t.perhaps = [c for c in t.perhaps if c not in found[1].get("found", [])]
                    t.perhaps += [c for c in found[1].get("found", []) if f is answer_leak and t.told[c] < SURE]
                if f is formula_leak and not (found and found[0]):
                    _honest(out.get("answer_leak"), t)
            out["twin_columns"] = _besides(out["twin_columns"], target)
            out["broken_rules"] = broken_rules(s, target)
            again = out["duplicate_rows"]
            if again and again[1]["copies"]:
                rows = s.row_keys([c for c in s.columns if not c.is_label])[t.rows]
                again[1].update(met=t.score(), new=t.score(together=rows))
    if other is not None:
        for f in PAIR:
            out[f.__name__] = f(s, other, target, out)
    return {k: v for k, v in out.items() if v is not None}


def _honest(leak, t):
    """A strong column that the model does not miss when it is gone: the others know as much, so there is no secret in it. That is no
    excuse for a column that says everything, or that has the shape of the answer, see there."""
    if not leak or not leak[1].get("maybe"):
        return
    d = leak[1]
    sure = [c for c in d["found"] if c not in d["maybe"]]
    rest = t.score(without=sure) if sure else d["with"]
    if rest - d["without"] < 3:
        t.leaks = [c for c in t.leaks if c not in d["maybe"]]
        t.perhaps = [c for c in t.perhaps if c not in d["maybe"]]
        late = d["late"] if d["late"] and not set(d["late"]["same"]) & set(d["maybe"]) else None
        d.update(found=sure, strong=[c for c in d["strong"] if c in sure], late=late, without=rest, level=d["level"] if sure else 0)


def _besides(twins, target):
    """A twin of the answer is a leak, and the answer tests say so already."""
    pairs = [([c for c in g if c != target], same) for g, same in zip(twins[1]["groups"], twins[1]["exact"])]
    pairs = [(g, same) for g, same in pairs if len(g) > 1]
    return sum(len(g) - 1 for g, _ in pairs), {"groups": [g for g, _ in pairs], "exact": [same for _, same in pairs]}


def plain(x):
    """Details hold numbers of numpy here and there; reports and JSON want plain ones."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [plain(v) for v in x]
    return x.item() if isinstance(x, np.generic) else x


def finite(x):
    """JSON knows no infinity and no NaN."""
    if isinstance(x, dict):
        return {k: finite(v) for k, v in x.items()}
    if isinstance(x, list):
        return [finite(v) for v in x]
    return None if isinstance(x, float) and not np.isfinite(x) else x
