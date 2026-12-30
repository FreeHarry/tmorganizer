"""Tests for passwords, threads, auto update, i18n and images."""

import base64
import hashlib
import importlib
import importlib.metadata
import os
import runpy
import subprocess
import sys
import threading
import traceback
from pathlib import Path

import keyring
import pytest
import requests
import wx
from keyring.errors import KeyringError

import tmorganizer
from tmorganizer import conf, i18n, launcher
from tmorganizer.ui import imglib
from tmorganizer.utils import admin, asynchro, auto_update, ubase

# ============================================================================ #
# Passwords and permissions


def encode_legacy(text: str) -> bytes:
    """Encode ``text`` like the old password files of the app."""
    salt = hashlib.sha256(
        (
            ubase.get_pc_user() + os.environ.get("COMPUTERNAME", "NoName")
        ).encode()
    ).hexdigest()
    core = base64.b64encode((text + salt).encode())[::-1].hex().encode()
    return b"0" * 32 + core + b"0" * 32


def test_pwd_round_trip() -> None:
    store = admin.PwdStore("a@example.org")
    assert store.get_pwd() == ""
    assert store.set_pwd("secret")
    assert store.get_pwd() == "secret"
    assert store.set_pwd("")
    assert store.get_pwd() == ""
    assert store.set_pwd("")
    assert admin.PwdStore("").account == "default"


def test_pwd_keyring_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise KeyringError

    monkeypatch.setattr(keyring, "get_password", fail)
    monkeypatch.setattr(keyring, "set_password", fail)
    store = admin.PwdStore("a")
    assert store.get_pwd() == ""
    assert not store.set_pwd("x")


def test_pwd_legacy_file_moves_to_keyring(tmp_path: Path) -> None:
    legacy = tmp_path / "pwd"
    legacy.write_bytes(encode_legacy("old-secret"))
    conf.opt["email/pwdFile"] = "x"
    store = admin.PwdStore("a", encode_legacy(str(legacy)))
    assert store.get_pwd() == "old-secret"
    assert not legacy.exists()
    assert conf.opt["email/pwdFile"] == ""
    assert admin.PwdStore("a").get_pwd() == "old-secret"


def test_pwd_legacy_file_broken(tmp_path: Path) -> None:
    legacy = tmp_path / "pwd"
    legacy.write_bytes(b"0" * 32 + b"not hex" + b"0" * 32)
    assert admin.PwdStore("a", str(legacy)).get_pwd() == ""
    assert legacy.exists()


def test_permissions_messages() -> None:
    perm = admin.Permissions(write=True)
    assert perm.msg == "You have write permissions!"
    perm.update(in_progress=True)
    assert not perm.write
    assert perm.in_progress
    assert "still running" in perm.msg
    perm.add_msg(" a", " b")
    assert perm.msg.endswith(" a b")


# ============================================================================ #
# Threads


def test_monitor_thread_wait_and_terminate() -> None:
    calls = []
    thread = asynchro.MonitorThread(target=calls.append, args=(1,))
    assert thread.wait(0)
    assert not thread.wait(0)
    thread.release()
    assert thread.wait(0)
    thread.terminate()
    assert thread.wait()
    thread.start()
    thread.join()
    assert calls == [1]


class Response:
    def __init__(
        self,
        data: object = None,
        chunks: list[bytes] | None = None,
        status: int = 200,
    ) -> None:
        self.data = data
        self.chunks = chunks or []
        self.status = status

    # ========== #

    def iter_content(self, chunk_size: int) -> list[bytes]:
        return self.chunks

    def json(self) -> object:
        return self.data

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(str(self.status))


def test_updater_reads_version_from_release_tag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        requests, "get", lambda url, timeout: Response({"tag_name": "v2.8"})
    )
    thread = asynchro.UpdaterThread()
    thread.run()
    assert thread.upd_version == "2.8"


def test_updater_reports_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        requests, "get", lambda url, timeout: Response(status=404)
    )
    thread = asynchro.UpdaterThread()
    monkeypatch.setattr(thread, "wait", lambda timeout: True)
    thread.run()
    assert isinstance(thread.upd_err, requests.HTTPError)
    assert thread.upd_version is None


def test_updater_retries_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    thread = asynchro.UpdaterThread()
    monkeypatch.setattr(thread, "wait", lambda timeout: True)
    thread.run()
    assert isinstance(thread.upd_err, requests.ConnectionError)
    assert thread.upd_version is None


def test_updater_retry_success_clears_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers: list[object] = [
        requests.ConnectionError("down"),
        Response({"tag_name": "v2.8"}),
    ]

    def get(url: str, timeout: float) -> object:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "get", get)
    thread = asynchro.UpdaterThread()
    monkeypatch.setattr(thread, "wait", lambda timeout: True)
    thread.run()
    assert thread.upd_err is None
    assert thread.upd_version == "2.8"


# ============================================================================ #
# Auto update


def test_download_app_checks_installer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = [b"MZ" + b"0" * (10**7)]
    monkeypatch.setattr(
        requests, "get", lambda url, stream, timeout: Response(chunks=good)
    )
    path = auto_update.download_app(tmp_path, "2.8")
    assert path.name == "tmorganizer-2.8-win-installer.exe"
    monkeypatch.setattr(
        requests, "get", lambda url, stream, timeout: Response(chunks=[b"MZ"])
    )
    with pytest.raises(RuntimeError):
        auto_update.download_app(tmp_path, "2.8")


