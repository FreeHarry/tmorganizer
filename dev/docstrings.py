#!/usr/bin/env -S uv run
"""Check that docstrings match the code and the markup rules of STYLE.md.

Run ``uv run dev/docstrings.py [PATH ...]``. Own code is parsed, never
imported; other packages are imported to look up the names in roles.
"""

import argparse
import ast
import builtins
import functools
import pkgutil
import re
import sys
import types
import typing as t
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATHS = ("src", "dev", "tests")
GENERATED = {ROOT / "src" / "tmorganizer" / "ui" / "imglib.py"}

type Function = ast.FunctionDef | ast.AsyncFunctionDef
type Documented = ast.Module | ast.ClassDef | Function

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
CONSTANTS = {"True", "False", "None"}
MARKUP = re.compile(
    r"``(?P<code>.+?)``"
    r"|:(?P<role>[a-z]+):`(?P<target>[^`]+)`"
    r"|`(?P<tick>[^`]+)`(?!_)"
    r"|(?<![\w.'\"])(?P<plain>True|False|None)(?![\w'\"])",
    re.DOTALL,
)
NAME = re.compile(r"\*{0,2}([^\W\d]\w*)((?:\.\w+)*)(?:\(\))?")
FIELD = re.compile(
    r"^\s*:(param|type|returns?|rtype|yields?|ytype|raises?)\b"
    r"([^:`\n]*):(?!`)",
    re.MULTILINE,
)
RETURN = re.compile(r"(?:^|[.;]\s+|\n\s*:)returns?\b", re.IGNORECASE)
YIELD = re.compile(r"(?:^|[.;]\s+|\n\s*:)yields?\b", re.IGNORECASE)


# ============================================================================ #
# Looking up names


class Module:
    """An own module with the names it defines."""

    def __init__(self, path: Path, name: str) -> None:
        self.name = name
        self.package = (
            name if path.stem == "__init__" else name.rpartition(".")[0]
        )
        self.source = path.read_text(encoding="utf-8")
        self.tree = ast.parse(self.source)

    # ========== #

    @functools.cached_property
    def names(self) -> dict[str, ast.AST]:
        """The definitions and imports, lazy imports in functions included."""
        found: dict[str, ast.AST] = {}
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import | ast.ImportFrom):
                for alias in node.names:
                    name = alias.asname or alias.name.split(".")[0]
                    found[name] = node
        return found | definitions(self.tree)


class Found(t.NamedTuple):
    """A definition in own code: its module and its syntax node."""

    module: Module
    node: ast.AST


def definitions(scope: ast.Module | ast.ClassDef) -> dict[str, ast.AST]:
    """Return what ``scope`` defines, attributes set on 'self' included."""
    found: dict[str, ast.AST] = {}
    todo: list[ast.AST] = list(scope.body)
    while todo:
        node = todo.pop()
        if isinstance(node, (ast.ClassDef, *FUNCTION)):
            found[node.name] = node
            if isinstance(scope, ast.ClassDef):
                found |= {
                    item.attr: item
                    for item in ast.walk(node)
                    if isinstance(item, ast.Attribute)
                    and isinstance(item.ctx, ast.Store)
                    and isinstance(item.value, ast.Name)
                    and item.value.id == "self"
                    and item.attr not in found
                }
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            found.setdefault(node.id, node)
        todo.extend(ast.iter_child_nodes(node))
    return found


@functools.cache
def own_module(name: str) -> Module | None:
    """Return the own module ``name``, or `None` for foreign ones."""
    parts = name.split(".")
    for base in (ROOT / "src", ROOT, ROOT / "dev"):
        path = base.joinpath(*parts)
        for file in (path / "__init__.py", path.with_suffix(".py")):
            if name and file.is_file():
                return Module(file, name)
    return None


def find(name: str) -> object:
    """Return the module or object with the absolute ``name``, or `None`."""
    if module := own_module(name):
        return module
    parent, _, last = name.rpartition(".")
    if parent and (owner := find(parent)):
        return member(owner, last)
    if own_module(name.split(".")[0]):
        return None
    return find_foreign(name)


