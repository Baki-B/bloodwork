"""The built-in forest against the random forest of scikit-learn: same benchmark sets, same rows, same columns, same exam.

usage: python audit/run_forest.py"""

import warnings

import numpy as np
from corpus import pick
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import balanced_accuracy_score

from bloodwork.answer import Target
from bloodwork.sample import Sample

warnings.simplefilter("ignore")


def rival(t):
    """Every row is answered by the trees that never saw it. Categories as numbers, blanks far below everything else."""
    at = t.rows[t.pick]
    X = np.array([np.nan_to_num(c.numbers()[at], nan=-1e9) if c.is_number else c.codes[at] for c in t.others if not c.is_label]).T
    y = t.y[t.pick]
    if not t.is_class:
        return 100 * max(0, RandomForestRegressor(300, oob_score=True, random_state=0, n_jobs=-1, max_features=1 / 3).fit(X, y).oob_score_)
    model = RandomForestClassifier(300, oob_score=balanced_accuracy_score, class_weight="balanced", random_state=0, n_jobs=-1).fit(X, y)
    k = len(np.unique(y))
    return 100 * max(0, (model.oob_score_ - 1 / k) / (1 - 1 / k))


if __name__ == "__main__":
    out = []
    for d in pick()[1]:
        t = Target(Sample(d["frame"], raw=True), d["target"])
        if t.usable and 300 <= len(d["frame"]) <= 5000:
            out.append((t.score(), rival(t), d["name"]))
            print(f"{out[-1][2]:44}{out[-1][0]:6.0f}{out[-1][1]:6.0f}")
    ours, theirs = np.array([x[:2] for x in out]).T
    print(
        f"{len(out)} sets: bloodwork {ours.mean():.1f} points on average, scikit-learn {theirs.mean():.1f}, typical difference {np.median(abs(ours - theirs)):.1f}"
    )
