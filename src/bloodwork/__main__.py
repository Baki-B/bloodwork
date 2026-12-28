import argparse
import os
import sys
from pathlib import Path

from . import __version__, ask, check


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="bloodwork", description="A blood test for datasets: what is out of range, why it matters, how to fix it."
    )
    p.add_argument("file", nargs="?", help="csv, tsv, json, jsonl, parquet or xlsx")
    p.add_argument("--demo", action="store_true", help="try it on a made-up table with faults in it, written to bloodwork-demo.csv")
    p.add_argument("-t", "--target", metavar="COLUMN", help="the column a model should predict")
    p.add_argument("--test", metavar="FILE", help="a second file to compare with, such as test.csv")
    p.add_argument(
        "--ask", action="store_true", help="print a question about the columns, without any row, that every AI assistant can answer"
    )
    p.add_argument("--notes", metavar="FILE", help="the answer to that question, or your own notes about the columns")
    p.add_argument("--lang", choices=["en", "tr"], default="en")
    p.add_argument("--html", nargs="?", const="", metavar="FILE", help="write the report as one page")
    p.add_argument("--repair", nargs="?", const="", metavar="FILE", help="write a Python script that repairs what was found")
    p.add_argument("--json", action="store_true", help="print the results as JSON")
    p.add_argument("--strict", action="store_true", help="exit with 1 when a result is critical")
    p.add_argument("--version", action="version", version=f"bloodwork {__version__}")
    a = p.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.demo:
        from .demo import TARGET, table

        if a.file:
            p.error("--demo brings its own file")
        a.file, a.target = "bloodwork-demo.csv", TARGET
        table().to_csv(a.file, index=False)
    elif not a.file:
        p.error("which file? Try --demo to see a report")
    for wanted, ending in ((a.html, ".html"), (a.repair, ".py")):
        if wanted and not wanted.endswith(ending):  # "--repair data.csv" must never overwrite the data
            p.error(f"{wanted} does not end in {ending}")
    try:
        if a.ask:
            print(ask(a.file, a.target, a.lang), end="")
            return 0
        report = check(a.file, a.target, a.test, a.lang, a.notes)
    except FileNotFoundError as e:
        p.exit(2, f"bloodwork: no such file: {e.filename}\n")
    except IsADirectoryError as e:
        p.exit(2, f"bloodwork: {e.filename} is a folder\n")
    except (KeyError, ValueError, ImportError, UnicodeError) as e:
        p.exit(2, f"bloodwork: {e.args[0] if e.args else e}\n")
    if a.json:
        print(report.json())
    else:
        print(report.text(color=sys.stdout.isatty() and "NO_COLOR" not in os.environ))
    stem = Path(a.file).name.split(".")[0]
    for wanted, name, make in ((a.html, f"{stem}.bloodwork.html", report.html), (a.repair, f"{stem}.repair.py", report.script)):
        if wanted is not None:
            out = Path(wanted or name)
            out.write_text(make(), encoding="utf-8")
            print(out, file=sys.stderr)
    return 1 if a.strict and report.critical else 0


if __name__ == "__main__":
    sys.exit(main())
