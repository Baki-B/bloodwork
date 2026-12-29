# Does it keep its promises?

A tool that judges data should be judged itself. This page says how that was done, what came out, and what is missed.
The scripts are in [audit/](../audit).

## Faults of a known size

Faults were put into real public tables on purpose, each in several doses, and the finished file was handed to bloodwork. A
fault counts as found when a fitting test raises a flag **and names the damaged column**. “Unrelated flags” is the share of
runs in which a test that has nothing to do with the fault raised a flag it had not raised before, the worst dose of each row.

### In a table and its columns

6,223 runs in 150 tables: **98% found**. The rules were written while looking at other tables. These were drawn afterwards,
93 of them for the first time. The claims about impossible values and broken rules are the exception: they were read for all public tables while the
rules were written. Ids and years are left out where a measurement is damaged: nobody can say that the id 101,000 is a slipped
decimal point.

| Fault | Found | Unrelated flags |
|---|---|---|
| A column left mostly blank | 60% blank: 100%; 95% blank: 100% | 6% |
| `?`, `n.a.` or `unknown` among numbers | 1 row: 100%; 1% of rows: 100%; 10% of rows: 100% | 1% |
| The same marks among words | 1 row: 100%; 1% of rows: 100%; 10% of rows: 100% | 2% |
| 999 or -999 for "not measured" | 1 row: 94%; 2 rows: 100%; 1% of rows: 98%; 10% of rows: 99% | 3% |
| 0 for "not measured" | 2 rows: 100%; 1% of rows: 89%; 10% of rows: 98% | 13% |
| 1900-01-01 or 9999-12-31 for "no date" | 3 rows: 100%; 5% of rows: 100% | 0% |
| Copied rows | 1% of rows: 95%; 5% of rows: 93%; 20% of rows: 94% | 6% |
| A number 100 times too big | 1 row: 99%; 3 rows: 100%; 2% of rows: 98% | 0% |
| A column that never changes | 100% | 1% |
| A text column again as codes | 98% | 7% |
| A number again in another unit | 94% | 5% |
| A number again, rounded | 97% | 5% |
| A copy of a column with a few differences | 1 row: 99%; 1% of rows: 93% | 5% |
| `about 12` or `12 kg` among numbers | 1 row: 99%; 5% of rows: 100% | 2% |
| A whole column written like `$1,200`, `45%` or `3,14` | 96% | 0% |
| Capitals or spaces that differ | 1 row: 99%; 1% of rows: 100%; 10% of rows: 100% | 0% |
| Two letters swapped | 1 row: 95%; 2% of rows: 97% | 2% |
| Letters read with the wrong alphabet | 1 row: 100%; 5% of rows: 100% | 4% |
| Codes with leading zeros | 100% | 1% |
| Dates written in two ways | 3 rows: 100%; 20% of rows: 100% | 0% |
| Values cut off at a limit | 3% cut off: 95%; 10% cut off: 95% | 2% |
| A column of e-mail addresses | 100% | 1% |
| An e-mail address inside a text | 1 row: 100%; 5% of rows: 100% | 5% |
| Credit card numbers | 100% | 0% |
| A value that cannot be, such as an age of 250 | 1 row: 93%; 1% of rows: 98% | 11% |
| Start and end the wrong way round | 1 row: 100%; 1% of rows: 100% | 1% |
| A total that is not the sum of its parts | 1 row: 99%; 1% of rows: 99% | 2% |
| A sum of money that is not pieces times price | 1 row: 97%; 1% of rows: 99% | 1% |
| A city in the wrong region | 1 row: 95%; 1% of rows: 95% | 5% |

One more fault needs a file of its own kind ([run_shifted.py](../audit/run_shifted.py)): in 411 rows of 137 tables one cell was taken out, so
that all that follows stands one column too far left. All of these rows are noticed, because they have a cell less than the others. For 125
of them the report also says where the cell is missing, and it is right for 123. No untouched table is said to have such a row.

### In the answer column

