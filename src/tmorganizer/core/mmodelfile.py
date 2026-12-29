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

from tmorganizer import conf, i18n
from tmorganizer.core import units

FORMAT = "tmorganizer-meeting-model"
VERSION = 1
TOO_DEEP = i18n.TrText("The file has too many levels.")

type Data = dict[str, object]
type Texts = dict[str, str]  # {text of the file or language: translation}

# ============================================================================ #
# Values of a file


def _get_plain_text(value: object) -> str:
    """Return a text of the file, not translated.

    Raise :exc:`ValueError` if it is invalid.
    """
    if isinstance(value, str):
        return value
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


def _get_list(value: object) -> list[object]:
    """Return a list of the file.

    Raise :exc:`ValueError` if it is invalid.
    """
    if isinstance(value, list):
        return value
    raise ValueError(f"Invalid list: {value!r}")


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
        stem = re.sub(r'[\x00-\x1f\\/:*?"<>|]', "_", name)
        file = f"{stem}.json"
        count = 2
        while file.casefold() in used:
            file = f"{stem} ({count}).json"
            count += 1
        used.add(file.casefold())
        files.append(file)
    return files


def write_mmodel(path: Path, name: str, mmodel: units.MNode) -> None:
    """Write ``mmodel`` to a file, without names of students and comments."""
    data = {
        "format": FORMAT,
        "version": VERSION,
        "name": name,
        "type": mmodel.mtyp,
        **_get_node_data(mmodel),
    }
    text = json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8")


# ============================================================================ #
# Reading


class MModelFile:
    """A file with a meeting model, read in the GUI language."""

    def __init__(self, path: Path) -> None:
        """Read the file.

        Raise :exc:`ValueError` if its header is invalid, :exc:`OSError` if it
        can't be read.
        """
        self.path = path
        try:
            self._data = self._load()
        except RecursionError as err:
            raise ValueError(TOO_DEEP) from err
        translations = self._get_translations()
        self._texts: Texts = {
            text: texts[conf.GUI_LANGUAGE]
            for text, texts in translations.items()
            if texts.get(conf.GUI_LANGUAGE)
        }

        name = _get_plain_text(self._data.get("name"))
        self.name = self._get_text(name).strip()
        if not self.name:
            raise ValueError(i18n.TrText("Meeting model has no name."))
        # The name with all its translations
        self.names = frozenset({name, *translations.get(name, {}).values()})

    # ========== #

    def _load(self) -> Data:
        """Return the contents of the file.

        Raise :exc:`ValueError` if it isn't a model file of a known version.
        """
        text = self.path.read_text(encoding="utf-8")
        # Some editors on Windows add a byte order mark
        data = json.loads(text.removeprefix("\ufeff"))
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise ValueError(
                i18n.TrText("This is no file with a meeting model.")
            )
        if _get_number(data.get("version")) > VERSION:
            raise ValueError(
                i18n.TrText("The file needs a newer version of the app.")
            )
        return data

    def _get_translations(self) -> dict[str, Texts]:
        """Return the translations by text and language.

        Raise :exc:`ValueError` if they are invalid.
        """
        table = self._data.get("translations", {})
        if not isinstance(table, dict):
            raise ValueError(f"Invalid translations: {table!r}")
        for texts in table.values():
            if not isinstance(texts, dict) or not all(
                isinstance(text, str) for text in texts.values()
            ):
                raise ValueError(f"Invalid translations: {texts!r}")
        return table

    def _get_text(self, value: object) -> str:
        """Return a text of the file, translated if possible.

        Raise :exc:`ValueError` if it is invalid.
        """
        text = _get_plain_text(value)
        return self._texts.get(text, text)

    def _get_type(self, value: object, builtin: dict[int, str]) -> int | str:
        """Return a type of the file: a ``builtin`` one or a translated name.

        An empty name means no type, like 0.
        Raise :exc:`ValueError` if it is invalid.
        """
        if type(value) is int:
            if value and value not in builtin:
                raise ValueError(f"Unknown type: {value!r}")
            return value
        return self._get_text(value).strip() or 0

    def _fill_node(self, node: units.Node, data: Data) -> None:
        """Set the attributes and children of ``node``.

        Raise :exc:`ValueError` if ``data`` is invalid.
        """
        node.title = self._get_text(data.get("title", ""))
        node.scheme = self._get_text(data.get("scheme", ""))
        node.typ = self._get_type(
            data.get("assignment_type", 0), conf.ASSIGNMENT_TYPES
        )
        node.reset_length(_get_joker(data.get("length", 0)))
        node.gap = _get_number(data.get("gap", 0))
        if isinstance(node, units.JNode) and "study" in data:
            source, study, point = _get_list(data["study"])
            node.study_src = _get_plain_text(source)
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
                raise ValueError(
                    i18n.TrText(
                        "Too many levels or rooms: '{title}'", title=node.title
                    )
                )
            child = units.FNode() if is_section else units.JNode()
            node.add_child(child)
            self._fill_node(child, part)

    # ========== #

    def get_mmodel(self) -> units.MNode:
        """Return a new copy of the model.

        Raise :exc:`ValueError` if the file is invalid.
        """
        mmodel = units.MNode()
        mmodel.mtyp = self.name
        if "type" in self._data:
            mmodel.mtyp = self._get_type(self._data["type"], conf.MEETING_TYPES)
        try:
            self._fill_node(mmodel, self._data)
        except RecursionError as err:
            raise ValueError(TOO_DEEP) from err
        return mmodel


# ============================================================================ #
# Default models


def get_default_files() -> list[MModelFile]:
    """Return the files of the supplied models."""
    return [MModelFile(p) for p in sorted(conf.MMODELDIR.glob("*.json"))]


def get_default_mmodels() -> dict[str, units.MNode]:
    """Return new copies of the supplied models by name."""
    return {file.name: file.get_mmodel() for file in get_default_files()}


@functools.cache
def get_type_names(mtyp: int | str) -> frozenset[int | str]:
    """Return ``mtyp`` with its translations, if it is that of a default model.

    A project keeps the name in the language in which the model was added.
    """
    for file in get_default_files():
        if mtyp in file.names:
            return frozenset(file.names)
    return frozenset({mtyp})
