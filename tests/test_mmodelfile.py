"""Tests for tmorganizer.core.mmodelfile."""

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests import factory
from tmorganizer import conf, i18n
from tmorganizer.core import mmodelfile, project, units


def write(path: Path, **data: object) -> Path:
    """Write a model file with ``data``."""
    head = {"format": mmodelfile.FORMAT, "version": 1, "name": "A"}
    path.write_text(json.dumps(head | data), encoding="utf-8")
    return path


def read(path: Path) -> units.MNode:
    """Return the model of a file."""
    return mmodelfile.MModelFile(path).get_mmodel()


def describe(node: units.Node) -> list[object]:
    """Return what a file keeps of ``node`` and its children."""
    study = (
        node.get_study_id(with_point=True)
        if isinstance(node, units.JNode)
        else None
    )
    return [
        type(node),
        (node.title, node.scheme, node.typ, node.length, node.gap, study),
        [describe(child) for child in node.children],
    ]


def get_texts(data: dict[str, Any]) -> set[str]:
    """Return the texts of a model or part that need a translation."""
    keys = ("name", "type", "title", "scheme", "assignment_type")
    texts = {data[key] for key in keys if isinstance(data.get(key), str)}
    return texts.union(*map(get_texts, data.get("parts", [])))


def find_translation_errors(data: dict[str, Any]) -> set[str]:
    """Return texts with missing, unused or unlike translations."""
    table = data.get("translations", {})
    texts = get_texts(data)
    return (texts ^ set(table)) | {
        text
        for text, translations in table.items()
        if set(translations) != set(i18n.LANGS) - {"en"}
        or not all(value.strip() for value in translations.values())
        or {v.count("???") for v in translations.values()}
        != {text.count("???")}
    }


def test_written_model_is_read_again(tmp_path: Path) -> None:
    model = units.MNode(title="Isaiah 1-2")
    model.mtyp = "Memorial"
    section = units.FNode("Section")
    part = units.JNode("Part", scheme="Scheme", length=5)
    part.typ, part.gap = "Service", 2
    part.study_src, part.study, part.study_point = "th", 3, "?"
    model.add_child(section)
    section.add_child(part)
    part.build_duplicate()
    path = tmp_path / "a.json"
    mmodelfile.write_mmodel(path, "My Memorial", model)
    file = mmodelfile.MModelFile(path)
    copy = file.get_mmodel()
    assert (file.name, copy.mtyp) == ("My Memorial", "Memorial")
    assert describe(copy) == describe(model)


def test_each_model_of_a_file_is_new(tmp_path: Path) -> None:
    file = mmodelfile.MModelFile(write(tmp_path / "a.json", parts=[{}]))
    model = file.get_mmodel()
    model.children[0].title = "Changed"
    assert file.get_mmodel().children[0].title == ""


def test_file_has_no_personal_data(
    tmp_path: Path, proj: project.Project
) -> None:
    path = tmp_path / "a.json"
    meeting = next(m for m in proj.meetings if m.mtyp == factory.LMM)
    meeting.comment = "Private"
    names = {n for node in meeting.iter_all() for n in node.name if n}
    assert names
    mmodelfile.write_mmodel(path, "A", meeting)
    text = path.read_text(encoding="utf-8")
    assert "Private" not in text
    assert not [n for n in names if n in text]


@pytest.mark.parametrize(
    "data",
    [
        {"format": "other"},
        {"version": 2},
        {"version": True},
        {"name": " "},
        {"name": {}},
        {"title": 1},
        {"title": {"en": "Topic"}},
        {"translations": ["A"]},
        {"translations": {"A": "B"}},
        {"translations": {"A": {"de": 1}}},
        {"type": 99},
        {"assignment_type": 999},
        {"gap": -1},
        {"length": [1]},
        {"parts": {}},
        {"parts": ["x"]},
        {"parts": [{"study": [1]}]},
        {"parts": [{"parts": [{"kind": "section"}]}]},
        {"parts": [{"parts": [{"parts": [{}]}]}]},
        {"parts": [{"parts": [{}, {}, {}]}]},
    ],
)
def test_invalid_file_is_refused(
    tmp_path: Path, data: dict[str, object]
) -> None:
    with pytest.raises(ValueError):  # noqa: PT011 - any message
        read(write(tmp_path / "a.json", **data))


