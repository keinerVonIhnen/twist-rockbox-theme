#!/usr/bin/env python3
"""Build the Twist Rockbox theme variants.

    build/venv/bin/python tools/build.py               # public build: themes/
    build/venv/bin/python tools/build.py --personal    # Bauhaus build: private/themes/
    build/venv/bin/python tools/build.py twist-light   # only the named variants

Converts the font family to Rockbox .fnt files and renders the skin templates
in src/skin/ twice per variant: for stock Rockbox into <out>/<variant>/.rockbox/,
and for PodBox (a Rockbox fork) into <out>/podbox/<variant>/.rockbox/.
Template placeholders look like {{accent}} or {{font_ui}}; see VARIANTS and ROLES.
Lines between "#if podbox", "#else" and "#endif" go into only one of the two builds.

The public build uses Comfortaa (SIL OFL, src/fonts/). Its Reserved Font Name
means converted or modified copies may not be called Comfortaa, so the .fnt
files are named TwistSans. The personal build uses Bauhaus, which is licensed
for personal use only: its TTFs and output live in private/, never published.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
BUILD = ROOT / "build"
CONVTTF = BUILD / "convttf"

# Metro palettes: one background, one foreground, a "subtle" grey for secondary
# text, a faint "dim" for the giant artist name, and one accent colour that marks
# whatever is active.
MODES = {
    "dark": dict(bg="000000", fg="ffffff", sub="999999", dim="3a3a3a", trough="333333"),
    "light": dict(bg="ffffff", fg="000000", sub="707070", dim="cccccc", trough="cccccc"),
}
# Accents per mode. The light shades are deeper so text in the accent colour
# keeps >= 4.5:1 contrast on white (copper e2712b would only reach 3.2:1).
ACCENTS = {
    "copper": dict(dark="e2712b", light="c2561a"),  # the orange of the original Zune logo
    "pink": dict(dark="ff0097", light="d6007f"),    # Windows Phone magenta
}
VARIANTS = {
    "twist": ("dark", "copper"),
    "twist-pink": ("dark", "pink"),
    "twist-light": ("light", "copper"),
    "twist-pink-light": ("light", "pink"),
}

# name: what the .fnt files are called. weights: TTF per weight, either a path or
# (variable font, wght value). spacing (optional): extra pixels between letters
# per role, e.g. spacing=dict(font_small=1).
FAMILIES = {
    "public": dict(
        name="TwistSans", out="themes",
        weights=dict(regular=("src/fonts/Comfortaa[wght].ttf", 400),
                     light=("src/fonts/Comfortaa[wght].ttf", 300)),
        license="src/fonts/Comfortaa-OFL.txt"),
    "personal": dict(
        name="Bauhaus", out="private/themes",
        weights=dict(regular="private/fonts/BauhausRegular.ttf")),
}

# Font roles: (template key, weight, lowercase-mapped, target line height, kind).
# Pixel sizes are searched per family so every font gets the line height the
# layout was designed with, whatever its own metrics are.
ROLES = [
    ("font_small", "regular", False, 14, None),   # top bar, labels
    ("font_sub", "regular", False, 18, None),     # secondary text
    ("font_ui", "regular", False, 21, None),      # lists (theme font)
    ("font_menu", "light", True, 36, None),       # main menu
    ("font_head", "light", True, 40, None),       # list headers
    ("font_clock", "light", False, 78, "ascii"),  # lock screen clock
    # now playing artist: huge, with the top sliced off every glyph so the name
    # looks cut by the edge above it (Rockbox can't place text off-screen).
    # Sized by x-height, not line height, so every family is cut the same way.
    ("font_cut", "light", True, None, "cut"),
]
CUT_XHEIGHT = 42    # x-height of the cut font in pixels
CUT_VISIBLE = 1.1   # pixels left above the baseline, in x-heights


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def convert(ttf, size, extra, out):
    # -A: our patched convttf keeps the font's own letter spacing. Stock convttf
    # drops advance widths and side bearings, so straight stems (u n i t) touch.
    run(CONVTTF, "-A", "-p", size, *extra, "-o", out, ttf)
    d = out.read_bytes()
    return int.from_bytes(d[6:8], "little"), int.from_bytes(d[8:10], "little")


def xheight_ratio(ttf):
    """x-height as a fraction of the ascent, measured from the 'x' glyph."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont
    f = TTFont(ttf)
    gs = f.getGlyphSet()
    pen = BoundsPen(gs)
    gs[f.getBestCmap()[ord("x")]].draw(pen)
    return pen.bounds[3] / f["hhea"].ascent


