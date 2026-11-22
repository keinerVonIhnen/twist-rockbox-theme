#!/usr/bin/env python3
"""Check which albums Rockbox can show album art for (read-only).

    python3 tools/artcheck.py /run/media/$USER/IPOD/music [-v] [album dirs...]

Rockbox's JPEG decoder only handles baseline JPEGs (apps/recorder/jpeg_load.c
returns -4 for anything else) with chroma sampling factors of 1 or 2, and it
can't decode PNG. FLACs carrying the cover as a base64 METADATA_BLOCK_PICTURE
Vorbis comment fail too: Rockbox picks that copy first and can't load it.
For every folder with audio files this reports the first
usable source, in the same order Rockbox searches:
embedded art (the default "prefer embedded" setting; if it fails to decode Rockbox
falls back to the files), then cover.jpg/jpeg/bmp,
folder.jpg or <album>.jpg next to the tracks.
"""
import base64
import sys
from collections import defaultdict
from pathlib import Path

AUDIO = {".flac", ".mp3", ".ogg", ".opus", ".m4a", ".mp4", ".aac", ".wma", ".ape", ".wv"}


def jpeg_kind(data):
    """'ok', or why Rockbox can't decode this image."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:2] != b"\xff\xd8":
        return "not-jpeg"
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return "broken-jpeg"
        m = data[i + 1]
        if m == 0xFF:
            i += 1
            continue
        seglen = int.from_bytes(data[i + 2:i + 4], "big")
        if m == 0xC0:
            ncomp = data[i + 9]
            for c in range(ncomp):
                samp = data[i + 11 + 3 * c]
                if (samp >> 4) > 2 or (samp & 15) > 2:
                    return "jpeg-subsampling"
            return "ok"
        if m in (0xC2, 0xC6, 0xCA, 0xCE):
            return "progressive-jpeg"
        if 0xC1 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            return "non-baseline-jpeg"
        if m == 0xDA:
            break
        i += 2 + seglen
    return "broken-jpeg"


def flac_picture(path):
    """First embedded picture of a FLAC file, or None."""
    with open(path, "rb") as f:
        if f.read(4) != b"fLaC":
            return None
        while True:
            h = f.read(4)
            if len(h) < 4:
                return None
            last, btype, n = h[0] >> 7, h[0] & 0x7F, int.from_bytes(h[1:], "big")
            if btype == 6:
                d = f.read(n)
                ml = int.from_bytes(d[4:8], "big")
                q = 8 + ml
                dl = int.from_bytes(d[q:q + 4], "big")
                q += 4 + dl + 16
                size = int.from_bytes(d[q:q + 4], "big")
                return d[q + 4:q + 4 + size]
            if btype == 4:
                d = f.read(n)
                vl = int.from_bytes(d[:4], "little")
                p = 4 + vl
                cnt = int.from_bytes(d[p:p + 4], "little")
                p += 4
                for _ in range(cnt):
                    ln = int.from_bytes(d[p:p + 4], "little")
                    c = d[p + 4:p + 4 + ln]
                    p += 4 + ln
                    if c[:23].upper() == b"METADATA_BLOCK_PICTURE=":
                        try:
                            blk = base64.b64decode(c[23:])
                        except Exception:
                            continue
                        # Rockbox reads this copy first and only ever the first
                        # picture, but fails to decode it (verified in the sim),
                        # so a PICTURE block after it is ignored too
                        return b"VORBIS"
            else:
                f.seek(n, 1)
            if last:
                return None


def id3_picture(path):
    """First APIC frame of an MP3's ID3v2 tag, or None."""
    with open(path, "rb") as f:
        h = f.read(10)
        if h[:3] != b"ID3":
            return None
        ver = h[3]
        size = sum((b & 0x7F) << (7 * (3 - i)) for i, b in enumerate(h[6:10]))
        tag = f.read(size)
    i = 0
    while i + 10 <= len(tag):
        fid = tag[i:i + 4]
        if fid[0] == 0:
            break
        raw = tag[i + 4:i + 8]
        fs = (sum((b & 0x7F) << (7 * (3 - k)) for k, b in enumerate(raw))
              if ver == 4 else int.from_bytes(raw, "big"))
        body = tag[i + 10:i + 10 + fs]
        if fid == b"APIC":
            enc = body[0]
            j = body.index(b"\0", 1) + 2  # mime, then picture type byte
            term = b"\0\0" if enc in (1, 2) else b"\0"
            k = body.index(term, j)
            if enc in (1, 2) and (k - j) % 2:
                k += 1
            return body[k + len(term):]
        i += 10 + fs
    return None


def embedded(path):
    ext = path.suffix.lower()
    try:
        if ext == ".flac":
            return flac_picture(path)
        if ext == ".mp3":
            return id3_picture(path)
    except (OSError, ValueError, IndexError):
        return b"unreadable"
    return None


def folder_image(d):
    for name in ("cover.jpg", "cover.jpeg", "cover.bmp", "folder.jpg"):
        for p in d.iterdir():
            if p.name.lower() == name:
                return p
    return None


def check_dir(d, tracks):
    results = defaultdict(int)
    for t in tracks:
        pic = embedded(t)
        own = t.with_suffix(".jpg")  # Rockbox checks <trackname>.jpg first
        if (not pic or pic == b"VORBIS" or jpeg_kind(pic) != "ok") \
                and own.exists() and jpeg_kind(own.read_bytes()) == "ok":
            results["track image ok"] += 1
        elif pic == b"VORBIS":
            results["embedded base64 picture in vorbis comment"] += 1
        elif pic:
            results["embedded " + jpeg_kind(pic)] += 1
        elif t.suffix.lower() in (".flac", ".mp3"):
            results["no embedded art"] += 1
        else:
            results[f"unchecked ({t.suffix.lower()})"] += 1
    img = folder_image(d)
    folder = None
    if img:
        folder = "ok" if img.suffix.lower() == ".bmp" else jpeg_kind(img.read_bytes())
    return results, img, folder


def usable(results, n):
    """True if every track has art Rockbox can decode without the folder image."""
    return results.get("embedded ok", 0) + results.get("track image ok", 0) == n


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    root, only = Path(args[0]), args[1:]
    verbose = "-v" in sys.argv
    summary = defaultdict(list)
    dirs = ([root / d for d in only] if only else
            sorted({p.parent for p in root.rglob("*") if p.suffix.lower() in AUDIO}))
    for d in dirs:
        tracks = sorted(p for p in d.iterdir() if p.suffix.lower() in AUDIO)
        results, img, folder = check_dir(d, tracks)
        if usable(results, len(tracks)):
            verdict = ("ok (embedded)" if not results.get("track image ok")
                       else "ok (embedded + per-track images)")
        elif folder == "ok":
            # undecodable embedded art falls back to the folder image (apps/playback.c)
            verdict = "ok (folder image)"
        else:
            bad = sorted(k for k in results if not k.endswith(" ok"))
            verdict = "BROKEN: " + ", ".join(bad)
            if img:
                verdict += f"; {img.name} is {folder}"
        summary[verdict].append(d.relative_to(root))
        if verbose or verdict.startswith("BROKEN"):
            print(f"{verdict:60}  {d.relative_to(root)}")
    print("\nsummary:")
    for v, ds in sorted(summary.items(), key=lambda x: -len(x[1])):
        print(f"  {len(ds):4}  {v}")


if __name__ == "__main__":
    main()