def test_types_are_trimmed_and_empty_ones_dropped(tmp_path: Path) -> None:
    parts = [{"assignment_type": " "}, {"assignment_type": " Service "}]
    path = write(tmp_path / "a.json", type=" Duty ", parts=parts)
    model = read(path)
    assert model.mtyp == "Duty"
    assert [child.typ for child in model.children] == [0, "Service"]
    assert read(write(path, type="")).mtyp == 0


def test_byte_order_mark_is_ignored(tmp_path: Path) -> None:
    path = write(tmp_path / "a.json")
    path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
    assert mmodelfile.MModelFile(path).name == "A"


@pytest.mark.parametrize("text", ["", "[]", "\x80", "[" * 200_000])
def test_other_file_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "a.json"
    path.write_text(text, encoding="latin-1")
    with pytest.raises(ValueError):  # noqa: PT011 - any message
        mmodelfile.MModelFile(path)


def test_too_deep_sections_are_refused(tmp_path: Path) -> None:
    path = write(tmp_path / "a.json", parts=["x"])
    depth = 2000
    parts = '{"kind": "section", "parts": [' * depth + "]}" * depth
    text = path.read_text(encoding="utf-8").replace('"x"', parts)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="too many levels"):
        read(path)


@pytest.mark.parametrize("lang", [*i18n.LANGS, "xx"])
def test_default_models_are_translated(
    monkeypatch: pytest.MonkeyPatch, lang: str
) -> None:
    monkeypatch.setattr(conf, "GUI_LANGUAGE", lang)
    models = mmodelfile.get_default_mmodels()
    names = ["Duty Roster", "Memorial", "Weekend Meeting"]
    assert len(models) == len(names)
    for english, (name, model) in zip(names, models.items(), strict=True):
        assert model.mtyp == name
        assert name in mmodelfile.get_type_names(english)
        assert (name == english) is (lang in {"en", "xx"})


@pytest.mark.parametrize(
    "path", list(conf.MMODELDIR.glob("*.json")), ids=lambda path: path.stem
)
def test_default_models_have_all_translations(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    assert find_translation_errors(data) == set()


@pytest.mark.parametrize(
    "translations",
    [
        {},
        {"Song ???": {"de": "Lied ???"}},
        {"Song ???": dict.fromkeys(i18n.LANGS[1:], " ")},
        {"Song ???": dict.fromkeys(i18n.LANGS[1:], "Lied")},
    ],
)
def test_translation_error_is_found(translations: object) -> None:
    data = {"translations": translations, "parts": [{"title": "Song ???"}]}
    assert find_translation_errors(data) == {"Song ???"}


def test_unused_translation_is_found() -> None:
    table = {"Song": dict.fromkeys(i18n.LANGS[1:], "Lied")}
    assert find_translation_errors({"translations": table}) == {"Song"}


def test_translations_apply_to_all_texts(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(conf, "GUI_LANGUAGE", "de")
    table = {
        "A": {"de": "A-de"},
        "B": {"de": "B-de", "tr": "B-tr"},
        "C": {"tr": "C-tr"},
        "D": {"de": ""},
    }
    part = {"title": "B", "scheme": "C", "assignment_type": "B"}
    path = write(
        tmp_path / "a.json",
        translations=table,
        type="B",
        title="D",
        parts=[part, part],
    )
    file = mmodelfile.MModelFile(path)
    model = file.get_mmodel()
    assert (file.name, model.mtyp, model.title) == ("A-de", "B-de", "D")
    assert [(c.title, c.scheme, c.typ) for c in model.children] == [
        ("B-de", "C", "B-de")
    ] * 2


def test_default_models_have_their_parts() -> None:
    assert {
        name: [(c.typ, c.length[0], c.gap) for c in model.children]
        for name, model in mmodelfile.get_default_mmodels().items()
    } == {
        "Duty Roster": [("Service", 0, 0)] * 4,
        "Memorial": [(1, 5, 0), (3, 45, 0), (1, 5, 0)],
        "Weekend Meeting": [(1, 5, 0), (3, 30, 5), (8, 60, 0)],
    }


def test_other_types_have_one_name() -> None:
    assert mmodelfile.get_type_names("Convention") == {"Convention"}
    assert mmodelfile.get_type_names(1) == {1}


@given(st.lists(st.text(alphabet="aA:/ (2)\0\n", min_size=1, max_size=6)))
def test_file_names_are_valid_and_differ(names: list[str]) -> None:
    files = mmodelfile.get_file_names(names)
    assert len({file.casefold() for file in files}) == len(names)
    assert not any(char in file for file in files for char in ":/\0\n")
