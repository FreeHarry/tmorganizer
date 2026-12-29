"""The edit hook only handles Python files of its own project."""

import json
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.conftest import ALLOWED_PROGRAMS

HOOK = Path(__file__).resolve().parent.parent / "dev/hooks/post_edit.py"
UNFORMATTED = '"""Fictional module."""\n\nx=1\n'
FORMATTED = '"""Fictional module."""\n\nx = 1\n'


@pytest.fixture(autouse=True)
def allow_python() -> Iterator[None]:
    """Let the test start the hook, which only writes to the temp dir."""
    ALLOWED_PROGRAMS.add(sys.executable)
    yield
    ALLOWED_PROGRAMS.clear()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("project/demo.py", FORMATTED),
        ("project/demo.txt", UNFORMATTED),
        ("outside/demo.py", UNFORMATTED),
    ],
)
def test_formats_only_python_files_of_the_project(
    tmp_path: Path, name: str, expected: str
) -> None:
    hook = tmp_path / "project/dev/hooks/post_edit.py"
    hook.parent.mkdir(parents=True)
    shutil.copy(HOOK, hook)
    file = tmp_path / name
    file.parent.mkdir(exist_ok=True)
    file.write_text(UNFORMATTED, encoding="utf-8")
    subprocess.run(
        [sys.executable, str(hook)],
        input=json.dumps({"tool_input": {"file_path": str(file)}}),
        text=True,
        check=True,
    )
    assert file.read_text(encoding="utf-8") == expected
