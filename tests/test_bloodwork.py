"""Every fault is put into a clean table on purpose. Its own test must find it, and the other tests must stay quiet."""

import http.server
import json
import re
import subprocess
import sys
import threading
import warnings
import zipfile
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bloodwork import ask, check
from bloodwork.__main__ import main
from bloodwork.answer import dates_of
from bloodwork.demo import TARGET, table
from bloodwork.files import layout, stem
from bloodwork.judge import PANELS, WEIGHT, reference
from bloodwork.letters import unbreak
from bloodwork.names import words as words_of
from bloodwork.repair import code, reading
from bloodwork.sample import Sample
from bloodwork.words import NAMES, READ, SAY, UI, WHY, tell, why

N = 1000


def clean():
    r = np.random.default_rng(1)
    age, pay = r.normal(45, 12, N).round(1), r.gamma(5, 9000, N).round(0) + 5000
    city = r.choice(["Ankara", "Lagos", "Lisbon", "Seoul"], N)
    job = r.choice(["nurse", "driver", "teacher"], N)
    left = ((age - 45) / 12 + r.normal(0, 1.5, N) > 0.4).astype(int)
    return pd.DataFrame({"age": age, "pay": pay, "city": city, "job": job, "visits": r.poisson(9, N), "left": left})


def report_of(df, tmp_path, target="left", test=None):
    """Always through a real file: that is how people use it."""
    df.to_csv(tmp_path / "t.csv", index=False)
    if test is not None:
        test.to_csv(tmp_path / "x.csv", index=False)
        test = tmp_path / "x.csv"
    report = check(tmp_path / "t.csv", target, test)
    for lang in UI:
        report.lang = lang
        text = report.text()
        assert not any(f"{{{w}}}" in text for w in ("c", "v", "k", "n", "p", "q", "list", "rows", "pct", "a", "b"))
        assert "<table>" in report.html()
        compile(report.script(), "script", "exec")
    json.loads(report.json())
    report.lang = "en"
    return report


def flags(*args, **kw):
    return {r.test: r.level for r in report_of(*args, **kw).findings}


def test_healthy_data_has_no_findings(tmp_path):
    assert flags(clean(), tmp_path) == {}


def rows(d, k=20):
    return d.sample(k, random_state=0).index


def words(d, *columns):
    for c in columns:
        d[c] = d[c].astype(object)


def blank_column(d):
    d.loc[rows(d, 700), "pay"] = np.nan


def question_marks(d):
    words(d, "age")
    d.loc[rows(d), "age"] = "?"


def padded_blanks(d):
    words(d, "city")
    d.loc[rows(d), "city"] = "NA "


def minus_999(d):
    d.loc[rows(d), "visits"] = -999


def odd_negative(d):
    d.loc[rows(d), "visits"] = -200


def survey_codes(d):
    d.loc[rows(d, 30), "visits"] = [98] * 10 + [99] * 20


def placeholder_dates(d):
    d["day"] = pd.date_range("2020-01-01", periods=N).strftime("%Y-%m-%d").astype(object)
    d.loc[rows(d), "day"] = "1900-01-01"


def zeros(d):
    d.loc[rows(d), "pay"] = 0


def copies(d):
    d.iloc[500:700] = d.iloc[0:200].to_numpy()


def constant(d):
    d["country"] = "TR"


def twins(d):
    d["city_code"] = d["city"].map({"Ankara": 6, "Lagos": 1, "Lisbon": 2, "Seoul": 3})


def scaled_twin(d):
    d["pay_in_thousands"] = d["pay"] / 1000


def rounded_twin(d):
    d["age_in_years"] = d["age"].round()


def one_word(d):
    words(d, "pay")
    d.loc[3, "pay"] = "about 40000"


def money(d):
    d["pay"] = d["pay"].map("${:,.0f}".format)


def comma(d):
    d["age"] = d["age"].map(lambda x: f"{x:.1f}".replace(".", ","))


def units(d):
    d["pay"] = d["pay"].map("{:.0f} EUR".format)


def two_units(d):
    d["pay"] = [f"{x:.0f} EUR" if i % 3 else f"{x / 1000:.1f} k" for i, x in enumerate(d["pay"])]


def leading_zeros(d):
    d["zip"] = [f"{x:05}" for x in np.random.default_rng(0).integers(100, 99999, N)]


def two_styles(d):
    d["day"] = pd.date_range("2020-01-01", periods=N).strftime("%Y-%m-%d").astype(object)
    d.loc[rows(d), "day"] = "24/03/2021"


def spelling(d):
    d.loc[::9, "city"] = d.loc[::9, "city"].str.upper() + " "


def typing_error(d):
    d.loc[7, "city"] = "Lisbno"
    d.loc[rows(d[d.city == "Lisbno"], 1), "city"] = "Lisbno"


def broken(d):
    d["city"] = d["city"].replace("Lagos", "GÃ¼ney")


def space_in_name(d):
    d.columns = [" age" if c == "age" else c for c in d.columns]


def typo(d):
    d.loc[11, "pay"] *= 100


def impossible_age(d):
    d.loc[11, "age"] = 640


def month_13(d):
    d["month"] = np.random.default_rng(0).integers(1, 13, N)
    d.loc[rows(d, 3), "month"] = 13


def end_before_start(d):
    a = pd.date_range("2020-01-01", periods=N, freq="7h")
    d["opened"], d["closed"] = a, a + pd.to_timedelta(np.random.default_rng(0).integers(1, 90, N), unit="D")
    d.loc[[5, 9], ["opened", "closed"]] = d.loc[[5, 9], ["closed", "opened"]].to_numpy()


def wrong_total(d):
    r = np.random.default_rng(0)
    d["net"], d["tax"] = r.integers(100, 9000, N), r.integers(10, 2000, N)
    d["total"] = d.net + d.tax
    d.loc[[4, 8], "total"] += 270


def wrong_product(d):
    r = np.random.default_rng(0)
    d["each"], d["pieces"] = r.gamma(3, 8, N).round(2) + 1, r.integers(1, 40, N)
    d["paid"] = (d.each * d.pieces).round(2)
    d.loc[7, "paid"] *= 1.5


def wrong_region(d):
    r = np.random.default_rng(0)
    k = r.integers(0, 40, N)
    d["town"], d["region"] = [f"T{x}" for x in k], np.array(["North", "South", "East", "West"])[np.arange(40) % 4][k]
    d.loc[3, "region"] = "East" if d.region[3] != "East" else "West"


def late_name(d):
    r = np.random.default_rng(0)
    d["closing_reason"] = np.where(r.random(N) < 0.75, d["left"], 1 - d["left"])


def ceiling(d):
    d["pay"] = d["pay"].clip(upper=d["pay"].quantile(0.93))


def leak(d):
    d["exit_interview"] = np.where(d["left"] == 1, "done", "none")


def late_number(d):
    d["days_since_exit"] = np.where(d["left"] == 1, np.random.default_rng(0).integers(1, 90, N), 0)


def two_flags(d):
    a = np.random.default_rng(0).integers(0, 2, N)
    d["a"], d["b"] = a, a ^ d["left"]


def sorted_file(d):
    return d.sort_values("left")


def no_answer(d):
    words(d, "left")
    d.loc[::40, "left"] = None


def rare(d):
    return d.drop(d[d.left == 1].index[12:])


def put(fault, d):
    """Most faults are put into the table itself, some return a new one."""
    new = fault(d)
    return d if new is None else new


FAULTS = [
    (blank_column, {"emptiest_column"}),
    (question_marks, {"disguised_blanks"}),
    (padded_blanks, {"disguised_blanks"}),
    (minus_999, {"disguised_blanks"}),
    (odd_negative, {"disguised_blanks"}),
    (survey_codes, {"disguised_blanks"}),
    (placeholder_dates, {"disguised_blanks"}),
    (zeros, {"zero_blanks"}),
    (copies, {"duplicate_rows"}),
    (constant, {"constant_columns"}),
    (twins, {"twin_columns"}),
    (scaled_twin, {"twin_columns"}),
    (rounded_twin, {"twin_columns"}),
    (one_word, {"mixed_columns"}),
    (money, {"mixed_columns"}),
    (comma, {"mixed_columns"}),
    (units, {"mixed_columns"}),
    (two_units, {"mixed_columns"}),
    (leading_zeros, {"codes_as_numbers"}),
    (two_styles, {"date_trouble"}),
    (spelling, {"spelling_variants"}),
    (typing_error, {"spelling_variants"}),
    (broken, {"broken_letters"}),
    (space_in_name, {"untidy_names"}),
    (typo, {"stray_values"}),
    (impossible_age, {"impossible_values"}),
    (month_13, {"impossible_values"}),
    (end_before_start, {"broken_rules"}),
    (wrong_total, {"broken_rules"}),
    (wrong_product, {"broken_rules"}),
    (wrong_region, {"broken_rules"}),
    (late_name, {"known_too_late"}),
    (ceiling, {"capped_values"}),
    (leak, {"answer_leak"}),
    (late_number, {"answer_leak"}),
    (two_flags, {"formula_leak"}),
    (sorted_file, {"sorted_answers"}),
    (no_answer, {"unanswered_rows"}),
    (rare, {"class_balance"}),
]


@pytest.mark.parametrize("fault, expected", FAULTS, ids=lambda f: getattr(f, "__name__", ""))
def test_each_fault_is_found_and_nothing_else(fault, expected, tmp_path):
    d = clean()
    d = put(fault, d)
    assert set(flags(d, tmp_path)) - ({"signal"} if fault is rare else set()) == expected


KEEPS = {
    zeros,
    two_units,
    ceiling,
    sorted_file,
    typo,
    rare,
    end_before_start,
    wrong_total,
    wrong_product,
    wrong_region,
    late_name,
}  # these are for a person to decide, the code only marks or shows them


@pytest.mark.parametrize(
    "faults",
    [[f] for f, _ in FAULTS if f not in KEEPS] + [[leak, twins, constant, copies, money, leading_zeros, space_in_name, broken]],
    ids=lambda f: "+".join(x.__name__ for x in f),
)
def test_the_repair_script_repairs(faults, tmp_path, monkeypatch):
    d = clean()
    for fault in faults:
        d = put(fault, d)
    report = report_of(d, tmp_path)
    monkeypatch.chdir(tmp_path)
    exec(compile(report.script(), "script", "exec"), {})
    left = {r.test for r in check(tmp_path / "t.clean.csv", "left").findings}
    assert left - {"codes_as_numbers"} == set()  # the zeros are safe in the clean file, but the next reader has to know as well


def test_every_finding_has_words_and_the_shown_code_runs(tmp_path):
    for fault, _ in FAULTS:
        d = clean()
        d = put(fault, d)
        report = report_of(d, tmp_path)
        for r in report.findings:
            for lang in UI:
                assert len(tell(r, lang, "left")) >= 10
            lines = code(r, report.sample, "left")
            if lines and r.test not in ("class_balance", "codes_as_numbers", "same_group"):
                exec(lines, {"pd": pd, "df": pd.read_csv(tmp_path / "t.csv")})


def test_what_a_leak_is_worth(tmp_path):
    d = clean()
    leak(d)
    r = report_of(d, tmp_path)["answer_leak"]
    assert r.level == 2 and r.details["found"] == ["exit_interview"] and r.details["with"] > 95 and r.details["without"] < 50


def test_a_strong_honest_column_is_no_leak(tmp_path):
    r = np.random.default_rng(0)
    d = clean()
    for i in range(3):  # three columns that all know a lot: that is a good table, not a leak
        d[f"exam_{i}"] = (d["left"] * 3 + r.normal(0, 0.8, N)).round(3)
    assert "answer_leak" not in flags(d, tmp_path)


def test_a_column_of_unique_values_is_no_leak(tmp_path):
    d = clean()
    d["passport"] = [f"P{i:06}" for i in np.random.default_rng(0).permutation(N)]
    assert flags(d, tmp_path) == {}


def test_misspellings_and_words_that_only_look_alike():
    from bloodwork.table import _typos

    def typos(**words):
        return _typos({w.replace("_", " "): (k, w) for w, k in words.items()})

    assert typos(january=12, jnauary=1) == {"jnauary": "january"}
    assert typos(united_kingdom=900, united_kingdon=22) == {"united kingdon": "united_kingdom"}
    assert typos(best_chefs=300, bset_chefs=5) and typos(screening_1=40, srceening_1=2)
    assert not typos(bronze_age_IA=500, bronze_age_IB=3) and not typos(customer=400, customers=4) and not typos(model_1=300, model_2=1)
    assert not typos(inland=6551, island=5) and not typos(county=209, country=6) and typos(district=167, distict=2)


def test_copies_are_told_from_look_alikes():
    r = np.random.default_rng(0)
    few = pd.DataFrame(
        {"sex": r.choice(["m", "f"], N), "class": r.integers(1, 4, N), "children": r.poisson(1, N), "alone": r.integers(0, 2, N)}
    )
    natural = check(few)["duplicate_rows"]
    assert natural.value > 0.5 and natural.level == 0
    d = clean()
    copied = check(pd.concat([d, d.iloc[:3]]))["duplicate_rows"]
    assert copied.details["rows"] == 3 and copied.level == 1


def test_measurements_in_a_table_with_copies_are_no_twins():
    """The credit card fraud data: 28 unrelated columns, all nearly unique, and some rows copied."""
    d = pd.DataFrame(np.random.default_rng(0).normal(size=(N, 8)), columns=list("abcdefgh"))
    assert [x.test for x in check(pd.concat([d, d.iloc[:40]])).findings] == ["duplicate_rows"]


def test_long_numbers_stay_apart(tmp_path):
    d = clean().assign(tweet=[1234567890123456000 + i for i in range(N)])
    assert "duplicate_rows" not in flags(d[["tweet", "left"]].assign(left=1), tmp_path, target=None)
    d["tweet"] = d["tweet"].astype(object)
    d.loc[0, "tweet"] = None
    assert "codes_as_numbers" in flags(d, tmp_path)


def test_ordinary_numbers_are_no_blanks():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {
            "degrees": r.normal(11, 6, N).round(),
            "rating": r.integers(-2, 3, N),
            "balance": r.integers(-1, 60, N),
            "age": r.integers(18, 100, N),
            "price": r.choice([5, 9, 15, 29, 49, 99], N),
            "change": r.integers(-9, 10, N),
        }
    )
    assert check(d)["disguised_blanks"].value == 0


def test_long_tails_are_no_strays():
    found = 0
    for seed in range(20):
        r = np.random.default_rng(seed)
        d = pd.DataFrame({"income": r.lognormal(10, 1.2, 3000).round(), "town": (1000 * (1 + r.pareto(1.5, 3000))).round()})
        found += check(d)["stray_values"].value > 0
    assert found <= 1


def test_contradictions_give_the_ceiling():
    r = np.random.default_rng(0)
    d = pd.DataFrame({"a": r.integers(0, 12, N), "b": r.integers(0, 12, N), "y": r.integers(0, 2, N)})
    found = check(d, "y")["contradictions"]
    best = d.groupby(["a", "b"]).y.agg(lambda s: s.value_counts().iloc[0]).sum() / N
    assert found.details["ceiling"] == pytest.approx(best) and found.level == 2


def test_wrong_answers_are_pointed_at():
    r = np.random.default_rng(0)
    x = r.normal(size=(N, 4))
    y = (x[:, 0] + x[:, 1] > 0).astype(int)
    keep = np.abs(x[:, 0] + x[:, 1]) > 0.4
    d = pd.DataFrame(x[keep], columns=list("abcd")).assign(y=y[keep])
    wrong = d.sample(25, random_state=1).index
    d.loc[wrong, "y"] = 1 - d.loc[wrong, "y"]
    found = check(d, "y")["wrong_answers"]
    assert found.level == 1 and len(set(found.details["at"][:10]) & set(wrong)) >= 9 and len(set(found.details["at"]) & set(wrong)) >= 18
    d.loc[wrong, "y"] = 1 - d.loc[wrong, "y"]
    assert not check(d, "y")["wrong_answers"].level


def test_wrong_answers_when_the_answer_is_a_number():
    r = np.random.default_rng(0)
    x = r.normal(size=(N, 3))
    d = pd.DataFrame(x, columns=list("abc")).assign(price=np.exp(3 + x[:, 0] + 0.5 * x[:, 1] + r.normal(0, 0.2, N)).round(2))
    assert not check(d, "price")["wrong_answers"].level
    wrong = d.sample(40, random_state=1).index
    d.loc[wrong, "price"] = r.permutation(d.price.to_numpy())[:40]
    found = check(d, "price")["wrong_answers"]
    assert found.level == 1 and len(set(found.details["at"][:10]) & set(wrong)) >= 9 and isinstance(found.details["says"][0][1], float)
    d["price"] = r.permutation(d.price.to_numpy())  # nobody can tell wrong from right here, and the report says so
    assert check(d, "price")["wrong_answers"].details["sees"] == "nothing"