def test_do_update_runs_script_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setattr(
        auto_update, "download_app", lambda d, v: Path(d, "setup.exe")
    )
    monkeypatch.setattr(
        auto_update, "run_update_script", lambda *args: calls.append(args)
    )
    func = auto_update.do_update("2.8", tmp_path)
    assert calls == []
    func()
    assert calls == [(tmp_path, tmp_path / "setup.exe")]
    assert auto_update.do_update("2.8") is not None


def test_update_script_needs_comspec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0, raising=False
    )
    monkeypatch.delenv("COMSPEC", raising=False)
    with pytest.raises(RuntimeError):
        auto_update.run_update_script(tmp_path, Path("setup.exe"))
    script = (tmp_path / "update.cmd").read_text(encoding="utf-8")
    assert "set installer=setup.exe" in script


def test_update_script_starts_cmd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started = []
    monkeypatch.setattr(
        subprocess, "CREATE_NEW_PROCESS_GROUP", 0, raising=False
    )
    monkeypatch.setattr(
        subprocess, "Popen", lambda cmd, creationflags: started.append(cmd)
    )
    monkeypatch.setenv("COMSPEC", "cmd.exe")
    auto_update.run_update_script(tmp_path, Path("setup.exe"))
    assert started[0].startswith('"cmd.exe" /C START')


# ============================================================================ #
# i18n


def test_language_names() -> None:
    names = i18n.get_installed_lang_names()
    # The settings dialog sorts the names, but keeps their indexes
    assert names == sorted(names)
    assert names[:2] == ["English", "German"]
    assert "Portuguese" in names[2]
    assert "Turkish" in names[3]
    assert i18n.get_lang_name("de") == "German"
    assert i18n.get_lang_name("xx-unknown") == "xx-unknown"


def test_system_locale_is_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    german = wx.Locale.FindLanguageInfo("de").Language
    monkeypatch.setattr(wx.Locale, "IsAvailable", lambda lang: lang == german)
    assert i18n.has_system_locale("de")
    assert not i18n.has_system_locale("tr")
    assert not i18n.has_system_locale("xx-unknown")


@pytest.mark.parametrize("name", ["a.epub", "{file}.epub", "{", "%s"])
def test_error_text_is_english_for_logs_and_translated_for_users(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setitem(
        i18n.__dict__, "_", {"Bad file '{file}'": "Datei '{file}' defekt"}.get
    )
    err = ValueError(i18n.TrText("Bad file '{file}'", file=name))
    assert str(err) == f"Bad file '{name}'"
    assert traceback.format_exception(err) == [
        f"ValueError: Bad file '{name}'\n"
    ]
    assert i18n.get_error_text(err) == f"Datei '{name}' defekt"


def test_other_errors_keep_their_text() -> None:
    assert i18n.get_error_text(ValueError("internal")) == "internal"
    assert i18n.get_error_text(ValueError()) == ""
    err = PermissionError(13, "denied", "a.tmo")
    assert i18n.get_error_text(err) == str(err)


def test_conf_colours_resolve_and_unknown_fails() -> None:
    assert isinstance(conf.FG_COLOR_TITLE, wx.Colour)
    with pytest.raises(AttributeError, match="NO_SUCH"):
        conf.NO_SUCH  # noqa: B018 - the lookup itself is the test


# ============================================================================ #
# Images


@pytest.mark.parametrize("name", list(imglib.catalog))
def test_icons_are_valid(name: str) -> None:
    assert imglib.bmp(name).IsOk()
    assert imglib.bmp(name, disabled=True).IsOk()


# ============================================================================ #
# Package metadata and entry points


def test_version_from_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "is_file", lambda self, **kw: False)
    module = importlib.reload(tmorganizer)
    try:
        assert module.PKG_INFO["version"] == module.VERSION
    finally:
        monkeypatch.undo()
        importlib.reload(tmorganizer)


def test_version_missing_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError

    monkeypatch.setattr(Path, "is_file", lambda self, **kw: False)
    monkeypatch.setattr(importlib.metadata, "version", missing)
    try:
        with pytest.raises(AttributeError, match="inaccessible"):
            importlib.reload(tmorganizer)
    finally:
        monkeypatch.undo()
        importlib.reload(tmorganizer)


def test_launcher_runs_main_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    loops = []

    class App:
        def __init__(self, redirect: bool) -> None:
            self.redirect = redirect

        # ========== #

        def GetTopWindow(self) -> object:  # noqa: N802 - mirrors the wx API
            return object()

    monkeypatch.setattr(launcher.mainwin, "BaseApp", App)
    monkeypatch.setattr("ablib.ui.restart.main_loop", loops.append)
    launcher.launch()
    assert len(loops) == 1
    assert loops[0].redirect is False


def test_main_module_starts_launcher(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(launcher, "launch", lambda: calls.append(1))
    monkeypatch.setattr(sys, "stderr", None)
    monkeypatch.setattr(
        "ablib.logkit.init_sys_stderr_redirecting", lambda: calls.append(0)
    )
    runpy.run_module("tmorganizer", run_name="__main__")
    assert calls == [0, 1]


def test_threads_are_daemonless_by_default() -> None:
    assert not asynchro.MonitorThread(target=None).daemon
    assert threading.active_count() >= 1
