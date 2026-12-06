# Twist

A Zune HD / Metro-inspired theme for [Rockbox](https://www.rockbox.org/), made for 320×240 players: iPod Video 5G, iPod Classic 6G/7G and others.
It's all typography: one background, one text color, one accent, and huge lowercase headers that run off the edge of the screen.

*Twist* was the name of the original Zune's interface.

![All four variants: main menu, lists, now playing, lock screen](screenshots/overview.png)

| Variant | Background | Accent |
|---|---|---|
| `twist` | black | copper `#e2712b`, the orange of the original Zune logo |
| `twist-pink` | black | pink `#ff0097`, Windows Phone magenta |
| `twist-light` | white | copper `#c2561a` |
| `twist-pink-light` | white | pink `#d6007f` |

The light variants use deeper shades of each accent, so text in the accent color keeps at least 4.5:1 contrast on white.

## Features

- **Main menu**: the menu itself is a giant lowercase list, the way the Zune HD did it.
- **Lists**: a small lowercase label (`settings`) above the list title in huge lowercase (`sound settings`), like a Windows Phone pivot page. The selected row is drawn in the accent color, with no bar.
- **Status column**: down the right edge, like the original Zune's, from the bottom up: battery, play state (a square when stopped), volume and the clock (hours over minutes). It leaves the top quarter of the screen free, so the huge headers still run off the right edge above it. The battery's fill turns accent-colored when it's low, and a small accent dot below it shows that a charger or USB cable is connected.
- **Top bar**: in the menus, the screen label on the left and the current song on the right. The label shows the volume while you change it.
- **Now playing**: no top bar. A giant artist name in a faint gray, cut off by the top and right screen edges and the art below, like the Zune HD's background text. Then large album art, title, album, year, *up next*, and a thin seek bar. Tracks without art get an accent tile with the album name.
- **Hold switch**: Now Playing turns into a lock screen with track info, a huge clock and the date; the status column stays, minus its clock. In the menus the top bar says `locked` and the list stays visible (see *Why the lock screen only covers Now Playing*).

## Installing

Download the zip of the variant you want from the [releases](https://github.com/keinerVonIhnen/twist-rockbox-theme/releases) and unzip it onto the player's root, merging its `.rockbox` folder with the existing one. Then go to **Settings → Theme Settings → Browse Themes** and pick it.
All four variants share their fonts, so installing several costs almost no extra space.

On [PodBox](https://github.com/anthonyfletcher/podbox), take the `-podbox` zip instead, such as `twist-podbox.zip` (see *PodBox* below). It needs PodBox: on stock Rockbox its menus fall back to the default look. The plain zips run on both, without PodBox's extras. Both use the same file names, so installing one variant's PodBox zip replaces its plain one.

The same files are in `themes/` (plain) and `themes/podbox/` if you'd rather copy them from the repository.

## PodBox

PodBox is a Rockbox fork for the iPod Classic and Video. The `themes/podbox/` variants look the same and add a few things that only PodBox can draw:

- **Album covers in lists**: albums, audiobooks, books and podcasts get a 44px cover beside their name. Rows like `[All Tracks]` get a faint empty tile.
- **Album header**: above an album's tracks, its cover, artist, year, track count and length. The huge title is the album name.
- **Busy dot**: a small dot travels at the top of the status column while the library or the art cache builds.
- **Screen labels** for PodBox's own screens (`music`, `search`, `lyrics`, `album covers`, …).
- **USB screen**: a thin USB glyph instead of the stock message box.

Dynamic Colors (the interface recolored from the album art) is off, so the accent stays copper or pink. To try it, switch on **Settings → Appearance → Interface Colours → Dynamic Colors**. PodBox keeps that choice when the theme is reloaded. The accent, the progress bars included, then takes a color PodBox picks to go with the cover, and the unselected list rows are drawn a little dimmer so the selected one stands out whatever the cover. On older PodBox builds, Now Playing can come up nearly empty with Dynamic Colors on; that is fixed in PodBox itself, so update PodBox if you see it.

## How it works

**Lowercase text.** Rockbox skins can't change text case, but Metro headers are lowercase. `tools/lowercase_font.py` makes a copy of the font whose uppercase letters draw the lowercase shapes. Any text rendered in that font comes out lowercase, including menu items, list titles (`%Lt`) and artist names (`%ia`).

**Cut-off text.** Rockbox can't place text off-screen: text that's too long is pulled back to x=0, so the left edge can't be cut. The other three edges can:
- **right**: a viewport clips text that's too long
- **bottom**: a viewport shorter than the font clips the bottoms of the letters
- **top**: `convttf -Ta N` slices N pixels off the top of every glyph. The cut font is sized by x-height, so the cut lands at the same place in any font.

**Letter spacing.** Stock `convttf` throws away a font's advance widths and side bearings. It makes every glyph cell exactly as wide as its ink and centers the ink, so letters with straight stems (u n i t) touch. `patches/convttf-keep-spacing.patch` adds a `-A` option that keeps the font's own spacing, and the build always uses it.

## Building

You need a Rockbox 4.0 source tree (only for the font converter), Python 3, FreeType and ImageMagick.

```sh
python3 -m venv build/venv && build/venv/bin/pip install fonttools pillow
cp -r <rockbox-4.0-src> build/rockbox-src
patch -d build/rockbox-src -p1 < patches/convttf-keep-spacing.patch
gcc -O2 -o build/convttf build/rockbox-src/tools/convttf.c $(pkg-config --cflags --libs freetype2) -lm
build/venv/bin/python tools/build.py                # all variants -> themes/<variant>/.rockbox
build/venv/bin/python tools/build.py twist-light    # or only some
```

- **Skin sources:** templates in `src/skin/`, with placeholders like `{{accent}}` and `{{font_ui}}`. Lines between `#if podbox`, `#else` and `#endif` go only into the PodBox build (`themes/podbox/`) or only into the stock one.
- **Palettes, accents and variants:** set at the top of `tools/build.py`.
- **Font sizes:** the build searches each font's pixel sizes so every font gets the line heights the layout was designed for. To try a different font, add it to `FAMILIES` in `tools/build.py`.
- **Personal fonts:** `--personal` builds with a font kept in `private/` (gitignored), for fonts you may use but not redistribute.
- **Release zips:** `build/venv/bin/python tools/release.py` packs `themes/` into `build/release/`, a plain and a `-podbox` zip per variant. Commit the build first; it refuses to pack uncommitted themes.

## Simulator

The screenshots come from a headless iPod 6G simulator built from a patched copy of Rockbox 4.0. It runs without a window and reads key presses from a FIFO, so screenshots can be scripted:

```sh
tools/sim.py start twist
tools/sim.py keys select sleep:600 down select sleep:3000 shot:wps hold shot:lock
tools/sim.py stop
```

Patches, all in `patches/`:
- `sim-scripted-input.patch`: FIFO input thread (`RBSIM_FIFO`) in `button-sdl.c`
- `build-fixes-glibc243-perl.patch` plus `nocgen.h`: builds on glibc 2.43 and GCC 16, where C23 `strchr`/`memchr` macros break `rb->strchr(...)`. Pass `nocgen.h` as `-include` in the sim Makefile's `GCCOPTS`. Also builds without the `perl-open` module.

For the PodBox variants, build PodBox's own simulator (`./build-sim.sh` in a PodBox checkout, with `patches/sim-scripted-input.patch` applied), link its `build-sim-ipod6g` folder as `build/podbox-sim`, and set `RBSIM_DIR=build/podbox-sim` for `tools/sim.py`, for example `tools/sim.py start themes/podbox/twist`. The same checkout also builds the patched `convttf`.

The sim's `make install` needs perl's `File::Copy`. Without it, fill `simdisk/.rockbox` by hand with the codecs; `tools/sim.py` installs the theme itself.

## Why the lock screen only covers Now Playing

When a viewport gets hidden, Rockbox clears its area. Lists also keep a *copy* of their viewport and only refresh it on a theme change. So a lock screen drawn over a list leaves the list blank after unlocking, until you scroll or press select. The WPS redraws itself properly, so the full lock screen lives there.

## Album art helpers

Rockbox only decodes **baseline** JPEGs (and BMP). Progressive JPEGs, PNGs, and covers stored as base64 text inside FLAC tags show no art at all.

```sh
python3 tools/artcheck.py <music dir>                              # read-only report per album
python3 tools/fixcovers.py <music dir> <backup dir> [--apply]      # dry run without --apply
```

`fixcovers.py` never touches music files. It writes a baseline `cover.jpg`, or one `<track>.jpg` per track when a folder's tracks have different art, converted from the art that's already there. Rockbox falls back to these files when the embedded art can't be decoded.

## Fonts

The fonts are **TwistSans**, converted from [Comfortaa](https://github.com/alexeiva/comfortaa) by The Comfortaa Project Authors under the [SIL Open Font License 1.1](src/fonts/Comfortaa-OFL.txt). Comfortaa is a Reserved Font Name, so the converted (and lowercase-mapped) fonts carry a different name. The license ships next to them as `TwistSans-License.txt`.

## License

- **Theme and tools:** MIT, see [LICENSE](LICENSE).
- **Fonts:** SIL Open Font License 1.1, see *Fonts* above.
- **Patches:** `patches/` modifies Rockbox source code, so those files are under Rockbox's GPL-2.0-or-later.
