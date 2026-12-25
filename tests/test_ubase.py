"""Tests for the base utilities."""

import datetime
import os
import re
import socket
from pathlib import Path

import psutil
import pytest
import wx
import wx.adv
from hypothesis import given
from hypothesis import strategies as st

from tmorganizer import conf
from tmorganizer.utils import ubase

words = st.text(alphabet="abcdefghij", min_size=1, max_size=6)

# ============================================================================ #
# Identities


def test_ids_fall_back_to_default_and_unknown() -> None:
    conf.opt["appId"] = ""
    conf.opt["user"] = None
    assert ubase.get_appid("x") == "x"
    assert ubase.get_appid() == "Unknown"
    assert ubase.get_user() == "Unknown"
    conf.opt["user"] = "Ruth"
    assert ubase.get_user("x") == "Ruth"


def test_uuid_is_unique() -> None:
    assert ubase.get_uuid() != ubase.get_uuid()


def test_pc_user_on_error_is_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> str:
        raise OSError

    monkeypatch.setattr("getpass.getuser", fail)
    assert ubase.get_pc_user() == ""


def test_pc_user() -> None:
    assert ubase.get_pc_user()


# ============================================================================ #
# Markup and web


def test_web_accessible_closes_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    closed = []

    class Sock:
        def __enter__(self) -> "Sock":
            return self

        def __exit__(self, *exc: object) -> None:
            self.close()

        # ========== #

        def close(self) -> None:
            closed.append(True)

    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: Sock())
    assert ubase.is_web_accessible("example.org")
    assert closed


def test_web_not_accessible(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError

    monkeypatch.setattr(socket, "create_connection", fail)
    assert not ubase.is_web_accessible("example.org")


@pytest.mark.parametrize(
    ("path", "host"),
    [
        ("/x/Dropbox/a", "www.dropbox.com"),
        ("/x/box/a", "www.box.com"),
        ("/x/OneDrive/a", "www.onedrive.live.com"),
        ("/x/Drive/a", "www.google.com"),
    ],
)
def test_cloud_host_by_path(
    monkeypatch: pytest.MonkeyPatch, path: str, host: str
) -> None:
    hosts = []
    monkeypatch.setattr(ubase, "is_web_accessible", hosts.append)
    ubase.is_cloud_accessible(path)
    assert hosts == [host]


def test_cloud_dir_needs_option() -> None:
    conf.opt["general/cloudCheck"] = False
    assert not ubase.is_cloud_dir("/home/Dropbox/x")
    conf.opt["general/cloudCheck"] = True
    assert ubase.is_cloud_dir("/home/Dropbox/x")
    assert not ubase.is_cloud_dir("/home/data/x")


def test_cloud_dir_match_returns_driver() -> None:
    assert ubase.get_cloud_dir_match("/a/OneDrive/b") == (
        "*OneDrive*",
        "OneDrive.exe",
    )
    assert ubase.get_cloud_dir_match("/a/b") == (None, None)


def test_cloud_app_running() -> None:
    assert ubase.is_cloud_app_running(psutil.Process().name())
    assert not ubase.is_cloud_app_running("no-such-process-*-x")


@pytest.mark.parametrize(
    ("lang", "folder"), [("en", "en"), ("de", "de"), ("pt_PT", "en")]
)
def test_web_url_per_language(
    monkeypatch: pytest.MonkeyPatch, lang: str, folder: str
) -> None:
    monkeypatch.setattr(conf.transl, "_language", lang)
    url = f"{conf.WEB_URL}/{folder}/"
    assert ubase.get_web_url_lang_domain() == url
    assert ubase.get_web_url_lang_domain("faq") == f"{url}faq"


@pytest.mark.parametrize(
    ("lang", "folder"), [("en", "en"), ("de", "de"), ("pt_PT", "en")]
)
def test_manual_url_is_bundled_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lang: str, folder: str
) -> None:
    docs = tmp_path / "with space"
    for name in ("en", "de"):
        (docs / name).mkdir(parents=True)
        (docs / name / "index.html").touch()
    monkeypatch.setattr(conf, "DOC_DIR", docs)
    monkeypatch.setattr(conf.transl, "_language", lang)
    url = ubase.get_manual_url()
    assert url.startswith("file:///")
    assert url.endswith(f"/with%20space/{folder}/index.html")