3,087 runs in the 140 benchmark sets of [PMLB](https://github.com/EpistasisLab/pmlb) with 100 to 20,000 rows: **76% found**. The rules were
tuned on these sets, there are no others with a known answer column to draw from. The judge of wrong answers has seen them too. How it
does on tables that it has not seen follows below.

| Fault | Found | Unrelated flags |
|---|---|---|
| A column that copies the answer | 0% noise: 96%; 2% noise: 96%; 10% noise: 72% | 4% |
| A number that is only above zero for one answer | 0% noise: 97%; 2% noise: 97%; 10% noise: 55% | 5% |
| A column that is only filled in for one answer | 0% noise: 100%; 2% noise: 100%; 10% noise: 98% | 5% |
| A column that is only known afterwards, by its name | 30% noise: 53%; 50% noise: 38% | 6% |
| Two columns whose sum is the answer | 100% | 7% |
| Two columns whose product is the answer | 100% | 8% |
| Two flags that know the answer only together | 98% | 7% |
| Several rows per person | 3 rows each: 46%; 10 rows each: 100% | 4% |
| An answer that drifts with the date | strongly: 94%; weakly: 23% | 5% |
| A file sorted by the answer | 90% | 0% |
| Equal rows with different answers | 1% of rows: 1%; 10% of rows: 96% | 20% |
| Wrong answers | 2% of rows: 28%; 5% of rows: 42%; 10% of rows: 49% | 11% |
| Wrong numbers | 2% of rows: 29%; 5% of rows: 46%; 10% of rows: 61% | 11% |
| Numbers with a slipped decimal point | 2% of rows: 88%; 5% of rows: 82% | 18% |
| A rare class | 1% of the other: 100%; 5% of the other: 100% | 10% |
| Fewer rows | 4 per column: 100%; 8 per column: 100% | 16% |
| Rows without an answer | 1 row: 100%; 5% of rows: 100% | 5% |

### In two files

2,040 runs in 200 tables that were split at random: **79% found**. Without any fault, 1 of 200 splits was called
“files that can be told apart”, and no column was said to have moved.

| Fault | Found | Unrelated flags |
|---|---|---|
| Training rows in the test file | 1 row: 64%; 5% of rows: 71% | 0% |
| The same people in both files | 3 rows each: 33%; 10 rows each: 79% | 9% |
| Training rows from the future | strongly: 90%; weakly: 33% | 4% |
| A category that training never saw | 1 row: 100%; 5% of rows: 100% | 3% |
| A number that moved | by 0.3 standard deviations: 44%; by 1: 95% | 1% |
| A number in another unit | 96% | 1% |
| Every number moved a little | by 0.25: 83%; by 0.5: 97% | 1% |
| A column half blank in the test file | 98% | 0% |
| A column missing in the test file | 100% | 5% |
| Text where training has numbers | 100% | 2% |

## Wrong answers in tables that the judge has never seen

The judge of wrong answers learnt from public tables ([how](reference.md#when-are-there-too-many-odd-answers)). It is only examined on
tables that are no relatives of those it learnt from: one family in eight is left out, the judge learns from the others, and this
is repeated until every family had its turn. A table counts as found when it is flagged.

| Wrong answers | Benchmark tables | Other public tables |
|---|---|---|
| none: false alarms | 8% | 2% |
| 2% of the rows have any other answer | 35% | 33% |
| 5% | 45% | 46% |
| 10% | 51% | 47% |
| 5% have the answer that looks most like the right one | 42% | 40% |
| 5%, always one answer in place of one other | 20% | 14% |
| **Numbers:** none, false alarms | 0% | 10% |
| 2%, 5%, 10% of the rows have the number of another row | 25%, 67%, 62% | 43%, 63%, 74% |
| 2%, 5% have a slipped decimal point | 38%, 67% | 57%, 69% |

What decides is how well the other columns explain the answer. With 5% wrong answers, by the points of the test model:

| Points | under 50 | 50 to 60 | 60 to 70 | 70 to 80 | 80 to 90 | over 90 |
|---|---|---|---|---|---|---|
| Found | 10% | 19% | 32% | 58% | 84% | 97% |

That is why the judge is careful where the model knows little: unusual rows look like wrong answers there. Version 0.3 was less careful. It
found 60% of the benchmark tables with 5% wrong answers, and raised a false alarm in 11% of the untouched ones and on the Titanic of Kaggle.

Of the rows pointed at in a flagged table, 77% are wrong when 2% of all answers are, 84% at 5% and 90% at 10%. They are 71% to 85% of all wrong ones.

A second look at 42 tables that neither this version nor the one before had seen, because they are too large or too wide for the
lessons, or come from elsewhere ([run_unseen.py](../audit/run_unseen.py)):

| Wrong answers | Before | Now |
|---|---|---|
| none: false alarms, 25 tables | 4% | 0% |
| 2% of the rows have any other answer | 27% | 33% |
| 5% of the rows have any other answer | 25% | 47% |
| 10% of the rows have any other answer | 29% | 48% |
| **Numbers:** none, false alarms, 17 tables | not tested | 6% |
| 2% have the number of another row | not tested | 51% |
| 5% have the number of another row | not tested | 76% |
| 10% have the number of another row | not tested | 92% |
| 2% have a slipped decimal point | not tested | 73% |
| 5% have a slipped decimal point | not tested | 76% |

“Before” is version 0.2, which was never published. It had fixed limits instead of a judge, and did not look at numbers. In the 14 tables where
the test model scores 70 points or more, 76% are flagged with 5% wrong answers, and of the rows pointed at in all flagged tables 97% are wrong.

## What the columns mean, in 3,087 public tables

Nobody damaged these tables. Every claim that rests on a meaning was read by hand.

- **Impossible values: 14 tables, twelve claims right.** Among them an age of 5,555, a garage built in 2207, a latitude of 99.999999, a
  rocket launched in 2918 and a peak first climbed in the year 201. Two are wrong. Losses of electricity in percent of a country's own
  production are above 100 in Benin, Togo and Luxembourg, which import most of theirs. And in a table of time zones a clock change is
  planned for December 2029.
- **Rules.** One table in four keeps at least one rule in every row. In 112 of the 3,087 tables, 4 of 100, a few rows break one. Most of these
  rows are real errors: a poll that ended 30 days before it began, “Januray” 56 times beside month 1, the names of athletes
  in the column of countries, 45 where the parts make 18, a judge who retired ten years before the appointment, palm fruits whose
  shortest length is above the longest. The others are real exceptions: there is a Kansas City in Kansas too.
- **Published dirty tables.** The data for [Raha](https://github.com/BigDaMa/raha) come with their corrected versions. In the hospital table the report names 15 of the 17 columns
  that hold errors, and 164 of the 171 rows that it says break a rule hold a real one. In the tax table it is 20 of 20.
- **Known only afterwards.** The best-known leak that no number gives away, the length of the call in the bank marketing data, is
  questioned by its name: 74 points with it, 44 without. No such question comes up in the churn, credit, attrition, mortgage and house price tables that were tried.

## What is missed, and why

- **Findings that cost nothing.** Rows that belong together, an answer that drifts with time and a sorted file are flagged when
  the test model loses 10 points. A weak drift costs less, so it stays unflagged, and that is meant to be so.
- **Copies among look-alikes.** In a table of a few yes-or-no questions, nine of ten rows are equal to another one without any
  copying. bloodwork compares with the number that coincidence explains, and says “may be look-alikes” when it cannot tell.
  Of copies put in on purpose it recognises about 92%. Of rows that only look alike it calls about 22% copies.
- **Wrong answers where the columns do not know the answer.** A wrong one looks like an unusual one there. The report says so: “the test model knows too little to see most of them”.
  Many models, more trees, a second round without the doubtful rows and other kinds of evidence were tried. None of them found more.
- **Leaks among strong columns.** In 28 of the 192 benchmark sets one column alone gives away 80% of the answer or more. Most of
  these are simply good columns. bloodwork names a column when it stands out from all the others, so a leak that is only as
  strong as the honest columns stays unnamed, unless its name sounds late or the notes say so.
- **Meaning behind a bare name.** A column called `x7` or `value` is only a number. The notes are made for that.
- **Rare words that look like typing errors.** In 2,301 public tables it claims 43 misspellings, among them “Unied States”, “Phlippines”
  and “Januray”, and all of them are right. In a table beyond these it is wrong twice: Fagaceae and Pinaceae are families of plants,
  and no slips for Fabaceae and Linaceae.

## Known flaws of famous datasets

127 flaws of 60 datasets that are documented or were confirmed by counting: the zeros in the Pima diabetes data, the question
marks in Adult, the prices cut off in the Boston and California housing data, the lifeboat numbers of the Titanic, Jabba's
weight in Star Wars, the garage of 2207 in the Ames houses, the shifted row of the Google Play apps, the baseball salaries that
Hoaglin and Velleman corrected in 1995. **121 are found.** These six are missed:

- two abalone shells with a height of 0, because other heights start at 0.01,
- a plot of 433,014 square metres in Melbourne, because other plots are very large too,
- two of the six baseball players with a wrong salary or career, who do not stand out,
- a college where 103 of 100 teachers have a PhD, because nothing says that the column is a percentage,
- 715 repeated cars, because two cars of one model look alike by nature.

The rules were tuned while looking at this list, so it is a check and not a proof. The whole list is in
[run_famous.py](../audit/run_famous.py).

## The repair code

1,257 of 2,301 public tables got a finding. The repair script was run on every one of them: none crashed. Of 1,612 findings that the
code is meant to repair, 1,607 were gone when the repaired table was tested again. What remained: a weight in kilograms here and pounds
there, text whose letters are lost for good, a spelling that another column had told apart before, and a table that is mostly blank
in its rows as well as in its columns. Where a value may be right after all, such as a far-off number or a row that breaks a rule, the code
only shows the rows. Values cut off at a limit are only marked, because what lay beyond the limit cannot be brought back.

## The test model

A finding is worth what the model says it is worth, so the model has to be any good. On 75 benchmark sets it reaches 61.1
points points on average and the random forest of scikit-learn, with 300 trees on the same rows, 60.3. The typical difference is 3
points. of scikit-learn, with 300 trees on the same rows, 59.5. The typical difference is 3
points. It is weaker where three or more columns only count together, such as in parity games, and stronger with rare classes.

## Against other tools

The same 2,134 files, untouched and faulty, were given to [deepchecks](https://github.com/deepchecks/deepchecks) 0.19.1 and to
[fg-data-profiling](https://github.com/Data-Centric-AI-Community/fg-data-profiling) 4.20.0, the former ydata-profiling, with their default limits. A tool gets the point when an
alarm of a fitting kind appears that the untouched file did not raise, or that names the damaged column for the first time.
An error message that names the reason counts too. What a person could read out of a table or a chart does not.

| Fault | Files | bloodwork | deepchecks | fg-data-profiling |
|---|---|---|---|---|
| A word or a code instead of a blank | 332 | 98% | 34% | 11% |
| A nearly empty column | 80 | 95% | 78% | 88% |
| Copied rows | 68 | 96% | 50% | 100% |
| A number 100 times too big | 57 | 95% | 77% | 18% |
| A column that never changes | 40 | 100% | 100% | 100% |
| Two columns that say the same | 129 | 98% | 89% | 100% |
| Numbers written as text | 112 | 98% | 44% | 0% |
| One word in several spellings | 87 | 94% | 41% | 0% |
| Broken letters | 48 | 100% | 0% | 0% |
| Two ways of writing a date | 80 | 100% | 28% | 0% |
| Codes that lose their zeros | 40 | 100% | 0% | 0% |
| Values cut off at a limit | 30 | 93% | 0% | 0% |
| One column gives away the answer | 204 | 85% | 65% | 94% |
| Two columns give it away together | 36 | 100% | 14% | 56% |
| The same person in many rows | 60 | 77% | 100% | 22% |
| An answer that drifts with time | 88 | 66% | 14% | 0% |
| A file sorted by the answer | 44 | 66% | 0% | 0% |
| Equal rows, different answers | 64 | 41% | 62% | 0% |
| Wrong answers | 32 | 38% | 25% | 0% |
| A rare class | 33 | 97% | 0% | 79% |
| Rows without an answer | 88 | 100% | 0% | 25% |
| Too few rows | 49 | 94% | 0% | 0% |
| Test rows seen in training | 60 | 62% | 20% | not made for it |
| A category never seen before | 10 | 60% | 30% | not made for it |
| A column that moved | 66 | 67% | 67% | not made for it |
| A column blank or missing in the test file | 60 | 97% | 50% | not made for it |
| A number that became text | 23 | 100% | 91% | not made for it |

This is a home game. The faults were chosen here, and both tools do things that bloodwork does not: deepchecks also examines
trained models, fg-data-profiling draws the distribution of every column. On untouched files they raised 1.2 and 2.7 alarms per
file, bloodwork 1.2. Two numbers need a word. fg-data-profiling catches most leaks because it warns of a high correlation in 69
of the 84 untouched files as well. And the class imbalance check of deepchecks 0.19.1 warns when the classes are balanced, not
when they are not.

## Speed and surroundings

| Table | Time | Memory |
|---|---|---|
| Titanic, 891 rows, 15 columns | 0.7 s | 0.1 GB |
| Hotel bookings, 119,390 rows, 32 columns | 6.4 s | 0.4 GB |
| Credit card fraud, 284,807 rows, 31 columns | 16 s | 1.3 GB |
| Made-up numbers and words, 1,000,000 rows, 15 columns, without an answer column | 10 s | 0.9 GB |

Measured on two cores of a cloud machine, starting Python included.

The tests pass with Python 3.10 to 3.14 and pandas 2.0 to 3.1. Every one of the 2,301 tables was turned into every form of the
report in both languages without a crash or a gap in a sentence, and so were 520 pairs of files.

## Run it yourself

```bash
# the public datasets: see docs/reference.md, "Build it again"
export BLOODWORK_DATA=data
python audit/run_faults.py faults.json plain seed=2027    # 7 minutes
python audit/run_faults.py answers.json answer pair       # 30 minutes on two cores
python audit/run_unseen.py unseen.json                    # 6 minutes
python audit/run_repairs.py repairs.json                  # 5 minutes
python audit/run_shifted.py                               # 2 minutes
python audit/run_famous.py                                # needs the files named at its top
python audit/run_forest.py                                # needs scikit-learn
```