def member(owner: object, name: str) -> object:
    """Return the attribute ``name`` of ``owner``, or `None`."""
    if isinstance(owner, Module):
        if name in owner.names:
            return follow(Found(owner, owner.names[name]), name)
        return own_module(f"{owner.name}.{name}")
    if not isinstance(owner, Found):
        if isinstance(owner, types.ModuleType):
            return find_foreign(f"{owner.__name__}.{name}")
        return getattr(owner, name, None)
    if not isinstance(owner.node, ast.ClassDef):
        return None
    if node := definitions(owner.node).get(name):
        return Found(owner.module, node)
    for base in bases(owner):
        if found := member(base, name):
            return found
    return None


def find_foreign(name: str) -> object:
    """Import ``name`` from another package, or return `None`."""
    try:
        return pkgutil.resolve_name(name)
    except (ImportError, AttributeError, ValueError):
        return None


def follow(found: Found, name: str) -> object:
    """Return what ``name`` stands for, if ``found`` is its import."""
    module, node = found
    if isinstance(node, ast.Import):
        for alias in node.names:
            if alias.asname == name:
                return find(alias.name)
        return find(name)
    if not isinstance(node, ast.ImportFrom):
        return found
    source = node.module or ""
    if node.level:
        parts = module.package.split(".")
        parts = parts[: len(parts) - node.level + 1]
        source = ".".join([*parts, *filter(None, [source])])
    for alias in node.names:
        if (alias.asname or alias.name) == name:
            return find(f"{source}.{alias.name}")
    return None


def bases(cls: Found) -> list[object]:
    """Return the base classes of ``cls`` that can be looked up."""
    if not isinstance(cls.node, ast.ClassDef):
        return []
    found = (
        look_up(ast.unparse(base), cls.module, []) for base in cls.node.bases
    )
    return [base for base in found if base is not None]


def look_up(target: str, module: Module, classes: list[ast.ClassDef]) -> object:
    """Return what ``target`` means in a docstring, or `None`.

    The innermost of the ``classes`` comes first, then the ``module``, the
    builtins and absolute names.
    """
    first, *rest = target.split(".")
    scopes = [*(Found(module, cls) for cls in reversed(classes)), module]
    starts = (member(scope, first) for scope in scopes)
    found = next((start for start in starts if start is not None), None)
    if found is None:
        found = getattr(builtins, first, None)
    if found is None:
        return find(target)
    for name in rest:
        found = member(found, name)
    return found


# ============================================================================ #
# Kinds


def is_class(found: object) -> bool:
    """Check whether ``found`` is a class."""
    if isinstance(found, Found):
        return isinstance(found.node, ast.ClassDef)
    return isinstance(found, type)


def is_exception(found: object) -> bool:
    """Check whether ``found`` is an exception class."""
    if isinstance(found, Found):
        return is_class(found) and any(map(is_exception, bases(found)))
    return isinstance(found, type) and issubclass(found, BaseException)


def is_function(found: object) -> bool:
    """Check whether ``found`` is a function or method."""
    if isinstance(found, Found):
        return isinstance(found.node, FUNCTION)
    return callable(found) and not isinstance(found, type)


def is_module(found: object) -> bool:
    """Check whether ``found`` is a module."""
    return isinstance(found, Module | types.ModuleType)


def is_value(found: object) -> bool:
    """Check whether ``found`` is no class and no module."""
    return not is_class(found) and not is_module(found)


ROLES: dict[str, t.Callable[[object], bool]] = {
    "attr": is_value,
    "class": is_class,
    "data": is_value,
    "exc": is_exception,
    "func": is_function,
    "meth": is_function,
    "mod": is_module,
}


# ============================================================================ #
# Checks


def parameters(node: Documented) -> list[str]:
    """Return the ordered parameter names; for a class, those to create it."""
    if isinstance(node, ast.ClassDef):
        for item in node.body:
            if isinstance(item, FUNCTION) and item.name == "__init__":
                return parameters(item)
        return [  # dataclass or named tuple
            item.target.id
            for item in node.body
            if isinstance(item, ast.AnnAssign)
            and isinstance(item.target, ast.Name)
        ]
    if isinstance(node, ast.Module):
        return []
    args = node.args
    every = [*args.posonlyargs, *args.args, args.vararg, *args.kwonlyargs]
    return [arg.arg for arg in (*every, args.kwarg) if arg]


