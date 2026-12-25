#!/usr/bin/env -S uv run
"""Build the website: the manual in all languages plus a start page.

Run ``uv run dev/scripts/build_site.py``. The site goes to ``docs/build/site``;
warnings are errors. It needs only the dependency group 'docs'.
"""

import shutil
import sys
from pathlib import Path

from sphinx.cmd.build import main as sphinx_build

DOCS = Path(__file__).resolve().parent.parent.parent / "docs"
SITE = DOCS / "build" / "site"
LANGUAGES = {"en": "English", "de": "Deutsch"}

# Keeps the language folders of the application's links, e.g. '/de'
START_PAGE = """\
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <title>TMOrganizer</title>
    <script>
      const lang = navigator.language.startsWith("de") ? "de" : "en";
      location.replace(lang + "/");
    </script>
    <noscript><meta http-equiv="refresh" content="0; url=en/"></noscript>
  </head>
  <body>
    <p>{links}</p>
  </body>
</html>
"""

# ============================================================================ #
# Building


def main() -> int:
    """Build the site from scratch; return the exit code."""
    if SITE.exists():
        shutil.rmtree(SITE)
    menu = ",".join(f"{lang}:{name}" for lang, name in LANGUAGES.items())
    for lang in LANGUAGES:
        options = ["-b", "html", "-E", "-W", "--keep-going"]
        options += ["-A", f"languages={menu}"]
        doctrees = DOCS / "build" / "doctrees-site" / lang
        folders = [str(DOCS / "source"), str(SITE / lang)]
        code = sphinx_build(
            [*options, "-D", f"language={lang}", "-d", str(doctrees), *folders]
        )
        if code:
            return code
    links = " | ".join(
        f'<a href="{lang}/">{name}</a>' for lang, name in LANGUAGES.items()
    )
    start_page = START_PAGE.format(links=links)
    (SITE / "index.html").write_text(start_page, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
