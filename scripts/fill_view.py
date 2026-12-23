"""Put a first picture of every level into a chapter's page, so a reader sees the table to
design for, the empty chip and the starting code at once, before Python has started.

    uv run python scripts/fill_view.py book/gates.py

A page places notebook results in <marimo-cell name="..."> elements. Whatever is inside one
stays there, so the page hides it (class "first") once the real results are in. This fills them from the notebook's own LEVELS, with
the same drawing code Python uses later, so the picture does not jump when it goes live.
Run it again after changing a level; scripts/build_book.py also runs it.
"""

import importlib.util
import json
import re
import sys
from html import escape
from pathlib import Path

from nand import Nand, gates
from nand.levels import glossary_data


def fill(notebook: Path, view="play"):
    spec = importlib.util.spec_from_file_location(notebook.stem, notebook)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, defs = module.app.run()
    page = notebook.parent / "studio" / notebook.stem / view / "index.html"
    html = page.read_text()
    before = list(defs.get("BEFORE", [Nand]))  # what earlier chapters built
    earlier = list(before)
    for name, level in defs["LEVELS"].items():
        start = level.starter(earlier)
        first = {
            "editor": f"<pre class='code-wait'>{escape(start)}</pre>",
            "table": level.attempt(start, {})._repr_html_(),
            "chip": level.blank(),
        }
        for kind, inner in first.items():
            host = re.compile(rf'(<marimo-cell name="{name.lower()}_{kind}"[^>]*>).*?(</marimo-cell>)', re.S)
            # class "first": the page's CSS takes these away once the real results are in
            html, n = host.subn(lambda m: f"{m.group(1)}<div class='first'>{inner}</div>{m.group(2)}", html)
            assert n == 1, f"{page}: expected one <marimo-cell name=\"{name.lower()}_{kind}\">"
        earlier.append(getattr(gates, name))
    _, entries = glossary_data(before, levels=list(defs["LEVELS"].keys())[:-1])
    payload = json.dumps(entries, ensure_ascii=False).replace("</", "<\\/")
    glossary_tag = re.compile(r'(<script id="glossary-data" type="application/json">).*?(</script>)', re.S)
    html, n = glossary_tag.subn(lambda m: f"{m.group(1)}{payload}{m.group(2)}", html)
    assert n == 1, f'{page}: expected one <script id="glossary-data" type="application/json">'
    page.write_text(html)
    print(f"filled {page}")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        fill(Path(path).resolve())
