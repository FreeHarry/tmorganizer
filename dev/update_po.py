"""Update the translations of the templates (gettext domain 'templates').

Extracts the texts into the pot file, merges them into the po files and
compiles these. Texts no longer used are dropped.

Usage: uv run dev/update_po.py [--check]
"""

import argparse
import datetime
import io
import sys
from pathlib import Path

from babel.messages.catalog import Catalog
from babel.messages.extract import extract_from_file
from babel.messages.mofile import read_mo, write_mo
from babel.messages.pofile import read_po, write_po

from tmorganizer import PKG_INFO, i18n

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "tmorganizer"
LOCALE_DIR = SRC / "locale"
POT_FILE = LOCALE_DIR / f"{i18n.TEMPLATES_DOMAIN}.pot"
SOURCE_LANG = "en"
JINJA_OPTIONS = {"trimmed": "true", "silent": "false"}

type Texts = dict[tuple[object, str | None], object]

# ============================================================================ #
# Catalogues


def new_catalog(lang: str | None = None) -> Catalog:
    """Return an empty catalogue with the header data of the project."""
    title = PKG_INFO["title"]
    return Catalog(
        locale=lang,
        project=title,
        version=PKG_INFO["version"],
        header_comment=f"# Texts of the templates in {title}",
        charset="utf-8",
        fuzzy=False,
    )


def extract() -> Catalog:
    """Return the texts of all templates and of the template engine."""
    catalog = new_catalog()
    sources = [(SRC / "templating.py", "python", {})]
    sources += [
        (path, "jinja2.ext:babel_extract", JINJA_OPTIONS)
        for path in sorted((SRC / "templates").rglob("*.jinja"))
    ]
    for path, method, options in sources:
        location = path.relative_to(ROOT).as_posix()
        for lineno, message, comments, context in extract_from_file(
            method, path, options=options
        ):
            catalog.add(
                message,
                locations=[(location, lineno)],
                auto_comments=comments,
                context=context,
            )
    return catalog


def load(path: Path, lang: str | None = None) -> Catalog:
    """Return the catalogue of a po or pot file; empty if it is missing."""
    if not path.exists():
        return new_catalog(lang)
    with path.open("rb") as fobj:
        return read_po(fobj, locale=lang)


def texts(catalog: Catalog, compiled: bool = False) -> Texts:
    """Return the translations by id and context.

    With ``compiled``, only those which belong into a mo file.
    """
    return {
        (message.id, message.context): message.string or ""
        for message in catalog
        if message.id
        and not (compiled and (message.fuzzy or not message.string))
    }


def save(path: Path, catalog: Catalog) -> None:
    """Write a po or pot file without line numbers, to keep diffs small."""
    buffer = io.BytesIO()
    write_po(buffer, catalog, width=80, include_lineno=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buffer.getvalue())


# ============================================================================ #
# Command line


def update_language(lang: str, template: Catalog, check: bool) -> list[Path]:
    """Update the po and mo file of ``lang``; return the outdated files.

    With ``check``, nothing is written.
    """
    po_file = LOCALE_DIR / lang / "LC_MESSAGES" / POT_FILE.name
    po_file = po_file.with_suffix(".po")
    mo_file = po_file.with_suffix(".mo")
    outdated = []

    catalog = load(po_file, lang)
    before = texts(catalog)
    catalog.update(template, no_fuzzy_matching=True)
    catalog.obsolete.clear()
    if not po_file.exists() or texts(catalog) != before:
        outdated.append(po_file)
        if not check:
            save(po_file, catalog)

    compiled = None
    if mo_file.exists():
        with mo_file.open("rb") as fobj:
            compiled = texts(read_mo(fobj))
    if compiled != texts(catalog, compiled=True):
        outdated.append(mo_file)
        if not check:
            with mo_file.open("wb") as fobj:
                write_mo(fobj, catalog)

    missing = sum(1 for m in catalog if m.id and not m.string)
    if missing:
        print(f"{lang}: {missing} untranslated texts")
    return outdated


def main() -> int:
    """Update or check all files; return the exit code."""
    parser = argparse.ArgumentParser(
        description="Update the translations of the templates."
    )
    parser.add_argument(
        "--check", action="store_true", help="only report outdated files"
    )
    check = parser.parse_args().check

    template = extract()
    outdated = []
    if not POT_FILE.exists() or texts(load(POT_FILE)) != texts(template):
        outdated.append(POT_FILE)
        if not check:
            template.creation_date = datetime.datetime.now().astimezone()
            save(POT_FILE, template)
    for lang in i18n.LANGS_PRINTING:
        if lang != SOURCE_LANG:
            outdated += update_language(lang, template, check)

    for path in outdated:
        state = "outdated" if check else "updated"
        print(f"{state}: {path.relative_to(ROOT)}")
    if check and outdated:
        print("Run: uv run dev/update_po.py", file=sys.stderr)
        return 1
    return 0


# ============================================================================ #
# Entry point

if __name__ == "__main__":
    sys.exit(main())
