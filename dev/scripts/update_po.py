"""Update the translations of the application, its templates and the manual.

Extracts the texts, merges them into the po files and compiles these. New
texts are untranslated, changed ones keep their old translation as a fuzzy
suggestion; neither gets into the mo files. ``--check`` writes nothing and
fails if files are outdated or texts aren't translated.

Usage: uv run dev/scripts/update_po.py [--check]
"""

import argparse
import copy
import datetime
import io
import sys
import tempfile
from pathlib import Path

from babel.messages.catalog import Catalog, Message
from babel.messages.extract import DEFAULT_KEYWORDS, extract_from_file
from babel.messages.mofile import read_mo, write_mo
from babel.messages.pofile import read_po, write_po
from build_site import DOCS, LANGUAGES
from sphinx.cmd.build import main as sphinx_build

from tmorganizer import PKG_INFO, i18n

ROOT = Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "src" / "tmorganizer"
LOCALE_DIR = SRC / "locale"
SOURCE_LANG = "en"
JINJA_OPTIONS = {"trimmed": "true", "silent": "false"}
TEMPLATE_ENGINE = SRC / "templating.py"  # its texts belong to the templates
KEYWORDS = {**DEFAULT_KEYWORDS, i18n.TrText.__name__: None}

APP_DOMAIN = PKG_INFO["name"]
DOMAINS = {  # {domain: header comment}
    APP_DOMAIN: "Texts of the user interface of",
    i18n.TEMPLATES_DOMAIN: "Texts of the templates in",
}
MANUAL_COMMENT = "Texts of the manual of"

# Let Poedit update the app's texts from the source code. The templates have
# no search path, because Poedit can't extract texts from Jinja files.
POEDIT_HEADERS = {
    "X-Poedit-SourceCharset": "UTF-8",
    "X-Poedit-Basepath": "../../../../..",
    "X-Poedit-Flags-xgettext": (
        "--keyword=pgettext:1c,2 --keyword=npgettext:1c,2,3 "
        f"--keyword={i18n.TrText.__name__}"
    ),
    "X-Poedit-SearchPath-0": SRC.relative_to(ROOT).as_posix(),
    "X-Poedit-SearchPathExcluded-0": (
        TEMPLATE_ENGINE.relative_to(ROOT).as_posix()
    ),
}

type Texts = dict[tuple[object, str | None], object]

# ============================================================================ #
# Catalogues


def new_catalog(domain: str, lang: str | None = None) -> Catalog:
    """Return an empty catalogue with the header data of the project.

    An unknown ``domain`` is a page of the manual.
    """
    title = PKG_INFO["title"]
    return Catalog(
        locale=lang,
        project=title,
        version=PKG_INFO["version"],
        header_comment=f"# {DOMAINS.get(domain, MANUAL_COMMENT)} {title}",
        charset="utf-8",
        fuzzy=False,
    )