def test_manual_url_of_missing_page_is_website(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(conf, "DOC_DIR", tmp_path)
    url = ubase.get_manual_url("faq.html")
    assert url == f"{conf.WEB_URL}/en/faq.html"


# ============================================================================ #
# Paths


def test_abs_dir_relative_to_cwd(tmp_path: Path) -> None:
    assert ubase.get_abs_dir("a/../b", cwd=tmp_path) == str(tmp_path / "b")
    assert ubase.get_abs_dir("x") == str(conf.APPDIR / "x")


def test_abs_dir_expands_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TMO_SUB", "sub")
    assert ubase.get_abs_dir("$TMO_SUB", cwd=tmp_path) == str(tmp_path / "sub")


def test_files_of_dir_sorted_by_extension(tmp_path: Path) -> None:
    for name in ("b.txt", "a.xsl", "c.txt", "sub/d.xsl"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).touch()
    assert ubase.get_files2dir(str(tmp_path)) == ["b.txt", "c.txt", "a.xsl"]
    assert ubase.get_files2dir(str(tmp_path), pattern=r".*\.xsl") == ["a.xsl"]
    assert sorted(ubase.get_files2dir(str(tmp_path), sublevel=1)) == [
        "a.xsl",
        "b.txt",
        "c.txt",
        str(Path("sub", "d.xsl")),
    ]
    assert ubase.get_files2dir(str(tmp_path / "missing")) == []


def test_glob_visible_skips_hidden(tmp_path: Path) -> None:
    (tmp_path / ".hidden").mkdir()
    (tmp_path / ".hidden" / "a.txt").touch()
    (tmp_path / ".b.txt").touch()
    (tmp_path / "c.txt").touch()
    assert ubase.glob_visible(tmp_path, "**/*.txt") == [tmp_path / "c.txt"]


def test_remove_path_file_and_dir(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "x").touch()
    (tmp_path / "f").touch()
    ubase.remove_path(tmp_path / "d")
    ubase.remove_path(str(tmp_path / "f"), silent=False)
    assert not list(tmp_path.iterdir())


def test_remove_path_by_patterns(tmp_path: Path) -> None:
    for name in ("a.log", "b.tmp", "c.txt"):
        (tmp_path / name).touch()
    ubase.remove_path(tmp_path, "*.log|*.tmp")
    assert [p.name for p in tmp_path.iterdir()] == ["c.txt"]


def test_remove_path_silent_ignores_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "f").touch()

    def fail(self: Path) -> None:
        raise PermissionError

    monkeypatch.setattr(Path, "unlink", fail)
    ubase.remove_path(tmp_path / "f")
    with pytest.raises(PermissionError):
        ubase.remove_path(tmp_path / "f", silent=False)


# ============================================================================ #
# Clipboard


def test_clipboard_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    store = {}
    monkeypatch.setattr(
        "ablib.ui.clipboard.set_text", lambda t: store.setdefault("t", t)
    )
    monkeypatch.setattr("ablib.ui.clipboard.get_text", lambda: store["t"])
    ubase.set_clipbrd_text("abc")
    assert ubase.get_clipbrd_text() == "abc"


def test_clipboard_failure_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr("ablib.ui.clipboard.set_text", lambda t: False)
    ubase.set_clipbrd_text("abc")
    assert "clipboard" in caplog.text


# ============================================================================ #
# Strings and names


def test_tolerant_findstr() -> None:
    assert ubase.get_tolerant_findstr("abc") == "*abc*"
    assert ubase.get_tolerant_findstr("a*c") == "a*c"
    assert ubase.get_tolerant_findstr("") == ""


def test_enhanced_findstr_matches_any_part() -> None:
    pattern = ubase.get_enhanced_findstr("anna|carl")
    assert re.match(pattern, "alder anna")
    assert re.match(pattern, "carl")
    assert not re.match(pattern, "elm emil")
    strict = ubase.get_enhanced_findstr("anna", tolerant=False)
    assert re.match(strict, "anna")
    assert not re.match(strict, "x anna")


@given(st.lists(st.integers(0, 999), max_size=4))
def test_minutes_are_the_last_number(numbers: list[int]) -> None:
    text = " ".join(f"x{n} min" for n in numbers)
    assert ubase.get_minutes2str(text) == (numbers[-1] if numbers else 0)


