"""Files to share meeting models, and the models supplied with the app.

A file is JSON, as those of other people can't be trusted. Its texts are plain;
a table in its header may translate them, all occurrences at once:
``"translations": {"Topic": {"de": "Thema"}}``. A text without a translation in
the GUI language stays as it is. Names of students and comments are never part
of a file.
"""

import functools
import json
import re
from pathlib import Path

from tmorganizer import conf
from tmorganizer.core import units

FORMAT = "tmorganizer-model"
VERSION = 1

type Data = dict[str, object]
type Texts = dict[str, str]  # {text of the file: translation}

# ============================================================================ #
# Reading


def _get_translations(data: Data) -> dict[str, Texts]:
    """Return the translations of the file by text and language.

    Raise :exc:`ValueError` if they are invalid.
    """
    table = data.get("translations", {})
    if not isinstance(table, dict):
        raise ValueError(f"Invalid translations: {table!r}")
    for texts in table.values():
        if not isinstance(texts, dict) or not all(
            isinstance(text, str) for text in texts.values()
        ):
            raise ValueError(f"Invalid translations: {texts!r}")
    return table


def _get_gui_texts(data: Data) -> Texts:
    """Return the translations of the file into the GUI language.

    Raise :exc:`ValueError` if they are invalid.
    """
    return {
        text: texts[conf.GUI_LANGUAGE]
        for text, texts in _get_translations(data).items()
        if texts.get(conf.GUI_LANGUAGE)
    }


def _get_text(value: object, texts: Texts) -> str:
    """Return a text of the file, translated if ``texts`` has it.

    Raise :exc:`ValueError` if it is invalid.
    """
    if isinstance(value, str):
        return texts.get(value, value)
    raise ValueError(f"Invalid text: {value!r}")


def _get_number(value: object) -> int:
    """Return a number of the file.

    Raise :exc:`ValueError` if it is invalid.
    """
    if type(value) is int and value >= 0:
        return value
    raise ValueError(f"Invalid number: {value!r}")


def _get_joker(value: object) -> int | str:
    """Return a number of the file, or the text that stands for it."""
    return value if isinstance(value, str) else _get_number(value)


def _get_type(
    value: object, builtin: dict[int, str], texts: Texts
) -> int | str:
    """Return a type of the file: a ``builtin`` one or a translated name.

    An empty name means no type, like 0.
    Raise :exc:`ValueError` if it is invalid.
    """
    if type(value) is int:
        if value and value not in builtin:
            raise ValueError(f"Unknown type: {value!r}")
        return value
    return _get_text(value, texts).strip() or 0


def _get_list(value: object) -> list[object]:
    """Return a list of the file.

    Raise :exc:`ValueError` if it is invalid.
    """
    if isinstance(value, list):
        return value
    raise ValueError(f"Invalid list: {value!r}")


def _fill_node(node: units.Node, data: Data, texts: Texts) -> None:
    """Set the attributes and children of ``node``, translated by ``texts``.

    Raise :exc:`ValueError` if ``data`` is invalid.
    """
    node.title = _get_text(data.get("title", ""), texts)
    node.scheme = _get_text(data.get("scheme", ""), texts)
    node.typ = _get_type(
        data.get("assignment_type", 0), conf.ASSIGNMENT_TYPES, texts
    )
    length = data.get("length", 0)
    node.reset_length(_get_joker(length))
    node.gap = _get_number(data.get("gap", 0))
    if isinstance(node, units.JNode) and "study" in data:
        source, study, point = _get_list(data["study"])
        node.study_src = _get_text(source, {})
        node.study = _get_joker(study)
        node.study_point = _get_joker(point)

    for part in _get_list(data.get("parts", [])):
        if not isinstance(part, dict):
            raise ValueError(f"Invalid part: {part!r}")
        is_section = part.get("kind") == "section"
        # Children of a part are its duplicates for other rooms
        if isinstance(node, units.JNode) and (
            is_section
            or isinstance(node.parent, units.JNode)
            or len(node.children) == 2
        ):
            raise ValueError(f"Too many levels or rooms: {node.title!r}")
        child = units.FNode() if is_section else units.JNode()
        node.add_child(child)
        _fill_node(child, part, texts)


