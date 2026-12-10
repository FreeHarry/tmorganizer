# ============================================================================ #
# Author and Copyright © Harald Hanöfner
# MIT License
# ============================================================================ #

"""
Download third-party files, which are not part of the repository, if missing.

- Microsoft Visual C++ Redistributable (for the Windows installer)
- Saxon-HE jars (for the XML to PDF conversion)
- Apache FOP (for the XML to PDF conversion)

Usage: python dev/fetch_assets.py [vcredist|saxon|fop|all] [--force]
"""

import argparse
import hashlib
import tempfile
import typing as t
import zipfile
from pathlib import Path, PurePosixPath

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BIN_DIR = ROOT / "src" / "tmorganizer" / "bin"
TIMEOUT = 60

VC_REDIST_URL = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
VC_REDIST_DST = ROOT / "extra" / "VC_redist.x64.exe"

SAXON_VERSION = "12.5"
SAXON_URL = (
    "https://github.com/Saxonica/Saxon-HE/releases/download/"
    "SaxonHE12-5/SaxonHE12-5J.zip"
)
SAXON_SHA256 = (
    "35a46728792bd4cec2fc262d48777b4c79b5cdeef03d2981e3a64ecb3a19f716"
)
SAXON_DIR = BIN_DIR / "saxon-he"

FOP_VERSION = "2.11"
FOP_URL = (
    "https://archive.apache.org/dist/xmlgraphics/fop/binaries/"
    f"fop-{FOP_VERSION}-bin.zip"
)
# Same as the official '.sha512' file of the download
FOP_SHA512 = (
    "4b2fc0819a63020154332b068dbbe2834c1b298a18d6c6e068b1f778105b94ad"
    "0354243ac2e72fc316f7ea670b4754cf61561a2ac8594cb820fc3a512ce20b47"
)
FOP_DIR = BIN_DIR / "fop"

# ============================================================================ #


def download(url: str, dst: Path) -> None:
    """Download `url` to `dst`; write to a .part file first."""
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
    """Remove files matching `pattern` below `root`, then empty dirs."""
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
    """Download and verify a zip file; unpack members into `dst_dir`.

    `map_member` returns the target path relative to `dst_dir`, or None to
    skip the member. `clean` is a glob pattern of old files, which are removed
    from `dst_dir` after the download is verified.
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
    """Download VC_redist.x64.exe into 'extra/', if missing."""
    if force or not VC_REDIST_DST.exists():
        download(VC_REDIST_URL, VC_REDIST_DST)
    return VC_REDIST_DST


def fetch_saxon(force: bool = False) -> None:
    """Download Saxon-HE and unpack it into 'bin/saxon-he/', if missing."""
    if not force and (SAXON_DIR / f"saxon-he-{SAXON_VERSION}.jar").exists():
        return

    def map_member(name: PurePosixPath) -> PurePosixPath | None:
        # Jars and license notices; the doc folder is not needed
        if name.suffix == ".jar" or name.parts[0] == "notices":
            return name
        return None

    # Remove the old version; its jars would stay on the classpath
    fetch_zip(SAXON_URL, "sha256", SAXON_SHA256, SAXON_DIR, map_member, "**/*")


def fetch_fop(force: bool = False) -> None:
    """Download Apache FOP and unpack it into 'bin/fop/', if missing."""
    if not force and (FOP_DIR / "build" / f"fop-{FOP_VERSION}.jar").exists():
        return

    def map_member(name: PurePosixPath) -> PurePosixPath | None:
        # 'fop-<VERSION>/fop/*' without examples, plus LICENSE and NOTICE
        parts = name.parts
        if len(parts) == 2 and parts[1] in ("LICENSE", "NOTICE"):
            return PurePosixPath(parts[1])
        if len(parts) > 2 and parts[1] == "fop" and parts[2] != "examples":
            return PurePosixPath(*parts[2:])
        return None

    # Remove the old version; its jars would stay on the classpath
    fetch_zip(FOP_URL, "sha512", FOP_SHA512, FOP_DIR, map_member, "**/*")
    # The zip has no unix permissions; make the shell launcher executable
    launcher = FOP_DIR / "fop"
    launcher.chmod(launcher.stat().st_mode | 0o111)


def main() -> None:
    """Command line interface."""
    parser = argparse.ArgumentParser(
        description="Download missing third-party files."
    )
    parser.add_argument(
        "asset",
        nargs="?",
        default="all",
        choices=["vcredist", "saxon", "fop", "all"],
    )
    parser.add_argument("--force", action="store_true", help="download again")
    args = parser.parse_args()
    if args.asset in ("vcredist", "all"):
        fetch_vc_redist(args.force)
    if args.asset in ("saxon", "all"):
        fetch_saxon(args.force)
    if args.asset in ("fop", "all"):
        fetch_fop(args.force)


# ============================================================================ #

if __name__ == "__main__":
    main()