@given(st.lists(words, min_size=1, max_size=4))
def test_validname_collapses_spaces(parts: list[str]) -> None:
    name = "  " + "   ".join(parts) + " "
    assert ubase.validname(name) == " ".join(parts)
    first, rest = ubase.validname(name, split=True)
    assert first == parts[0]
    assert rest == " ".join(parts[1:])


def test_validname_lowercase() -> None:
    assert ubase.validname(" A  B ", lowercase=True) == "a b"


def test_dispname_follows_option() -> None:
    conf.opt["display/familyNameFirst"] = True
    assert ubase.dispname(("Alder", "Anna")) == "Alder Anna"
    conf.opt["display/familyNameFirst"] = False
    assert ubase.dispname(("Alder", "Anna")) == "Anna Alder"
    assert ubase.dispname(("Alder", "")) == "Alder"


def test_splitname_drops_empty_and_double() -> None:
    assert ubase.splitname(" a, b ;a ,,c", ",;") == ["a", "b", "c"]


@given(
    st.lists(words, min_size=1, max_size=3),
    st.sets(st.text(alphabet="abcdefghij. ", max_size=8), max_size=5),
)
def test_abbrevname_avoids_excluded(
    parts: list[str], exclude: set[str]
) -> None:
    name = " ".join(parts)
    abbrev = ubase.abbrevname(name, exclude)
    assert abbrev not in exclude or abbrev == name
    assert len(abbrev.split(" ")) == len(parts)


def test_abbrevname_examples() -> None:
    assert ubase.abbrevname("Anna Maria") == "A. M."
    assert ubase.abbrevname("Anna Maria", {"A. M."}) == "An. M."
    assert ubase.abbrevname("") == ""
    assert ubase.abbrevname("A", {"A"}) == "A"


# ============================================================================ #
# Dates


def test_uts_formats_python_and_wx_dates() -> None:
    dt = datetime.datetime(2026, 3, 4, 5, 6, 7)
    assert ubase.uts(dt, "%Y-%m-%d %H:%M") == "2026-03-04 05:06"
    assert ubase.uts(ubase.conv_pydt2wxdt(dt), "%H:%M:%S") == "05:06:07"
    assert ubase.uts(None, "%Y") == ""


def test_iso2dt() -> None:
    assert ubase.iso2dt("2026-03-04T05:06:07.5") == datetime.datetime(
        2026, 3, 4, 5, 6, 7, 5
    )


@given(
    st.datetimes(datetime.datetime(1971, 1, 1), datetime.datetime(2099, 1, 1))
)
def test_wx_datetime_round_trip(dt: datetime.datetime) -> None:
    dt = dt.replace(microsecond=0)
    back = ubase.conv_wxdt2pydt(ubase.conv_pydt2wxdt(dt))
    # Clock shifts at DST changes may move non-existing local times
    assert abs(back - dt) <= datetime.timedelta(hours=1)


def test_wx_datetime_with_given_time() -> None:
    wxdt = ubase.conv_pydt2wxdt(datetime.date(2026, 1, 2))
    assert ubase.conv_wxdt2pydt(wxdt, 10, 20, 30) == datetime.datetime(
        2026, 1, 2, 10, 20, 30
    )


def test_conv_dt() -> None:
    assert ubase.conv_dt(datetime.date(2026, 1, 2), 3) == datetime.datetime(
        2026, 1, 2, 3
    )


@given(
    st.dates(datetime.date(2000, 1, 1), datetime.date(2090, 1, 1)),
    st.integers(0, 40),
)
def test_add_month_sets_month_and_day(date: datetime.date, months: int) -> None:
    result = ubase.add_month2dt(date, months, day=1)
    assert result.day == 1
    total = date.year * 12 + date.month - 1 + months
    assert result.year * 12 + result.month - 1 == total


@given(
    st.dates(datetime.date(2000, 1, 1), datetime.date(2090, 1, 1)),
    st.integers(0, 40),
)
def test_add_month_stays_within_month(date: datetime.date, months: int) -> None:
    result = ubase.add_month2dt(date, months)
    total = date.year * 12 + date.month - 1 + months
    assert result.year * 12 + result.month - 1 == total
    is_last_day = (result + datetime.timedelta(1)).day == 1
    assert result.day == date.day or (result.day < date.day and is_last_day)


def test_add_month_without_day() -> None:
    assert ubase.add_month2dt(datetime.date(2026, 11, 5), 3) == (
        datetime.date(2027, 2, 5)
    )


