"""Puts the package into one page that runs in the browser: docs/index.html.

usage: python tools/build_page.py          (a test checks that the page holds the current sources)"""

import json
from pathlib import Path

ROOT = Path(__file__).parent.parent


def page():
    files = {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "src" / "bloodwork").iterdir())
        if p.suffix in (".py", ".json") and p.name != "__main__.py"
    }
    package = json.dumps(files, ensure_ascii=False).replace("<", "\\u003c")  # so that no text can end the script element
    return (ROOT / "tools" / "page.html").read_text(encoding="utf-8").replace("/*PACKAGE*/", package)


if __name__ == "__main__":
    out = ROOT / "docs" / "index.html"
    out.write_text(page(), encoding="utf-8", newline="\n")
    print(out, f"{out.stat().st_size / 1000:.0f} kB")
