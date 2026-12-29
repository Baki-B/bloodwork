"""Known flaws of famous datasets, each confirmed by counting it directly. Does the report point at them?

usage: python audit/run_famous.py          (the files go into the folder famous of BLOODWORK_DATA)

Where the files come from: jbrownlee/Datasets (Pima, Adult, Abalone, red wine, oil spill, breast cancer), selva86/datasets
(Boston, bank marketing, diamonds, supermarket, spam), rfordatascience/tidytuesday (hotel bookings, coffee), EpistasisLab/pmlb
(irish, collins, bodyfat), vincentarelbundock/Rdatasets (CreditCard, birthwt, starwars, ames, august_senate_polls),
rfordatascience/tidytuesday (peaks, museums, athletes, colony), mwaskom/seaborn-data (Titanic), justmarkham/DAT8 (hitters,
bikeshare, chipotle), Shreyas3108/house-price-prediction (kc_house), YBI-Foundation/Dataset (bigmart: Big Sales Data),
rashida048/Datasets (nhanes), amankharwal/Website-data (student-mat), 4GeeksAcademy/data-preprocessing-project-tutorial (airbnb_nyc),
krishnaik06/playstore-Dataset (googleplaystore), propublica/compas-analysis (compas: compas-scores-two-years), selva86/datasets
(college), ArjunAnilPillai/Chronic-Kidney-Disease-dataset (kidney), sundeepblue/movie_rating_prediction (movie_metadata),
ryanschaub/Mobile-Games-A-B-Testing-with-Cookie-Cats (cookie_cats), jakevdp/data-CDCbirths (births), gastonstat/CreditScoring
(credit_scoring), lutzhamel/fake-news (fakenews: fake_or_real_news), alexeygrigorev/mlbookcamp-code (mlcar), codebasics/py (hr_comma),
the others under these names from UCI or Kaggle."""

import json
import sys
import warnings

from corpus import DATA

import bloodwork

warnings.simplefilter("ignore")
BLANK, ZERO, COPY, STRAY, SAME, TWIN = (
    {x} for x in ("disguised_blanks", "zero_blanks", "duplicate_rows", "stray_values", "constant_columns", "twin_columns")
)
LATE, NEVER, RULE = {"known_too_late"}, {"impossible_values"}, {"broken_rules"}
WRONG, SPELL, MIXED = {"wrong_answers"}, {"spelling_variants"}, {"mixed_columns"}
LEAK, FORMULA, CUT, EMPTY, RARE = (
    {"answer_leak"},
    {"formula_leak", "answer_leak"},
    {"capped_values"},
    {"emptiest_column"},
    {"class_balance"},
)

