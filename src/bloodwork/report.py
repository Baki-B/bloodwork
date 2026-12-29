"""The report: as text for the terminal, as one self-contained page, as plain data, as a repair script."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from difflib import get_close_matches
from html import escape
from os import PathLike

import pandas as pd

from .answer import Target, guess_target
from .files import read
from .judge import CRITICAL, FOUND, PANELS, Result, findings, judge, reference
from .meaning import question, read_as, take_notes
from .measure import finite, measure, plain
from .names import words
from .repair import code, reading, script
from .sample import Sample
from .words import NAMES, READ, SAY, UI, counted, number, remark, rule_text, tell, value, value_text, visible, why


class Report:
    """What the blood test found. text() and html() for people, data() and json() for programs, script() to repair.

    results holds every test, findings the ones that are out of range, the worst first, and critical the worst of them."""

    results: list[Result]
    findings: list[Result]
    critical: list[Result]
    target: str | None

    def __init__(self, sample: Sample, target=None, other: Sample | None = None, lang="en", notes=None, ignore=()):
        self.sample, self.other, self.lang = sample, other, lang if lang in UI else "en"
        self.in_page = False
        self.unknown = take_notes(sample, notes)  # notes about columns that are not there
        self.guessed = target is None
        self.target = guess_target(sample) if target is None else _column(sample, str(target))
        self.usable = self.target is not None and Target(sample, self.target).usable
        self.results = judge(
            {k: (float(v), plain(d)) for k, (v, d) in measure(sample, self.target if self.usable else None, other).items()}
        )
        ignore = _tests(ignore)
        for r in self.results:
            r.accepted, r.level = r.level > 0 and r.test in ignore, 0 if r.test in ignore else r.level
        self.findings = findings(self.results)
        self.critical = [r for r in self.findings if r.level == CRITICAL]

    def __getitem__(self, test: str) -> Result:
        for r in self.results:
            if r.test == test:
                return r
        raise KeyError(f"{test!r} was not measured. What was measured: " + ", ".join(r.test for r in self.results))

    # ---- pieces shared by all forms

    def _flag(self, r):
        ui = UI[self.lang]
        if r.level == CRITICAL:
            return ui["flags"][2]
        if r.test == "known_too_late":  # only a name speaks against this column
            return ui["question"]
        return (
            ui["found"]
            if r.test in FOUND
            or r.test in ("duplicate_rows", "shared_rows", "answer_leak")
            or (r.test == "empty_cells" and r.value <= r.limit)  # few cells, but rows without any
            else ui["low"]
            if r.low
            else ui["flags"][1]
        )

    def _summary(self):
        ui, n = UI[self.lang], len(self.findings) - len(self.critical)
        if not self.findings:
            return ui["clean"]
        parts = [ui["critical_n"].format(n=len(self.critical))] if self.critical else []
        parts += [ui["high_n"].format(n=n)] if n else []
        return ", ".join([*parts, ui["normal_n"].format(n=len(self.results) - len(self.findings))])

    def _facts(self):
        ui, s, n = UI[self.lang], self.sample, lambda x: number(x, self.lang)
        answer = f"{self.target} ({ui['guessed']})" if self.target and self.guessed else self.target or ui["not_set"]
        facts = [
            (ui["sample"], s.name),
            (ui["size"], f"{n(s.n)} {ui['rows']}, {n(len(s.columns))} {ui['columns']}"),
            (ui["answer"], answer),
        ]
        if self.other:
            facts.append((ui["against"], f"{self.other.name}, {n(self.other.n)} {ui['rows']}"))
        return facts

    def _place(self, r):
        """Where the result stands among the public datasets, in words."""
        ui = UI[self.lang]
        if r.test in FOUND or r.test in ("duplicate_rows", "shared_rows", "sorted_answers", "same_group", "time_order", "known_too_late"):
            if r.found_in is None or r.test in ("formula_leak", "known_too_late"):
                return ""
            k = round(100 * r.found_in)
            return ui["seen"].format(k=k) if k else ui["seen_rare"]
        if r.below is None:
            return ""
        return ui["lower" if r.low else "higher"].format(k=round((1 - r.below if r.low else r.below) * 100))

    def _notes(self):
        ui, notes = UI[self.lang], []
        if self.sample.broken:
            notes.append(counted(ui, "broken", self.sample.broken, self.lang).format(n=number(self.sample.broken, self.lang)))
        s, told = self.sample, self.sample.told
        if s.sheets > 1:
            notes.append(ui["sheet" if "sheet_name" in told else "sheets"].format(n=s.sheets, name=told.get("sheet_name")))
        if told.get("skiprows"):
            notes.append(ui["skipped" if told["skiprows"] > 1 else "skipped_one"].format(n=told["skiprows"]))
        if s.footer:
            notes.append(ui["footer" if s.footer > 1 else "footer_one"].format(n=s.footer))
        if s.unnamed:
            notes.append(ui["unnamed"])
        elif "names" in told and told["names"][0] == "Unnamed: 0":
            notes.append(ui["row_names"])
        nameless = sum(bool(re.fullmatch(r"Unnamed: \d+", c.name)) for c in s.columns)
        if nameless > max(1, 0.4 * len(s.columns)):
            notes.append(ui["nameless"].format(n=nameless, m=len(s.columns)))
        if self.sample.notes:
            notes.append(ui["by_notes"].format(n=len(self.sample.notes), m=len(self.sample.columns)))
        if self.unknown:
            notes.append(ui["unknown_notes"].format(list=", ".join(self.unknown[:6]) + (" …" if len(self.unknown) > 6 else "")))
        if self.target is not None and not self.usable:
            notes.append(ui["unusable"].format(c=self.target))
        prose = [c.name for c in s.columns if c.is_prose and c.name != self.target] if self.usable else []
        if prose:
            notes.append(ui["prose"].format(c=", ".join(prose[:3]) + (" …" if len(prose) > 3 else "")))
        return notes

    def _reading(self):
        """Only when the plain call, such as pd.read_csv(file), would get it wrong."""
        return reading(self.sample).removeprefix("df = ") if self.sample.told or self.sample.inside else ""

    def _steps(self):
        gone, short = set(), (12, UI[self.lang]["short"])
        for r in self.findings:
            lines = code(r, self.sample, self.target if self.usable else None, gone, short=short)
            yield r, tell(r, self.lang, self.target), why(r, self.lang), lines

    def _kept(self):
        """The rules that every row keeps, simple ones first."""
        kept = self["broken_rules"].details["kept"]
        return [
            rule_text(x, self.lang)
            for x in sorted(kept, key=lambda x: (["order", "sum", "product", "decides"].index(x["kind"]), len(x["columns"])))
        ]

    def question(self) -> str:
        """A question about the columns for any assistant. Its answer goes back in as notes."""
        return question(self.sample, self.target if self.usable else None, self.lang)

    def _panel(self, panel):
        """The rows worth a line of their own, and the names of the tests that found nothing."""
        rows = [r for r in self.results if r.panel == panel]
        always = ("answer_leak", "wrong_answers", "class_balance", "rows_per_column", "signal", "same_group")
        quiet = [
            r
            for r in rows
            if not r.level
            and not r.accepted
            and r.test not in always
            and (not r.value or r.test in FOUND or r.test == "sorted_answers" and not remark(r, self.lang))
        ]
        return [r for r in rows if r not in quiet], [NAMES[self.lang][r.test] for r in quiet]

    # ---- terminal

    def text(self, color: bool = False) -> str:
        ui, names = UI[self.lang], NAMES[self.lang]
        bold, faint, blue, by_level = "1", "2", "36", {0: "0", 1: "33", 2: "1;31"}
        out = [("", None), (f"  {ui['title']}", bold)]  # lines, each with its colour

        def add(*lines, c=None):
            out.extend((line, c) for line in lines)

        width = max(len(k) for k, _ in self._facts())
        add(*(f"  {k:<{width}}  {v}" for k, v in self._facts()), "")
        if self._notes():
            add(*(line for x in self._notes() for line in _wrap(x, 2)), "")
        if self._reading():
            add(f"  {ui['reading']}")
            add(*(f"      {line}" for line in self._reading().splitlines()), c=blue)
            add("")
        add(f"  {ui['test']:<34}{ui['result']:>14}  {'':<9} {ui['normal']}", c=faint)
        for panel in PANELS:
            rows, quiet = self._panel(panel)
            if not rows and not quiet and panel != "answer":
                continue
            add(f"  {ui['panels'][panel]}", c=bold)
            if not rows and not quiet:
                add(f"    {ui['no_answer']}")
            for r in rows:
                value, normal = value_text(r, self.lang)
                flag = self._flag(r) if r.level else ""
                line = f"    {names[r.test]:<32}{value:>14}  {flag:<9} {normal:<18}{remark(r, self.lang)}"
                add(line.rstrip(), c=by_level[r.level])
            if quiet:
                add(*_wrap(f"{ui['nothing']} {', '.join(quiet)}."))
        add("")
        add(f"  {self._summary()}", c=bold)
        for r, found, reason, lines in self._steps():
            add("")
            add(f"  {names[r.test]} ({self._flag(r)})", c=by_level[r.level])
            add(*_wrap(found), *_wrap(reason))
            add(*(f"      {line}" for line in lines.splitlines()), c=blue)
        kept = self._kept()
        if kept:
            add("")
            add(f"  {ui['rules']}", c=bold)
            add(*(f"    {x}" for x in kept[:6]), *([f"    {SAY[self.lang]['more'].format(n=len(kept) - 6)}"] if len(kept) > 6 else []))
        add("", *(line for x in self._legend(ui["teach"] if not self.sample.notes else "") for line in _wrap(x, 2)), "")
        return "\n".join(f"\033[{c}m{visible(x)}\033[0m" if color and c else visible(x) for x, c in out)

    def __str__(self):
        return self.text()

    def _legend(self, *more):
        """What a reader has to know, sentence by sentence."""
        ui, n = UI[self.lang], lambda x: number(x, self.lang)
        out = [ui["legend_text"].format(n=n(reference()["datasets"]), m=n(reference()["with_answer"]))]
        if self.usable:
            out.append(ui["points"])
        if any(r.test in ("broken_rules", "stray_values", "contradictions", "wrong_answers") for r in self.findings):
            first = self.sample.told.get("skiprows", 0) + (1 if self.sample.headless else 2)
            lines = self.sample.reader in ("read_csv", "read_excel")
            out.append(ui["counted"] + (" " + ui["first_line"].format(k=first) if lines else ""))
        return [x for x in (*out, *more) if x]

    # ---- data

    def data(self) -> dict:
        words = ["normal", "high", "critical"]
        return {
            "sample": self.sample.name,
            "rows": self.sample.n,
            "columns": len(self.sample.columns),
            "target": self.target,
            "critical": len(self.critical),
            "flagged": len(self.findings),
            "results": [
                {
                    "test": r.test,
                    "value": r.value,
                    "flag": "low" if r.low and r.level == 1 else words[r.level],
                    "limit": r.limit,
                    "higher_than": r.below,
                    "found_in": r.found_in,
                    "says": tell(r, self.lang, self.target) if r.level or r.accepted else None,
                    **({"accepted": True} if r.accepted else {}),
                    "details": r.details,
                }
                for r in self.results
            ],
            "read": read_as(self.sample),
            "rules": self._kept(),
        }

    def json(self) -> str:
        return json.dumps(finite(self.data()), indent=2, ensure_ascii=False, allow_nan=False, default=str)

    # ---- repairs

    def script(self) -> str:
        """A Python file that reads the data, repairs it step by step and saves a clean copy."""
        return script(self, UI[self.lang], lambda r: tell(r, self.lang, self.target))

    # ---- page

    def html(self) -> str:
        ui, names, e = UI[self.lang], NAMES[self.lang], escape
        sample_no = hashlib.sha256(f"{self.sample.name}{self.sample.n}{[c.name for c in self.sample.columns]}".encode()).hexdigest()[:8]
        panels = []
        for panel in PANELS:
            rows, quiet = self._panel(panel)
            if not rows and not quiet and panel != "answer":
                continue
            body = "".join(self._row(r) for r in rows)
            if quiet:
                body += f'<tr class="quiet"><td colspan="4">{e(ui["nothing"])} {e(", ".join(quiet))}.</td></tr>'
            body = body or f'<tr class="quiet"><td colspan="4">{e(ui["no_answer"])}</td></tr>'
            panels.append(
                f'<tbody class="{panel}"><tr class="panel"><th colspan="4" scope="rowgroup"><i class="tube"></i>{e(ui["panels"][panel])}</th></tr>{body}</tbody>'
            )
        notes = "".join(
            f'<article class="l{r.level}" id="{r.test}"><h3>{e(names[r.test])} <span class="flag">{e(self._flag(r))}</span></h3>'
            f'<p class="found">{e(found)}</p><p>{e(why)}</p>' + (f"<pre>{e(lines)}</pre>" if lines else "") + "</article>"
            for r, found, why, lines in self._steps()
        )
        extra = "".join(f'<p class="note">{e(x)}</p>' for x in self._notes())
        if self._reading():
            extra += f'<p class="note">{e(ui["reading"])}</p><pre class="read">{e(self._reading())}</pre>'
        facts = "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in [*self._facts(), (ui["drawn"], _day(self.lang))])
        legend = [ui["legend"], *self._legend()]
        read = self._read()
        page = PAGE.format(
            lang=self.lang,
            title=e(f"{ui['title']}: {self.sample.name}"),
            h1=e(ui["title"]),
            facts=facts,
            summary=e(self._summary()),
            level=max((r.level for r in self.results), default=0),
            test=e(ui["test"]),
            result=e(ui["result"]),
            normal=e(ui["normal"]),
            scale=e(ui["scale"]),
            panels="".join(panels),
            legend="".join(f'<p class="legend">{e(x)}</p>' for x in legend),
            extra=extra,
            person=e(ui["person"]),
            no=sample_no,
            read=read,
            notes=f'<section class="notes"><h2>{e(ui["notes"])}</h2>{notes}</section>' if notes else "",
        )
        return visible(page)

    def _read(self):
        """How every column was understood, and the rules that the table keeps."""
        ui, e, rows = UI[self.lang], escape, []
        told = any(r["known"] for r in read_as(self.sample))
        for r in read_as(self.sample):
            what = r["means"] or READ[self.lang][r["read"]].format(n=number(r["different"], self.lang))
            if r["read"] in ("two", "category", "one"):
                holds = ", ".join(str(x)[:24] for x in r["holds"]) + (" …" if r["different"] > len(r["holds"]) else "")
            else:
                a, b = (value(float(f"{x:.4g}"), self.lang) for x in r["holds"]) if len(r["holds"]) == 2 else ("", "")
                holds = "" if not a else ui["nearly_always"].format(v=a) if a == b else ui["from_to"].format(a=a, b=b)
            known = f"<td>{e(ui.get(r['known'], ''))}</td>" if told else ""
            name = re.sub(r"([_./-])(?=\w)", r"\1<wbr>", e(r["column"]))  # on a phone a long name breaks here and not inside a word
            rows.append(f'<tr><th scope="row">{name}</th><td>{e(what)}</td><td>{e(holds)}</td>{known}</tr>')
        head = "".join(f'<th scope="col">{e(ui[k])}</th>' for k in ("a_column", "read_as", "holds", *(["known_when"] if told else [])))
        kept = self._kept()
        rules = f"<p>{e(ui['rules'])}</p><ul>" + "".join(f"<li>{e(x)}</li>" for x in kept[:12]) + "</ul>" if kept else ""
        return f'<details class="read"><summary>{e(ui["read"])}</summary><div><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>{rules}<p>{self._teach()}</p></details>'

    def _teach(self):
        """How to put it right when a column was misread. The page in the browser has a button for it."""
        text = escape(UI[self.lang]["teach_here" if self.in_page else "teach"])
        for word in ("--ask", "--notes"):
            text = text.replace(word, f"<code>{word}</code>")
        return text

    def _row(self, r):
        e, ui = escape, UI[self.lang]
        value, normal = value_text(r, self.lang)
        name = e(NAMES[self.lang][r.test])
        name = f'<a href="#{r.test}">{name}</a>' if r.level else name
        place, strip = e(self._place(r)), ""
        if r.below is not None and r.limit is not None:
            a, b = r.normal
            strip = f'<div class="strip" role="img" aria-label="{place}" title="{place}"><b style="left:{a:.1%};width:{b - a:.1%}"></b><u style="left:{r.below:.1%}"></u></div>'
        words = place if r.level else e(remark(r, self.lang))
        strip += f"<small>{words}</small>" if words else ""
        flag = f'<span class="flag">{e(self._flag(r))}</span>' if r.level else ""
        return (
            f'<tr class="l{r.level}"><th scope="row">{name}</th><td class="value">{e(value)}{flag}</td>'
            f'<td class="normal"><span>{e(ui["normal"])}: </span>{e(normal)}</td><td class="where">{strip}</td></tr>'
        )

    def _repr_html_(self):
        page = escape(self.html(), quote=True)
        return f'<iframe srcdoc="{page}" style="width:100%;height:760px;border:0" title="bloodwork"></iframe>'


def _wrap(text, indent=4, width=92):
    line, out = "", []
    for word in text.split():
        if len(line) + len(word) + 1 > width - indent:
            out.append(" " * indent + line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return [*out, " " * indent + line]


def _day(lang):
    d = date.today()
    return f"{d.day:02}.{d.month:02}.{d.year}" if lang == "tr" else d.isoformat()


PAGE = """<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>
:root{{color-scheme:light;--ink:#16262b;--soft:#51656b;--line:#d5dedd;--desk:#dfe8e5;--red:#a3142b;--amber:#8f5200;--band:#c9d3d2}}
*{{box-sizing:border-box;margin:0}}
body{{background:var(--desk);color:var(--ink);font:16px/1.5 "Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;font-variant-numeric:tabular-nums;padding:24px 12px}}
main{{max-width:860px;margin:auto;background:#fff;padding:40px 48px 32px;border-top:10px solid var(--red)}}
header{{display:grid;grid-template-columns:1fr auto;gap:8px 32px;align-items:end;padding-bottom:20px;border-bottom:2px solid var(--ink)}}
h1{{font-size:30px;line-height:1.15;font-weight:650;letter-spacing:-.01em;text-wrap:balance}}
header p{{color:var(--soft);font-size:14px;text-align:right}}
dl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px 24px;padding:18px 0 22px}}
dt{{color:var(--soft);font-size:14px}} dd{{font-weight:600;overflow-wrap:anywhere}}
.summary{{font-size:22px;line-height:1.3;font-weight:600;padding:2px 0 22px}} .note{{padding:0 0 12px;margin-top:-8px;max-width:70ch}} .s2{{color:var(--red)}} .s1{{color:var(--amber)}}
table{{width:100%;border-collapse:collapse}}
thead th{{font-size:14px;font-weight:400;color:var(--soft);text-align:left;padding:0 0 4px;vertical-align:bottom}} thead th:nth-child(2){{padding-right:20px}}
.panel th{{text-align:left;font-size:18px;font-weight:650;padding:22px 0 6px;border-bottom:1px solid var(--ink)}}
.tube{{display:inline-block;width:10px;height:22px;margin-right:10px;vertical-align:-5px;border:1.5px solid var(--ink);border-radius:2px 2px 6px 6px;background:linear-gradient(var(--cap) 0 7px,#fff 7px 11px,#a3142b 11px)}}
.table{{--cap:#9a86c9}} .columns{{--cap:#7fb6de}} .answer{{--cap:#e3ac1c}} .pair{{--cap:#5aa35c}}
tbody tr:not(.panel)>*{{padding:9px 0;border-bottom:1px solid var(--line);vertical-align:top;text-align:left}}
tbody tr:not(.panel) th{{font-weight:400;padding-right:16px;width:31%}} a{{color:inherit;text-underline-offset:3px;text-decoration-color:var(--band)}}
.value{{font-weight:600;white-space:nowrap;padding-right:20px!important;width:24%}} .normal{{white-space:nowrap;color:var(--soft);padding-right:20px!important;width:17%}} .normal span{{display:none}}
.flag{{margin-left:8px;font-size:14px;font-weight:600;padding:1px 7px;border:1.5px solid;border-radius:3px}}
.l1 .value,.l1 .flag{{color:var(--amber)}} .l2 .value,.l2 .flag,.l2 th a{{color:var(--red)}} .l2 .flag{{background:var(--red);border-color:var(--red);color:#fff}} .l2 th a{{font-weight:600}}
.strip{{position:relative;height:8px;margin:8px 6px 4px;border:1px solid var(--band);border-radius:4px}}
.strip b{{position:absolute;top:0;bottom:0;background:var(--band);border-radius:3px}}
.strip u{{position:absolute;top:50%;width:12px;height:12px;margin:-6px 0 0 -6px;border-radius:50%;background:var(--ink);box-shadow:0 0 0 2px #fff}}
.l1 .strip u{{background:var(--amber)}} .l2 .strip u{{background:var(--red)}}
small{{display:block;font-size:14px;line-height:1.4;color:var(--soft);overflow-wrap:anywhere}} .strip+small{{padding:2px 6px 0}} .quiet{{color:var(--soft);font-size:15px}}
.legend{{font-size:14px;color:var(--soft);padding-top:12px;max-width:75ch}}
.notes{{padding-top:32px}} h2{{font-size:24px;font-weight:650;padding-bottom:4px;border-bottom:2px solid var(--ink)}}
article{{padding:18px 0;border-bottom:1px solid var(--line);scroll-margin-top:12px}} h3{{font-size:18px;font-weight:650;padding-bottom:4px}}
.found{{font-weight:600}} article p{{max-width:70ch;overflow-wrap:anywhere}}
pre{{margin-top:10px;padding:10px 12px;background:#eef3f2;font:14px/1.5 ui-monospace,Consolas,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}} .read{{margin:0 0 18px}}
details{{padding-top:28px}} summary{{font-size:18px;font-weight:650;cursor:pointer}} details p{{max-width:75ch;padding-top:12px}} details div{{overflow-x:auto;padding-top:8px}} details ul{{padding:6px 0 0 20px}} code{{white-space:nowrap}} li{{overflow-wrap:anywhere}}
.read td,.read tbody th{{display:table-cell;padding:6px 16px 6px 0!important;font-size:15px;width:auto!important;font-weight:400;overflow-wrap:break-word}} .read tbody th{{font-weight:600!important}} .read tbody tr{{display:table-row!important}} .read thead{{display:table-header-group!important}}
footer{{padding-top:20px;font-size:14px;color:var(--soft)}}
@media(max-width:640px){{main{{padding:24px 18px}} h1{{font-size:25px}} header{{grid-template-columns:1fr}} header p{{text-align:left}} body{{padding:0}}
thead{{display:none}} tbody tr:not(.panel){{display:grid;grid-template-columns:1fr auto;gap:0 12px;padding:10px 0;border-bottom:1px solid var(--line)}}
tbody tr:not(.panel)>*{{border:0;padding:0;width:auto!important}} .value{{padding:0!important;text-align:right}} .normal{{grid-column:1/-1;font-size:14px}} .normal span{{display:inline}} .where{{grid-column:1/-1}} .where:empty{{display:none}} .quiet td{{grid-column:1/-1}}
.read td,.read tbody th{{padding-right:10px!important;font-size:14px}}}}
@media print{{body{{background:#fff;padding:0;font-size:12px}} main{{padding:0;max-width:none;border-top-width:4px}} article,tr{{break-inside:avoid}} *{{print-color-adjust:exact;-webkit-print-color-adjust:exact}}}}
</style></head><body><main>
<header><h1>{h1}</h1><p>bloodwork<br>{no}</p></header>
<dl>{facts}</dl><p class="summary s{level}">{summary}</p>{extra}
<table><thead><tr><th scope="col">{test}</th><th scope="col">{result}</th><th scope="col">{normal}</th><th scope="col">{scale}</th></tr></thead>{panels}</table>
{legend}
{notes}{read}<footer><p>{person}</p></footer></main></body></html>
"""


def _take(x, name):
    """A table from a file name, from a DataFrame of any library, or from whatever pandas can turn into one."""
    if isinstance(x, Sample):  # the page in the browser reads the file itself
        return x
    if isinstance(x, (str, PathLike)):
        return read(x)
    if hasattr(x, "collect") and not hasattr(x, "to_pandas"):  # a LazyFrame of polars
        x = x.collect()
    x = x.to_pandas() if hasattr(x, "to_pandas") else x
    return Sample(x if isinstance(x, pd.DataFrame) else pd.DataFrame(x), name)


def _tests(names):
    """The tests with these names, however they are written: duplicate_rows or Repeated rows."""
    said = {n.casefold(): t for lang in NAMES.values() for t, n in lang.items()} | {t: t for t in NAMES["en"]}
    out = set()
    for name in [names] if isinstance(names, str) else names:
        if name.strip().casefold() not in said:
            raise ValueError(f"no test is called {name!r}. The tests are: " + ", ".join(NAMES["en"]))
        out.add(said[name.strip().casefold()])
    return out


def check(data, target: str | None = None, test=None, lang: str = "en", notes=None, ignore=()) -> Report:
    """Runs the blood test. data and test: a file name or a DataFrame, of pandas or anything that has to_pandas().

    notes: what is known about the columns, as a dict, as the answer to ask(), or as a file with one of them:
    {"age": {"known": "before", "lowest": 0, "highest": 120, "means": "age in years"}}

    ignore: tests whose result you have looked at and accept, such as ["duplicate_rows"]"""
    return Report(_take(data, "DataFrame"), target, _take(test, "test") if test is not None else None, lang, notes, ignore)


def _column(s, name):
    """The column that is meant. "Chance of Admit" will do when the file says "Chance of Admit " or "chance_of_admit"."""
    same = [name] if name in s.by_name else [c for c in s.by_name if words(c) == words(name)]
    if len(same) == 1:
        return same[0]
    near = get_close_matches(name, list(s.by_name), 1)
    raise KeyError(
        f"no column called {name!r}. "
        + (f"Did you mean {near[0]!r}? " if near else "")
        + "The columns are: "
        + ", ".join(repr(c) if c != c.strip() else c for c in list(s.by_name)[:30])
        + (" …" if len(s.by_name) > 30 else "")
    )


def ask(data, target: str | None = None, lang: str = "en") -> str:
    """A question about the columns that any assistant can answer. It holds no row of the table. Hand the answer to check(notes=...)."""
    s = _take(data, "DataFrame")
    target = guess_target(s) if target is None else _column(s, str(target))
    return question(s, target, lang)
