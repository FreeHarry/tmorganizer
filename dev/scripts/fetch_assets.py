"""Download third-party files, which are not part of the repository, if missing.

- Microsoft Visual C++ Redistributable (for the Windows installer)
- WeasyPrint for Windows (creates the PDFs in the Windows version)

Usage: uv run dev/scripts/fetch_assets.py [vcredist|weasyprint|all] [--force]
"""

import argparse
import hashlib
import tempfile
import typing as t
import zipfile
from pathlib import Path, PurePosixPath

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BIN_DIR = ROOT / "src" / "tmorganizer" / "bin"
TIMEOUT = 60

VC_REDIST_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
VC_REDIST_DST = ROOT / "extra" / "VC_redist.x64.exe"

WEASYPRINT_VERSION = "70.0"
WEASYPRINT_URL = (
    "https://github.com/Kozea/WeasyPrint/releases/download/"
    f"v{WEASYPRINT_VERSION}/weasyprint-windows-onedir.zip"
)
WEASYPRINT_SHA256 = (
    "ab1151f210b4e6bb7aa7a79e91a67e8ddb760094c107bfda55241b6aaefe7d53"
)
WEASYPRINT_DIR = BIN_DIR / "weasyprint"

# ============================================================================ #
# Downloads


def download(url: str, dst: Path) -> None:
    """Download ``url`` to ``dst``; write to a .part file first."""
    print(f"Download {url} ...")
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_name(dst.name + ".part")
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT) as response:
            response.raise_for_status()
            with part.open("wb") as fobj:
                for chunk in response.iter_content(chunk_size=1 << 16):
                    fobj.write(chunk)
        part.replace(dst)
    finally:
        part.unlink(missing_ok=True)


def file_hash(path: Path, algorithm: str) -> str:
    """Return the hex digest of a file."""
    digest = hashlib.new(algorithm)
    with path.open("rb") as fobj:
        for chunk in iter(lambda: fobj.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def remove_files(root: Path, pattern: str) -> None:
    """Remove files matching ``pattern`` below ``root``, then empty dirs."""
    if not root.is_dir():
        return
    for path in root.glob(pattern):
        if path.is_file() or path.is_symlink():
            path.unlink()
    dirs = sorted((p for p in root.rglob("*") if p.is_dir()), reverse=True)
    for path in dirs:
        if not any(path.iterdir()):
            path.rmdir()


def fetch_zip(
    url: str,
    algorithm: str,
    expected: str,
    dst_dir: Path,
    map_member: t.Callable[[PurePosixPath], PurePosixPath | None],
    clean: str | None = None,
) -> None:
    """Download and verify a zip file; unpack members into ``dst_dir``.

    ``map_member`` returns the target path relative to ``dst_dir``, or `None` to
    skip the member. ``clean`` is a glob pattern of old files, which are removed
    from ``dst_dir`` after the download is verified.

    Raise :exc:`RuntimeError` if the hash or a path in the zip file is wrong.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        zip_path = Path(tmpdir) / "download.zip"
        download(url, zip_path)
        if file_hash(zip_path, algorithm) != expected:
            raise RuntimeError(f"{algorithm.upper()} mismatch for {url}")
        if clean:
            remove_files(dst_dir, clean)
        with zipfile.ZipFile(zip_path) as zfile:
            for info in zfile.infolist():
                if info.is_dir():
                    continue
                name = PurePosixPath(info.filename)
                if name.is_absolute() or ".." in name.parts:
                    raise RuntimeError(f"Unsafe path in zip: {name}")
                rel = map_member(name)
                if rel is None:
                    continue
                dst = dst_dir.joinpath(*rel.parts)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(zfile.read(info))
        print(f"  unpacked into {dst_dir.relative_to(ROOT)}")


def fetch_vc_redist(force: bool = False) -> Path:
    """Download VC_redist.x64.exe into ``extra/``, if missing."""
    if force or not VC_REDIST_DST.exists():
        download(VC_REDIST_URL, VC_REDIST_DST)
    return VC_REDIST_DST


def fetch_weasyprint(force: bool = False) -> None:
    """Download WeasyPrint for Windows into ``bin/weasyprint/``, if missing."""
    # The files don't tell their version
    marker = WEASYPRINT_DIR / f"version-{WEASYPRINT_VERSION}"
    if not force and marker.exists():
        return

    def map_member(name: PurePosixPath) -> PurePosixPath | None:
        # 'onedir/weasyprint/*' plus LICENSE
        parts = name.parts
        if parts[:2] == ("onedir", "weasyprint"):
            return PurePosixPath(*parts[2:])
        return name if parts == ("LICENSE",) else None

    # Remove the old version; its libraries would stay beside the new ones
    fetch_zip(
        WEASYPRINT_URL,
        "sha256",
        WEASYPRINT_SHA256,
        WEASYPRINT_DIR,
        map_member,
        "**/*",
    )
    marker.touch()


def main() -> None:
    """Command line interface."""
    parser = argparse.ArgumentParser(
        description="Download missing third-party files."
    )
    parser.add_argument(
        "asset",
        nargs="?",
        default="all",
        choices=["vcredist", "weasyprint", "all"],
    )
    parser.add_argument("--force", action="store_true", help="download again")
    args = parser.parse_args()
    if args.asset in ("vcredist", "all"):
        fetch_vc_redist(args.force)
    if args.asset in ("weasyprint", "all"):
        fetch_weasyprint(args.force)


# ============================================================================ #
# Entry point

if __name__ == "__main__":
    main()
