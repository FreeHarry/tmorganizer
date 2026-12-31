"""Tests for the project's settings of :mod:`ablib.tools.builddist`."""

from pathlib import Path

from ablib.tools import builddist

ROOT = Path(__file__).resolve().parent.parent


def test_settings_match_the_project() -> None:
    settings = builddist.read_settings(ROOT)
    assert settings.has_app
    # Only downloaded for the Windows build
    settings.files["tmorganizer"].remove("bin/weasyprint/**")
    files = builddist.find_files(settings, settings.files)
    targets = {target for _, target in files}
    assert Path("resources", "app.ico") in targets
    assert Path("locale", "de", "LC_MESSAGES", "ablib.mo") in targets
    zipped = builddist.find_files(settings, settings.zip_files, zipped=True)
    assert {target.parts[0] for _, target in zipped} == {"ablib", "tmorganizer"}
