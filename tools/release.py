#!/usr/bin/env python3
"""Pack the built themes into release zips.

    build/venv/bin/python tools/release.py

Writes build/release/<variant>.zip from themes/<variant>/ and
build/release/<variant>-podbox.zip from themes/podbox/<variant>/, one pair per
variant in tools/build.py. Each zip holds a .rockbox folder that merges into
the player's own. Run tools/build.py and commit its output first: the zips
are packed from themes/ as committed, so this refuses to run while themes/
has changes git has not seen.
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from build import VARIANTS  # noqa: E402

THEMES = ROOT / "themes"
OUT = ROOT / "build" / "release"


def pack(src, dst):
    """Zip src/.rockbox as .rockbox/, folders included, in a stable order."""
    rb = src / ".rockbox"
    if not rb.is_dir():
        raise SystemExit(f"not built: {rb}")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted([rb, *rb.rglob("*")]):
            z.write(path, path.relative_to(src))
    print(f"{dst.relative_to(ROOT)}  ({dst.stat().st_size // 1024} KiB)")


def main():
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "themes"],
                           cwd=ROOT, capture_output=True, text=True,
                           check=True).stdout
    if dirty:
        raise SystemExit("themes/ has uncommitted changes:\n" + dirty)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.zip"):
        old.unlink()
    for name in VARIANTS:
        pack(THEMES / name, OUT / f"{name}.zip")
        pack(THEMES / "podbox" / name, OUT / f"{name}-podbox.zip")


if __name__ == "__main__":
    main()