# ---------- what the columns mean ----------


def test_names_are_split_into_words():
    same = [words_of(x) for x in ("customer_id", "customerID", "Customer ID", "customer.id")]
    assert all(x == ["customer", "id"] for x in same)
    assert [words_of(x) for x in ("DOĞUM_TARİHİ", "pct female", "Alcohol%", "HTTPServer", "age5to14")] == [
        ["doğum", "tarihi"],
        ["pct", "female"],
        ["alcohol", "%"],
        ["http", "server"],
        ["age", "5", "to", "14"],
    ]


def test_a_name_counts_only_when_the_values_agree():
    r = np.random.default_rng(0)
    for name, values, count in (
        ("age", np.r_[r.integers(18, 90, N - 1), 250], 1),
        ("age", r.integers(200, 900, N), 0),
        ("wage", r.normal(1.5, 0.8, N), 0),
        ("price", np.r_[r.gamma(5, 10, N - 2) + 5, -20, -35], 2),
        ("price_change", np.r_[r.gamma(5, 10, N - 2) + 5, -20, -35], 0),
        ("lat", np.r_[r.uniform(30, 50, N - 1), 99.9], 0),
        ("latitude", np.r_[r.uniform(30, 50, N - 1), 99.9], 1),
        ("house age", np.r_[r.integers(1, 120, N - 1), 160], 0),
        ("NumWebVisitsMonth", np.r_[r.integers(1, 12, N - 2), 14, 20], 0),
        ("age_in_years", np.r_[r.integers(18, 90, N - 1), 250], 1),
        ("duration_hours", np.r_[r.integers(1, 24, N - 2), 30, 48], 0),
        ("pct_children", np.r_[r.uniform(5, 99, N - 1), 140], 1),
        ("year_born", np.r_[r.integers(1900, 2020, N - 1), 201], 1),
        ("year_born", np.r_[r.integers(1400, 2020, N - 1), 925], 0),
    ):
        assert check(pd.DataFrame({name: values, "x": r.normal(size=N)}))["impossible_values"].value == count, name


def test_a_column_that_runs_to_infinity():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {"start": r.integers(0, 90, N), "end": np.where(r.random(N) < 0.1, np.inf, r.integers(90, 200, N)), "x": r.normal(size=N)}
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        report = check(d)
        assert "199" in report.html() or "198" in report.html()
        assert '"end": ' in report.question() and "inf" not in report.question()


def test_how_the_columns_were_read():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {"pool_area": np.r_[np.zeros(N - 3), 300, 410, 520], "total_price_of_stay": r.integers(100, 900, N), "x": r.normal(size=N)}
    )
    page = check(d, notes={"x": {"known": "after", "means": "a score <b>"}}).html()
    assert (
        "nearly always 0" in page
        and "total_<wbr>price_<wbr>of_<wbr>stay" in page
        and "a score &lt;b&gt;" in page
        and "with the answer or later" in page
    )
    assert "neredeyse hep 0" in check(d, lang="tr").html()


def test_notes_that_speak_of_another_unit():
    r = np.random.default_rng(0)
    d = pd.DataFrame({"share": r.uniform(0, 100, N), "humidity": np.r_[r.uniform(20, 99, N - 3), 100.00001, 128, 140]})
    found = check(d, notes={"share": {"lowest": 0, "highest": 1}})
    lines = code(found["impossible_values"], found.sample)
    assert "another unit" in tell(found["impossible_values"], "en") and "share" not in lines  # a column is not blanked on such a word
    space = {"df": d.copy(), "pd": pd}
    exec(lines, space)
    assert space["df"].humidity.isna().sum() == 2 and space["df"].share.notna().all()  # and a rounding error stays


def rule(d, kind):
    r = check(d)["broken_rules"]
    return next((x for x in r.details["rules"] + r.details["kept"] if x["kind"] == kind), None), r


def test_an_order_by_coincidence_is_no_rule():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {
            "founded": pd.Timestamp("1990-01-01") + pd.to_timedelta(r.integers(0, 8900, N), unit="D"),
            "visited": pd.Timestamp("2014-01-01") + pd.to_timedelta(r.integers(0, 900, N), unit="D"),
            "x": r.normal(size=N),
        }
    )
    assert 0 < (d.founded > d.visited).sum() < 0.02 * N
    found = check(d)["broken_rules"]
    assert not found.level and not found.details["kept"]
    found = check(d.rename(columns={"founded": "birth_date"}))["broken_rules"]  # nobody is born after the visit
    assert found.value == (d.founded > d.visited).sum()


def test_one_finding_for_one_cell():
    r = np.random.default_rng(0)
    town = r.integers(0, 40, N)
    d = pd.DataFrame(
        {
            "year": r.integers(1990, 2020, N),
            "town": [f"T{x}" for x in town],
            "region": np.array(["North", "South", "East", "West"], dtype=object)[np.arange(40) % 4][town],
        }
    )
    d.loc[rows(d, 3), "year"], d.loc[rows(d, 6), "region"] = 0, "unknown"
    found = {r.test for r in check(d).findings}
    assert found == {"impossible_values", "disguised_blanks"}  # no suspicious zeros, and "unknown" is no other region


def test_rules_that_the_table_keeps():
    r = np.random.default_rng(0)
    height, weight = r.normal(1.7, 0.1, N).round(2), r.normal(75, 12, N).round(1)
    d = pd.DataFrame({"weight": weight, "height": height, "bmi": (weight / height**2).round(1), "note": r.normal(size=N)})
    found, whole = rule(d, "product")
    assert (
        found["columns"][0] == "bmi"
        and dict(zip(found["columns"][1:], found["weights"])) == {"weight": 1, "height": -2}
        and not whole.level
    )  # rounding breaks no rule
    d.loc[17, "bmi"] = 51.2
    found, whole = rule(d, "product")
    assert found["at"] == [17] and whole.level == 1 and found["should"] == pytest.approx(weight[17] / height[17] ** 2)
    d = pd.DataFrame({"a": r.integers(0, 50, N), "b": r.integers(0, 90, N), "c": r.poisson(3, N)}).assign(total=lambda x: x.a + x.b + x.c)
    d.loc[[3, 8], "total"] += [5, -4]
    found, whole = rule(d, "sum")
    assert found["columns"][0] == "total" and set(found["columns"][1:]) == set("abc") and found["at"] == [3, 8]
    share = pd.DataFrame(r.dirichlet((3, 4, 5), N) * 100, columns=list("abc")).assign(size=r.integers(100, 900, N))
    share = share.assign(both=share.a + share.b).round()  # whole percentages, rounded one by one
    assert not check(share)["broken_rules"].level
    low = r.normal(10, 5, N).round(1)
    d = pd.DataFrame({"temp_min": low, "temp_max": low + r.gamma(3, 2, N).round(1) + 0.1})
    d.loc[5, ["temp_min", "temp_max"]] = [21.0, 12.5]
    found, whole = rule(d, "order")
    assert found["columns"] == ["temp_min", "temp_max"] and found["at"] == [5]


def test_a_column_that_decides_another():
    r = np.random.default_rng(0)
    town = r.integers(0, 30, N)
    d = pd.DataFrame({"town": [f"town {x}" for x in town], "land": np.array(["A", "B", "C"])[town % 3]})
    assert rule(d, "decides")[0]["columns"] == ["town", "land"] and not check(d)["broken_rules"].level
    d.loc[[2, 40], "land"] = ["Z", "Q"]
    found, whole = rule(d, "decides")
    assert found["at"] == [2, 40] and found["should"] == "ABC"[town[2] % 3]
    d["land"] = np.where(r.random(N) < 0.2, r.choice(list("ABC"), N), d.land)  # mostly is not nearly always
    assert rule(d, "decides")[0] is None


def test_the_question_gives_no_row_away(tmp_path):
    d = clean().assign(
        name=[f"Person {i}" for i in range(N)], mail=[f"p{i}@example.com" for i in range(N)], rare=["usual"] * (N - 1) + ["Ada Lovelace"]
    )
    d.loc[0, "pay"] = 987654
    text = ask(d, "left")
    assert all(f'"{c}"' in text for c in d.columns) and "Ankara" in text and "before" in text
    assert not any(x in text for x in ("Person 1", "example.com", "Ada Lovelace", "987654", "990000"))
    assert "known" not in ask(d.drop(columns="left")) and "Sütunlar" in ask(d, "left", "tr")


ANSWER = """Sure! Here is what I think:
```json
{"age": {"known": "before", "lowest": 18, "highest": 70, "means": "age in years"}, "Exit Interview": {"known": "AFTER", "lowest": null}, "salary": {"known": "before"},}
```
Tell me if you need more."""


def test_notes_teach_the_columns(tmp_path):
    d = clean()
    leak(d)
    d.loc[[1, 2], "age"] = [12, 88]
    before = check(d, "left", notes={"exit_interview": {"known": "before"}})
    assert not before["answer_leak"].level and before["answer_leak"].value > 0.99  # strong, but known in time
    (tmp_path / "notes.txt").write_text(ANSWER, encoding="utf-8")
    for notes in (ANSWER, tmp_path / "notes.txt", str(tmp_path / "notes.txt")):
        r = check(d, "left", notes=notes)
        assert r["known_too_late"].level == 2 and r["known_too_late"].details["found"] == ["exit_interview"] and not r["answer_leak"].level
        assert r["signal"].value < 60 and r.unknown == ["salary"] and "salary" in r.text()
        assert {f[0]: f[4] for f in r["impossible_values"].details["columns"]}[
            "age"
        ] >= 2 and "drop(columns=['exit_interview'])" in r.script()
        assert "age in years" in r.html() and json.loads(r.json())["read"][0]["means"] == "age in years"
    for bad in ('{"age": 5}', '{"age": {"lowest": 0}', "no such file.json"):
        with pytest.raises((ValueError, FileNotFoundError)):
            check(d, "left", notes=bad)


def test_a_question_goes_away_once_it_is_answered():
    d = clean()
    late_name(d)
    asked = check(d, "left")["known_too_late"]
    assert asked.level == 1 and asked.details["asked"] == ["closing_reason"] and asked.details["with"] - asked.details["without"] >= 10
    assert not check(d, "left", notes={"closing_reason": {"known": "before"}})["known_too_late"].level
    assert check(d, "left", notes={"closing_reason": {"known": "after"}})["known_too_late"].details["found"] == ["closing_reason"]


def test_the_answer_as_a_sum_and_as_a_product():
    r = np.random.default_rng(0)
    a, b, c = r.gamma(3, 10, N), r.gamma(3, 20, N), r.normal(size=N)
    d = pd.DataFrame({"casual": a, "registered": b, "wind": c, "rides": a + b})
    found = check(d, "rides")["formula_leak"]
    assert (
        found.level == 2
        and set(found.details["found"]) == {"casual", "registered"}
        and "rides = registered + casual" in tell(found, "en", "rides")
    )
    d["rides"] = a * b
    assert "rides = " in tell(check(d, "rides")["formula_leak"], "tr", "rides")
    d["rides"] = a + b + r.normal(0, 15, N)
    assert check(d, "rides")["formula_leak"].level == 0


def test_units_beside_the_number():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {
            "rooms": [f"{x} room" + "s" * int(x > 1) for x in r.integers(1, 6, N)],
            "minutes": [f"{x} min" for x in r.integers(50, 180, N - 2)] + ["1 hr 34 min", "2 hr 5 min"],
            "street": [f"{x} {r.choice(['Main St', 'Elm St', 'Oak Rd', 'High St', 'Park Av'])}" for x in r.integers(1, 99, N)],
        }
    )
    report = check(d)
    rooms, minutes, street = report.sample.columns
    assert (
        rooms.is_number
        and minutes.is_number
        and not street.is_number
        and not street.units
        and minutes.strangers == ["1 hr 34 min", "2 hr 5 min"]
    )
    space = {"df": d.copy(), "pd": pd}
    exec(code(report["mixed_columns"], report.sample), space)
    assert space["df"].minutes.isna().sum() == 2 and space["df"].rooms.max() == 5  # and not 134 minutes


@pytest.mark.parametrize(
    "values, number, units",
    [
        (["1 kg", "2 kg", "5 lbs", "20 lbs"], False, True),
        (["90 min", "101 min", "1 Season", "2 Seasons"], False, True),
        (["€1.2M", "€3.4M", "€900K", "€750K"], False, True),
        (["1Story", "2Story", "1.5Fin", "2.5Unf"], False, False),
        (["1st", "2nd", "3rd", "4th"], False, False),
        (["3ar", "3br", "3cr", "5ar"], False, False),
        (["38 S", "40 M", "42 L", "44 M"], False, False),
        (["2:Med", "1:Sm", "3:Lg", "4:Xl"], False, False),
        (["0_no", "0_no", "0_no", "0_no"], False, False),
        (["5'4\"", "5'11\"", "6'0\"", "6'2\""], False, False),
        (["6' 0\"", "5' 9\"", "5' 10\"", "6' 1\""], False, False),
        (['71"', '72"', '70"', '68"'], True, False),
        (["10,000+", "500+", "1,000+", "50+"], True, False),
        (["1'200'000", "3'400'000", "900'000", "12'000"], True, False),
        (["155 lbs.", "170 lbs.", "135 lbs.", "120 lbs."], True, False),
    ],
    ids=lambda v: v[0] if isinstance(v, list) else "",
)
def test_what_may_stand_behind_a_number(values, number, units):
    c = Sample(pd.DataFrame({"a": np.random.default_rng(0).choice(values, 200)})).columns[0]
    assert (c.is_number, bool(c.units)) == (number, units)


def test_the_same_people_on_both_sides():
    r = np.random.default_rng(0)
    who = np.repeat(np.arange(120), 8)
    looks = r.normal(size=(120, 6))
    d = pd.DataFrame(looks[who] + r.normal(0, 0.05, (960, 6)), columns=list("abcdef")).assign(
        patient=[f"P{i:03}" for i in who], ill=r.integers(0, 2, 120)[who]
    )
    found = check(d.sample(frac=1, random_state=0), "ill")["same_group"]
    assert found.level == 2 and found.details["column"] == "patient" and found.details["met"] > 90 and found.details["new"] < 40


def test_the_code_that_keeps_people_apart():
    pytest.importorskip("sklearn")
    r = np.random.default_rng(0)
    who = np.repeat(np.arange(100), 10)
    d = pd.DataFrame({"patient": [f"P{i}" for i in who], "a": r.normal(size=N), "y": r.integers(0, 2, 100)[who]})
    report = check(d, "y")
    space = {"df": d}
    exec(code(report["same_group"], report.sample, "y"), space)
    assert len(space["train"]) and len(space["test"]) and not set(space["train"].patient) & set(space["test"].patient)


def test_asked_about_the_future():
    r = np.random.default_rng(0)
    t = np.arange(N)
    d = pd.DataFrame(
        {
            "day": pd.date_range("2020-01-01", periods=N).strftime("%d/%m/%Y"),
            "sales": 100 + 0.5 * t + r.normal(0, 5, N),
            "stock": 80 + 0.5 * t + r.normal(0, 90, N),
            "staff": 9 + 0.1 * t + r.normal(0, 20, N),
        }
    )
    d = d.sample(frac=1, random_state=0)
    assert check(d, "sales")["time_order"].level == 2


def test_no_signal():
    r = np.random.default_rng(0)
    d = pd.DataFrame(r.normal(size=(N, 4)), columns=list("abcd")).assign(y=r.integers(0, 2, N))
    assert [x.test for x in check(d, "y").findings] == ["signal"]


def test_two_files(tmp_path):
    d = clean()
    a, b = d.iloc[:700].copy(), d.iloc[700:].copy()
    assert flags(a, tmp_path, test=b) == {}
    assert set(flags(a, tmp_path, test=pd.concat([b, a.iloc[:100]]))) == {"shared_rows"}
    c = b.copy()
    c.loc[c.index[:20], "city"] = "Tokyo"
    assert set(flags(a, tmp_path, test=c)) == {"new_categories"}
    assert set(flags(a, tmp_path, test=b.assign(age=b.age + 15))) == {"drift"}
    c = b.copy()
    c.loc[c.index[::2], "pay"] = np.nan
    assert set(flags(a, tmp_path, test=c)) == {"drift"}
    assert set(flags(a, tmp_path, test=b.drop(columns=["pay", "left"]))) == {"unmatched_columns"}
    assert set(flags(a, tmp_path, test=b.assign(visits="v" + b.visits.astype(str)))) == {"unmatched_columns"}
    # no column has moved, but they no longer go together: pay follows age in one file and not in the other
    a, b = a.assign(pay=(a.age * 900).round()), b.assign(pay=(b.age.sample(frac=1, random_state=0) * 900).round().to_numpy())
    assert "told_apart" in flags(a, tmp_path, test=b) and "drift" not in flags(a, tmp_path, test=b)


