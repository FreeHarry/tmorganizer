"""Tests for the write guard of conftest; probes use nonexistent paths only."""

import os
import shutil
import subprocess
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pytest
import wx

from tests.conftest import GUARD_VIOLATIONS, REPO, ROOT, Modals
from tmorganizer.utils import ubase

PROBE = REPO / "no-such-guard-probe"


# ============================================================================ #
# Tests


@pytest.mark.parametrize(
    "action",
    [
        lambda: PROBE.write_text("x", encoding="utf-8"),
        lambda: PROBE.write_bytes(b"x"),
        lambda: os.open(PROBE, os.O_WRONLY | os.O_CREAT),
        lambda: shutil.rmtree(PROBE),
        lambda: PROBE.unlink(),
        lambda: os.rmdir(PROBE),  # noqa: PTH106 - probe the os function
        lambda: Path("x").rename(PROBE),
        lambda: shutil.move("x", PROBE),
    ],
)
# ============================================================================ #
# Tests


def test_guard_blocks_repo_writes(action: Callable[[], object]) -> None:
    assert not PROBE.exists()
    try:
        with pytest.raises(PermissionError, match="outside temp dirs"):
            action()
    finally:
        GUARD_VIOLATIONS.clear()
    assert not PROBE.exists()


@pytest.mark.parametrize(
    "action",
    [
        lambda: subprocess.Popen(["true"]),  # noqa: S607 - probe the guard
        lambda: os.system("true"),  # noqa: S605, S607 - probe the guard
        lambda: webbrowser.open_new_tab("https://example.org"),
    ],
)
def test_guard_blocks_programs(action: Callable[[], object]) -> None:
    try:
        with pytest.raises(PermissionError, match="start programs"):
            action()
    finally:
        GUARD_VIOLATIONS.clear()


def test_guard_allows_temp_programs(tmp_path: Path) -> None:
    script = tmp_path / "ok"
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    script.chmod(0o755)
    assert subprocess.run([script], check=False).returncode == 0


def test_guard_allows_temp_writes(tmp_path: Path) -> None:
    (tmp_path / "a").write_text("x", encoding="utf-8")
    (tmp_path / "a").rename(tmp_path / "b")
    ubase.remove_path(tmp_path / "b", silent=False)
    Path("here").write_text("x", encoding="utf-8")
    assert not (REPO / "here").exists()


def test_environment_is_isolated() -> None:
    assert Path.cwd().is_relative_to(ROOT) or not Path.cwd().is_relative_to(
        REPO
    )
    assert Path.home().is_relative_to(ROOT)
    assert Path(os.environ["XDG_CONFIG_HOME"]).is_relative_to(ROOT)


def test_unscripted_dialog_path_raises(modals: Modals) -> None:
    dlg = wx.FileDialog(None, "Save")
    assert dlg.ShowModal() == wx.ID_CANCEL
    with pytest.raises(AssertionError, match="unscripted path"):
        dlg.GetPath()
    modals.choose(ROOT / "a.pdf")
    assert dlg.ShowModal() == wx.ID_OK
    assert dlg.GetPath() == str(ROOT / "a.pdf")
    with pytest.raises(ValueError, match="absolute"):
        modals.choose(Path("rel.pdf"))