def source_ttf(fam, weight, lower):
    """Path of the TTF to convert: static instance, optionally lowercase-mapped."""
    src = fam["weights"][weight]
    work = BUILD / "ttf"
    work.mkdir(parents=True, exist_ok=True)
    if isinstance(src, tuple):
        path, wght = src
        ttf = work / f"{fam['name']}-{weight}.ttf"
        if not ttf.exists():
            from fontTools.ttLib import TTFont
            from fontTools.varLib.instancer import instantiateVariableFont
            f = TTFont(ROOT / path)
            instantiateVariableFont(f, {"wght": wght}, inplace=True)
            f.save(ttf)
    else:
        ttf = ROOT / src
    if lower:
        low = work / f"{fam['name']}-{weight}-lower.ttf"
        if not low.exists():
            run(sys.executable, ROOT / "tools/lowercase_font.py", ttf, low)
        ttf = low
    return ttf


def build_fonts(fam):
    """Convert one family's roles; returns {template key: fnt file name}."""
    cache = BUILD / "fonts"
    cache.mkdir(parents=True, exist_ok=True)
    names = {}
    for key, weight, lower, height, kind in ROLES:
        weight = weight if weight in fam["weights"] else "regular"
        ttf = source_ttf(fam, weight, lower)
        style = ("Lower-" if lower else "") + weight.capitalize()
        extra = ["-s", "32", "-l", "126"] if kind == "ascii" else []
        if key in fam.get("spacing", {}):
            extra += ["-c", str(fam["spacing"][key])]
        tmp = cache / "probe.fnt"
        if kind == "cut":
            ratio = xheight_ratio(ttf)
            metric, target = 1, CUT_XHEIGHT / ratio   # match the ascent that gives CUT_XHEIGHT
        else:
            metric, target = 0, height                # match the line height
        # both metrics are close to linear in pixel size: one probe, then refine
        size = round(target)
        m = convert(ttf, size, extra, tmp)[metric]
        size = max(1, round(size * target / m))
        while True:
            h, asc = convert(ttf, size, extra, tmp)
            if (h, asc)[metric] <= target or size == 1:
                break
            size -= 1
        if kind == "cut":
            extra = extra + ["-Ta", str(asc - round(CUT_VISIBLE * asc * ratio))]
            style += "-Cut"
        name = f"{size}-{fam['name']}-{style}.fnt"
        out = cache / name
        if not out.exists() or out.stat().st_mtime < ttf.stat().st_mtime:
            convert(ttf, size, extra, out)
        names[key] = name
    (cache / "probe.fnt").unlink(missing_ok=True)
    return names


# status column viewports shown on every screen, lock screen included (the
# clock and busy dot are chosen separately). The charging dot shows while a
# charger (%bp) or any USB cable (%bu) supplies power: PodBox counts a USB
# supply as a charger only once the battery is seen taking charge for a few
# seconds, so with a full battery %bp alone never comes on.
STATUS = ("%Vd(svo)%?if(%mp, =, 3)<%Vd(psu)|%?if(%mp, >, 1)<%Vd(psp)|%Vd(pss)>>"
          "%?if(%bl, <, 16)<%Vd(blo)|%Vd(bok)>%?or(%bp,%bu)<%Vd(bcd)>")
SEEK_W = 276   # width of the seek bars, x 12-288


def select_lines(text, podbox):
    """Keep the lines of the "#if podbox" / "#else" / "#endif" blocks this build wants."""
    out, keep = [], [True]
    for line in text.splitlines(keepends=True):
        tag = line.strip()
        if tag == "#if podbox":
            keep.append(keep[-1] and podbox)
        elif tag == "#else":
            keep[-1] = keep[-2] and not keep[-1]
        elif tag == "#endif":
            keep.pop()
        elif keep[-1]:
            out.append(line)
    if len(keep) != 1:
        raise SystemExit("unbalanced #if podbox")
    return "".join(out)