def test_the_same_people_and_the_future_in_both_files():
    r = np.random.default_rng(0)
    who = np.repeat(np.arange(200), 5)
    d = pd.DataFrame(
        {"patient": [f"P{i}" for i in who], "a": r.normal(size=N), "b": r.normal(size=200)[who], "y": r.integers(0, 2, 200)[who]}
    ).sample(frac=1, random_state=1)
    report = check(d[:700].reset_index(drop=True), "y", d[700:].reset_index(drop=True))
    assert report["shared_groups"].level and report["shared_groups"].value > 0.9
    train, test = d[:700], d[700:]
    space = {"train": train, "test": test}
    exec(code(report["shared_groups"], report.sample), space)
    assert not set(space["train"].patient) & set(test.patient)
    cut = d[d.patient < "P5"], d[d.patient >= "P5"]
    assert "shared_groups" not in {x.test for x in check(*(cut[0], "y", cut[1])).findings}

    t = np.arange(N)
    d = pd.DataFrame(
        {
            "day": pd.date_range("2020-01-01", periods=N).strftime("%Y-%m-%d"),
            "a": r.normal(size=N),
            "price": 0.05 * t + r.normal(0, 4, N),
            "stock": 80 + 0.5 * t + r.normal(0, 90, N),
            "staff": 9 + 0.1 * t + r.normal(0, 20, N),
        }
    )
    mixed = d.sample(frac=1, random_state=1)
    report = check(mixed[:700].reset_index(drop=True), "price", mixed[700:].reset_index(drop=True))
    assert report["time_overlap"].level and 0.4 < report["time_overlap"].value < 0.6
    space = {"train": mixed[:700], "test": mixed[900:], "pd": pd}
    exec(code(report["time_overlap"], report.sample), space)
    assert space["train"].day.max() < mixed[900:].day.min()
    assert check(d[:700], "price", d[700:].reset_index(drop=True))["time_overlap"].value == 0


def test_personal_data(tmp_path):
    from bloodwork.personal import card, iban, national

    assert card("4111 1111 1111 1111") and not card("4111 1111 1111 1112")  # the numbers payment firms give out for trying
    assert iban("GB82 WEST 1234 5698 7654 32") and not iban("GB82 WEST 1234 5698 7654 33")
    assert national("10000000146") and not national("10000000147")  # examples from public documents
    d = clean()
    d["contact"] = [f"person{i}@example.com" for i in range(N)]
    d["note"] = np.where(np.arange(N) % 100 == 0, "write to me at someone@example.org, thanks", "fine")
    report = report_of(d, tmp_path)
    assert {r.test for r in report.findings} == {"personal_data"} and [f[:2] for f in report["personal_data"].details["columns"]] == [
        ["contact", "email"],
        ["note", "inside"],
    ]
    space = {"pd": pd, "df": d}
    exec(code(report["personal_data"], report.sample), space)
    assert "@" not in space["df"].to_csv() and space["df"].contact.nunique() == N


@pytest.mark.parametrize(
    "name, write",
    [
        ("semi.csv", lambda d, p: d.to_csv(p, index=False, sep=";")),
        ("t.tsv", lambda d, p: d.to_csv(p, index=False, sep="\t")),
        ("w.csv", lambda d, p: d.to_csv(p, index=False, encoding="utf-16")),
        ("w2.csv", lambda d, p: d.to_csv(p, index=False, encoding="utf-16-le")),
        ("tr.csv", lambda d, p: d.assign(city="Muğla").to_csv(p, index=False, encoding="cp1254")),
        ("t.csv.gz", lambda d, p: d.to_csv(p, index=False)),
        ("t.jsonl", lambda d, p: d.to_json(p, orient="records", lines=True)),
        ("t.json", lambda d, p: d.to_json(p, orient="records")),
        ("bom.csv", lambda d, p: d.to_csv(p, index=False, encoding="utf-8-sig")),
        ("t.parquet", lambda d, p: d.to_parquet(p)),
        ("t.xlsx", lambda d, p: d.to_excel(p, index=False)),
    ],
)
def test_file_kinds(name, write, tmp_path, monkeypatch):
    if name.endswith((".parquet", ".xlsx")):
        pytest.importorskip("pyarrow" if name.endswith("parquet") else "openpyxl")
    write(clean(), tmp_path / name)
    s = check(tmp_path / name, "left").sample
    assert (s.n, len(s.columns), s.columns[0].name) == (N, 6, "age")
    assert name != "tr.csv" or list(s.by_name["city"].texts) == ["Muğla"]
    monkeypatch.chdir(tmp_path)  # and the line in the repair script reads it the same way
    space = {"pd": pd}
    exec(reading(s), space)
    assert space["df"].shape == (N, 6) and list(space["df"].columns) == list(clean().columns)


@pytest.mark.parametrize("name", ["t.csv", "t.json", "t.json.gz", "t.xlsx"])
def test_codes_survive_in_every_kind_of_file(name, tmp_path, monkeypatch):
    if name.endswith("xlsx"):
        pytest.importorskip("openpyxl")
    d = clean()
    leading_zeros(d)
    monkeypatch.chdir(tmp_path)
    getattr(d, {"csv": "to_csv", "json": "to_json", "xlsx": "to_excel"}[name.split(".")[1]])(
        name, **({"orient": "records"} if "json" in name else {"index": False})
    )
    report = check(name, "left")
    assert [r.test for r in report.findings] == ["codes_as_numbers"]
    space = {"pd": pd}
    exec(code(report["codes_as_numbers"], report.sample), space)
    assert list(space["df"]["zip"]) == list(d["zip"])


def test_json_with_one_record_per_line(tmp_path, monkeypatch):
    clean().to_json(tmp_path / "t.json", orient="records", lines=True)
    monkeypatch.chdir(tmp_path)
    space = {"pd": pd}
    exec(reading(check("t.json").sample), space)
    assert space["df"].shape == (N, 6)
    (tmp_path / "t.json").write_text('{"status": "ok"}')
    with pytest.raises(ValueError, match="does not hold a table"):
        check("t.json")


def test_json_with_years_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("t.json").write_text(json.dumps([{"2020": i, "2021": -i} for i in range(40)]))
    space = {"pd": pd}
    exec(reading(check("t.json").sample), space)
    assert list(space["df"].columns) == ["2020", "2021"]


def test_years_as_column_names(tmp_path, monkeypatch):
    pytest.importorskip("openpyxl")
    monkeypatch.chdir(tmp_path)
    d = pd.DataFrame({"country": [f"c{i}" for i in range(60)], 2019: -999, 2020: range(60)})
    d.loc[5:, 2019] = range(55)
    with pd.ExcelWriter("t.xlsx") as book:
        d.to_excel(book, sheet_name="a", index=False)
        d.to_excel(book, sheet_name="b", index=False)
    report = check("t.xlsx")
    assert "2 sheets" in report.text() and report["disguised_blanks"].details["columns"][0][0] == "2019"
    space = {}
    exec(report.script(), space)
    assert space["df"]["2019"].isna().sum() == 5


def test_a_picture_is_no_table(tmp_path):
    (tmp_path / "photo.csv").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0")
    with pytest.raises(ValueError, match="not a table"):
        check(tmp_path / "photo.csv")


def test_the_page_holds_the_current_package():
    tools = Path(__file__).parent.parent / "tools"
    if not tools.exists():
        pytest.skip("only in the repository")
    space = {"__file__": str(tools / "build_page.py"), "__name__": "page"}
    exec((tools / "build_page.py").read_text(encoding="utf-8"), space)
    assert (tools.parent / "docs" / "index.html").read_text(encoding="utf-8") == space["page"](), "run python tools/build_page.py"


def test_file_without_names(tmp_path):
    p = tmp_path / "t.csv"
    clean().to_csv(p, index=False, header=False)
    s = check(p, "column_6").sample
    assert s.unnamed and s.n == N
    pd.DataFrame({"country": ["a", "b"], "2019": [1, 2], "2020": [3, 4]}).to_csv(p, index=False)
    assert [c.name for c in check(p).sample.columns] == ["country", "2019", "2020"]


def test_broken_rows_are_counted(tmp_path):
    p = tmp_path / "t.csv"
    clean().to_csv(p, index=False)
    p.write_text(p.read_text() + "1,2,3,4,5,6,7,8\n")
    report = check(p, "left")
    assert report.sample.n == N and "1 row had more cells than the table has columns" in " ".join(report.text().split())


def test_a_table_without_rows(tmp_path):
    (tmp_path / "t.csv").write_text("a,b\n")
    for empty in (tmp_path / "t.csv", pd.DataFrame({"a": [], "b": []})):
        with pytest.raises(ValueError, match="has no rows"):
            check(empty)


@pytest.mark.parametrize("content", ["a,b\n1,2\n", "a\n1\n2\n", "a,b\n,\n,\n", "a,a\n1,1\n2,2\n", 'a;b\n"x;y";2\n', "\n\na,b\n1,2\n"])
def test_tiny_files_do_not_crash(content, tmp_path):
    (tmp_path / "t.csv").write_text(content)
    check(tmp_path / "t.csv").html()


def odd_frames():
    i = np.arange(60)
    yield pd.DataFrame({"a": pd.array([None, *range(1, 60)], dtype="Int64"), "b": i % 7})
    yield pd.DataFrame({"a": pd.Categorical(list("abc") * 20), "b": i})
    yield pd.DataFrame({"a": i % 2 == 0, "b": pd.date_range("2020", periods=60)})
    yield pd.DataFrame({"a": [[1, 2]] * 60, "b": [{"x": 1}] * 60})
    yield pd.DataFrame({"a": pd.to_timedelta(i, unit="h"), "b": pd.period_range("2020", periods=60, freq="D")})
    yield pd.DataFrame(np.c_[i, i % 3], columns=["a", "a"])
    yield pd.DataFrame(np.c_[i, i % 3], columns=pd.MultiIndex.from_tuples([("x", 1), ("x", 2)]))
    yield pd.DataFrame(np.c_[i % 5, i % 3])
    yield pd.DataFrame({"a": [np.inf, -np.inf, *range(58)], "b": i + 1j})
    yield pd.DataFrame({"a": [1, "x", None, 2.5] * 15, "b": [None] * 60})


@pytest.mark.parametrize("frame", list(odd_frames()), ids=str)
def test_odd_frames_do_not_crash(frame):
    for target in [None, *(str(c) for c in frame.columns)]:
        try:
            report = check(frame, target)
        except KeyError:
            assert target not in {str(c) for c in frame.columns}
            continue
        for lang in UI:
            report.lang = lang
            report.html(), report.text(), report.json(), report.script()


def test_command(tmp_path, capsys):
    d = clean()
    leak(d)
    f = tmp_path / "t.csv"
    d.to_csv(f, index=False)
    assert main([str(f), "-t", "left"]) == 0
    assert "Answer leak" in capsys.readouterr().out
    assert main([str(f), "-t", "left", "--strict", "--json", "--html", str(tmp_path / "r.html"), "--repair", str(tmp_path / "r.py")]) == 1
    assert (
        json.loads(capsys.readouterr().out)["critical"] == 1
        and (tmp_path / "r.html").exists()
        and "drop(columns=['exit_interview'" in (tmp_path / "r.py").read_text()
    )
    assert main([str(f), "-t", "left", "--ask"]) == 0
    (tmp_path / "n.json").write_text('{"exit_interview": {"known": "after"}}')
    assert (
        "exit_interview" in capsys.readouterr().out
        and main([str(f), "-t", "left", "--notes", str(tmp_path / "n.json"), "--lang", "tr"]) == 0
    )
    assert "Sonradan bilinen sütun" in capsys.readouterr().out
    before = f.read_bytes()
    for bad in (
        ["nope.csv"],
        [str(f), "--notes", "nope.json"],
        [str(f), "--notes", str(f)],
        [str(f), "-t", "nope"],
        [],
        [str(f), "--repair", str(f)],
        [str(f), "--html", str(f)],
        [str(f), "--demo"],
        [str(tmp_path)],
    ):
        with pytest.raises(SystemExit) as e:
            main(bad)
        assert e.value.code == 2
    assert f.read_bytes() == before


def test_the_demo_shows_what_it_should(tmp_path, monkeypatch):
    found = {r.test for r in check(table(), TARGET).findings}
    assert {
        "answer_leak",
        "duplicate_rows",
        "disguised_blanks",
        "zero_blanks",
        "impossible_values",
        "broken_rules",
        "stray_values",
        "capped_values",
        "spelling_variants",
        "broken_letters",
        "mixed_columns",
    } <= found
    monkeypatch.chdir(tmp_path)
    assert main(["--demo"]) == 0


def test_nothing_leaves_the_computer(tmp_path):
    """No part of the package may open a connection."""
    clean().to_csv(tmp_path / "t.csv", index=False)
    program = (
        "import socket\ndef no(*a, **k): raise SystemExit('a connection!')\nsocket.socket.connect = no\nsocket.create_connection = no\n"
        f"import bloodwork; r = bloodwork.check({str(tmp_path / 't.csv')!r}, 'left'); r.html(); r.script(); print('ok')"
    )
    assert subprocess.run([sys.executable, "-c", program], capture_output=True, text=True).stdout.strip() == "ok"


def test_page_is_safe(tmp_path):
    d = clean().rename(columns={"pay": "<script>alert(1)</script>"})
    d["<b>x"] = "<img src=x onerror=alert(1)>"
    html = check(d, "left").html()
    assert "<script" not in html and "<img" not in html and "http" not in html


