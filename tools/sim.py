#!/usr/bin/env python3
"""Drive the headless Rockbox iPod 6G simulator in build/sim.

    tools/sim.py start <variant>      install themes/<variant> and boot the sim
    tools/sim.py keys down down select sleep:1500 shot:menu ...
    tools/sim.py stop
    tools/sim.py run <variant>        install and open the sim in a window, to play with it

Window keys: Up/Down = wheel, Enter = select, Esc = menu, Space = play/pause,
Left/Right = previous/next, H = hold switch, F5 = screenshot (into build/sim/simdisk).
You can also click the buttons on the iPod picture.

Keys: up down select menu play left right hold (iPod click wheel),
sleep:<ms>, shot:<name> (saves screenshots/<name>.png).

The sim is a patched build (see build/rockbox-src, button-sdl.c) that reads
SDL key names from the FIFO in $RBSIM_FIFO and runs with no window.
"""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# RBSIM_DIR=build/podbox-sim drives a PodBox sim instead of the stock one
SIM = ROOT / os.environ.get("RBSIM_DIR", "build/sim")
DISK = SIM / "simdisk"
FIFO = SIM / "input.fifo"
PIDF = SIM / "sim.pid"
SHOTS = ROOT / "screenshots"

KEYS = {
    # single-word SDL names: the FIFO reader splits lines on spaces
    "up": "Up", "down": "Down", "select": "Return", "menu": "Escape",
    "play": "Space", "left": "Left", "right": "Right", "hold": "H",
}


def install(variant):
    # "twist" -> themes/twist; a path like private/themes/twist is used as given
    src = ROOT / ("themes/" + variant if "/" not in variant else variant) / ".rockbox"
    variant = Path(variant).name
    if not src.exists():
        raise SystemExit(f"no such variant: {src}")
    rb = DISK / ".rockbox"
    shutil.copytree(src, rb, dirs_exist_ok=True)
    cfg = (src / "themes" / f"{variant}.cfg").read_text()
    extra = "start in screen: main menu\nidle poweroff: off\nbacklight timeout: always on\n"
    (rb / "config.cfg").write_text(cfg + extra)
    # PodBox renames a pending config.cfg.new over config.cfg at boot
    (rb / "config.cfg.new").unlink(missing_ok=True)


def send(lines):
    with open(FIFO, "w") as f:
        f.write("\n".join(lines) + "\n")


def shot(name):
    before = set(DISK.glob("dump*.bmp"))
    send(["F5"])
    for _ in range(50):
        time.sleep(0.1)
        new = set(DISK.glob("dump*.bmp")) - before
        if new:
            break
    else:
        raise SystemExit("screendump did not appear")
    time.sleep(0.3)
    bmp = new.pop()
    SHOTS.mkdir(exist_ok=True)
    from PIL import Image
    Image.open(bmp).convert("RGB").save(SHOTS / f"{name}.png")
    bmp.unlink()
    print(f"screenshots/{name}.png")


def keys(args):
    batch = []
    for a in args:
        if a.startswith("shot:"):
            if batch:
                send(batch)
                batch = []
            time.sleep(0.3 + 0.12 * 0)  # let the last key settle
            shot(a[5:])
        elif a.startswith("sleep:"):
            if batch:
                send(batch)
                batch = []
            time.sleep(int(a[6:]) / 1000)
        else:
            batch.append(KEYS.get(a, a))
    if batch:
        send(batch)
        time.sleep(0.15 * len(batch))


def start(variant):
    stop(quiet=True)
    install(variant)
    if not FIFO.exists():
        os.mkfifo(FIFO)
    env = dict(os.environ, SDL_VIDEODRIVER="offscreen", SDL_AUDIODRIVER="dummy",
               RBSIM_FIFO=str(FIFO))
    log = open(SIM / "sim.log", "w")
    p = subprocess.Popen(["./rockboxui", "--nobackground"], cwd=SIM, env=env,
                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    PIDF.write_text(str(p.pid))
    time.sleep(3)
    if p.poll() is not None:
        raise SystemExit(f"sim exited early, see {SIM / 'sim.log'}")
    print(f"sim running, pid {p.pid}")


def run(variant):
    stop(quiet=True)
    install(variant)
    # the default (GPU) SDL renderer shows a black window on GNOME/Wayland
    env = dict(os.environ)
    env.setdefault("SDL_RENDER_DRIVER", "software")
    subprocess.Popen(["./rockboxui", "--zoom", "2"], cwd=SIM, env=env,
                     stdout=open(SIM / "sim.log", "w"), stderr=subprocess.STDOUT,
                     start_new_session=True)
    print("sim window opened")


def stop(quiet=False):
    if PIDF.exists():
        try:
            os.killpg(int(PIDF.read_text()), signal.SIGTERM)
        except ProcessLookupError:
            pass
        PIDF.unlink()
        if not quiet:
            print("sim stopped")


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "start":
        start(rest[0] if rest else "twist")
    elif cmd == "keys":
        keys(rest)
    elif cmd == "run":
        run(rest[0] if rest else "twist")
    elif cmd == "stop":
        stop()
    else:
        print(__doc__)