# file: (answer column, [(what is wrong, the tests that may find it, the column, the row or the word that has to be named)])
KNOWN = {
    "pima-indians-diabetes.csv": (
        "column_9",
        [
            ("5 people with a glucose of 0", ZERO, "column_2"),
            ("35 blood pressures of 0", ZERO, "column_3"),
            ("227 skin folds of 0", ZERO, "column_4"),
            ("374 insulin values of 0", ZERO, "column_5"),
            ("11 body mass indexes of 0", ZERO, "column_6"),
        ],
    ),
    "adult-all.csv": (
        "column_15",
        [
            ("? for the employer", BLANK, "column_2"),
            ("? for the job", BLANK, "column_7"),
            ("? for the country", BLANK, "column_14"),
            ("a capital gain of 99999", BLANK | CUT | STRAY, "column_11"),
            ("education written twice", TWIN, "column_5"),
        ],
    ),
    "BostonHousing.csv": ("medv", [("house prices cut off at 50", CUT, "medv")]),
    "california.csv": (
        "median_house_value",
        [
            ("house prices cut off at 500001", CUT, "median_house_value"),
            ("income cut off at 15.0001", CUT, "median_income"),
            ("house age cut off at 52", CUT, "housing_median_age"),
        ],
    ),
    "abalone.csv": (
        "column_9",
        [("2 shells with a height of 0", ZERO, "column_4"), ("a height of 1.13, the usual is 0.14", STRAY, "column_4")],
    ),
    "telco.csv": ("Churn", [("11 total charges are a space", BLANK, "TotalCharges")]),
    "airquality.csv": (None, [("-200 means not measured", BLANK, "CO(GT)"), ("-200 in the second sensor", BLANK, "NMHC(GT)")]),
    "hotels.csv": (
        "is_canceled",
        [
            ("reservation_status is the answer", LEAK, "reservation_status"),
            ("31,994 repeated bookings", COPY, None),
            ("a room for 5400 a night", STRAY, "adr"),
        ],
    ),
    "titanic.csv": (
        "survived",
        [
            ("alive is the answer", LEAK, "alive"),
            ("deck is mostly blank", EMPTY, "deck"),
            ("class written twice", TWIN, "class"),
            ("harbour written twice", TWIN, "embark_town"),
        ],
    ),
    "titanic3.csv": (
        "survived",
        [
            ("only survivors have a lifeboat number", LEAK, "boat"),
            ("only the dead have a body number", LEAK, "body"),
            ("body numbers are mostly blank", EMPTY, "body"),
        ],
    ),
    "CreditCard.csv": ("card", [("only card holders spend with the card", LEAK, "expenditure")]),
    "bikeday.csv": ("cnt", [("casual + registered riders = all riders", FORMULA, "casual")]),
    "birthwt.csv": ("low", [("low is calculated from the weight", LEAK, "bwt")]),
    "starwars.csv": (None, [("Jabba weighs 1358 kg", STRAY, "mass")]),
    "coffee.csv": (
        "total_cup_points",
        [("the total is the sum of the parts", FORMULA, None), ("a farm 190 km above the sea", STRAY, "altitude_mean_meters")],
    ),
    "winequality-red.csv": ("column_12", [("240 repeated wines", COPY, None)]),
    "creditcard.csv": ("column_31", [("fraud is 0.17% of the rows", RARE, None), ("1,081 repeated rows", COPY, None)]),
    "bank-additional-full.csv": (
        "y",
        [
            ("pdays 999 means never called", BLANK, "pdays"),
            ("unknown for the job", BLANK, "job"),
            ("unknown for the loan", BLANK, "loan"),
            ("the length of a call is known when it is over", LATE, "duration"),
        ],
    ),
    "ames.csv": ("price", [("a garage built in 2207", NEVER | STRAY, "Garage.Yr.Blt")]),
    "peaks.csv": (None, [("a peak first climbed in 201", NEVER | STRAY, "first_ascent_year")]),
    "museums.csv": (None, [("a latitude of 99.999999", NEVER, "Latitude")]),
    "august_senate_polls.csv": (None, [("a poll that ended before it began", RULE, "end_date")]),
    "athletes.csv": (None, [("89 names of athletes among the countries", RULE, "country")]),
    "marketing.csv": (
        "Response",
        [
            ("an income of 666666", STRAY | BLANK, "Income"),
            ("born in 1893", STRAY, "Year_Birth"),
            ("Z_Revenue never changes", SAME, "Z_Revenue"),
            ("Z_CostContact never changes", SAME, "Z_CostContact"),
            ("182 repeated customers under another number", COPY, None),
        ],
    ),
    "melbourne.csv": (
        "Price",
        [
            ("a house built in 1196", STRAY, "YearBuilt"),
            ("a building of 44515 square metres", STRAY, "BuildingArea"),
            ("a plot of 433014 square metres", STRAY, "Landsize"),
        ],
    ),
    "diamonds.csv": (
        "price",
        [
            ("8 diamonds with a length of 0", ZERO, "x"),
            ("20 diamonds with a depth of 0", ZERO, "z"),
            ("a diamond 58.9 mm wide", STRAY, "y"),
            ("a diamond 31.8 mm deep", STRAY, "z"),
        ],
    ),
    "supermarket_sales.csv": (
        None,
        [("the margin never changes", SAME, "gross margin percentage"), ("tax, total, cost and income are one number", TWIN, "Tax 5%")],
    ),
    "oil-spill.csv": ("column_50", [("a column that never changes", SAME, "column_23")]),
    "breast-cancer-wisconsin.csv": ("column_10", [("16 values are ?", BLANK, "column_6")]),
    "spam.csv": (None, [("391 repeated mails", COPY, None)]),
    "irish.tsv.gz": ("target", [("the level reached is the answer", LEAK, "Educational_level")]),
    "collins.tsv.gz": ("target", [("the genre is the answer", LEAK, "Genre")]),
    "560_bodyfat.tsv.gz": ("target", [("fat was calculated from density", LEAK, "Density")]),
    # D. C. Hoaglin and P. F. Velleman corrected these in 1995 (The American Statistician 49, 277-285)
    "hitters.csv": (
        "Salary",
        [
            ("Steve Sax earned 740 and not 90", WRONG, 282),
            ("Jeffrey Leonard earned 900 and not 100", WRONG, 153),
            ("Mike Schmidt stands next to the career of somebody else", WRONG, 217),
            ("so does Terry Kennedy", WRONG, 295),
            ("so does R. J. Reynolds", WRONG, 261),
            ("Dave Henderson earned 525 and not 325", WRONG, 78),
        ],
    ),
    "kc_house.csv": (
        "price",
        [("a house with 33 bedrooms", STRAY, "bedrooms"), ("20,699 houses were renovated in the year 0", ZERO, "yr_renovated")],
    ),
    "airbnb_nyc.csv": (None, [("11 rooms for nothing", ZERO, "price"), ("a stay of at least 1250 nights", STRAY, "minimum_nights")]),
    "bikeshare.csv": (
        "count",
        [("casual + registered riders = all riders", FORMULA, "casual"), ("22 hours with a humidity of 0", ZERO, "humidity")],
    ),
    "bigmart.csv": (
        "Item_Outlet_Sales",
        [
            ("LF next to Low Fat", SPELL, "LF"),
            ("reg next to Regular", SPELL, "reg"),
            ("879 products take up no room on the shelf", ZERO, "Item_Visibility"),
        ],
    ),
    "sales_april.csv": (
        None,
        [("35 rows hold the names of the columns", {"mixed_columns"}, "header"), ("59 rows are blank", {"empty_cells"}, None)],
    ),
    "co2.csv": (
        None,
        [
            ("-9.99 means no value", BLANK, "Standard Deviation"),
            ("-1 means no value", BLANK, "Number of Days"),
            ("-0.99 means no value", BLANK, "Uncertainty"),
        ],
    ),
    "attrition.csv": (
        "Attrition",
        [
            ("everybody is one employee", SAME, "EmployeeCount"),
            ("everybody is over 18", SAME, "Over18"),
            ("everybody works 80 hours", SAME, "StandardHours"),
        ],
    ),
    "mushrooms.csv": ("type", [("2,480 stalk roots are ?", BLANK, "stalk_root"), ("the veil never changes", SAME, "veil_type")]),
    "layoffs.csv": (
        None,
        [
            ("Crypto Currency next to CryptoCurrency", SPELL, "CryptoCurrency"),
            ("United States. next to United States", SPELL, "United States."),
            ("5 repeated rows", COPY, None),
        ],
    ),
    "nhanes.csv": (
        None,
        [
            ("9 means that they do not know", BLANK, "SMQ020"),
            ("999 drinks a day mean the same", BLANK, "ALQ130"),
            ("26 people with a blood pressure of 0", ZERO, "BPXDI1"),
            ("everybody above 80 is 80 years old", CUT, "RIDAGEYR"),
        ],
    ),
    "student-mat.csv": ("G3", [("38 pupils with 0 points", ZERO, "G3")]),
    "heart.csv": ("target", [("a patient who is there twice", COPY, None)]),
    "netflix.csv": (None, [("films that Excel has renamed, such as Oct-01", {"date_trouble"}, "title")]),
    "chipotle.tsv": (None, [("prices written as $2.39", {"mixed_columns"}, "item_price")]),
    "colony.csv": (None, [("the United States stand among the states", STRAY, "United States")]),
    "googleplaystore.csv": (
        None,
        [
            ("row 10,472 has no category, and all that follows stands one column too far left", MIXED, "shifted"),
            ("800 prices written as $4.99", MIXED, "Price"),
            ("483 repeated rows", COPY, None),
        ],
    ),
    "compas.csv": (
        "two_year_recid",
        [
            ("the charge of the next crime is only known when there was one", LEAK, "r_charge_degree"),
            ("so is its date", LEAK, "r_offense_date"),
            ("and whether it was a violent one", LEAK, "vr_charge_degree"),
            ("is_recid is nearly the answer", LEAK, "is_recid"),
        ],
    ),
    "college.csv": (
        "Private",
        [
            ("118 of 100 students graduate", NEVER, "Grad.Rate"),
            ("103 of 100 teachers have a PhD", NEVER | STRAY | {"wrong_numbers"}, "PhD"),
        ],
    ),
    "kidney.csv": ("class", [("ckd with a tab behind it is one more answer", SPELL, "ckd\t"), ("a ? with a tab before it", BLANK, "pcv")]),
    "movie_metadata.csv": ("imdb_score", [("45 films with 16 instead of 16:9", STRAY, "aspect_ratio"), ("45 repeated rows", COPY, None)]),
    "cookie_cats.csv": ("retention_7", [("a player who played 49,854 rounds", STRAY, "sum_gamerounds")]),
    "births.csv": (None, [("350 days with the number 99", BLANK, "day")]),
    "credit_scoring.csv": (
        "Status",
        [(f"99999999 for a missing number in {c}", BLANK, c) for c in ("Income", "Assets", "Debt")],
    ),
    "fakenews.csv": ("label", [("all ids up to 5,276 are real and all others fake", LEAK, "id")]),
    "mlcar.csv": (
        "MSRP",
        [
            ("1,036 cars for exactly 2,000 dollars", CUT, "MSRP"),
            ("354 miles per gallon", STRAY, "highway MPG"),
            ("715 repeated rows", COPY, None),
        ],
    ),
    "hr_comma.csv": ("left", [("3,008 repeated rows", COPY, None)]),
}

if __name__ == "__main__":
    found, missed = 0, []
    for name, (target, flaws) in KNOWN.items():
        if not (DATA / "famous" / name).exists():
            sys.exit(f"{DATA / 'famous' / name} is missing")
        report = bloodwork.check(DATA / "famous" / name, target)
        flagged = {r.test: json.dumps(r.details) for r in report.findings}
        for what, tests, column in flaws:
            if isinstance(column, int):
                hit = column in report["wrong_answers"].details["at"] and "wrong_answers" in flagged
            else:
                hit = any(t in flagged and (column is None or json.dumps(column) in flagged[t]) for t in tests)
            found += hit
            missed += [] if hit else [f"{name}: {what}"]
        print(f"{name:32}{len(flaws):3} known, flags: {', '.join(flagged)}")
    print(f"{found} of {found + len(missed)} found. Missed: {'; '.join(missed)}")
