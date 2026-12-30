"""Tests for the script which updates the translations."""

import gettext
import importlib
from pathlib import Path
from types import ModuleType

import pytest
from babel.messages.catalog import Catalog

SCRIPTS = Path(__file__).parent.parent / "dev" / "scripts"
OLD = "The project was saved in the user directory."
CHANGED = "The project was saved in the user directory!"

# ============================================================================ #
# Fixtures and helpers


@pytest.fixture
def update_po(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Return the script as module."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    return importlib.import_module("update_po")


def template(*ids: str | tuple[str, str]) -> Catalog:
    """Return a catalogue with untranslated texts."""
    catalog = Catalog()
    for text in ids:
        catalog.add(text)
    return catalog


@pytest.fixture
def po_file(update_po: ModuleType, tmp_path: Path) -> Path:
    """Return the file of the app with one translated text and its mo file."""
    path = tmp_path / "de" / "LC_MESSAGES" / f"{update_po.APP_DOMAIN}.po"
    catalog = update_po.new_catalog(path.stem, "de")
    catalog.add(OLD, "Gespeichert.")
    update_po.save(path, catalog)
    update_po.update_language(path, "de", template(OLD))
    return path


def translate(path: Path, text: str) -> str:
    """Return the translation of ``text`` in the mo file beside ``path``."""
    with path.with_suffix(".mo").open("rb") as fobj:
        return gettext.GNUTranslations(fobj).gettext(text)


# ============================================================================ #
# Updating


def test_new_text_is_untranslated(update_po: ModuleType, po_file: Path) -> None:
    new = template(OLD, "Quit", ("{num} day", "{num} days"))
    assert update_po.update_language(po_file, "de", new) == [po_file]
    assert not update_po.load(po_file)["Quit"].string
    assert translate(po_file, OLD) == "Gespeichert."
    assert translate(po_file, "Quit") == "Quit"
    assert update_po.update_language(po_file, "de", new) == []


def test_changed_text_keeps_a_suggestion(
    update_po: ModuleType, po_file: Path
) -> None:
    new = template(CHANGED)
    changed = [po_file, po_file.with_suffix(".mo")]
    assert update_po.update_language(po_file, "de", new) == changed
    message = update_po.load(po_file)[CHANGED]
    assert message.fuzzy
    assert message.string == "Gespeichert."
    assert f'#| msgid "{OLD}"' in po_file.read_text(encoding="utf-8")
    assert translate(po_file, CHANGED) == CHANGED
    assert update_po.update_language(po_file, "de", new) == []


def test_only_the_manual_keeps_removed_texts(
    update_po: ModuleType, po_file: Path
) -> None:
    page = po_file.with_name("intro.po")
    page.write_bytes(po_file.read_bytes())
    for path in (po_file, page):
        update_po.update_language(path, "de", template("Quit"))
        assert translate(path, OLD) == OLD
    assert OLD not in po_file.read_text(encoding="utf-8")
    assert f'#~ msgid "{OLD}"' in page.read_text(encoding="utf-8")


def test_check_writes_nothing(update_po: ModuleType, po_file: Path) -> None:
    before = po_file.read_bytes()
    outdated = update_po.update_language(
        po_file, "de", template("Quit"), check=True
    )
    assert outdated == [po_file, po_file.with_suffix(".mo")]
    assert po_file.read_bytes() == before
    assert translate(po_file, OLD) == "Gespeichert."


def test_check_reports_unfinished_texts(
    update_po: ModuleType, po_file: Path
) -> None:
    new = template(CHANGED)
    update_po.update_language(po_file, "de", new)
    assert update_po.update_language(po_file, "de", new) == []
    assert update_po.update_language(po_file, "de", new, check=True) == [
        po_file
    ]


def test_check_includes_the_manual(
    update_po: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def extract(args: list[str]) -> int:
        update_po.save(Path(args[-1], "pages", "intro.pot"), template(OLD))
        return 0

    monkeypatch.setattr(update_po, "sphinx_build", extract)
    monkeypatch.setattr(update_po, "DOCS", tmp_path)
    folder = tmp_path / "source" / "locale" / "de" / "LC_MESSAGES" / "pages"
    page = folder / "intro.po"
    assert page in update_po.update_manual(check=True)
    assert not page.exists()
    catalog = update_po.new_catalog(page.stem, "de")
    catalog.add(OLD, "Gespeichert.")
    update_po.save(page, catalog)
    update_po.update_manual(check=False)
    assert update_po.update_manual(check=True) == []


def test_check_fails_if_any_part_is_outdated(
    update_po: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outdated: dict[str, list[Path]] = {"app": [], "manual": []}
    monkeypatch.setattr(update_po, "ROOT", tmp_path)
    monkeypatch.setattr(update_po, "DOMAINS", ["app"])
    monkeypatch.setattr(
        update_po, "update_domain", lambda name, _check: outdated[name]
    )
    monkeypatch.setattr(
        update_po, "update_manual", lambda _check: outdated["manual"]
    )
    monkeypatch.setattr("sys.argv", ["update_po.py", "--check"])
    assert update_po.main() == 0
    for files in outdated.values():
        files.append(tmp_path / "de.po")
        assert update_po.main() == 1
        files.clear()


def test_gate_updates_only_with_fix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    gate = importlib.import_module("check")
    update = ["uv", "run", "dev/scripts/update_po.py"]
    check = [*update, "--check"]
    assert [cmd for cmd in gate.steps(False) if update[-1] in cmd] == [check]
    assert [cmd for cmd in gate.steps(True) if update[-1] in cmd] == [
        update,
        check,
    ]


def test_error_texts_are_extracted(update_po: ModuleType) -> None:
    catalog = update_po.extract(update_po.APP_DOMAIN)
    assert "Invalid database file!" in catalog


def test_poedit_finds_the_source_code(
    update_po: ModuleType, po_file: Path
) -> None:
    text = po_file.read_text(encoding="utf-8")
    assert "--keyword=TrText" in text
    assert '"X-Poedit-SearchPath-0: src/tmorganizer\\n"' in text
