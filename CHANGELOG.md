# Changelog

This project follows [semantic versioning](https://semver.org). While the version starts with 0, limits and wording may still change.

## Unreleased

- On the page the report no longer shakes. On Windows a scroll bar inside it came and went without end, depending on the size of the screen.
- The report explains itself in whole sentences, in English and in Turkish. Up to now it said many things in a few words, such as “age goes up to 640”.
- Each finding gets a reason that fits it. A year written with two digits is no longer explained with the order of day and month, and a rare answer no longer with a common one.
- On the Turkish page, messages about files that cannot be read are in Turkish too.

## 0.4.0 (2026-12-29)

A search for its own mistakes, in 4,700 public files and in 200 tables that everybody knows. The most important ones first:

- **Repairs that did harm.** Prices such as `$4.99` among many `0` became blanks, the versions `1.0-1` and `1.0.1` became one, and `NESTLÉ®` could lose its letters.
- **False alarms.** 8 of 100 untouched benchmark tables are said to hold wrong answers, and no longer 11. The Titanic of Kaggle is not among them any more.
- **Things it did not see.** Shifted rows, two units in one column, rows that are totals of others, columns that are filled in for one answer only, flags that are the answer taken apart.

Reading files

- The table is found wherever it begins: below a title, below comments, below the `sep=;` line that Excel writes. What was left out is said in the report.
- Notes below a table, such as `Source: …` in the last lines of a spreadsheet, are left out, and the report says so.
- Files written by R with row names no longer have their columns shifted by one. Columns made with spaces are read, and so is text in single quotation marks.
- Files that are not UTF-8 are recognised by their letters: Russian, Greek, Hebrew, Arabic, Thai, Chinese, Japanese, Korean and Central European ones, not only Western and Turkish. So are files from an old Mac. A few broken bytes in a UTF-8 file no longer spoil all other letters.
- A column of `$1,200` in a file with one column is no longer cut at the comma. Cells without a column name are never dropped without a word.
- What counts is what is in a file and not its name: a text file called `.xls`, a workbook called `.csv`. A web page, a PDF or a database that pretends to be a table gets a plain answer.
- `.bz2`, `.xz`, `.arff`, `.xlsm`, zip files with one table in them (also from a Mac, which adds files of its own), and the largest sheet when the first one is only a cover.
- The address of a file on the web: `bloodwork https://…/titanic.csv`.
- JSON lines are no longer cut at rare line marks inside of a text, and a damaged line is named.
- A file of words without a line of names is noticed, such as `'40-49','premeno','15-19'`.
- `$4.99` among many `0`, and `1,250` where most numbers are below 1,000, are read as numbers. Up to now they counted as blanks, and the repair made blanks of them. `0,123` is no longer taken for 123.
- One cell may hold a whole book. Long texts are read ten times as fast: 30 MB of news articles take three seconds.
- In Python: whatever pandas can turn into a table, and lazy frames of polars.
- In a notebook the report crashed for a table with numbers written as text and empty texts between them, as after `fillna("")`. And `--ask` did when ten columns with alike names never change.

Safety

- A file name with a line break in it could put code into the repair script. It cannot any more.
- Characters that a terminal obeys, such as "clear the screen", are spelled out.

Fewer false alarms

- `CAFÉ’S`, `NESTLÉ®` and `l’éclat` are not broken, although their letters would also make a word in another alphabet. In 0.3.0 the repair could have spoiled them.
- Numbers that are names, such as the number of a volcano, have no stray and no capped values. And `paid`, `grid` or `covid` are no longer taken for names because they end in `id`.
- A song may be called “Empty”, an album “?”, a province Nan, a host Na, and an airport UNK.
- A value that comes thirty times on average is no stray one.
- Rows that only differ in their number, such as two postcodes of one town, are out of range but not critical, unless a model is to learn from them.
- Two columns of numbers are only called twins when one rises with the other. The latitude and longitude of ten towns are not.
- All years of China and India lie far above those of the other countries. Values that belong to whole groups are no strays any more. And a time of day, such as `17:11:40`, decides nothing.
- Patients who were seen a second day do not break the rule that a patient has one day of admission.
- A table with only a few different rows, such as treatment and sex, no longer contradicts itself. It is a summary of groups.
- Rows without a name are not all one person.
- The lifeboats 1 to 16 and A to D are names. Up to now the repair would have made blanks of the letters.
- Numbers that are blank in the same rows are no twins for that reason.
- `-1` in a column of days is the day before the treatment and no blank.
- Two columns that are 0 in all rows but two are no twins.
- A table of countries that starts in the year 1700 is not cut off there.
- Month `01` is no code that loses its zero, and neither is a single `01` that somebody typed among many `1`.
- No question about zeros where the next values follow closely, such as years of school.
- George Town and Georgetown are two cities, and a TC and a tC two cars, when another column says so.
- The versions `1.0-1` and `1.0.1` are two versions, and 1.5 cl is neither 15 cl nor 1-5 cl. In 0.3.0 the repair would have made one of them.
- Where most apps are free, a price is only compared with the other prices.
- Day 99 of a month is a blank, and no sign for “as much or more”. A year is no twin of the national product.
- When the answers of a table depend on sentences, a low score of the test model is no verdict: it cannot read.
- `ckd` and `ckd` with a tab behind it are one answer. A model used to be examined on both.
- A file that is sorted by its answer is out of range, but no longer critical: one shuffle cures it. And nobody is told to shuffle a file that is in the order of time.
- A strong column is no answer leak when the test model hardly misses it. The smell of a mushroom tells a lot, and the other columns know the rest. A column that says everything, or that has the shape of the answer, is one all the same.
- Equal rows with different numbers as answers are no longer critical: two houses of the same size have different prices.
- Where the test model scores under 75 points, it takes more to call answers wrong. Untouched tables are flagged less often now, and the Titanic of Kaggle is not one of them any more.
- An answer that changes with the year a car was built is no longer critical: that year is no date of the sale.
- A year that explains the answer, as in a growing series, is no answer leak, and a table without its uncertain leaks no longer counts as contradicting itself.
- Codes with letters in a column called `code` or `version` are no numbers with text between them. `y` next to `x` is a place, not the answer.

New

- **Shifted rows.** Row 10,472 of the well-known Google Play data has no category, so all that follows stands one column too far left: a rating of 19, a price of “Everyone”. bloodwork names the row and the column, puts it right for all other tests, and writes the code for it. Rows with fewer cells than the others are reported even when nobody can say where the cell is missing. Pandas says nothing about them.
- **Columns that are filled in for one answer only**, however many there are and however few rows they cover: the number of the body next to the lifeboat on the Titanic, and 13 columns about the next crime in the COMPAS data.
- Flags that are the answer taken apart: a machine has failed as soon as one of its kinds of failure is set, though none of them says much alone.
- `2,50,000` is a number, written the Indian way. A first line that only counts the columns, `0,1,2,3`, is left out. And 118 of 100 students cannot graduate.
- An id that gives away the answer. In a well-known collection of fake news all ids up to 5,276 are real.
- Two units in one column of numbers are noticed although nothing says so: “189 of 1,600 values in glucose look like the others divided by 18” are mmol/l among mg/dl. When all of them come from one clinic, the report names it.
- The test model knows the hour, the weekday and the month of a date, so energy, traffic and sales get the points they deserve. It says so when there are sentences that it cannot read.
- Grades from 0 to 20 are predicted as a number and not as 21 classes.
- A grade that was cut from the points is an answer leak in small tables too. And a column that is only filled in for one of the answers is critical when the test model needs it, like the lifeboat of the Titanic.
- `2/23/37` is 1937, and pandas takes it for 2037. The report says so and the script turns it back. A film that was released in 2046 is an impossible value, as is a launch in 2918.
- Pieces below zero are reported when they are few: they may have been sent back.
- Rows that are totals of others are found, such as `Total` in the last line of a spreadsheet, `Both sexes` next to `Female` and `Male`, or `United States` among the states. The numbers prove it and not the name, for Total is also an oil company.
- Rows that are completely blank, and rows that hold the names of the columns once more: signs of files that were put together. The script removes both and the columns are numbers again.
- A `9` next to answers from 1 to 5 stands for "no answer", as in many surveys.
- `-9.99` and `-0.99` are codes for blanks, as in the measurements of carbon dioxide on Mauna Loa.
- `NA` among codes of countries is Namibia, among those of continents North America, and pandas reads it as a blank. Excel: `25-Jun` among other texts was `6-25` once, and `2-Sep` the gene SEPT2.
- `--ignore duplicate_rows` accepts a finding that you have looked at, so that `--strict` can pass.
- `20141013T000000` is a date, and so are seconds since 1970 in a column called `timestamp`.
- More zeros that were never measured: among prices when nothing costs less than 10, in years such as `yr_renovated`, and in columns where one value follows the other and nothing lies next to 0.
- Months without a day (`2024-12`, `Dec 2024`, `Dec-24`, `12/2024`), days as `20241231` and years as `82` are time as well.
- `CryptoCurrency` next to `Crypto Currency`, and `B.V.` next to `BV`, however rare both are.
- `M` and `F` next to `Male` and `Female`, `Y` and `N` next to `Yes` and `No`, `LF` and `reg` next to `Low Fat` and `Regular`.
- Quotation marks that lost their last byte, as in `â€œnoâ€`, and `voilÃ ` with a plain space at its end.
- Letters that were broken on a Mac: `don‚Äôt`, `don‰Ûªt` and `BeyoncÌ©` are found and repaired, not only `donâ€™t`.
- Dashes of every length and marks in brackets, such as `(-)`, count as blanks.
- A negative price or number of pieces may be a refund or a return: the code shows these rows and no longer removes the values.

- After a leak the report names the strongest column that is left. In the COMPAS data that is `end`, which knows most of the answer too.

Repairs

- Every spelling that changes is written out, so that you can take out the one that you do not want. The loop that did this before often chose another spelling than the report had said. Of two spellings that are equally common the one wins that looks like the rest of the column, spaces that nobody sees never win, and columns that share their words get the same spelling.
- A copy of a row that differs only in a space at the end of a cell is removed too, and so is an answer that says “unknown”.
- Rows that are totals of others are no stray values as well. The code for both at once crashed in 7 of 2,301 public tables.
- No column `cigarettes_known` where `smoker` says the same already.
- A report of a table with 800 columns lists the first twelve of them and leaves the others to the script.
- Blank rows and headings are no longer counted as copies of each other.
- The exam about later dates may know the hour, the weekday and the month, only not the day itself.
- When a strong column is a part of a sum, the sum is named too: `count = registered + casual`.
- A total with several parts that are nearly always 0 is understood.
- Copies are found although a column with a running number has a space behind its name.
- The example for broken letters shows the place where they are broken.
- `12 lbs` in a column of kilograms is reported and never turned into 12. Up to now this only happened from 10% on.
- Zeros are only removed where a zero is impossible, such as in a blood pressure. For a fare or a salary the script shows the line and leaves the decision to you. So it does with a 99999 that may be the largest number that fits.
- The same column name twice, tables with row names of their own, and cells that hold lists get code that works.
- A column that belongs to one answer is described as it is: only filled in there, only blank there, or one value there and nowhere else.
- The report says that rows are counted from 0, and which line of the file that is.
- Errors are one line that says what to do, not a traceback.
- `--target "Chance of Admit"` finds the column `Chance of Admit ` with its hidden space, and a wrong name gets a suggestion.

- The test for personal data is now called “E-mails and personal numbers”, because that is what it finds. Names and birthdays it does not see.

Package

- The functions carry types, and the package says so (`py.typed`).
- The version stands in one place, `src/bloodwork/__init__.py`.

## 0.3.0 (2026-12-28)

The first public release.

- 37 tests: on the whole table, its columns, the answer column, and a training file against a test file.
- "Normal" is counted on 3,088 public datasets.
- A small model of its own shows what a finding costs, in points.
- Columns are understood by their names, by the rules the table keeps, and by notes from you or your assistant (`--ask`, `--notes`).
- Wrong answers are found by a judge that learnt from public tables damaged on purpose.
- Reports in the terminal, as a page, as JSON and in a notebook, in English and Turkish, with code that repairs.
- A page that does all this in the browser, without a server.
- A skill for Claude Code and Codex.
