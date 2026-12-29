# Contributing

Thank you for looking in. The most useful thing you can send is a **wrong verdict**: a flag on something harmless, or a fault
that went unnoticed. [Tell us about it](https://github.com/Baki-B/bloodwork/issues/new/choose), a few made-up rows are enough.

## Set up

```bash
git clone https://github.com/Baki-B/bloodwork && cd bloodwork
pip install -e ".[dev]"
python -m pytest -q              # about a minute
ruff check . && ruff format .
```

The page in the browser holds a copy of the package. After a change in `src/bloodwork` or `tools/page.html`, run
`python tools/build_page.py`. A test fails if you forget.

## Where things are

| | |
|---|---|
| `files.py`, `letters.py`, `shifted.py` | find the table in a file, undo letters that were read with the wrong alphabet, and put shifted rows straight |
| `sample.py`, `dates.py`, `nodata.py` | what every column holds, and which rows and cells are no data |
| `table.py`, `answer.py`, `pair.py` | the tests on the table, on the answer column and on two files |
| `names.py`, `meaning.py`, `rules.py`, `personal.py` | what the name of a column says, what the column means, which rules a table keeps by itself, and what identifies a person |
| `forest.py` | the small model that takes the exams |
| `suspect.py`, `judge.json` | when there are too many odd answers |
| `judge.py`, `reference.json` | what is normal, and when a result is flagged |
| `words.py` | every sentence of the report, in English and Turkish |
| `repair.py`, `report.py` | the code that repairs, and the forms of the report |
| `audit/`, `tools/` | the exams the tool has to pass, and the scripts that build its data files |

## A new test, or a new limit

1. Say what damage the fault does. A finding that costs nothing is noise.
2. Measure before you choose a limit. [docs/reference.md](docs/reference.md) says how to get the public datasets, and
   `audit/run_faults.py` puts faults of a known size into them.
3. Read what your test claims about undamaged public tables, one claim after the other. False alarms cost more trust than misses.
4. Write the sentence a tired person understands at first reading. If you do not speak Turkish, copy the English one, and we
   will translate it.

Two promises are not up for change: the package needs nothing besides pandas and numpy, and no data leaves the user's computer.
