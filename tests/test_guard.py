"""Tests for the write guard of conftest; probes use nonexistent paths only."""

import contextlib
import os
import shutil
import subprocess
import webbrowser
from collections.abc import Callable
from pathlib import Path

import pytest
import wx

from tests import factory
from tests.conftest import (
    GUARD_VIOLATIONS,
    REPO,
    ROOT,
    Modals,
    _get_program,
)
from tmorganizer import conf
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
    # On Windows, 'webbrowser' catches the error itself
    with contextlib.suppress(PermissionError):
        action()
    violations = GUARD_VIOLATIONS[:]
    GUARD_VIOLATIONS.clear()
    assert violations
    assert all("start programs" in v for v in violations)


@pytest.mark.parametrize(
    ("command", "program"),
    [
        (["a b", "c"], "a b"),
        ('"a b" c', "a b"),
        ("a b", "a"),
        ("a", "a"),
    ],
)
def test_guard_finds_program(command: str | list[str], program: str) -> None:
    assert _get_program(command) == program


def test_guard_allows_temp_programs(tmp_path: Path) -> None:
    program = factory.write_program(tmp_path / "ok", "raise SystemExit(3)")
    assert subprocess.run([program], check=False).returncode == 3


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
    assert conf.CONFIGDIR_USER.is_relative_to(ROOT)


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