def extract(domain: str) -> Catalog:
    """Return the texts of ``domain`` from the source code or templates."""
    catalog = new_catalog(domain)
    if domain == APP_DOMAIN:
        sources = [
            (path, "python", {})
            for path in sorted(SRC.rglob("*.py"))
            if path != TEMPLATE_ENGINE
        ]
    else:
        sources = [(TEMPLATE_ENGINE, "python", {})]
        sources += [
            (path, "jinja2.ext:babel_extract", JINJA_OPTIONS)
            for path in sorted((SRC / "templates").rglob("*.jinja"))
        ]
    for path, method, options in sources:
        location = path.relative_to(ROOT).as_posix()
        for lineno, message, comments, context in extract_from_file(
            method, path, keywords=KEYWORDS, options=options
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
        return new_catalog(path.stem, lang)
    with path.open("rb") as fobj:
        return read_po(fobj, locale=lang)


def texts(catalog: Catalog) -> Texts:
    """Return the translations by id and context."""

    def key(value: object) -> object:
        # Plural forms are lists or tuples, depending on their source
        return tuple(value) if isinstance(value, list) else value

    return {
        (key(message.id), message.context): key(message.string or "")
        for message in catalog
        if message.id
    }


def is_finished(message: Message) -> bool:
    """Return whether the text is translated in all forms and not fuzzy."""
    forms = message.string
    if isinstance(forms, str) or forms is None:
        forms = [forms]
    return all(forms) and not message.fuzzy


def finished(catalog: Catalog) -> Catalog:
    """Return a copy with only those texts which belong into a mo file."""
    result = copy.deepcopy(catalog)
    for message in catalog:
        if message.id and not is_finished(message):
            result.delete(message.id, message.context)
    return result


def save(path: Path, catalog: Catalog) -> None:
    """Write a po or pot file without line numbers, to keep diffs small."""
    catalog.project = PKG_INFO["title"]
    catalog.version = PKG_INFO["version"]
    buffer = io.BytesIO()
    write_po(
        buffer, catalog, width=80, include_lineno=False, include_previous=True
    )
    content = buffer.getvalue().decode("utf-8")
    if path.name == f"{APP_DOMAIN}.po":
        # Babel drops headers it doesn't know
        last = '"Content-Transfer-Encoding: 8bit\\n"\n'
        extra = "".join(f'"{k}: {v}\\n"\n' for k, v in POEDIT_HEADERS.items())
        content = content.replace(last, last + extra, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


# ============================================================================ #
# Command line


def update_language(
    po_file: Path, lang: str, template: Catalog, check: bool = False
) -> list[Path]:
    """Update ``po_file`` and its mo file; return the outdated files.

    The old translation of a changed text is kept as a fuzzy one. With
    ``check``, nothing is written and unfinished files are returned as well.
    """
    mo_file = po_file.with_suffix(".mo")
    outdated = []

    catalog = load(po_file, lang)
    before = texts(catalog)
    catalog.update(template)
    if po_file.stem in DOMAINS:  # the manual keeps its unused translations
        catalog.obsolete.clear()
    if not po_file.exists() or texts(catalog) != before:
        outdated.append(po_file)
        if not check:
            save(po_file, catalog)

    compiled = None
    if mo_file.exists():
        with mo_file.open("rb") as fobj:
            compiled = texts(read_mo(fobj))
    result = finished(catalog)
    if compiled != texts(result):
        outdated.append(mo_file)
        if not check:
            with mo_file.open("wb") as fobj:
                write_mo(fobj, result)

    missing = len(catalog) - len(result)
    if missing:
        name = f"{po_file.stem}, {lang}"
        print(f"{name}: {missing} untranslated or fuzzy texts")
        if check and po_file not in outdated:
            outdated.append(po_file)
    return outdated


def update_domain(domain: str, check: bool) -> list[Path]:
    """Update the files of ``domain``; return the outdated ones.

    ``check`` works as in :func:`update_language`.
    """
    template = extract(domain)
    pot_file = LOCALE_DIR / f"{domain}.pot"
    outdated = []
    if not pot_file.exists() or texts(load(pot_file)) != texts(template):
        outdated.append(pot_file)
        if not check:
            template.creation_date = datetime.datetime.now().astimezone()
            save(pot_file, template)
    for lang in i18n.LANGS:
        if lang != SOURCE_LANG:
            po_file = LOCALE_DIR / lang / "LC_MESSAGES" / f"{domain}.po"
            outdated += update_language(po_file, lang, template, check)
    return outdated


def update_manual(check: bool) -> list[Path]:
    """Update the files of the manual; return the outdated ones.

    ``check`` works as in :func:`update_language`. Raise :exc:`RuntimeError` if
    Sphinx fails.
    """
    outdated = []
    with tempfile.TemporaryDirectory() as tempdir:
        # Without locations, as they would contain local paths
        options = ["-q", "-b", "gettext", "-D", "gettext_location=0"]
        if sphinx_build([*options, str(DOCS / "source"), tempdir]):
            raise RuntimeError("Sphinx can't extract the texts of the manual.")
        for pot_file in sorted(Path(tempdir).rglob("*.pot")):
            template = load(pot_file)
            page = pot_file.relative_to(tempdir).with_suffix(".po")
            for lang in LANGUAGES:
                if lang != SOURCE_LANG:
                    folder = DOCS / "source" / "locale" / lang / "LC_MESSAGES"
                    outdated += update_language(
                        folder / page, lang, template, check
                    )
    return outdated


def main() -> int:
    """Update or check all files; return the exit code."""
    parser = argparse.ArgumentParser(
        description="Update the translations of app, templates and manual."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="only report outdated files and missing translations",
    )
    check = parser.parse_args().check

    outdated = []
    for domain in DOMAINS:
        outdated += update_domain(domain, check)
    outdated += update_manual(check)
    for path in outdated:
        state = "outdated or unfinished" if check else "updated"
        print(f"{state}: {path.relative_to(ROOT)}")
    if check and outdated:
        print(
            "Run uv run dev/scripts/update_po.py, translate the texts and run "
            "it again.",
            file=sys.stderr,
        )
        return 1
    return 0


# ============================================================================ #
# Entry point

if __name__ == "__main__":
    sys.exit(main())