def test_repair_script_cannot_be_tricked(tmp_path, monkeypatch):
    """Names and values come from the file. They must stay text inside the script."""
    d = clean().assign(**{"x']; import os; os.abort() #": "a\nimport os; os.abort()"})
    d["y\nimport os; os.abort()"] = [1, 2] * (N // 2)
    d["z"] = ["?\nimport os"] * 30 + ["b", "c"] * ((N - 30) // 2)
    report = report_of(d, tmp_path)
    monkeypatch.chdir(tmp_path)
    exec(compile(report.script(), "script", "exec"), {})


def test_same_result_every_time_and_in_any_order():
    d = clean()
    copies(d), zeros(d), spelling(d)
    a = {r.test: (r.level, r.value) for r in check(d, "left").results}
    assert a == {r.test: (r.level, r.value) for r in check(d, "left").results}
    b = {r.test: r.level for r in check(d.sample(frac=1, random_state=3)[d.columns[::-1]], "left").results}
    assert {k: v[0] for k, v in a.items()} == b


BROKEN = {
    "GÃ¼ney": "Güney",
    "MuÄŸla": "Muğla",
    "LumiÃƒÂ©re": "Lumiére",
    "donâ€™t": "don’t",
    "don‚Äôt": "don’t",
    "don‰Ûªt": "don’t",
    "BeyoncÌ©": "Beyoncé",
    "Soci√©t√© Bic": "Société Bic",
    "SociâˆšÂ©tâˆšÂ© Bic": "Société Bic",
}


# Nothing is wrong with these, though the letters would fit another alphabet by chance: l’éclat and an Armenian letter
BROKEN |= {"He said â€œno.â€": "He said “no.”", "5â€ pipe": "5” pipe", "voilÃ  tout": "voilà tout", "dÃ©jÃ vu": "déjà vu"}
BROKEN |= {"CafÃ© Ã Paris": "Café à Paris", "l'accÃ¨s Ã l'eau": "l'accès à l'eau", "cittÃ ": "città"}
FINE = """MANHÃ DE SOL|IRMÃ |LÃ NATURAL|XÃ hội|Güney|POSPÍŠIL|plain|naïve “quote”|東京|½ × 3 √2|Łódź|l’éclat|Théâtre|CAFÉ’S|NESTLÉ®|CAFFÈ™|BEYONCÉ’s|groß…|Spaß“|Paris–Évry|MALMÖ–LUND
C’è|qu’à|L’Étoile|Kanapéágy|officials…\xa0|Ñ–|—à|Ü”|5×±2""".replace("\n", "|").split("|")


@pytest.mark.parametrize("text", [*BROKEN, *FINE, 3.5, None])
def test_letters_read_wrongly(text):
    assert unbreak(text) == BROKEN.get(text, text)


def test_everything_is_there_in_both_languages():
    tests = [t for p in PANELS.values() for t in p]
    assert sorted(tests) == sorted(WEIGHT)
    for lang in UI:
        assert set(tests) <= set(NAMES[lang]) and set(tests) <= set(WHY[lang])
    for words_ in (NAMES, SAY, WHY, UI, READ):
        assert words_["en"].keys() == words_["tr"].keys()
    assert reference()["datasets"] > 3000


# ---------- files as people have them ----------

LAYOUTS = {
    "written by R": ('"a","b"\n"1",10,x\n"2",11,y\n"3",12,z\n', ["Unnamed: 0", "a", "b"], 3),
    "written by R with spaces": ('"a" "b"\n"1" 10 "x y"\n"2" 11 "y"\n"3" 12 "z"\n', ["Unnamed: 0", "a", "b"], 3),
    "comments": ("# made by a sensor, in Celsius\n# 2024\nt,v\n1,2\n2,3\n3,4\n", ["t", "v"], 3),
    "names in a comment": ("# from a genome browser\n#id,name,score\n1,x,3\n2,y,4\n3,z,5\n", ["#id", "name", "score"], 3),
    "one name with a comment sign": ("#tag\nred\nblue\nred\n", ["#tag"], 3),
    "title": ("Sales report 2024,,\n,,\nname,qty,price\nA,1,2\nB,2,3\nC,3,4\n", ["name", "qty", "price"], 3),
    "World Bank": (
        '"Data Source","World Development Indicators",\n\n"Last Updated","2024-06-28",\n\n'
        '"Country","Code","1960","1961",\n"Aruba","ABW","1.5","",\n"Chad","TCD","","2.5",\n"Peru","PER","3.5","4.5",\n',
        ["Country", "Code", "1960", "1961", "Unnamed: 4"],
        3,
    ),
    "line for Excel": ("sep=;\na;b\n1;2\n3;4\n", ["a", "b"], 2),
    "columns made with spaces": ("  1.5   8  x\n 15.0  16  y\n 16.0   8  z\n", ["column_1", "column_2", "column_3"], 3),
    "other quotation marks": ("a,b\n'x, y',1\n'z',2\n'p, q',3\n", ["a", "b"], 3),
    "comma at the end of every row": ("a,b\n1,2,\n3,4,\n", ["a", "b"], 2),
    "a last column without a name": ("a,b\n1,2,x\n1,4,\n1,5,y\n", ["a", "b", "Unnamed: 2"], 3),
    "one column": ("a;b\n1\n2\n3\n", ["a;b"], 3),
    "one column with commas": ('price\n"$1,200.50"\n$900.10\n$1,300.00\n$2,100.00\n'.replace('"', ""), ["price"], 4),
    "one column of texts": ("text\nhello, you\nfine; thanks, and you?\nyes\n", ["text"], 3),
    "one column of times": ("wait\n0 days 00:06:45\n1 days 00:01:45\n2 days 07:06:45\n", ["wait"], 3),
    "names missing but one": (",value\n0,5\n1,6\n2,7\n", ["Unnamed: 0", "value"], 3),
    "text with quotes and commas": ('id,json\n1,"[{""a"": 1, ""b"": 2}]"\n2,"[{""a"": 3, ""b"": 4}]"\n', ["id", "json"], 2),
}


@pytest.mark.parametrize("name", LAYOUTS)
def test_files_as_people_have_them(name, tmp_path, monkeypatch):
    """The table is found wherever it begins, and the report says how pandas has to read the file."""
    text, columns, rows = LAYOUTS[name]
    monkeypatch.chdir(tmp_path)
    Path("t.csv").write_text(text, encoding="utf-8")
    s = check("t.csv").sample
    assert ([c.name for c in s.columns], s.n) == (columns, rows)
    space = {"pd": pd}
    exec(reading(s), space)
    assert (list(space["df"].columns), len(space["df"])) == (columns, rows)


WRITTEN_IN = {
    "cp1252": "Name,Stadt\nJörg Müller,Köln\nBärbel Groß,Nürnberg\nHélène Lefèvre,Orléans\n",
    "cp1254": "ad,şehir\nAyşe Yılmaz,İstanbul\nÇağrı Öztürk,Iğdır\nBüşra Şahin,Muğla\n",
    "mac_roman": "name,said\nPenélope,I don’t know\nChloë,that’s it\nVélez,naïve\nSkarsgård,“yes”\n",
    "cp1250": "imię,miasto\nMałgorzata,Łódź\nWładysław,Wrocław\nGrażyna,Białystok\nPaweł,Częstochowa\n",
    "cp1251": "имя;город\nИван Петров;Москва\nАнна Смирнова;Санкт-Петербург\nОльга Кузнецова;Новосибирск\n",
    "cp1253": "όνομα;πόλη\nΓιώργος Παπαδόπουλος;Αθήνα\nΜαρία Νικολάου;Θεσσαλονίκη\n",
    "cp1256": "الاسم,المدينة\nمحمد علي,القاهرة\nفاطمة حسن,الرياض\nأحمد سالم,بغداد\n",
    "cp932": "名前,都市\n田中太郎,東京都\n佐藤花子,大阪市\nスズキイチロー,名古屋市\n山田さん,横浜市\n",
    "cp949": "이름,도시\n김민수,서울\n이영희,부산\n박지성,대전시\n최유리,인천\n",
    "gb18030": "姓名,城市\n王小明,北京市\n李华,上海市\n张伟,广州市\n刘洋,深圳市\n",
    "big5": "姓名,城市\n王小明,台北市\n李華,高雄市\n張偉,台中市\n林美玲,新竹市\n",
}


@pytest.mark.parametrize("encoding", WRITTEN_IN)
def test_letters_of_the_world(encoding, tmp_path, monkeypatch):
    """Excel saves a csv in the letters of its country. Nothing in the file says which."""
    monkeypatch.chdir(tmp_path)
    text = WRITTEN_IN[encoding]
    Path("t.csv").write_bytes(text.encode(encoding))
    space = {"pd": pd}
    exec(reading(check("t.csv").sample), space)
    assert space["df"].iloc[0, 0] == text.splitlines()[1].split(";" if ";" in text else ",")[0]


def test_a_few_broken_bytes(tmp_path, monkeypatch):
    """The rest of the letters stay right, and the broken ones are said to be lost."""
    monkeypatch.chdir(tmp_path)
    names = ["Jörg", "Zoë", "Łukasz", "Ayşe", "José", "Søren"] * 5
    Path("t.csv").write_bytes(("name,n\n" + "".join(f"{x},{i}\n" for i, x in enumerate(names))).encode() + b"Ren\xe9,7\n")
    report = check("t.csv")
    assert report.sample.told == {"encoding_errors": "replace"} and "lost letters for good" in report.text()
    space = {"pd": pd}
    exec(reading(report.sample), space)
    assert list(space["df"]["name"][:6]) == names[:6]


def test_strange_letters_late_in_a_large_file(tmp_path):
    """What the file looks like is judged by its beginning, unless that turns out to be wrong."""
    p = tmp_path / "t.csv"
    p.write_bytes(b"name,n\n" + b"plain,1\n" * 40_000 + "Jörg,2\nBärbel,3\n".encode("cp1252"))
    s = check(p).sample
    assert s.told == {"encoding": "cp1252"} and s.n == 40_002


def test_what_is_no_table(tmp_path):
    p = tmp_path / "speech.txt"
    p.write_text("Good evening, dear, friends\n" + "a, b, c, d, e\n1, 2, 3, 4, 5, 6\nof, all, that, we, did, this, year\n" * 9)
    with pytest.raises(ValueError, match="does not look like a table"):
        check(p)


def test_a_title_above_an_excel_table(tmp_path, monkeypatch):
    pytest.importorskip("openpyxl")
    monkeypatch.chdir(tmp_path)
    with pd.ExcelWriter("t.xlsx") as book:
        pd.DataFrame({"About": ["made by hand"]}).to_excel(book, sheet_name="cover", index=False)
        clean().to_excel(book, sheet_name="data", index=False, startrow=3)
        pd.DataFrame(columns=["People who left"]).to_excel(book, sheet_name="data", index=False)
    report = check("t.xlsx", "left")
    assert (report.sample.n, report.sample.told) == (N, {"sheet_name": "data", "skiprows": 3})
    assert "“data”" in report.text() and "first 3 lines" in report.text()
    space = {"pd": pd}
    exec(reading(report.sample), space)
    assert space["df"].shape == (N, 6)


def test_a_header_of_two_lines_is_mentioned(tmp_path):
    (tmp_path / "t.csv").write_text(",2023,,2024,\nshop,mean,max,mean,max\n" + "a,1,2,3,4\nb,2,3,4,5\n" * 9)
    assert "3 of 5 columns have no name" in check(tmp_path / "t.csv").text()


def test_a_packed_table(tmp_path, monkeypatch):
    import zipfile

    monkeypatch.chdir(tmp_path)
    clean().to_csv("train.csv", index=False)
    with zipfile.ZipFile("train.csv.zip", "w") as z:
        z.write("train.csv")
    s = check("train.csv.zip").sample
    space = {"pd": pd}
    exec(reading(s), space)
    assert s.n == N and space["df"].shape == (N, 6)
    with zipfile.ZipFile("two.zip", "w") as z:
        z.write("train.csv")
        z.write("train.csv", "test.csv")
    with pytest.raises(ValueError, match="holds 2 files"):
        check("two.zip")
    Path("bad.csv.gz").write_bytes(b"this was never packed")
    with pytest.raises(ValueError, match="is damaged"):
        check("bad.csv.gz")


@pytest.mark.parametrize(
    "file, name",
    [("sales.2024.csv", "sales.2024"), ("a.csv.gz", "a"), ("A.CSV", "A"), ("v1.2", "v1.2"), (".csv", "table"), ("a.b.parquet", "a.b")],
)
def test_names_of_what_is_written(file, name):
    assert stem(file) == name


def test_layout_of_nothing():
    assert layout("x", "t.csv") == {} and layout("\n\n", "t.csv") == {}


@pytest.mark.parametrize("part, factor", [(0.05, 1 / 18.016), (0.3, 1 / 100), (0.1, 1000)])
def test_two_units_in_one_column_of_numbers(part, factor):
    d, r = clean(), np.random.default_rng(3)
    d["glucose"] = r.normal(110, 20, N).round(1)
    other = r.random(N) < part
    d.loc[other, "glucose"] = (d["glucose"] * factor).round(3)
    report = check(d, "left")
    found = report["stray_values"].details["scales"][0]
    assert found[:2] == ["glucose", other.sum()] and found[2] == pytest.approx(max(factor, 1 / factor), rel=0.01)
    assert "values in the column glucose look like the others" in tell(report["stray_values"], "en")
    space = {"df": d.copy()}
    exec(code(report["stray_values"], report.sample), space)
    assert space["df"]["glucose"].between(30, 200).all()
    d["unit"] = np.where(other, "mmol/l", "mg/dl")  # now the table says it itself
    assert not check(d, "left")["stray_values"].details["scales"]


def test_a_few_pounds_among_kilograms():
    d = clean()
    d["weight"] = d["age"].map("{} kg".format)
    few, some = d.copy(), d.copy()
    few.loc[7, "weight"], some.loc[:60, "weight"] = "99.5 lbs", d["age"][:61].map("{} lbs".format)
    report = check(few)
    assert "the column weight has “99.5 lbs” between the numbers" in " ".join(report.text().lower().split())
    space = {"df": few, "pd": pd}
    exec(code(report["mixed_columns"], report.sample), space)
    assert np.isnan(space["df"]["weight"][7]) and space["df"]["weight"].notna().sum() == N - 1  # and not 99.5 kg
    assert "The column weight mixes different units" in " ".join(check(some).text().split())


def test_namibia_is_no_blank(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    codes = "AO BE CA DE EG FR GH HU IT JP KE LU MA NA NE NG NL NO PL QA RO SE TR UA VN ZA ZM".split()
    d = pd.DataFrame({"iso": codes * 4, "x": np.arange(4 * len(codes)) % 17})
    d.to_csv("t.csv", index=False)
    report = check("t.csv")
    assert "among country codes it stands for Namibia" in " ".join(
        report.text().split()
    ) and "a whole part of the world disappears" in " ".join(report.text().split())
    space = {}
    exec(report.script(), space)
    assert space["df"]["iso"].tolist() == d["iso"].tolist()
    d["y"] = np.where(d["x"] > 8, "NA", "a")  # here NA stands for a blank everywhere, as R writes it
    d.to_csv("t.csv", index=False)
    assert not check("t.csv")["codes_as_numbers"].level


def test_north_america_is_no_blank(tmp_path):
    (tmp_path / "t.csv").write_text("land,where\n" + "".join(f"{i},{x}\n" for i, x in enumerate(["AF", "AS", "EU", "NA", "OC", "SA"] * 9)))
    assert "it stands for North America" in " ".join(check(tmp_path / "t.csv").text().split())


def test_files_that_were_put_together(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d = clean()
    text = d.iloc[:500].to_csv(index=False) + ",,,,,\n" * 7 + d.iloc[500:].to_csv(index=False)
    Path("t.csv").write_text(text)
    report = check("t.csv", "left")
    said = " ".join(report.text().split())
    assert (
        re.search(r"Empty cells \S+ found", said)
        and "7 rows are completely blank and hold no information" in said
        and "1 row holds the names of the columns once more." in said
    )
    assert not any(f[1] == "strangers" for f in report["mixed_columns"].details["columns"])
    space = {}
    exec(report.script(), space)
    assert len(space["df"]) == N and pd.api.types.is_numeric_dtype(space["df"]["age"]) and space["df"]["pay"].sum() == d["pay"].sum()


def test_all_years_of_a_large_country_are_no_slips():
    r = np.random.default_rng(4)
    size = np.exp(r.normal(1.5, 1, 120)).clip(0.1, 40)
    size[:2] = 900, 1000
    d = pd.DataFrame({"land": np.repeat([f"land {i}" for i in range(120)], 20), "year": np.tile(range(2000, 2020), 120)})
    d["people"] = (np.repeat(size, 20) * 1.01 ** (d["year"] - 2000)).round(3)
    assert not check(d)["stray_values"].level
    slip = d.assign(people=d["people"].mask(d.index == 777, 5000.0))
    assert check(slip)["stray_values"].details["columns"][0][:4] == ["people", 1, 5000.0, d["people"].max()]
    assert not check(d.assign(people=d["people"].mask(d.index == 777, 1300.0)))["stray_values"].level
    once = d.assign(people=np.repeat(size, 20))  # one value in all rows of a group may be a slip that was copied
    assert check(once)["stray_values"].details["columns"][0][:3] == ["people", 40, 1000.0]


def test_one_hospital_measures_in_another_unit():
    r = np.random.default_rng(6)
    d = pd.DataFrame({"glucose": np.exp(r.normal(4.6, 0.25, 1500)).round(1), "place": r.choice([f"clinic {x}" for x in "ABCDEFGH"], 1500)})
    d.loc[d["place"] == "clinic C", "glucose"] = (d["glucose"] / 18.016).round(1)
    said = " ".join(check(d).text().split())
    assert (
        "in the column glucose look like the others divided by 18, so two different units may have been mixed here. All of them have “clinic C” in the column place."
        in said
    )
    d["unit"] = np.where(d["place"] == "clinic C", "mmol/l", "mg/dl")  # then everybody knows
    assert not check(d)["stray_values"].level


def test_patients_who_were_seen_again_break_no_rule():
    r = np.random.default_rng(7)
    d = pd.DataFrame({"patient": np.repeat([f"p{i}" for i in range(80)], 30), "x": r.normal(size=2400)})
    d["seen"] = np.repeat([f"2024-0{1 + i % 9}-{10 + i % 19}" for i in range(80)], 30)
    again = d.copy()
    for i in range(12):
        again.loc[30 * i : 30 * i + 1, "seen"] = f"2025-0{1 + i % 9}-05"  # two rows about the second visit
    assert not check(again)["broken_rules"].level
    slips = d.copy()
    slips.loc[r.choice(2400, 15, replace=False), "seen"] = [f"2023-0{1 + i % 9}-{10 + i}" for i in range(15)]
    assert check(slips)["broken_rules"].value == 15


def test_a_table_of_two_groups_has_no_contradictions():
    r = np.random.default_rng(8)
    d = pd.DataFrame({"treatment": r.choice(["lifestyle", "met", "rosi"], 700), "outcome": r.choice(["failure", "success"], 700)})
    report = check(d, "outcome")
    assert "contradictions" not in {x.test for x in report.results}
    report = check(d.assign(age=r.integers(20, 70, 700), town=r.integers(0, 3, 700)), "outcome")
    assert "contradictions" in {x.test for x in report.results}


def test_rows_without_a_name_are_not_one_person():
    r = np.random.default_rng(9)
    home, away = r.integers(0, 5, (2, 900))
    team = np.array([f"team {i}" for i in range(30)])
    d = pd.DataFrame({"home": home, "away": away, "a": r.choice(team, 900), "b": r.choice(team, 900)})
    d["winner"] = np.where(home > away, d["a"], np.where(home < away, d["b"], None))
    d["result"] = np.where(home > away, "home", np.where(home < away, "away", "draw"))
    assert "same_group" not in {x.test for x in check(d, "result").findings}


def test_ways_to_write_a_moment():
    r = np.random.default_rng(16)
    day = np.sort(r.integers(0, 900, 800))
    y = (day / 900 + r.normal(0, 0.05, 800)).round(3)  # it grows with the days
    d = (
        pd.DataFrame({"x": r.normal(size=800).round(3), "z": r.normal(size=800).round(3), "y": y})
        .sample(frac=1, random_state=1)
        .reset_index(drop=True)
    )
    when = pd.Timestamp("2021-01-01") + pd.to_timedelta(pd.Series(day).sample(frac=1, random_state=1).reset_index(drop=True), unit="D")
    for style in ("%Y-%m-%d", "%Y%m%dT%H%M%S", "%Y%m%d", "seconds"):
        d["time"] = (when - pd.Timestamp(0)) // pd.Timedelta("1s") if style == "seconds" else when.dt.strftime(style)
        assert dates_of(Sample(d).by_name["time"]) is not None, style


def test_an_exam_by_time_that_may_know_the_weekday():
    r = np.random.default_rng(17)
    day = pd.date_range("2022-01-01", periods=900, freq="D")
    d = pd.DataFrame({"day": day.strftime("%Y-%m-%d"), "x": r.normal(size=900).round(3)})
    d["sold"] = (50 * (day.day_of_week >= 5) + np.arange(900) / 30 + r.normal(0, 3, 900)).round(1)
    order = check(d, "sold")["time_order"].details
    assert order["mixed"] > 40  # without the weekday it would know nothing


def test_a_strong_part_belongs_to_the_sum():
    r = np.random.default_rng(18)
    registered, casual = r.gamma(2, 90, 1500).round(), r.gamma(1, 12, 1500).round()
    d = pd.DataFrame({"registered": registered, "casual": casual, "heat": r.normal(20, 6, 1500).round(1), "count": registered + casual})
    report = check(d, "count")
    assert report["answer_leak"].details["found"] == ["registered"]
    assert set(report["formula_leak"].details["columns"]) == {"registered", "casual"} and report["formula_leak"].details["with"] > 95


def test_zeros_among_prices_and_years():
    r = np.random.default_rng(19)
    d = pd.DataFrame(
        {"price": r.gamma(3, 50, 3000).round() + 10, "yr_renovated": np.where(r.random(3000) < 0.95, 0, r.integers(1950, 2015, 3000))}
    )
    d.loc[:6, "price"] = 0
    d["seen"] = r.uniform(0.0036, 0.3, 3000)  # the share of the shelf that a product takes: 0 in no shop that sells it
    d.loc[r.choice(3000, 150, replace=False), "seen"] = 0
    assert [f[0] for f in check(d)["zero_blanks"].details["columns"]] == ["yr_renovated", "seen", "price"]


def test_one_question_for_columns_that_are_named_alike():
    r = np.random.default_rng(15)
    d = pd.DataFrame(
        {f"gene{i}": r.normal(5, 1, 60).round(3) for i in range(40)} | {"age": r.integers(20, 80, 60), "# of rooms": r.integers(1, 9, 60)}
    )
    question = ask(d)
    assert question.count("gene") == 1 and '- "gene#" (40 columns, # stands for a number, one answer is enough): numbers' in question
    report = check(d, notes={"gene#": {"lowest": 4, "means": "how active a gene is"}, "# of rooms": {"highest": 9}})
    assert len(report.sample.notes) == 41 and not report.unknown
    assert report["impossible_values"].level


def test_lifeboats_are_no_numbers():
    r = np.random.default_rng(14)
    boat = r.choice([*map(str, range(1, 17))] * 6 + ["A", "B", "C", "D", "C D", "13 15"], 500).astype(object)
    boat[r.random(500) < 0.5] = None
    d = pd.DataFrame({"boat": boat, "x": r.normal(size=500)})
    assert not check(d)["mixed_columns"].level and not check(d).sample.by_name["boat"].is_number
    assert check(d.rename(columns={"boat": "age"}))["mixed_columns"].details["columns"][0][:2] == ["age", "strangers"]
    # written down afterwards: only those who were saved have a boat
    d["saved"] = np.where(d["boat"].notna(), 1, 0)
    d.loc[r.choice(500, 30, replace=False), "saved"] = 1
    leak = check(d.assign(z=r.normal(size=500)), "saved")["answer_leak"]
    assert leak.level == 2 and leak.details["found"] == ["boat"]


def test_month_01_is_no_code(tmp_path):
    def found(texts):
        pd.DataFrame(texts | {"x": range(200)}).to_csv(tmp_path / "t.csv", index=False)
        return [f[0] for f in check(tmp_path / "t.csv")["codes_as_numbers"].details["columns"]]

    r = np.random.default_rng(10)
    assert (
        found({"month": [f"{i:02d}" for i in r.integers(1, 13, 200)], "fiber_g": [str(i) for i in r.integers(0, 10, 199)] + ["01"]}) == []
    )
    assert found({"dept": [f"{i:02d}" for i in r.integers(1, 96, 200)], "part": ["0", "00", "01", "1", "10"] * 40}) == ["dept", "part"]


def test_how_a_column_belongs_to_one_answer():
    r = np.random.default_rng(11)
    y = r.choice(["won", "lost", "draw"], 600)
    team = np.array([f"team {i}" for i in range(40)])
    base = pd.DataFrame({"x": r.normal(size=600) + (y == "won"), "z": r.normal(size=600), "y": y})
    say = lambda **k: check(base.assign(**k), "y").text().replace("\n    ", " ")
    assert "Only the rows with the answer “draw” are blank in winner." in say(winner=np.where(y == "draw", None, r.choice(team, 600)))
    assert "Only the rows with the answer “lost” have something filled in for fee." in say(
        fee=np.where(y == "lost", r.normal(50, 9, 600), np.nan)
    )
    assert "Nearly all rows have the same value in fee, and only the rows with the answer “lost” have another one." in say(
        fee=np.where(y == "lost", r.normal(50, 9, 600).round(1), 0)
    )
    assert "The column medal is “gold” wherever the answer is “won”, and nowhere else." in say(
        medal=np.where(y == "won", "gold", r.choice(team, 600))
    )


def with_totals(name, last_only=False):
    r = np.random.default_rng(12)
    d = pd.DataFrame({"land": np.tile([f"land {i}" for i in range(20)], 20), "year": np.repeat(range(2000, 2020), 20)})
    d["sold"] = r.integers(5, 500, 400)
    more = (
        pd.DataFrame({"land": [name], "sold": [d["sold"].sum()]})
        if last_only
        else d.groupby("year", as_index=False)["sold"].sum().assign(land=name)
    )
    return pd.concat([d, more], ignore_index=True)


def test_rows_that_are_totals_of_others():
    report = check(with_totals("Total", last_only=True))
    said = " ".join(report.text().split())
    assert (
        "Row 400 is not an ordinary row but the total of other rows, because its column land says “Total”." in said
        and "value in the column sold" not in said
    )
    assert "df = df[df['land'] != 'Total']" in report.script()
    for name in ("Total", "World"):  # the second one has no name that gives it away
        assert "20 rows are totals of other rows" in " ".join(check(with_totals(name)).text().split())
    oil = with_totals("Total")
    oil.loc[oil["land"] == "Total", "sold"] = range(100, 120)  # an oil company
    assert not check(oil)["stray_values"].details["totals"]
    mean = with_totals("Average")
    mean["sold"] = mean["sold"].where(mean["land"] != "Average", mean["sold"] / 20)
    assert "20 rows are averages of other rows and not ordinary rows, because their column land says “Average”." in " ".join(
        check(mean).text().split()
    )
    assert "20 satır başka satırların toplamı" in " ".join(check(with_totals("World"), lang="tr").text().split())


def test_blank_rows_are_no_copies(tmp_path):
    (tmp_path / "t.csv").write_text(clean().iloc[:400].to_csv(index=False) + ",,,,,\n" * 30)
    report = check(tmp_path / "t.csv")
    assert report["empty_cells"].details["rows"] == 30 and not report["duplicate_rows"].level


def test_a_total_with_many_small_parts():
    r = np.random.default_rng(13)
    d = pd.DataFrame({f"p{i}": r.poisson(20, 300) for i in range(4)} | {f"rare{i}": 0 for i in range(3)})
    d.loc[[5, 90], ["rare0", "rare1", "rare2"]] = [[3, 9, 4], [7, 2, 5]]
    d["all"] = d.sum(axis=1)
    assert not check(d)["broken_rules"].level  # both rows need all three at once


def test_a_time_of_day_decides_nothing():
    r = np.random.default_rng(5)
    at = r.integers(0, 40, 900)
    d = pd.DataFrame(
        {
            "end": [f"17:{10 + x // 6}:{x % 6}0" for x in at],
            "state": [["NM", "AZ", "TX", "UT"][x // 10] for x in at],
            "x": r.normal(size=900),
        }
    )
    d.loc[[3, 9], "state"] = "CA"
    assert not check(d)["broken_rules"].level
    d["end"] = [f"zone {x}" for x in at]
    assert check(d)["broken_rules"].level


def test_a_file_of_words_without_names(tmp_path):
    r = np.random.default_rng(3)
    d = pd.DataFrame(
        {
            i: r.choice(x, 200)
            for i, x in enumerate((["40-49", "50-59", "60-69"], ["yes", "no"], ["left", "right"], ["low", "high"], ["a", "b"]))
        }
    )
    d.to_csv(tmp_path / "t.csv", index=False, header=False)
    report = check(tmp_path / "t.csv")
    assert report.sample.n == 200 and report.sample.unnamed and "The file has no column names" in report.text()
    d.columns = ["age", "node", "side", "grade", "group"]
    d.to_csv(tmp_path / "t.csv", index=False)
    assert not check(tmp_path / "t.csv").sample.unnamed


def test_some_dates_with_a_time_zone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    day = pd.date_range("1965-01-01", periods=300, freq="9D")
    d = pd.DataFrame({"Date": day.strftime("%m/%d/%Y"), "strength": range(300)})
    d.loc[[7, 90], "Date"] = ["1975-02-23T02:58:41.000Z", "2125-04-28T02:53:41.000Z"]  # and one that has not come yet
    d.to_csv("quakes.csv", index=False)
    report = check("quakes.csv")
    assert {"date_trouble", "impossible_values"} <= {x.test for x in report.findings}
    exec(report.script(), {})
    after = pd.read_csv("quakes.clean.csv")
    assert pd.to_datetime(after["Date"], utc=True).notna().sum() == 299


def test_notes_below_the_table(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d = clean().iloc[:60]
    below = pd.DataFrame(
        {d.columns[0]: [None, "Source: Statistical Office", "1) People who moved in the middle of the year are counted twice"]}
    )
    both = pd.concat([d, below], ignore_index=True)
    both.to_csv("t.csv", index=False)
    both.to_excel("t.xlsx", index=False)
    for name in ("t.csv", "t.xlsx"):
        report = check(name)
        assert report.sample.n == 60 and "The last 3 lines hold only notes and were left out." in " ".join(report.text().split())
        space = {"pd": pd}
        exec(reading(report.sample), space)
        assert len(space["df"]) == 60 and pd.api.types.is_numeric_dtype(space["df"][d.columns[0]]) == pd.api.types.is_numeric_dtype(
            d[d.columns[0]]
        )
    pd.DataFrame({"review": ["I liked this one a lot, and so did my cat and my neighbours"] * 9, "stars": [5] * 7 + [None] * 2}).to_csv(
        "t.csv", index=False
    )
    assert check("t.csv").sample.n == 9  # long texts are what this table is about


def test_short_forms_of_the_same_word():
    r = np.random.default_rng(22)
    d = pd.DataFrame(
        {"fat": r.choice(["Low Fat", "Regular", "LF", "reg", "low fat"], 900), "album": r.choice(["Spice", "Spiceworld", "Forever"], 900)}
    )
    d["land"] = r.choice(["United Kingdom", "UK", "France", "United States of America", "USA"], 900)
    found = {f[0]: {a: b for a, b, *_ in f[1]} for f in check(d)["spelling_variants"].details["columns"]}
    assert found["fat"] == {"LF": "Low Fat", "reg": "Regular", "low fat": "Low Fat"} or found["fat"]["LF"] == "low fat"
    assert found["land"] == {"UK": "United Kingdom", "USA": "United States of America"} and "album" not in found


def test_words_that_differ_in_a_space():
    d = pd.DataFrame(
        {
            "industry": ["Crypto Currency"] * 2 + ["CryptoCurrency"] + ["Crypto", "Retail", "Food"] * 40,
            "stage": ["Stage III", "stage I-II", "Stage IV"] * 41,
        }
    )
    found = check(d)["spelling_variants"].details["columns"]
    assert [f[0] for f in found] == ["industry"] and found[0][1] == [["CryptoCurrency", "Crypto Currency"]]


def test_the_day_before_the_treatment():
    r = np.random.default_rng(23)
    v = np.where(r.random(600) < 0.5, -1, r.integers(1, 12, 600) * 28)
    assert not check(pd.DataFrame({"ISDY": v, "study_day": v}))["disguised_blanks"].level
    assert check(pd.DataFrame({"number of days": v}))["disguised_blanks"].level
    assert check(pd.DataFrame({"ISDY": v, "weight": v}))["disguised_blanks"].details["columns"][0][0] == "weight"


def test_numbers_that_are_blank_in_the_same_rows_are_no_twins():
    r = np.random.default_rng(24)
    d = pd.DataFrame(r.random((230, 3)).round(6), columns=["CD8NR", "CD15NR", "CD68NR"])  # NR sounds like a number that names something
    d.loc[r.choice(230, 130, replace=False)] = np.nan
    assert not check(d)["twin_columns"].level


def test_the_name_of_the_answer_may_differ_in_a_space(capsys, tmp_path):
    r = np.random.default_rng(26)
    d = pd.DataFrame({"GRE Score": r.integers(290, 340, 200), "Chance of Admit ": r.random(200).round(2)})
    for name in ("Chance of Admit ", "Chance of Admit", "chance_of_admit"):
        assert check(d, name).target == "Chance of Admit " and "Chance of Admit " in ask(d, name)
    d.to_csv(tmp_path / "t.csv", index=False)
    with pytest.raises(SystemExit):
        main([str(tmp_path / "t.csv"), "-t", "Chance of Admission"])
    said = capsys.readouterr().err
    assert "Did you mean 'Chance of Admit '? The columns are: GRE Score, 'Chance of Admit '" in said and "Traceback" not in said


def test_a_symptom_of_one_illness_is_no_leak():
    r = np.random.default_rng(25)
    ill = r.integers(0, 4, 800)
    d = pd.DataFrame(
        {f"x{i}": (ill == i) * 3 + r.normal(0, 0.6, 800) for i in range(4)} | {"spots": np.where(ill == 2, r.integers(1, 5, 800), 0)}
    )
    d["illness"] = [f"illness {i}" for i in ill]
    leak = check(d, "illness")["answer_leak"]
    assert not leak.level and leak.details["with"] - leak.details["without"] < 3
    d["report"] = np.where(ill == 2, r.integers(1, 5, 800), np.nan)  # only written for one of them
    assert check(d.drop(columns="spots"), "illness")["answer_leak"].level


def test_nine_stands_for_no_answer():
    r = np.random.default_rng(20)
    d = pd.DataFrame(
        {
            "educ": r.choice([1, 2, 3, 4, 5, 9], 900, p=[0.2, 0.2, 0.2, 0.2, 0.18, 0.02]),
            "smokes": r.choice([1, 2, 7, 9], 900, p=[0.4, 0.57, 0.01, 0.02]),
        }
    )
    d["children"] = r.choice([0, 1, 2, 3, 9], 900, p=[0.4, 0.3, 0.2, 0.09, 0.01])  # large families exist
    d["store_id"] = r.choice([1, 2, 3, 9], 900)
    assert [f[0] for f in check(d)["disguised_blanks"].details["columns"]] in (["smokes", "educ"], ["educ", "smokes"])


def test_grades_are_a_number_and_a_year_is_no_date_of_sale():
    r = np.random.default_rng(21)
    skill = r.normal(size=900)
    d = pd.DataFrame(
        {
            "a": skill + r.normal(0, 0.5, 900),
            "b": r.normal(size=900),
            "grade": np.clip((11 + 3 * skill + r.normal(0, 1, 900)).round(), 0, 20),
        }
    )
    assert check(d, "grade")["signal"].details is not None and "class_balance" not in {x.test for x in check(d, "grade").results}
    built = r.integers(1995, 2020, 900)
    car = pd.DataFrame(
        {
            "Year": built,
            "km": (2021 - built) * 10 + r.integers(1, 200, 900),
            "price": (1.2 ** (built - 1995) * 100 * r.uniform(0.8, 1.2, 900)).round(),
        }
    )
    assert check(car, "price")["time_order"].level == 1
    car["Year"] = pd.to_datetime(car["Year"].astype(str) + "-05-01").dt.strftime("%Y-%m-%d")
    assert check(car, "price")["time_order"].level == 2


def test_headings_that_come_again_among_words():
    d = pd.DataFrame(
        {"town": ["Rome", "Oslo"] * 60, "colour": ["red", "blue", "green"] * 40, "size": range(120), "odd": ["1", "x", "3"] * 40}
    ).astype(str)
    d.loc[[40, 80]] = [list(d.columns)] * 2
    report = check(d)
    assert "2 rows hold the names of the columns once more." in " ".join(report.text().split())
    words_only = check(d[["town", "colour"]])
    assert (
        "2 rows hold the names of the columns once more." in " ".join(words_only.text().split()) and not words_only["duplicate_rows"].level
    )


def shop(n=400):
    rng = np.random.default_rng(3)
    return pd.DataFrame(
        {
            "app": [f"App number {i} of the shop" for i in range(n)],
            "kind": rng.choice(["GAME", "TOOLS", "NEWS"], n),
            "rating": rng.integers(10, 50, n) / 10,
            "reviews": rng.integers(0, 90000, n),
            "paid": rng.choice(["Free", "Paid"], n),
            "price": rng.integers(0, 90, n) / 10,
            "seen": pd.date_range("2024-01-01", periods=n).strftime("%Y-%m-%d"),
            "age": rng.choice(["Everyone", "Teen"], n),
        }
    )


@pytest.mark.parametrize("by", [1, -1])
def test_a_row_with_a_missing_cell(tmp_path, monkeypatch, by):
    d = shop().astype(object)
    whole = d.copy()
    if by == 1:  # the kind of row 217 is missing, and the last cell stays blank
        whole.loc[217, "kind"] = np.nan
        d.iloc[217, 1:] = [*d.iloc[217, 2:], np.nan]
    else:  # a cell too many, and nothing in the last one
        whole.loc[217, "age"] = np.nan
        d.iloc[217, 1:] = [np.nan, *d.iloc[217, 1:-1]]
    monkeypatch.chdir(tmp_path)
    d.to_csv("apps.csv", index=False)
    r = check(tmp_path / "apps.csv")
    said = " ".join(r.text().split())
    assert ("Row 217 is shifted: from the column kind on" if by == 1 else "Row 217 is shifted: from the column rating on") in said
    assert "every cell belongs one column further to the " + ("right" if by == 1 else "left") in said
    assert [x.test for x in r.findings] == ["mixed_columns"] and "217. satır kaymış" in check(tmp_path / "apps.csv", lang="tr").text()
    space = {}
    exec(r.script(), space)
    cells = lambda x: ["" if pd.isna(v) else float(v) if re.fullmatch(r"[\d.]+", str(v)) else v for v in x.iloc[217]]
    assert cells(space["df"]) == cells(whole)
    assert space["df"]["rating"].dtype == float and space["df"].drop(index=217).equals(
        pd.read_csv("apps.csv").drop(index=217).astype(space["df"].dtypes)
    )
    for index in (range(1000, 1400), [f"r{i}" for i in range(400)], [7] * 400):  # a table that comes from somewhere else
        named = d.set_axis(list(index))
        report = check(named)
        assert report["mixed_columns"].details["columns"][0][1:] == ["shifted", [217], 1, by]
        now = {"df": named.copy(), "pd": pd}
        exec(code(report["mixed_columns"], report.sample), now)
        assert cells(now["df"]) == cells(whole)
    assert not check(shop())["mixed_columns"].level


MIXED = {
    "free apps": (["0"] * 930 + [f"${x}.99" for x in range(1, 71)], 0.0, 70.99),
    "above 1000": ([str(x) for x in range(1, 901)] + [f"{x:,}" for x in range(1000, 60000, 590)], 1, 60000 - 590 + 0),
    "in India": (["4,25,000", "80,000", "1,00,000", "0,000", "25,80,000"] * 40, 0, 2580000),
    "kilometres": (["45,000 kms", "40 kms", "1,00,000 kms"] * 60 + ["Petrol"] * 4, 40, 100000),
    "one dollar": ([str(x) for x in range(1, 300)] + ["$5"], 1, 299),
    "small ones": ([f"0,{x}" for x in range(100, 400)], 0.1, 0.399),
    "refunds": ([str(x) for x in range(1, 300)] + ["(1,250)", "(75)"], -1250, 299),
    "weight": ([str(x) for x in range(40, 340)] + ["72 kg"] * 5, 40, 339),
}


@pytest.mark.parametrize("name", MIXED)
def test_some_numbers_are_written_in_another_way(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    texts, low, high = MIXED[name]
    pd.DataFrame({name: texts, "k": np.random.default_rng(0).permutation(len(texts))}).to_csv("t.csv", index=False)
    r = check("t.csv")
    v = r.sample.by_name[name].numbers()
    if name != "above 1000":
        assert (np.nanmin(v), np.nanmax(v)) == (low, high)
    assert np.isfinite(v).sum() == sum(x != "Petrol" for x in texts)
    space = {}
    exec(r.script(), space)
    np.testing.assert_allclose(space["df"][name].to_numpy(float), v)


def test_numbers_and_texts_side_by_side_in_one_column():
    d = pd.DataFrame({"price": [*range(1, 200), "$5", "1,250", None, "free", 7.5], "k": range(204)})
    r = check(d)
    space = {"df": d.copy(), "pd": pd}
    exec(code(r["mixed_columns"], r.sample), space)
    assert space["df"]["price"].sum() == sum(range(200)) + 5 + 1250 + 7.5 == np.nansum(r.sample.by_name["price"].numbers())


def test_a_number_that_another_sign_would_change():
    whole, part = [str(x) for x in range(1, 400)], [f"0.{x}" for x in range(100, 500)]
    for texts, odd in (
        (whole, ["3.0M"] * 4),
        (whole, ["72 kg", "150 lb"] * 4),
        (whole, ["12a", "12b", "7d"]),
        (whole, ["3, 26"]),
        (whole, ["1,2", "2,3"] * 9),
        (part, ["5%"] * 20),
        (part, ["3,5"]),
    ):
        c = check(pd.DataFrame({"x": texts + odd})).sample.by_name["x"]
        assert c.is_number and c.written is None and set(c.strangers) == set(odd), odd
    old = check(pd.DataFrame({"age": whole[:90] * 3 + ["30s"] * 3, "year": ["2001", "1999"] * 135 + ["4 years"] * 3})).sample
    assert old.by_name["age"].strangers == ["30s"] and old.by_name["year"].strangers == ["4 years"]


def test_a_line_that_only_counts_the_columns(tmp_path):
    d = pd.DataFrame([["", "gold", "silver", "total"], *([f"Land {i}", i, i + 1, 2 * i + 1] for i in range(40))])
    d.to_csv(tmp_path / "medals.csv", index=False)
    s = check(tmp_path / "medals.csv").sample
    assert [c.name for c in s.columns] == ["Unnamed: 0", "gold", "silver", "total"] and s.n == 40 and s.told["skiprows"] == 1


def test_a_point_between_two_digits_says_something():
    drinks = (
        ["1.5 cl"] * 60
        + ["15 cl"] * 2
        + ["1-5 cl"] * 2
        + ["4 cl"] * 40
        + ["E-82 E2"] * 40
        + ["E82 E2"] * 2
        + ["1 000 g"] * 9
        + ["1  000 g"]
    )
    found = check(pd.DataFrame({"size": drinks, "k": range(len(drinks))}))["spelling_variants"].details["columns"][0][1]
    assert {tuple(x[:2]) for x in found} == {("E82 E2", "E-82 E2"), ("1  000 g", "1 000 g")}


def test_versions_and_ranges():
    versions = ["1.0-1"] * 30 + ["1.0.1"] * 20 + ["1.0_1"] * 3 + ["2.1"] * 40
    assert not check(pd.DataFrame({"version": versions, "k": range(93)}))["spelling_variants"].level
    heights = ["1800-2000"] * 30 + ["1800 - 2000"] * 9 + ["1800–2000"] * 2 + ["1400-1900 m"] * 40 + ["1400- 1900 m"] * 3
    found = check(pd.DataFrame({"altitude": heights, "k": range(84)}))["spelling_variants"].details["columns"][0][1]
    assert {x[0]: x[1] for x in found} == {"1800 - 2000": "1800-2000", "1800–2000": "1800-2000", "1400- 1900 m": "1400-1900 m"}


def test_a_letter_that_is_missing_four_times():
    d = pd.DataFrame({"state": ["married"] * 881 + ["single"] * 656 + ["divorced"] * 282 + ["divored"] * 4, "age": range(1823)})
    assert check(d)["spelling_variants"].details["columns"][0][1][0][:2] == ["divored", "divorced"]


def test_two_towns_that_sound_alike():
    rng = np.random.default_rng(1)
    towns = {f"Town {chr(65 + i // 26)}{chr(65 + i % 26)}": f"Land {i % 9}" for i in range(60)}
    towns |= {"George Town": "Cayman Islands", "Georgetown": "Guyana", "Porto Alegre": "Brazil", "PortoAlegre": "Brazil"}
    d = pd.DataFrame({"town": rng.choice(list(towns), 1500)})
    d["land"], d["goals"] = d["town"].map(towns), rng.integers(0, 9, 1500)
    found = check(d)["spelling_variants"].details["columns"]
    assert [sorted(x[:2] for x in f[1]) for f in found] == [[["Porto Alegre", "PortoAlegre"]]] or found[0][1][0][1] in (
        "Porto Alegre",
        "PortoAlegre",
    )
    assert not any("George" in x[0] for f in found for x in f[1])
    assert any("George" in x[0] for f in check(d.drop(columns="land"))["spelling_variants"].details["columns"] for x in f[1])


def test_columns_about_what_came_later():
    rng = np.random.default_rng(2)
    n, again = 900, rng.random(900) < 0.45
    late = pd.Series(np.where(again, "charge", None), dtype=object)
    d = pd.DataFrame({"again": again.astype(int), "age": rng.integers(18, 70, n), "before": rng.integers(0, 9, n)})
    d["r_charge"] = late.mask(again & (rng.random(n) < 0.02))
    d["r_date"] = np.where(again, "2014-0" + pd.Series(rng.integers(1, 10, n)).astype(str) + "-11", None)
    d["r_jail"] = np.where(again & (rng.random(n) < 0.5), rng.integers(1, 300, n), np.nan)
    d["is_again"] = np.where(again, "yes", "no")
    r = check(d, "again")
    leak = r["answer_leak"]
    assert leak.level == 2 and set(leak.details["found"]) == {"r_charge", "r_date", "r_jail", "is_again"}
    said = " ".join(r.text().split())
    assert "have something filled in for r_jail. A test model scores 100 of 100 points with these columns" in said
    one = check(d.drop(columns=["r_charge", "r_date", "is_again"]), "again")["answer_leak"]
    assert one.details["found"] == ["r_jail"] and one.level == 2 and one.details["with"] - one.details["without"] > 30
    # blank more often for one answer is no secret
    d = pd.DataFrame({"again": again.astype(int), "age": rng.integers(18, 70, n), "income": rng.integers(1, 9000, n) * 1.0})
    d.loc[rng.random(n) < np.where(again, 0.2, 0.7), "income"] = np.nan
    assert not check(d, "again")["answer_leak"].level


def test_an_answer_taken_apart():
    rng = np.random.default_rng(7)
    d = pd.DataFrame(rng.random((4000, 3)), columns=["heat", "speed", "wear"])
    for name, share in (("tool", 0.01), ("power", 0.015), ("strain", 0.012), ("chance", 0.01)):
        d[name] = (rng.random(4000) < share).astype(int)
    d["failure"] = d[["tool", "power", "strain"]].max(axis=1)
    r = check(d, "failure")["formula_leak"]
    assert r.level == 2 and set(r.details["found"]) == {"tool", "power", "strain"} and r.details["with"] - r.details["without"] > 50
    assert "The answer is “1” as soon as one of these columns is set: power, strain, tool." in " ".join(check(d, "failure").text().split())
    d["failure"] = d["failure"].where(rng.random(4000) < 0.5, (rng.random(4000) < 0.05).astype(int))  # they often come together, no more
    assert not check(d, "failure")["formula_leak"].level


def test_an_id_that_gives_away_the_answer():
    rng = np.random.default_rng(4)
    d = pd.DataFrame({"id": rng.permutation(10000)[:3000], "x": rng.random(3000)})
    d["label"] = np.where(d["id"] < 5000, "REAL", "FAKE")
    r = check(d, "label")["answer_leak"]
    assert r.details["found"] == ["id"] and r.level == 2 and r.details["with"] > 95 > 20 > r.details["without"]


def test_the_model_cannot_read_and_says_nothing_about_the_columns():
    rng = np.random.default_rng(5)
    words = np.array("the bank opened late and rain fell on every old street while people waited for news about a missing train".split())
    d = pd.DataFrame({"text": [" ".join(rng.choice(words, 12)) for _ in range(2000)], "label": rng.choice(["ham", "spam"], 2000)})
    r = check(d, "label")
    assert not r["signal"].level and "it cannot read sentences" in r.text() and "Cümle" not in r.text()
    assert check(d.assign(text=rng.random(2000)), "label")["signal"].level


def test_answers_in_two_spellings():
    rng = np.random.default_rng(6)
    d = pd.DataFrame(rng.random((300, 3)), columns=list("xyz"))
    d["sick"] = np.where(d.sum(axis=1) > 1.5, "ckd", "notckd")
    d.loc[d.index[d["sick"] == "ckd"][:2], "sick"] = "ckd\t"
    r = check(d, "sick")
    assert r["signal"].value > 70 and not r["class_balance"].level
    assert "In the column sick, “ckd” also appears with other spaces in it" in " ".join(r.text().split())


def test_a_cell_may_hold_a_whole_book(tmp_path):
    book = "It was a dark, stormy night. " * 6000
    rows = [f'{i},"{book if i in (1, 30) else "a short one"}",{i % 3}' for i in range(60)]
    (tmp_path / "books.csv").write_text("\n".join(["id,text,stars", *rows, "61,a,b,2"]), encoding="utf-8")
    report = check(tmp_path / "books.csv")
    assert report.sample.n == 60 and report.sample.broken == 1 and len(report.text()) < 9000


def test_two_lines_of_headings_are_no_shifted_row(tmp_path):
    d = pd.DataFrame({f"question {i}": ["Response", *np.random.default_rng(i).choice(["Yes", "No"], 200)] for i in range(9)})
    d.insert(0, "id", [np.nan, *range(200)])
    d.to_csv(tmp_path / "survey.csv", index=False)
    assert not check(tmp_path / "survey.csv").sample.shifted


def test_long_texts_are_shown_where_they_differ():
    fox = "The quick brown fox jumps over the lazy dog near the {} Thames"
    both = [fox.format("River")] * 30 + [fox.format("river")] * 5 + ["  A shelf  with doors"] * 20 + ["  A shelf with doors"] * 5
    said = check(pd.DataFrame({"x": both + ["other", "more"] * 10, "y": range(80)})).text()
    assert "both “…dog near the river Thames” and “…dog near the River Thames” are used" in " ".join(said.split())
    assert "“A shelf with doors” also appears with other spaces in it" in " ".join(said.split())


def test_codes_for_blanks_with_a_decimal_point():
    r = np.random.default_rng(0)
    d = pd.DataFrame(
        {"sd": r.uniform(0.05, 1.2, 400).round(2), "doubt": r.uniform(0.05, 0.6, 400).round(2), "profit": r.normal(0, 3, 400).round(2)}
    )
    d.loc[:90, ["sd", "doubt"]] = -9.99, -0.99
    d.loc[91, "doubt"] = 0
    d.loc[:1, "profit"] = -0.99
    assert [f[0] for f in check(d)["disguised_blanks"].details["columns"]] == ["sd", "doubt"]


def test_a_strong_column_that_nobody_misses_is_no_leak():
    r = np.random.default_rng(1)
    y = r.integers(0, 2, 600)
    d = pd.DataFrame(
        {"smell": np.where(r.random(600) < 0.03, 1 - y, y)} | {f"x{i}": y + r.normal(0, 0.35, 600) for i in range(6)} | {"y": y}
    )
    report = check(d, "y")
    assert report["answer_leak"].details["columns"][0][1] > 0.85 and not report["answer_leak"].level
    alone = check(d[["smell", "x0", "y"]].assign(x0=r.normal(size=600)), "y")
    assert alone["answer_leak"].level  # here nothing else knows the answer


def test_where_the_answer_differs_from_a_column_no_rule_is_broken():
    r = np.random.default_rng(2)
    smell = r.integers(0, 12, 900)
    d = pd.DataFrame({"smell": [f"kind {x}" for x in smell], "y": np.where(smell % 2, "good", "bad"), "x": r.normal(size=900)})
    d.loc[:4, "y"] = "bad"
    assert "broken_rules" not in {x.test for x in check(d, "y").findings} and "broken_rules" in {x.test for x in check(d).findings}


def test_airports_may_be_called_nan():
    r = np.random.default_rng(0)
    codes = ["".join(x) for x in r.choice(list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), (400, 3))] + ["NAN", "UNK"]
    assert not check(pd.DataFrame({"iata": codes, "n": range(402)})).sample.columns[0].disguised.any()


def test_pieces_that_were_sent_back():
    d = clean()
    d["quantity"] = np.random.default_rng(1).integers(1, 30, N)
    d.loc[rows(d), "quantity"] *= -1
    report = check(d, "left")
    assert report["impossible_values"].details["columns"][0][0] == "quantity"
    assert why(report["impossible_values"], "en").endswith(SAY["en"]["refund"])


def test_songs_may_be_called_empty():
    songs = [f"Song {i % 700}" for i in range(2000)] + ["Empty", "?", "unknown", "n/a"]
    c = check(pd.DataFrame({"song": songs, "n": range(2004)})).sample.by_name["song"]
    assert set(c.texts[c.disguised]) == {"unknown", "n/a"}
    for column in ([f"{x}.5" for x in range(99)], [f"${x},000" for x in range(1, 100)], [f"2024-01-{x % 28 + 1:02}" for x in range(99)]):
        assert check(pd.DataFrame({"x": [*column, "?"]})).sample.columns[0].disguised.sum() == 1  # nothing is called "?" here


def test_the_example_shows_where_the_letters_are_broken():
    long = "A long story about a small town in the south, told by "
    d = pd.DataFrame({"a": [long + "JosÃ©"] * 3 + [long + "Ann"] * 40, "b": [long + "Jos\ufffd"] * 3 + ["x"] * 40})
    text = " ".join(check(d).text().split())
    assert "told by JosÃ©” should be" in text and "told by José”" in text and "told by Jos\ufffd” has lost letters for good" in text


def test_a_space_behind_a_name_changes_nothing():
    d = clean()
    copies(d)
    d.insert(0, "UniqueID ", np.arange(N) * 3 % 1009 + 5)
    assert check(d, "left")["duplicate_rows"].details["ignored"] == ["UniqueID "]


def test_what_excel_makes_of_sizes_and_genes():
    d = pd.DataFrame(
        {"staff": ["5-Jan", "25-Jun", "26-100", "100-500", "more"] * 20, "gene": ["TP53", "BRCA1", "SEPT9", "2-Sep", "MYC"] * 20}
    )
    report = check(d)
    found = {f[0]: f for f in report["date_trouble"].details["columns"]}
    assert found["staff"][1:4] == ["excel", "5-Jan", 40] and found["gene"][2] == "2-Sep"
    assert "Excel makes such dates out of entries like 6-25 or SEPT2" in " ".join(report.text().split())
    compile(report.script(), "script", "exec")
    assert not check(pd.DataFrame({"day": ["5-Jan", "25-Jun"] * 20}))["date_trouble"].level


def test_a_province_is_called_nan():
    names = [f"Province {i}" for i in range(60)] + ["Nan", "nan"]
    assert check(pd.DataFrame({"name": names, "x": range(62)})).sample.by_name["name"].disguised.sum() == 1


def test_a_finding_can_be_accepted(tmp_path, capsys):
    d = clean()
    copies(d)
    d.to_csv(tmp_path / "t.csv", index=False)
    report = check(d, "left")
    assert [r.test for r in report.critical] == ["duplicate_rows"]
    for name in ("duplicate_rows", "Repeated rows", "tekrar eden satır"):
        report = check(d, "left", ignore=[name])
        assert not report.findings and "accepted by you" in report.text() and "accepted by you" in report.html()
        assert [x["test"] for x in report.data()["results"] if x.get("accepted")] == ["duplicate_rows"]
        assert "duplicated" not in report.script()
    file = str(tmp_path / "t.csv")
    assert main([file, "-t", "left", "--strict"]) == 1
    assert main([file, "-t", "left", "--strict", "--ignore", "duplicate_rows,twin_columns"]) == 0
    with pytest.raises(SystemExit):
        main([file, "--ignore", "nonsense"])
    assert "no test is called 'nonsense'" in capsys.readouterr().err


def test_of_two_twins_the_one_that_people_can_read_stays():
    d = clean().assign(row_id=lambda d: d["job"].map({"nurse": 11, "driver": 12, "teacher": 13}))[["row_id", "job", "age", "left"]]
    d["changed"] = d["job"].map({"nurse": "2020-01-05", "driver": "2020-03-01", "teacher": "2021-07-09"})
    report = check(d, "left")
    assert report["twin_columns"].details["groups"] == [["row_id", "job"]]  # the day is something else
    assert "df = df.drop(columns=['row_id'])" in report.script()


def test_the_example_shows_what_is_wrong():
    d = pd.DataFrame({"votes": ["1"] * 9 + [f"{x:,}" for x in range(990, 1030)]})
    assert "numbers in the column votes are stored as text, for example “1,000”" in " ".join(check(d).text().split())


def test_a_zero_is_only_removed_where_it_is_impossible():
    d = clean()
    d["weight"] = d["age"] + 40
    d.loc[rows(d), ["weight", "pay"]] = 0
    report = check(d, "left")
    assert "A value of 0 is not possible here" not in " ".join(
        report.text().split()
    ) and "check whether these zeros were really measured" in " ".join(report.text().split())
    script = report.script()
    assert "\ndf['weight'] = df['weight'].mask(df['weight'] == 0)" in script and "A value of 0 is not possible here" in " ".join(
        script.replace("#", " ").split()
    )
    assert "#       df['pay'] = df['pay'].mask(df['pay'] == 0)" in script


def test_99999_may_be_the_largest_number_that_fits():
    d = clean()
    d["gain"] = (d["pay"] / 2).round()  # five digits
    d.loc[rows(d), ["gain", "visits"]] = 99999, 999
    report = check(d, "left")
    assert "In the column gain, “99999” may also mean “as much or more”" in " ".join(
        report.text().split()
    ) and "In the column visits, “999” may" not in " ".join(report.text().split())
    script = report.script()
    assert "\ndf['visits'] = df['visits'].mask(df['visits'].isin([999]))" in script
    assert "#       df['gain'] = df['gain'].mask(df['gain'].isin([99999]))" in script


# ---------- time ----------


def series(days=400, **more):
    """A file in the order of time, whose answer rises and falls with the seasons."""
    r, day = np.random.default_rng(4), np.arange(days)
    warm = 10 + 8 * np.sin(day / 58) + r.normal(0, 1, days)
    return pd.DataFrame(
        {"day": pd.date_range("2023-01-01", periods=days).astype(str), "sun": warm + r.normal(0, 4, days), "warm": warm}
    ).assign(**more)


def test_nobody_is_told_to_shuffle_a_file_that_is_in_the_order_of_time(tmp_path):
    d = series()
    report = check(d, "warm")
    assert "sorted_answers" not in {r.test for r in report.findings} and "in the order of day" in report.text()
    assert "sample(frac=1" not in report.script()
    report = check(d.drop(columns="day"), "warm")  # nobody can know that this is time
    assert "sorted_answers" in {r.test for r in report.findings}
    assert "Rows next to each other have similar answers" in " ".join(
        report.text().split()
    ) and "unless the order is that of time" in " ".join(report.text().split())


@pytest.mark.parametrize(
    "write",
    [
        lambda d: d.dt.strftime("%Y-%m"),
        lambda d: d.dt.strftime("%b %Y"),
        lambda d: d.dt.strftime("%b-%y"),
        lambda d: d.dt.strftime("%m/%Y"),
        lambda d: d.dt.strftime("%Y%m%d").astype(int),
        lambda d: d.dt.year,
        lambda d: d.dt.year - 1900,
    ],
)
def test_time_is_written_in_many_ways(write):
    r, n = np.random.default_rng(5), 600
    when = pd.Series(pd.date_range("1970-01-01", "1998-12-31", periods=n))
    x = r.normal(size=n)
    d = pd.DataFrame({"year": write(when), "x": x, "y1": 2 * x + np.arange(n) / 100 + r.normal(0, 0.3, n)})
    report = check(d, "y1")
    assert report["time_order"].level and report["time_order"].details["column"] == "year"
    space = {"df": d.sample(frac=1, random_state=0), "pd": pd}
    exec(code(report["time_order"], report.sample, "y1"), space)
    assert space["df"]["year"].tolist() == d["year"].tolist() and len(space["test"]) == n / 5


def test_the_model_knows_what_time_of_the_day_it_is():
    when = pd.Series(pd.date_range("2024-01-01", periods=1500, freq="h"))
    use = 3 + 2 * np.sin(when.dt.hour / 24 * 2 * np.pi) + (when.dt.day_name() == "Sunday") + np.random.default_rng(0).normal(0, 0.2, 1500)
    d = pd.DataFrame({"time": when.astype(str), "use": use})
    assert check(d, "use")["signal"].value > 80
    hour, day, month = check(d, "use").sample.columns[0].dates.parts()
    assert (hour - 1 == when.dt.hour).all() and len(set(zip(day, when.dt.day_name()))) == 7 and (month == when.dt.month).all()


def test_a_grade_that_was_cut_from_the_points():
    r = np.random.default_rng(2)
    d = pd.DataFrame({"half": r.normal(58, 15, 200).round(1), "other": r.normal(size=200)})
    d["points"] = (d["half"] + r.normal(0, 9, 200)).round(1)
    d["grade"] = pd.cut(d["points"], [-99, 40, 50, 65, 85, 999], labels=list("FDCBA")).astype(str)
    report = check(d, "grade")
    assert report["answer_leak"].details["found"] == ["points"] and report["answer_leak"].value == 1


def test_sentences_are_not_read_and_the_report_says_so():
    r = np.random.default_rng(2)
    said = [" ".join(r.choice(["we", "met", "at", "noon", "and", "left", "early"], 9)) for _ in range(300)]
    d = pd.DataFrame({"note": said, "x": r.normal(size=300), "y": r.integers(0, 2, 300)})
    assert "cannot read sentences (note)" in check(d, "y").text() and "sentences" not in check(d).text().replace("Teach", "")


@pytest.mark.parametrize("write", ["%m/%d/%y", "%d.%m.%y", "%b-%y", "%d-%b-%y"])
def test_a_year_with_two_digits(write):
    when = pd.Series(pd.date_range("1931-05-13", "1999-10-20", periods=200)).dt.floor("D")
    d = pd.DataFrame({"signed": when.dt.strftime(write), "x": range(200)})
    report = check(d)
    kinds = [f[1] for f in report["date_trouble"].details["columns"]]
    assert kinds == ["century"] and "pandas takes that for the year 20" in " ".join(report.text().split())
    space = {"df": d.copy(), "pd": pd}
    exec(code(report["date_trouble"], report.sample), space)
    assert (space["df"]["signed"].dt.year == when.dt.year).all()


def test_days_that_have_not_come_yet():
    when = pd.Series(pd.date_range("1950-01-01", "2023-01-01", periods=300)).dt.strftime("%Y-%m-%d")
    film = when.where(when > "1956", (when.str[:4].astype(int) + 100).astype(str) + when.str[4:])  # 1950 as 2050
    launch = when.copy()
    launch[7] = "2918-10-11"
    d = pd.DataFrame({"release_date": film, "launch": launch, "contract_end": launch, "x": range(300)})
    found = {f[0]: f for f in check(d)["impossible_values"].details["columns"]}
    assert set(found) == {"release_date", "launch"} and found["release_date"][4] == (film > "2030").sum() and found["launch"][4] == 1


def test_a_month_has_no_day_to_compare():
    r = np.random.default_rng(6)
    start = pd.Timestamp("2022-01-01") + pd.to_timedelta(r.integers(0, 700, 400), unit="D")
    end = start + pd.to_timedelta(r.integers(0, 200, 400), unit="D")
    d = pd.DataFrame({"start_date": start.astype(str), "end_month": end.strftime("%Y-%m")})  # the same month at times
    assert check(d)["broken_rules"].details["kept"][0]["columns"] == ["start_date", "end_month"]


def test_customer_numbers_are_no_shift(tmp_path):
    d = clean()
    d["customer_id"] = np.arange(N) * 7 % 991 + 1000
    other = clean().assign(customer_id=np.arange(N) * 7 % 991 + 90000)
    report = report_of(d, tmp_path, test=other.iloc[::-1])
    assert "customer_id" not in {c[0] for c in report["drift"].details["columns"]}


def test_a_year_that_explains_the_answer_is_no_leak():
    year, month = np.divmod(np.arange(144), 12)
    d = pd.DataFrame({"year": year + 1949, "month": month + 1, "passengers": 120 + 30 * year + 25 * np.sin(month / 2)})
    report = check(d, "passengers")
    assert report["answer_leak"].details["columns"][0][0] == "year" and report["answer_leak"].value > 0.85
    assert not {"answer_leak", "contradictions"} & {r.test for r in report.findings}


# ---------- files of all kinds ----------

CSV = clean().to_csv(index=False)


def test_packed_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name, module in (("t.csv.gz", "gzip"), ("t.csv.bz2", "bz2"), ("t.csv.xz", "lzma")):
        Path(name).write_bytes(pytest.importorskip(module).compress(CSV.encode()))
        report = check(name)
        assert report.sample.n == N and f"df = pd.read_csv('{name}')" in report.script()
        Path(name).write_bytes(Path(name).read_bytes()[:900])
        with pytest.raises(ValueError, match="is damaged"):
            check(name)


def test_a_zip_file_from_a_mac(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with zipfile.ZipFile("t.zip", "w") as z:
        z.writestr("data/", "")
        z.writestr("data/t.csv", CSV)
        z.writestr("__MACOSX/data/._t.csv", b"\0\5\x16\7")
        z.writestr("data/.DS_Store", b"\0")
    report = check("t.zip")
    assert report.sample.n == N and "ZipFile('t.zip').open('data/t.csv')" in report.text()
    space = {}
    exec(report.script(), space)
    assert len(space["df"]) == N
    with zipfile.ZipFile("two.zip", "w") as z:
        z.writestr("train.csv", CSV)
        z.writestr("test.csv", CSV)
    with pytest.raises(ValueError, match=r"holds 2 files: train.csv, test.csv\. Unpack it"):
        check("two.zip")


@pytest.mark.parametrize(
    "start, what",
    [
        (b"\n<!DOCTYPE html>\n<html><body>1, 2</body></html>", "a web page, not a table"),
        (b"%PDF-1.4\n%\xe2\xe3\n1 0 obj, 2\n", "a PDF, not a table"),
        (b"SQLite format 3\0" + bytes(4000), "a database, not a table"),
        (b"\x80\4\x95\n\0\0\0", "a pickle, not a table"),
        (b"version https://git-lfs.github.com/spec/v1\noid sha256:4d7a\nsize 12345\n", "git lfs pull"),
        (bytes(range(256)) * 9, "not a table in text form"),
        (b"@relation x\n@attribute a real\n@data\n{0 1, 3 5}\n", "ARFF file of a kind"),
    ],
)
def test_what_is_no_table_gets_a_plain_answer(start, what, tmp_path):
    (tmp_path / "t.csv").write_bytes(start)
    with pytest.raises(ValueError, match=what):
        check(tmp_path / "t.csv")


def test_what_is_in_a_file_counts_and_not_its_name(tmp_path):
    clean().to_parquet(tmp_path / "t.parquet")
    (tmp_path / "t.parquet").rename(tmp_path / "parquet.csv")
    clean().to_excel(tmp_path / "t.xlsx", index=False)
    (tmp_path / "t.xlsx").rename(tmp_path / "excel.csv")
    (tmp_path / "text.xls").write_text(CSV.replace(",", "\t"))
    for name, how in (("parquet.csv", "read_parquet"), ("excel.csv", "read_excel"), ("text.xls", "read_csv")):
        report = check(tmp_path / name)
        assert (report.sample.n, report.sample.reader) == (N, how)


def test_arff(tmp_path):
    rows = [f"{i % 9}.5, ?, 'very, good'" if i % 7 else f"{i % 5}.1, 3, bad" for i in range(90)]
    head = [
        "% Fisher's paper",
        "@RELATION x",
        "@ATTRIBUTE length REAL",
        "@attribute 'petal width' numeric",
        "@attribute class {bad,'very, good'}",
    ]
    (tmp_path / "t.arff").write_text("\n".join([*head, "", "@DATA", *rows, "%"]) + "\n")
    report = check(tmp_path / "t.arff")
    assert [c.name for c in report.sample.columns] == ["length", "petal width", "class"] and report.sample.n == 90
    assert set(report.sample.by_name["class"].texts) == {"bad", "very, good"} and report.sample.by_name["petal width"].filled == 13
    assert "disguised_blanks" not in {r.test for r in report.findings}  # "?" is how this format writes a blank
    assert "The file has no column names" not in report.text()


def test_a_file_on_the_web(tmp_path):
    (tmp_path / "t.csv").write_text(CSV)
    with http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    ) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        at = f"http://127.0.0.1:{server.server_address[1]}/"
        report = check(at + "t.csv?raw=1")
        assert (report.sample.name, report.sample.n) == ("t.csv", N) and f"pd.read_csv('{at}t.csv?raw=1')" in report.script()
        with pytest.raises(ValueError, match="could not be fetched: HTTP Error 404"):
            check(at + "missing.csv")
        server.shutdown()


@pytest.mark.parametrize(
    "text, what",
    [
        ('{"a": 1}\n{"a": 2}\n{"a":\n', "line 3, Expecting value"),
        ('{"count": 2, "results": [{"a": 1}, {"a": 2}]}', "holds its table under 'results'"),
        ('{"data": [{"a": 1}, {"a": 2}]}', "holds its table under 'data'"),
        ('{"a": [1, 2, 3], "b": [1]}', "does not hold a table: All arrays"),
        ('{"message": "Not Found"}', "does not hold a table"),
    ],
)
def test_json_that_is_no_table(text, what, tmp_path):
    (tmp_path / "t.json").write_text(text)
    with pytest.raises(ValueError, match=what):
        check(tmp_path / "t.json")


def test_a_line_of_json_ends_where_the_line_ends(tmp_path):
    lines = [json.dumps({"i": i, "t": "one\u2028two\u0085three"}, ensure_ascii=False) for i in range(40)]
    (tmp_path / "t.jsonl").write_text("\n".join(lines), encoding="utf-8")
    assert check(tmp_path / "t.jsonl").sample.n == 40


# ---------- names and rows of a DataFrame ----------


def test_the_same_name_twice():
    d = pd.DataFrame(np.c_[np.arange(60) % 7, np.ones(60), np.arange(60) % 5], columns=["a", "b", "a"])
    space = {"df": d.assign(b=1)}
    exec(check(d).script().replace("df.to_csv", "#"), space)
    assert list(space["df"].columns) == ["a", "a (2)"]


def test_rows_are_called_by_their_own_names():
    d = clean()
    d.loc[5, "pay"] = 9e9
    for index, line in (
        (np.arange(N), "df.loc[[5], ['pay']]"),
        (np.arange(N) + 100, "df.loc[[105], ['pay']]"),
        (np.zeros(N, int), "df[['pay']].iloc[[5]]"),
    ):
        named = d.set_index(index)
        assert line in check(named, "left").text()
        assert (eval(line, {"df": named}) == 9e9).all(axis=None)


def test_whatever_pandas_can_turn_into_a_table():
    rows = clean().head(50)
    for data in (rows.to_dict("records"), rows.to_dict("list"), rows.to_numpy()):
        assert len(check(data).sample.columns) == 6
    assert check(rows["age"]).sample.n == 50
    pl = pytest.importorskip("polars")
    assert check(pl.from_dict(rows.to_dict("list")).lazy()).sample.n == 50


def test_an_unknown_test_is_a_key_error():
    with pytest.raises(KeyError, match="was not measured"):
        check(clean())["answer_leek"]


# ---------- hostile files ----------


def test_no_name_becomes_code(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    evil = "import os; os.mkdir('hacked')"
    d = pd.DataFrame({f"a\r{evil}": [7] * 60, f"b\u2028{evil}": ["?"] * 5 + list(range(55)), f"'); {evil} #": [1] * 60, "c": range(60)})
    name = "t.csv" if sys.platform == "win32" else f"t\n{evil}\n#.csv"
    d.to_csv(name, index=False)
    exec(check(name).script(), {})
    assert not Path("hacked").exists()


def test_the_screen_gets_no_orders():
    """A file may hold characters that clear a terminal or write backwards."""
    d = pd.DataFrame({"\x1b[2Ja\x00": ["?"] * 5 + list(range(55)), "\u202eb": ["?"] * 5 + list(range(55)), "c": ["\x1b[31mx"] * 60})
    report = check(d)
    for text in (report.text(), report.html(), report.script()):
        assert not {"\x1b", "\x00", "\u202e"} & set(text)
    assert "\\x1b[2Ja" in report.text()


def test_json_without_infinity():
    d = pd.DataFrame({"a": [np.inf, -np.inf, np.nan, *range(57)], "b": [1e308, -1e308, 1e-300] * 20, "y": [0, 1, 1.5] * 20})
    json.loads(check(d, "y").json(), parse_constant=lambda x: pytest.fail(x))


@pytest.mark.parametrize("wrong", ["folder", "missing", "output"])
def test_errors_are_one_line(wrong, tmp_path, capsys):
    clean().to_csv(tmp_path / "t.csv", index=False)
    call = {"folder": [tmp_path], "missing": [tmp_path / "no.csv"], "output": [tmp_path / "t.csv", "--html", tmp_path / "no" / "x.html"]}[
        wrong
    ]
    with pytest.raises(SystemExit) as stop:
        main([str(x) for x in call])
    err = capsys.readouterr().err
    assert stop.value.code == 2 and err.startswith("bloodwork: ") and err.count("\n") == 1


def test_one_is_not_many(tmp_path):
    d = clean()
    d.loc[3, "left"] = np.nan
    text = report_of(d, tmp_path).text()
    assert "1 row has no answer." in text and "1 rows" not in text


# ---------- what reading many reports brought up ----------


def column_of(*pairs, n=200):
    """A column in which every word stands as often as said, in no order."""
    out = [w for w, k in pairs for _ in range(k)]
    return list(np.random.default_rng(3).permutation(np.array((out * n)[:n], dtype=object)))


def test_initials_are_spellings():
    d = pd.DataFrame(
        {"sex": column_of(("Male", 9), ("Female", 9), ("M", 1), ("F", 1)), "size": column_of(("S", 1), ("M", 1), ("Large", 2))}
    )
    d["row"] = np.arange(200) % 17
    found = check(d)["spelling_variants"].details["columns"]
    assert [f[0] for f in found] == ["sex"] and sorted(x[:2] for x in found[0][1]) == [["F", "Female"], ["M", "Male"]]


def test_x_and_y_are_a_place():
    r = np.random.default_rng(1)
    d = pd.DataFrame({"x": r.normal(size=99), "y": r.normal(size=99), "tree": column_of(("oak", 1), ("elm", 2), n=99)})
    assert check(d).target is None and check(d.drop(columns="x")).target == "y"


def test_codes_with_letters_are_no_numbers():
    r = np.random.default_rng(1)
    some = [str(x) if i % 12 else f"A{x}" for i, x in enumerate(r.integers(100, 999, 200))]
    d = pd.DataFrame(
        {"product_code": some, "weight": [str(x) if i % 12 else f"about {x}" for i, x in enumerate(r.integers(100, 999, 200))]}
    )
    assert [f[0] for f in check(d)["mixed_columns"].details["columns"]] == ["weight"]


def test_twins_mean_the_same():
    """Ten towns: latitude and longitude split the rows alike, and still say two different things."""
    r = np.random.default_rng(1)
    town = r.integers(0, 10, 400)
    d = pd.DataFrame({"town": [f"town {x}" for x in town], "lat": r.uniform(-60, 60, 10)[town], "lon": r.uniform(-90, 90, 10)[town]})
    d["town_id"] = r.permutation(10)[town] * 7 + 3
    d["people"], d["n"] = r.integers(20_000, 900_000, 10)[town], r.normal(size=400)
    assert check(d)["twin_columns"].details["groups"] == [["town", "town_id"]]


def test_a_return_is_looked_at_first():
    r = np.random.default_rng(1)
    d = pd.DataFrame({"quantity": r.integers(1, 6, 300), "age": r.integers(20, 60, 300), "z": r.normal(size=300)})
    d.loc[7, ["quantity", "age"]] = [-1, 640]
    report = check(d)
    assert "df.loc[[7], ['quantity']]" in report.text() and "df['age'].mask(" in report.text()
    assert "print(df.loc[[7], ['quantity']])" in report.script()


def run_step(d, test, tmp_path, target=None):
    """The table after the one step of the repair that belongs to this test."""
    path = tmp_path / "t.csv"
    d.to_csv(path, index=False)
    report = check(path, target)
    space = {"pd": pd, "df": pd.read_csv(path)}
    exec(code(report[test], report.sample, target), space)
    return space["df"]


def test_rows_that_are_totals_are_no_outliers(tmp_path):
    rng = np.random.default_rng(0)
    rows = [(y, r, int(rng.integers(50, 90))) for y in range(2000, 2020) for r in ("north", "south", "east", "west")]
    d = pd.DataFrame(rows, columns=["year", "region", "bags"])
    d.loc[5, "bags"] = 7000
    sums = d.groupby("year", as_index=False)["bags"].sum().assign(region="Total")
    d = pd.concat([d, sums[d.columns]], ignore_index=True)
    found = check(d)["stray_values"]
    assert [f[0] for f in found.details["totals"]] == ["region"]
    assert found.details["columns"][0][1] == 1 and found.details["columns"][0][4] == [5]  # not the total of that year as well
    after = run_step(d, "stray_values", tmp_path)  # the row that is shown is still there when the totals are gone
    assert "Total" not in set(after["region"]) and len(after) == 80


def test_every_spelling_is_written_out(tmp_path):
    towns = [
        "Ankara",
        "Bursa",
        "Adana",
        "Konya",
        "Mersin",
        "Samsun",
        "Trabzon",
        "Malatya",
        "Kayseri",
        "Sivas",
        "Tokat",
        "Ordu",
        "Rize",
        "Van",
        "Bitlis",
        "Siirt",
    ]
    d = pd.DataFrame({"town": towns * 6 + [t.upper() for t in towns], "k": range(16 * 7)})
    report = check(d)
    shown = report._steps()
    lines = next(lines for r, _, _, lines in shown if r.test == "spelling_variants")
    assert "and 4 more" in lines and len(lines.splitlines()) == 15  # a report has room for twelve
    assert report.script().count("': '") == 16  # the script has them all
    assert sorted(run_step(d, "spelling_variants", tmp_path)["town"].unique()) == sorted(towns)


def test_the_spelling_that_wins(tmp_path):
    """The most common one, without the spaces around it. Of two equals the one that looks like the rest of the column."""
    d = pd.DataFrame({"job": ["clerk "] * 9 + ["clerk"] * 3 + ["Nurse", "nurse", "driver", "cook"] * 5, "k": range(32)})
    assert set(run_step(d, "spelling_variants", tmp_path)["job"]) == {"clerk", "nurse", "driver", "cook"}
    d = pd.DataFrame({"city": ["Des Moines", "DesMoines", "Oslo", "Rome", "Paris"] * 6, "k": range(30)})
    assert set(run_step(d, "spelling_variants", tmp_path)["city"]) == {"Des Moines", "Oslo", "Rome", "Paris"}


def test_a_copy_with_a_space_at_the_end(tmp_path):
    d = pd.DataFrame(
        {"title": [f"film {i}" for i in range(60)], "year": [1950 + i for i in range(60)], "minutes": [80 + i % 40 for i in range(60)]}
    )
    d = pd.concat([d, d.head(3).assign(title=d.title.head(3) + "\u00a0")], ignore_index=True)
    assert check(d)["duplicate_rows"].details["rows"] == 3
    assert len(run_step(d, "duplicate_rows", tmp_path)) == 60


def test_a_note_that_another_column_holds_already(tmp_path):
    rng = np.random.default_rng(0)
    smokes = rng.random(300) < 0.3
    d = pd.DataFrame(
        {
            "smoker": np.where(smokes, "yes", "no"),
            "daily": np.where(smokes, rng.integers(1, 40, 300), np.nan),
            "age": rng.integers(18, 80, 300),
        }
    )
    d["shoe"] = np.where(rng.random(300) < 0.4, rng.integers(36, 47, 300), np.nan)
    after = run_step(d, "emptiest_column", tmp_path)
    assert list(after.columns) == ["smoker", "age", "shoe_known"]  # who smokes is known already


def test_an_answer_that_says_unknown(tmp_path):
    d = pd.DataFrame({"age": range(200), "class": ["a", "b", "c", "b"] * 49 + [None, "unknown", "unknown", "?"]})
    assert check(d, "class")["unanswered_rows"].details["rows"] == 4
    assert set(run_step(d, "unanswered_rows", tmp_path, "class")["class"]) == {"a", "b", "c"}


def test_columns_that_share_their_words_share_their_spelling(tmp_path):
    d = pd.DataFrame({"first": ["DUI - Enhanced"] * 20 + ["DUI- Enhanced"] * 3 + ["Battery", "Theft"] * 11 + ["Arson"], "k": range(46)})
    d["second"] = (["DUI- Enhanced"] * 4 + ["DUI - Enhanced"] * 2 + ["Battery", "Theft"] * 20)[:46]
    d["sex"], d["unit"] = (["M", "F"] * 20 + ["m"] * 6), ["m", "cm"] * 23
    after = run_step(d, "spelling_variants", tmp_path)
    assert set(after["first"]) == {"DUI - Enhanced", "Battery", "Theft", "Arson"} and set(after["second"]) == {
        "DUI - Enhanced",
        "Battery",
        "Theft",
    }
    assert set(after["sex"]) == {"M", "F"} and set(after["unit"]) == {"m", "cm"}


def test_a_report_has_no_room_for_all_of_forty_columns():
    d = pd.DataFrame({f"c{i}": [1] * 60 for i in range(40)} | {"x": range(60)})
    report = check(d)
    (lines,) = [lines for r, _, _, lines in report._steps() if r.test == "constant_columns"]
    assert "'c11'" in lines and "'c12'" not in lines and "and 28 more" in lines
    assert all(f"'c{i}'" in report.script() for i in range(40))


def test_two_dashes_in_one_column(tmp_path):
    d = pd.DataFrame({"place": ["18–36", "13–16", "17–20", "1", "2", "3"] * 8 + ["14-16"] * 6 + ["14–16"] * 3, "k": range(57)})
    assert set(run_step(d, "spelling_variants", tmp_path)["place"]) == {"18–36", "13–16", "17–20", "1", "2", "3", "14–16"}


def test_a_copy_of_the_answer_is_a_leak_although_the_others_know_as_much():
    """In a table that explains its answer well, a leak costs the test model nothing. It is one all the same."""
    rng = np.random.default_rng(0)
    a, b, c = rng.integers(0, 4, (3, 1500))
    answer = np.where(a + b + c > 4, "yes", "no")
    d = pd.DataFrame({"a": a, "b": b, "c": c, "answer": answer})
    plain = check(d, "answer")
    assert plain["signal"].value > 97 and not plain["answer_leak"].level
    flips = rng.random(1500) < 0.03
    leaks = {
        "copy": np.where((answer == "yes") ^ flips, "x", "z"),
        "refund": np.where((answer == "yes") ^ flips, rng.integers(1, 400, 1500), 0),
        "sure": np.where(answer == "yes", "x", "z"),
    }
    for name, column in leaks.items():
        assert check(d.assign(**{name: column}), "answer")["answer_leak"].details["found"] == [name]


def test_blanks_that_are_empty_texts():
    """A table from read_csv(dtype=str, keep_default_na=False), or after fillna(""): every form of the report has to stand it."""
    ages = ["", "31", "04", "25", "62", "", "47"] * 10
    d = pd.DataFrame(
        {"age": ages, "code": ["", "+4915112345678"] * 35, "city": ["Oslo", "", "Rome", " ", "Bern", "Oslo", ""] * 10, "k": range(70)}
    )
    for target in (None, "city", "age"):
        report = check(d, target)
        report.text(), report.html(), report.json(), report.question(), compile(report.script(), "script", "exec")
    assert report._repr_html_()


def test_the_question_about_many_columns_that_never_change():
    d = pd.DataFrame({f"f{i}": [i % 3] * 80 for i in range(24)} | {f"g{i}": [0, 1] * 40 for i in range(12)} | {"y": [0, 1, 1, 0] * 20})
    asked = check(d, "y").question()
    assert "f#" in asked and "g#" in asked


def test_the_report_on_the_page_has_no_scroll_bar_of_its_own():
    """The bar made the text narrower and higher, the frame grew, the bar went, and the report shook without end on some screens."""
    page = (Path(__file__).parents[1] / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'd.documentElement.style.overflow = "hidden"' in page and "Math.ceil(d.documentElement.getBoundingClientRect().height)" in page


def test_every_reason_belongs_to_what_was_found():
    """A year of two digits has nothing to do with the order of day and month, and a rare answer nothing with a common one."""
    d = pd.DataFrame({"answer": ["a"] * 60 + ["b"] * 60 + ["c"] * 4, "x": range(124)})
    rare = why(check(d, "answer")["class_balance"], "en")
    assert "never learns it" in rare and "share of correct answers" not in rare
    most = why(check(d.assign(answer=["a"] * 116 + ["b"] * 8), "answer")["class_balance"], "en")
    assert "share of correct answers" in most and "never learns it" in most


def test_reasons_are_whole_sentences():
    for lang in ("en", "tr"):
        for text in WHY[lang].values():
            assert text.endswith(".") and len(text.split()) >= (12 if lang == "tr" else 18), text
