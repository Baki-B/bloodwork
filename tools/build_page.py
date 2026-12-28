"""Puts the package into one page that runs in the browser: docs/index.html.

usage: python tools/build_page.py          (a test checks that the page holds the current sources)"""

import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent.parent


def page():
    files = {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "src" / "bloodwork").iterdir())
        if p.suffix in (".py", ".json") and p.name != "__main__.py"
    }
    package = json.dumps(files, ensure_ascii=False).replace("<", "\\u003c")  # so that no text can end the script element
    html = (ROOT / "tools" / "page.html").read_text(encoding="utf-8")
    # the English words stand in the page itself, for search engines and until the script has started
    said = dict(re.findall(r'(\w+): "((?:[^"\\]|\\.)*)"', html.split("\n  en: {")[1].split("\n  tr: {")[0]))
    html = re.sub(r'(<(\w+)[^>]* data-t="(\w+)"[^>]*>)(?=</\2>)', lambda m: m[1] + escape(said[m[3]], quote=False), html)
    return html.replace("/*PACKAGE*/", package)


if __name__ == "__main__":
    out = ROOT / "docs" / "index.html"
    out.write_text(page(), encoding="utf-8", newline="\n")
    print(out, f"{out.stat().st_size / 1000:.0f} kB")
