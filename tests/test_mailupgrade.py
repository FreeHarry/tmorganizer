"""Tests for the upgrade of notification texts and options."""

import hashlib
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tmorganizer import conf, templating
from tmorganizer.utils import mailupgrade

VALUES = {
    "n_name": "Alder",
    "s_mailto": "",
    "p_cuser": "B",
    "globalcomment": "C",
}

# ============================================================================ #
# Conversion


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (
            "Dear $n_name, $globalcomment",
            "Dear {{ n_name }}, {{ globalcomment }}",
        ),
        ("$$n_name costs 5$", "$n_name costs 5$"),
        ("$unknown $n $n_ $$other", "$unknown $n $n_ $$other"),
        ("body {color:red}", "body {color:red}"),
        ("{$n_name}", "{{ '{' }}{{ n_name }}}"),
    ],
)
def test_convert_text(old: str, new: str) -> None:
    assert mailupgrade.convert_text(old) == new


@given(
    st.lists(
        st.one_of(
            st.sampled_from([f"${name}" for name in VALUES]),
            st.text("{}%#-+ab'\" ", min_size=1),
        )
    )
)
def test_converted_text_renders_like_before(parts: list[str]) -> None:
    # A space keeps letters from extending a variable's name
    old = "".join(f"{part} " if part[0] == "$" else part for part in parts)
    expected = old
    for name, value in VALUES.items():
        expected = expected.replace(f"${name}", value)
    new = mailupgrade.convert_text(old)
    assert templating.render_text(new, VALUES) == expected


def test_subjects_lose_defaults_and_line_rules() -> None:
    subjects = {
        "en": "! Notification to your Assignment !",
        "de": "Aufgabe: $n_title $79:10?2",
        "tr": "$n_name",
    }
    assert mailupgrade.upgrade_subjects(subjects) == {
        "de": "Aufgabe: {{ n_title }}",
        "tr": "{{ n_name }}",
    }


def test_default_messages_are_recognised_by_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    digest = hashlib.sha256(b"<p>\n  Hi\n</p>").hexdigest()
    monkeypatch.setattr(mailupgrade, "OLD_DEFAULT_MSGS", {digest})
    msgs = {"en": "<p> \r\n  Hi\r\n</p>\n", "de": "<p>\n  Ho\n</p>"}
    assert mailupgrade.upgrade_msgs(msgs) == {"de": msgs["de"]}


# ============================================================================ #
# Options


def test_options_of_2_7_are_upgraded_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fname = tmp_path / "options.cfg"
    monkeypatch.setattr(
        mailupgrade, "is_default_msg", lambda msg: msg == "default"
    )
    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.7.5")
    opt["email/notifySubj"] = {"en": "For $n_name"}
    opt["email/notifyMsg"] = {"en": "default", "de": "<p>$n_name {{</p>"}
    opt.save()

    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.0")
    upgraded = {"de": "<p>{{ n_name }} {{ '{{' }}</p>"}
    assert opt["email/notifySubj"] == {"en": "For {{ n_name }}"}
    assert opt["email/notifyMsg"] == upgraded
    opt.save()

    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.1")
    assert opt["email/notifyMsg"] == upgraded


def test_print_paths_of_2_7_get_the_new_names(tmp_path: Path) -> None:
    fname = tmp_path / "options.cfg"
    old = str(conf.TEMPLDIR / "wm-a4.xsl")
    new = str(conf.TEMPLDIR_PRINT / "wm-a4.html.jinja")
    # Own templates stay as they are, even with the name of a standard one
    own = str(tmp_path / "wm-a4.xsl")
    unknown = str(conf.TEMPLDIR / "gone.xsl")
    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.7.5")
    opt["print/selHistory"] = {old: {1: [[2]]}, own: {}}
    opt["print/outputPaths"] = {old: "a.pdf", unknown: "b.pdf"}
    opt.save()

    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.0")
    assert opt["print/selHistory"] == {new: {1: [[2]]}, own: {}}
    assert opt["print/outputPaths"] == {new: "a.pdf", unknown: "b.pdf"}
