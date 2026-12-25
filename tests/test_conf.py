"""Tests for the upgrade of the options."""

from pathlib import Path

from tmorganizer import conf


def test_mail_texts_of_2_7_are_reset_once(tmp_path: Path) -> None:
    fname = tmp_path / "options.cfg"
    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.7.5")
    opt["email/notifySubj"] = {"en": "For $n_name"}
    opt["email/notifyMsg"] = {"de": "<p>$n_name</p>"}
    opt.save()

    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.0")
    assert opt["email/notifySubj"] == opt["email/notifyMsg"] == {}
    opt["email/notifyMsg"] = {"de": "<p>{{ n_name }}</p>"}
    opt.save()

    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.1")
    assert opt["email/notifyMsg"] == {"de": "<p>{{ n_name }}</p>"}


def test_last_file_may_be_missing_in_old_options(tmp_path: Path) -> None:
    fname = tmp_path / "options.cfg"
    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.0")
    opt["version"] = "1.9"
    opt["lastFile"] = None
    opt.save()
    opt = conf.load_options(fname, conf.OPT_DEFAULT, "2.8.0")
    assert opt["lastFile"] is None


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