def _load(path: Path) -> Data:
    """Return the contents of a model file.

    Raise :exc:`ValueError` if it is invalid.
    """
    text = path.read_text(encoding="utf-8")
    # Some editors on Windows add a byte order mark
    data = json.loads(text.removeprefix("\ufeff"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("This is no file with a meeting model.")
    if _get_number(data.get("version")) > VERSION:
        raise ValueError("The file needs a newer version of the app.")
    return data


def read_model(path: Path) -> tuple[str, units.MNode]:
    """Return name and model of a file, in the GUI language.

    Raise :exc:`ValueError` if the file is invalid, :exc:`OSError` if it can't
    be read.
    """
    try:
        data = _load(path)
        texts = _get_gui_texts(data)
        name = _get_text(data.get("name"), texts).strip()
        if not name:
            raise ValueError("The meeting model has no name.")
        model = units.MNode()
        model.mtyp = name
        if "type" in data:
            model.mtyp = _get_type(data["type"], conf.MEETING_TYPES, texts)
        _fill_node(model, data, texts)
    except RecursionError as err:
        raise ValueError("The file has too many levels.") from err
    return name, model


# ============================================================================ #
# Writing


def _get_node_data(node: units.Node) -> Data:
    """Return the attributes and children of ``node``, without empty ones."""
    minutes, length = node.length
    data: Data = {
        "title": node.title,
        "scheme": node.scheme,
        "assignment_type": node.typ,
        "length": length or minutes,
        "gap": node.gap,
        "parts": [_get_node_data(child) for child in node.children],
    }
    if isinstance(node, units.JNode) and node.study:
        data["study"] = [node.study_src, node.study, node.study_point]
    data = {key: value for key, value in data.items() if value}
    if isinstance(node, units.FNode):
        data = {"kind": "section", **data}
    return data


def get_file_names(names: list[str]) -> list[str]:
    """Return a valid file name for each of the model ``names``.

    They differ also on file systems that ignore the case.
    """
    files: list[str] = []
    used: set[str] = set()
    for name in names:
        stem = re.sub(r'[\\/:*?"<>|]', "_", name)
        file = f"{stem}.json"
        count = 2
        while file.casefold() in used:
            file = f"{stem} ({count}).json"
            count += 1
        used.add(file.casefold())
        files.append(file)
    return files


def write_model(path: Path, name: str, model: units.MNode) -> None:
    """Write ``model`` to a file, without names of students and comments."""
    data = {
        "format": FORMAT,
        "version": VERSION,
        "name": name,
        "type": model.mtyp,
        **_get_node_data(model),
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")


# ============================================================================ #
# Default models


def get_default_files() -> dict[Path, str]:
    """Return the files of the supplied models with the name of the model."""
    files = {}
    for path in sorted(conf.MODELDIR.glob("*.json")):
        data = _load(path)
        files[path] = _get_text(data.get("name"), _get_gui_texts(data))
    return files


def get_default_models() -> dict[str, units.MNode]:
    """Return new copies of the supplied models by name."""
    return dict(read_model(path) for path in get_default_files())


@functools.cache
def get_type_names(mtyp: int | str) -> frozenset[int | str]:
    """Return ``mtyp`` with its translations, if it is that of a default model.

    A project keeps the name in the language in which the model was added.
    """
    for path in conf.MODELDIR.glob("*.json"):
        data = _load(path)
        name = _get_text(data.get("name"), {})
        names = {name, *_get_translations(data).get(name, {}).values()}
        if mtyp in names:
            return frozenset(names)
    return frozenset({mtyp})
