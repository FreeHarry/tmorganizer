#!/usr/bin/env -S uv run
"""Check or fix the docstring rules of STYLE.md that ruff does not cover.

Run ``uv run dev/docstrings.py`` (``--fix`` rewrites, paths are optional).
Too long lines are left to ruff (E501).
"""

import argparse
import ast
import re
import sys
import textwrap
import typing as t
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATHS = ("src", "dev", "tests")
GENERATED = {ROOT / "src" / "tmorganizer" / "ui" / "imglib.py"}
WIDTH = 80

type Documented = ast.Module | ast.ClassDef | FunctionNode
type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

LITERAL = re.compile(r"([rRuU]?)(\"\"\"|''')(.*)\2", re.DOTALL)
FIELD = re.compile(
    r":(param|type|returns?|rtype|yields?|raises?)\b([^:`\n]*):(?!`)[ \t]*(.*)"
)
FIELD_NAMES = {"returns": "return", "yields": "yield", "raise": "raises"}
FIELD_ORDER = ("param", "type", "return", "rtype", "yield", "raises")
TYPE_FIELDS = {"type", "rtype"}
SECTION = re.compile(
    r"^\s*(Args|Arguments|Parameters|Returns|Yields|Raises)"
    r"(:[ \t]*$|[ \t]*\n\s*---)",
    re.MULTILINE,
)
MARKUP = re.compile(
    r"(?P<keep>``.+?``|:[\w:]+:`[^`]+`|`[^`]+`__?)"
    r"|`(?P<tick>[^`\n]+)`"
    r"|(?<![\w*\\])\*(?P<star>[^\W\d][\w.]*)\*(?![\w*])",
    re.DOTALL,
)
CODE = re.compile(r"``.+?``")
PLAIN_WORD = re.compile(r"[^\W\d_]+(?:[-'][^\W\d_]+)*[,:;]?")
LIST_ITEM = re.compile(r"\s*([-*+]|\d+\.)\s")


# ============================================================================ #
# Formatting


class Field(t.NamedTuple):
    """A Sphinx field; ``lines`` holds the description as written."""

    name: str
    arg: str
    lines: list[str]


def convert_markup(text: str) -> str:
    """Mark names as ````name````, except in literal blocks."""

    def replace(match: re.Match[str]) -> str:
        name = match["tick"] or match["star"]
        return f"``{name}``" if name else match[0]

    chunks: list[tuple[bool, list[str]]] = [(False, [])]
    block_indent: int | None = None
    for line in text.split("\n"):
        indent = len(line) - len(line.lstrip())
        if block_indent is not None and line.strip() and indent <= block_indent:
            block_indent = None
        literal = block_indent is not None or line.lstrip().startswith(">>>")
        if chunks[-1][0] != literal:
            chunks.append((literal, []))
        chunks[-1][1].append(line)
        if not literal and line.rstrip().endswith("::"):
            block_indent = indent
    return "\n".join(
        "\n".join(lines) if literal else MARKUP.sub(replace, "\n".join(lines))
        for literal, lines in chunks
    )


def split_fields(
    lines: list[str], indent: str
) -> tuple[list[str], list[Field], list[str]]:
    """Split into the prose, the fields and any text after the fields."""
    first = next(
        (i for i, line in enumerate(lines) if parse_field(line, indent)),
        len(lines),
    )
    fields: list[Field] = []
    for i, line in enumerate(lines[first:], first):
        if field := parse_field(line, indent):
            fields.append(field)
        elif (
            line.strip()
            and not lines[i - 1].strip()
            and not line.startswith(indent + " ")
        ):
            return lines[:first], fields, lines[i:]
        else:
            fields[-1].lines.append(line)
    return lines[:first], fields, []


def parse_field(line: str, indent: str) -> Field | None:
    """Return the field that starts in ``line``, if any."""
    match = FIELD.fullmatch(line.removeprefix(indent).rstrip())
    if match is None or not line.startswith(indent):
        return None
    name, arg, text = match.groups()
    return Field(FIELD_NAMES.get(name, name), " ".join(arg.split()), [text])


def format_field(field: Field, indent: str) -> list[str]:
    """Return the lines of a field with a tidy, wrapped description."""
    head = f"{indent}:{field.name}{' ' if field.arg else ''}{field.arg}:"
    lines = list(field.lines)
    while len(lines) > 1 and not lines[-1].strip():
        lines.pop()
    if not all(map(str.strip, lines[1:])) or any(
        map(LIST_ITEM.match, lines[1:])
    ):  # several paragraphs or a list: the line breaks have a meaning
        text = capitalize(lines[0].strip())
        return [f"{head} {text}".rstrip(), *map(str.rstrip, lines[1:])]
    text = capitalize(" ".join(map(str.strip, lines)).strip())
    if not text:
        return [head]
    if not text.endswith((".", "!", "?", '."', ".)")):
        text = text.rstrip(",:;") + "."
    # Spaces inside code must neither collapse nor wrap
    text = CODE.sub(lambda match: match[0].replace(" ", "\0"), text)
    wrapped = textwrap.wrap(
        " ".join(text.split()),
        WIDTH,
        initial_indent=f"{head} ",
        subsequent_indent=f"{indent}    ",
        break_long_words=False,
        break_on_hyphens=False,
    )
    return [line.replace("\0", " ") for line in wrapped]


def capitalize(text: str) -> str:
    """Start with a capital letter, unless the first word is code."""
    word = text.split(maxsplit=1)[0] if text else ""
    if PLAIN_WORD.fullmatch(word) and word.islower():
        return text[0].upper() + text[1:]
    return text