def check_markup(
    text: str, node: Documented, module: Module, classes: list[ast.ClassDef]
) -> t.Iterator[str]:
    """Yield the names in ``text`` that are outdated or wrongly marked."""
    names = parameters(node)
    for match in MARKUP.finditer(text):
        if code := match["code"]:
            name = NAME.fullmatch(code)
            if name and name[1] not in names:
                yield f"``{code}`` is no parameter; use a role for other names"
        elif role := match["role"]:
            target = match["target"].removeprefix("~")
            if role not in ROLES:
                yield f"unknown role :{role}:"
                continue
            found = look_up(target, module, classes)
            if found is None:
                yield f":{role}:`{target}` does not exist"
            elif not ROLES[role](found):
                yield f":{role}:`{target}` has another kind"
        elif tick := match["tick"]:
            if not hasattr(builtins, tick):
                yield f"`{tick}` is no builtin"
            elif is_exception(getattr(builtins, tick)):
                yield f"`{tick}` needs the role :exc:"
        else:
            yield f"{match['plain']} without backticks"


def check_fields(
    text: str, node: Documented, module: Module, classes: list[ast.ClassDef]
) -> t.Iterator[str]:
    """Yield the fields that are forbidden, incomplete or outdated.

    Fields are optional, but then they must cover all parameters in order.
    """
    fields = [(name, arg.strip()) for name, arg in FIELD.findall(text)]
    documented = [arg.lstrip("*") for name, arg in fields if name == "param"]
    for name, arg in fields:
        if name in {"type", "rtype", "ytype"}:
            yield f"field ':{name}:'; types belong in the annotations"
        elif not documented:
            yield f"field ':{name}:' without ':param:'; use prose"
        elif name in {"raise", "raises"} and not is_exception(
            look_up(arg, module, classes)
        ):
            yield f"':{name} {arg}:' is no exception"
    names = parameters(node)
    if names and names[0] in {"self", "cls"}:
        del names[0]
    if not documented or documented == names:
        return
    missing = [name for name in names if name not in documented]
    unknown = [name for name in documented if name not in names]
    if missing:
        yield f"missing ':param:' for {', '.join(missing)}"
    if unknown:
        yield f"':param:' for unknown {', '.join(unknown)}"
    if not missing and not unknown:
        yield "':param:' fields are repeated or not in signature order"


def body_nodes(
    node: ast.AST, caught: frozenset[str] = frozenset()
) -> t.Iterator[tuple[ast.AST, frozenset[str]]]:
    """Yield the own nodes of a function and the exceptions caught there."""
    for name, value in ast.iter_fields(node):
        here = caught
        if name == "body" and isinstance(node, ast.Try | ast.TryStar):
            for handler in node.handlers:
                here |= exception_names(handler.type)
        for child in value if isinstance(value, list) else [value]:
            if isinstance(child, ast.AST):
                yield child, here
                if not isinstance(child, (*FUNCTION, ast.ClassDef, ast.Lambda)):
                    yield from body_nodes(child, here)


def exception_names(node: ast.expr | None) -> set[str]:
    """Return the last names in the 'except' expression ``node``."""
    if node is None:
        return {"BaseException"}
    items = node.elts if isinstance(node, ast.Tuple) else [node]
    return {ast.unparse(item).split(".")[-1] for item in items}


def raised_exceptions(
    node: Function, module: Module, classes: list[ast.ClassDef]
) -> set[str]:
    """Return the exceptions that ``node`` raises itself and lets through."""
    raised = set()
    for item, caught in body_nodes(node):
        if not isinstance(item, ast.Raise) or item.exc is None:
            continue
        exc = item.exc.func if isinstance(item.exc, ast.Call) else item.exc
        target = ast.unparse(exc)
        found = look_up(target, module, classes)
        name = target.split(".")[-1]
        if is_exception(found) and not caught & ancestors(found, name):
            raised.add(name)
    return raised - {"NotImplementedError"}


