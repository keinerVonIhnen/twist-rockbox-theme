#!/usr/bin/env python3
"""Make a copy of a TTF whose uppercase codepoints draw the lowercase glyphs.

Rockbox skins can't change text case, but Metro headers are all lowercase.
Rendering a header with this font turns "Playback Settings" into
"playback settings" on screen, for any dynamic text (%Lt, %ia, ...).
"""
import sys
from fontTools.ttLib import TTFont

src, dst = sys.argv[1], sys.argv[2]
font = TTFont(src)
for table in font["cmap"].tables:
    if not table.isUnicode():
        continue
    cmap = table.cmap
    for cp in list(cmap):
        ch = chr(cp)
        low = ch.lower()
        if low != ch and len(low) == 1 and ord(low) in cmap:
            cmap[cp] = cmap[ord(low)]
family = font["name"].getDebugName(1) or "Font"
for rec in font["name"].names:
    if rec.nameID in (1, 4, 6):
        s = rec.toUnicode().replace(family, family + "Lower")
        rec.string = s.replace(" ", "") if rec.nameID == 6 else s
font.save(dst)