def format_docstring(text: str, indent: str) -> str:
    """Return the source text between the quotes in the standard format."""
    text = convert_markup(text)
    prose, fields, rest = split_fields(text.split("\n"), indent)
    if not fields:
        return text
    while prose and not prose[-1].strip():
        prose.pop()
    fields.sort(key=lambda field: FIELD_ORDER.index(field.name))
    lines = [*prose, ""]
    for field in fields:
        lines += format_field(field, indent)
    if rest:
        return "\n".join([*lines, "", *rest])
    return "\n".join([*lines, indent])


# ============================================================================ #
# Checks that need a human


def signature(node: Documented) -> list[str] | None:
    """Return the parameter names, or ``None`` if any name is allowed."""
    if isinstance(node, ast.ClassDef):
        inits = [
            item
            for item in node.body
            if isinstance(item, ast.FunctionDef) and item.name == "__init__"
        ]
        return signature(inits[0]) if inits else None
    if isinstance(node, ast.Module) or node.args.kwarg:
        return None
    args = node.args
    names = [arg.arg for arg in (*args.posonlyargs, *args.args)]
    if args.vararg:
        names.append(args.vararg.arg)
    return names + [arg.arg for arg in args.kwonlyargs]


def find_problems(node: Documented, text: str, indent: str) -> list[str]:
    """Return the rule violations that cannot be fixed automatically."""
    problems = []
    if match := SECTION.search(text):
        problems.append(f"section {match[1]!r} instead of Sphinx fields")
    _, fields, rest = split_fields(text.split("\n"), indent)
    if rest:
        problems.append("text after the fields")
    problems += [
        f"field ':{field.name}:'; types belong in the annotations"
        for field in fields
        if field.name in TYPE_FIELDS
    ]
    documented = [
        field.arg.split()[-1].lstrip("\\*") if field.arg else ""
        for field in fields
        if field.name == "param"
    ]
    names = signature(node)
    if names is None:
        return problems
    unknown = [name for name in documented if name not in names]
    problems += [f"unknown parameter {name!r}" for name in unknown]
    if not unknown and documented != sorted(documented, key=names.index):
        problems.append("parameters not in signature order")
    return problems


# ============================================================================ #
# Files


def follows_comment(source: str, expr: ast.stmt) -> bool:
    """Tell whether the last line before ``expr`` is a comment."""
    *before, line = source.split("\n")[: expr.lineno]
    if not line.lstrip().startswith(tuple("rRuU\"'")):
        return False  # on the same line as the signature
    previous = next(filter(str.strip, reversed(before)), "")
    return previous.lstrip().startswith("#")


def process_source(source: str) -> tuple[str, list[tuple[int, str]]]:
    """Return the formatted source and the (line, problem) pairs in it.

    Formatting differences are no problems; compare the source for them.
    """
    data = source.encode()
    starts = [0]
    for line in data.split(b"\n"):
        starts.append(starts[-1] + len(line) + 1)
    edits: list[tuple[int, int, bytes]] = []
    problems: list[tuple[int, str]] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(
            node,
            ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
        ):
            continue
        if ast.get_docstring(node, clean=False) is None:
            continue
        expr = node.body[0]
        start = starts[expr.lineno - 1] + expr.col_offset
        end = starts[(expr.end_lineno or 0) - 1] + (expr.end_col_offset or 0)
        if not isinstance(node, ast.Module) and follows_comment(source, expr):
            problems.append((expr.lineno, "comment before the docstring"))
        match = LITERAL.fullmatch(data[start:end].decode())
        if match is None or match[2] in match[3]:
            continue
        indent = " " * expr.col_offset
        text = format_docstring(match[3], indent)
        edits.append(
            (start, end, f"{match[1]}{match[2]}{text}{match[2]}".encode())
        )
        problems += [
            (expr.lineno, problem)
            for problem in find_problems(node, text, indent)
        ]
    for start, end, new in sorted(edits, reverse=True):
        data = data[:start] + new + data[end:]
    return data.decode(), sorted(problems)


def process_file(path: Path, fix: bool) -> list[str]:
    """Check or fix a file and return the remaining findings."""
    raw = path.read_text(encoding="utf-8", newline="")
    source = raw.replace("\r\n", "\n")
    try:
        new, problems = process_source(source)
    except SyntaxError as err:
        return [f"{path}:{err.lineno}: {err.msg}"]
    if new != source:
        if fix:
            newline = "\r\n" if "\r\n" in raw else "\n"
            path.write_text(new, encoding="utf-8", newline=newline)
        else:
            pairs = zip(source.split("\n"), new.split("\n"), strict=False)
            lineno = next(
                (i for i, (old, line) in enumerate(pairs, 1) if old != line), 1
            )
            problems.insert(0, (lineno, "docstring format, first difference"))
    return [f"{path}:{lineno}: {problem}" for lineno, problem in problems]


def find_files(paths: list[Path]) -> list[Path]:
    """Return the Python files in ``paths`` without the generated ones."""
    files: set[Path] = set()
    for path in paths:
        files.update(path.rglob("*.py") if path.is_dir() else [path])
    return sorted(file for file in files if file.resolve() not in GENERATED)


def main() -> int:
    """Run the command line interface."""
    parser = argparse.ArgumentParser(description="Check docstring formatting.")
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--fix", action="store_true", help="rewrite the files")
    args = parser.parse_args()
    for path in args.paths:
        if not path.exists():
            parser.error(f"no such file or directory: {path}")
    paths = args.paths or [ROOT / name for name in DEFAULT_PATHS]
    findings = [
        finding
        for path in find_files(paths)
        for finding in process_file(path, args.fix)
    ]
    for finding in findings:
        print(finding)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