def ancestors(found: object, name: str) -> set[str]:
    """Return ``name`` and the names of all base classes of ``found``."""
    if isinstance(found, type):
        return {cls.__name__ for cls in found.__mro__}
    names = {name}
    if isinstance(found, Found) and isinstance(found.node, ast.ClassDef):
        for expr, base in zip(found.node.bases, bases(found), strict=False):
            names |= ancestors(base, ast.unparse(expr).split(".")[-1])
    return names


def check_function(
    text: str,
    node: Function,
    module: Module,
    classes: list[ast.ClassDef],
) -> t.Iterator[str]:
    """Yield the exceptions and results in ``text`` that don't fit."""
    if module.name.split(".")[0] != "tests":
        named = {
            match["target"].split(".")[-1].lstrip("~")
            for match in MARKUP.finditer(text)
            if match["role"] == "exc"
        } | {
            arg.strip().split(".")[-1]
            for name, arg in FIELD.findall(text)
            if name in {"raise", "raises"}
        }
        for name in sorted(raised_exceptions(node, module, classes) - named):
            yield f"raises {name}, but :exc:`{name}` is missing"
    yields = any(
        isinstance(item, ast.Yield | ast.YieldFrom)
        for item, _ in body_nodes(node)
    )
    nothing = node.returns is not None and ast.unparse(node.returns) == "None"
    if RETURN.search(text) and nothing:
        yield "documents a return value, but returns nothing"
    if YIELD.search(text) and not yields:
        yield "documents yielded values, but yields nothing"


def follows_comment(source: str, expr: ast.stmt) -> bool:
    """Check whether the last line before ``expr`` is a comment."""
    *before, line = source.split("\n")[: expr.lineno]
    if not line.lstrip().startswith(tuple("rRuU\"'")):
        return False  # on the same line as the signature
    previous = next(filter(str.strip, reversed(before)), "")
    return previous.lstrip().startswith("#")


def check_module(module: Module) -> t.Iterator[tuple[int, str]]:
    """Yield the line and text of each problem in ``module``."""
    todo: list[tuple[ast.AST, list[ast.ClassDef]]] = [(module.tree, [])]
    while todo:
        node, classes = todo.pop()
        if isinstance(node, ast.ClassDef):
            classes = [*classes, node]
        todo.extend((child, classes) for child in ast.iter_child_nodes(node))
        if not isinstance(node, (ast.Module, ast.ClassDef, *FUNCTION)):
            continue
        text = ast.get_docstring(node)
        if not text:
            continue
        expr = node.body[0]
        problems = [
            *check_markup(text, node, module, classes),
            *check_fields(text, node, module, classes),
        ]
        if isinstance(node, FUNCTION):
            problems += check_function(text, node, module, classes)
        if not isinstance(node, ast.Module) and follows_comment(
            module.source, expr
        ):
            problems.append("comment before the docstring")
        for problem in problems:
            yield expr.lineno, problem


# ============================================================================ #
# Files


def module_name(path: Path) -> str:
    """Return the dotted name of the module at ``path``."""
    path = path.resolve().with_suffix("")
    for base in (ROOT / "src", ROOT):
        if path.is_relative_to(base):
            parts = path.relative_to(base).parts
            return ".".join(parts).removesuffix(".__init__")
    return path.name


def find_files(paths: list[Path]) -> list[Path]:
    """Return the Python files in ``paths`` without the generated ones."""
    files: set[Path] = set()
    for path in paths:
        files.update(path.rglob("*.py") if path.is_dir() else [path])
    return sorted(file for file in files if file.resolve() not in GENERATED)


def check_file(path: Path) -> list[str]:
    """Return the problems in the file ``path``, sorted by line."""
    try:
        module = Module(path, module_name(path))
    except SyntaxError as err:
        return [f"{path}:{err.lineno}: {err.msg}"]
    return [
        f"{path}:{line}: {text}" for line, text in sorted(check_module(module))
    ]


def main() -> int:
    """Run the command line interface."""
    parser = argparse.ArgumentParser(description="Check the docstrings.")
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args()
    for path in args.paths:
        if not path.exists():
            parser.error(f"no such file or directory: {path}")
    paths = args.paths or [ROOT / name for name in DEFAULT_PATHS]
    sys.path[:0] = [str(ROOT)]
    problems = [text for path in find_files(paths) for text in check_file(path)]
    print(*problems, sep="\n", end="\n" if problems else "")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