def usb_image(path):
    """PodBox's USB screen picture: a USB trident in a thin circle, 1-bit.
    Dark pixels are drawn in the theme's foreground, so one file fits every variant."""
    from PIL import Image, ImageDraw
    k = 4                                        # drawn 4x, then scaled down
    img = Image.new("L", (72 * k, 72 * k), 255)
    d = ImageDraw.Draw(img)
    w = 2 * k
    d.ellipse((k, k, 71 * k, 71 * k), outline=0, width=w)
    d.line((36 * k, 22 * k, 36 * k, 54 * k), fill=0, width=w)            # stem
    d.polygon([(36 * k, 15 * k), (31 * k, 23 * k), (41 * k, 23 * k)], fill=0)
    d.line((36 * k, 45 * k, 26 * k, 38 * k, 26 * k, 33 * k), fill=0, width=w)
    d.ellipse((23 * k, 28 * k, 29 * k, 34 * k), fill=0)                 # left: dot
    d.line((36 * k, 49 * k, 46 * k, 42 * k, 46 * k, 36 * k), fill=0, width=w)
    d.rectangle((43 * k, 31 * k, 49 * k, 37 * k), fill=0)               # right: square
    d.ellipse((32 * k, 52 * k, 40 * k, 60 * k), fill=0)                 # base
    img = img.resize((72, 72), Image.LANCZOS).point(lambda v: 255 if v > 140 else 0)
    img.convert("1").save(path)


def render(text, vals, podbox=False):
    text = select_lines(text, podbox)
    text = text.replace("{{status}}", STATUS)
    for k, v in vals.items():
        text = text.replace("{{" + k + "}}", str(v))
    if "{{" in text:
        raise SystemExit(f"unfilled placeholder near: {text[text.index('{{'):][:40]}")
    return text


def build_variant(name, mode, accent, fam, fonts, podbox=False):
    vals = dict(MODES[mode], accent=ACCENTS[accent][mode], name=name,
                label=f"{accent}, {mode}" + (", PodBox" if podbox else ""), **fonts)
    out = fam["out"] + ("/podbox" if podbox else "")
    dst = ROOT / out / name / ".rockbox"
    if dst.exists():
        shutil.rmtree(dst)
    for sub in ("fonts", "themes", "wps"):
        (dst / sub).mkdir(parents=True)
    for f in fonts.values():
        shutil.copy2(BUILD / "fonts" / f, dst / "fonts" / f)
    if "license" in fam:
        shutil.copy2(ROOT / fam["license"], dst / "fonts" / f"{fam['name']}-License.txt")
    tpl = SRC / "skin"
    for ext, sub in (("cfg", "themes"), ("sbs", "wps"), ("wps", "wps")):
        text = render((tpl / f"theme.{ext}").read_text(), vals, podbox)
        (dst / f"{sub}/{name}.{ext}").write_text(text)
    (dst / f"wps/{name}").mkdir()
    if podbox:
        # PodBox draws the progress bars in colours, so Dynamic Colors reaches them
        usb_image(dst / f"wps/{name}/usb.bmp")
    else:
        # progress bar fill and trough images
        from PIL import Image
        Image.new("RGB", (SEEK_W, 4), "#" + vals["trough"]).save(dst / f"wps/{name}/trough.bmp")
        Image.new("RGB", (SEEK_W, 4), "#" + vals["accent"]).save(dst / f"wps/{name}/fill.bmp")
    print(f"built {out}/{name:18} ({vals['label']}, {fam['name']})")


def main():
    args = sys.argv[1:]
    fam = FAMILIES["personal" if "--personal" in args else "public"]
    only = [a for a in args if not a.startswith("--")]
    fonts = build_fonts(fam)
    for name, (mode, accent) in VARIANTS.items():
        if not only or name in only:
            build_variant(name, mode, accent, fam, fonts)
            build_variant(name, mode, accent, fam, fonts, podbox=True)


if __name__ == "__main__":
    main()