# ============================================================================ #
# Objects


class Point:
    def __init__(self, x: object) -> None:
        self.x = x


def test_is_equal_recurses() -> None:
    a = {"k": [1, (2, {3})], "p": Point([1])}
    b = {"k": [1, (2, {3})], "p": Point([1])}
    assert ubase.is_equal(a, b)
    b["p"].x = [2]
    assert not ubase.is_equal(a, b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ([1], [1, 2]),
        ({"a": 1}, {"b": 1}),
        ({"a": 1}, {"a": 1, "b": 2}),
        ({1}, {1, 2}),
        (1, "1"),
        ((1,), (2,)),
    ],
)
def test_is_equal_detects_differences(a: object, b: object) -> None:
    assert not ubase.is_equal(a, b)


def test_is_equal_compares_mixed_sets() -> None:
    assert ubase.is_equal({1, "Reader"}, {"Reader", 1})
    assert not ubase.is_equal({1, "Reader"}, {2, "Reader"})


def test_is_equal_handles_cycles() -> None:
    a: list[object] = [1]
    a.append(a)
    b: list[object] = [1]
    b.append(b)
    assert ubase.is_equal(a, b)
    assert ubase.is_equal(None, None)


@given(st.lists(st.integers(0, 2), min_size=1), st.integers())
def test_common_value(values: list[int], default: int) -> None:
    shared = all(v == values[0] for v in values)
    expected = values[0] if shared else default
    assert ubase.common_value(values, default) == expected


def test_common_value_needs_values() -> None:
    with pytest.raises(IndexError):
        ubase.common_value([], None)


@given(st.recursive(st.integers(), lambda c: st.lists(c, max_size=3)))
def test_flatten_keeps_order(nested: object) -> None:
    def expected(x: object) -> list[object]:
        return (
            [i for y in x for i in expected(y)] if isinstance(x, list) else [x]
        )

    data = nested if isinstance(nested, list) else [nested]
    assert ubase.flatten(data) == expected(data)


def test_tol_sorted_numbers_before_strings() -> None:
    assert ubase.tol_sorted(["b", 2, (1, "x"), "a", [], 1.5]) == [
        [],
        (1, "x"),
        1.5,
        2,
        "a",
        "b",
    ]
    assert ubase.tol_sorted([1, "a"], reverse=True) == ["a", 1]


def test_neighbor_value() -> None:
    assert ubase.get_neighbor_value([1, 3, 5], 3) == 5
    assert ubase.get_neighbor_value([1, 3, 5], 3, higher=False) == 1
    assert ubase.get_neighbor_value([1, 3, 5], 6) is None


# ============================================================================ #
# Mixed


def test_fd_wildcards() -> None:
    assert ubase.get_fd_wildcards("PDF", "ALL").count("|") == 3


def test_fonts() -> None:
    assert ubase.get_font(14).GetPointSize() == 14
    assert isinstance(ubase.get_mono_font(), wx.Font)


def test_update_history_moves_and_cuts() -> None:
    items = ["a", "b", "c"]
    ubase.update_history(items, "c", length=2)
    assert items == ["c", "a"]


def test_update_history_normcase(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os.path, "normcase", str.lower)
    items = ["A", "b"]
    ubase.update_history(items, "a", normcase=True)
    assert items == ["a", "b"]


def test_update_history_normcase_drops_adjacent_duplicates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os.path, "normcase", str.lower)
    items = ["A", "a", "B", "b"]
    ubase.update_history(items, "c", normcase=True)
    assert items == ["c", "A", "B"]


def test_combo_box_items(frame: wx.Frame) -> None:
    cmb = wx.adv.BitmapComboBox(frame)
    bmp = wx.Bitmap(4, 4)
    ubase.set_combo_box_items(cmb, ["a", "b"], "b", bmp)
    assert cmb.GetStringSelection() == "b"
    ubase.set_combo_box_items(cmb, ["c", "d"], 0, [bmp, bmp])
    assert cmb.GetStringSelection() == "c"
    plain = wx.ComboBox(frame)
    ubase.set_combo_box_items(plain, ["x", "y"], 1)
    assert plain.GetStringSelection() == "y"
    ubase.set_combo_box_items(plain, ["x", "z"])
    assert plain.GetStringSelection() == "z"
