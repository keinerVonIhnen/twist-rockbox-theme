#!/usr/bin/env python3
"""Give album folders a cover.jpg that Rockbox can decode (baseline JPEG).

    python3 tools/fixcovers.py <music root> <backup dir> [--apply] [dirs...]

For every album folder under <music root> (or only the listed relative dirs)
that artcheck.py reports as BROKEN, this takes the art that is already there
and writes it back as a baseline JPEG (sRGB, max 600px, 4:2:0). Rockbox falls
back to these files whenever the embedded art can't be decoded:
  - an existing progressive cover/folder image is replaced in place
  - if all undecodable tracks embed the same picture: cover.jpg
  - if they embed different pictures (singles folders): <track name>.jpg each,
    which Rockbox checks before cover.jpg
Music files are never touched. An existing cover image that gets replaced is
copied to <backup dir> first, under its path relative to the music root.

Without --apply it only prints what it would do.
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artcheck import AUDIO, check_dir, embedded, folder_image, jpeg_kind, usable  # noqa: E402


def plan(d, tracks):
    """[(destination, image bytes, description)] for one broken folder."""
    img = folder_image(d)
    if img and img.suffix.lower() != ".bmp":
        return [(img, img.read_bytes(), img.name)]
    groups = {}
    for t in tracks:
        pic = embedded(t)
        if pic and pic not in (b"VORBIS", b"unreadable") and jpeg_kind(pic) != "ok":
            groups.setdefault(pic, []).append(t)
    if len(groups) == 1:
        pic, ts = next(iter(groups.items()))
        return [(d / "cover.jpg", pic, f"embedded in {ts[0].name}")]
    return [(t.with_suffix(".jpg"), pic, "embedded") for pic, ts in groups.items() for t in ts]


def to_baseline(data):
    return subprocess.run(
        ["magick", "-", "-auto-orient", "-colorspace", "sRGB",
         "-background", "black", "-alpha", "remove",
         "-resize", "600x600>", "-sampling-factor", "4:2:0",
         "-interlace", "none", "-strip", "-quality", "90", "jpg:-"],
        input=data, capture_output=True, check=True).stdout


def main():
    args = [a for a in sys.argv[1:] if a != "--apply"]
    apply = "--apply" in sys.argv
    root, backup, only = Path(args[0]), Path(args[1]), args[2:]
    dirs = ([root / d for d in only] if only else
            sorted({p.parent for p in root.rglob("*") if p.suffix.lower() in AUDIO}))
    fixed = skipped = 0
    for d in dirs:
        tracks = sorted(p for p in d.iterdir() if p.suffix.lower() in AUDIO)
        results, img, folder = check_dir(d, tracks)
        rel = d.relative_to(root)
        if usable(results, len(tracks)) or folder == "ok":
            print(f"fine      {rel}")
            continue
        jobs = plan(d, tracks)
        if not jobs:
            print(f"NO ART    {rel}   (nothing to convert, needs a cover from elsewhere)")
            skipped += 1
            continue
        for dst, data, src in jobs:
            out = to_baseline(data)
            assert jpeg_kind(out) == "ok", f"conversion failed for {dst}"
            action = f"replace {dst.name}" if dst.exists() else f"write {dst.name}"
            print(f"{'FIX' if apply else 'would'}     {rel}   {action} from {src}, {len(out) // 1024} KB")
            if apply:
                if dst.exists():
                    b = backup / rel / dst.name
                    b.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst, b)
                dst.write_bytes(out)
            fixed += 1
    print(f"\n{fixed} images {'written' if apply else 'to write'}, {skipped} without any art")


if __name__ == "__main__":
    main()
