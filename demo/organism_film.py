"""Film an organism growing, and picture six that grew apart: a GIF and a PNG, to show what the game is.

The game's own code runs on a game clock. Nothing calls Claude: with no mind the organism makes things by chance
(instinct.py), so what you see is its body, room and things as the game draws them, not what Claude would choose.
Someone touches it and feeds it now and then, as a person would. The save folder is a temporary one, gone afterwards. The same seed gives the same two files on one machine. In another
time zone, or with MY_ORGANISM_MAKES_PER_DAY set, they differ.

    .venv/bin/python demo/organism_film.py             both, into demo/film/
    .venv/bin/python demo/organism_film.py DIR         somewhere else
    .venv/bin/python demo/organism_film.py DIR 7       growing from another seed (23 unless you say)

grow.gif        one organism from a blob on: each making as it happens, and the time between left out
organisms.png   six organisms after five hours each
"""

import argparse
import atexit
import os
import random
import shutil
import sys
import tempfile
import time

os.environ["MY_ORGANISM_HOME"] = os.environ["MY_PET_HOME"] = tempfile.mkdtemp()     # nothing of yours is touched
atexit.register(shutil.rmtree, os.environ["MY_ORGANISM_HOME"], True)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw  # noqa: E402

from organism import life, mind, room  # noqa: E402
from organism.acts import Do  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "film")
FPS = 15
W, H = 600, 260                       # the room, in pixels
STRIP = 22                            # the line under it that says when, and what it has just made
NOON = time.mktime((2026, 12, 12, 13, 0, 0, 0, 0, -1))
INK, DIM, BACK = (214, 212, 206), (128, 126, 122), (18, 18, 22)
MAKINGS = 8                           # how many makings the film follows
OTHERS = (3, 8, 11, 17, 31, 40)       # the seeds of the six


def live(o, m, t, dt):
    """One step of its life, with someone there who touches it every four minutes and feeds it every quarter hour."""
    t += dt
    o.seen(t)
    if int(t / 240) != int((t - dt) / 240):
        o.touch(t)
    if int(t / 900) != int((t - dt) / 900):
        o.feed(t)
    o.tick(t, dt)
    m.step(o, t)
    return t


def held(o):
    return [e for e in o.made if not e.get("unmade")]


def shot(o, t, words=""):
    """The room as the game draws it, over one line of words."""
    im = Image.new("RGB", (W, H + STRIP), BACK)
    im.paste(room.frame(o, t, t, W, H).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(im)
    spent = t - NOON
    when = "newly come to be" if spent < 60 else f"{int(spent // 3600)} h {int(spent % 3600 // 60):02d} min"
    d.text((8, H + 5), when, fill=DIM)
    d.text((120, H + 5), words, fill=INK)
    return im


def film(seed, out):
    """Follow one organism: a few seconds of the blob, then each making as it happens, then what it is like."""
    o, m = life.Organism(now=NOON, seed=seed), mind.Mind(why_not="turned off")
    m.rng = random.Random(seed)                             # the same film every time, in one time zone
    t, frames, words = NOON, [], "a little grey matter in a bare room"

    def roll(seconds, every=3):
        nonlocal t
        for i in range(int(seconds * FPS)):
            t = live(o, m, t, 1 / FPS)
            if i % every == 0:
                frames.append(shot(o, t, words))

    roll(3.0)
    while len(held(o)) < MAKINGS and t < NOON + 8 * 3600:
        if o.making is None:                                # the time between is left out
            t = live(o, m, t, 0.5)
            continue
        had, news = len(held(o)), len(o.news)
        words = f"making {o._article(o.making['what'])}"
        while o.making is not None and len(held(o)) == had:
            roll(0.2)
        if len(held(o)) > had:
            words = o.news[-1] if len(o.news) > news else f"it made {o._article(held(o)[-1]['what'])}"
            roll(2.2)
    if o.asleep():
        o.touch(t)
    words = "what it has made of itself, by chance"
    roll(1.0)
    for do in (Do.WANDER, Do.CALL, Do.SHINE, Do.WATCH):     # a little of what it can now do
        if str(do) in o.repertoire(t):
            o.direct([{"do": str(do), "at": "here"}], t)
            roll(2.2)
    path = os.path.join(out, "grow.gif")
    first, *rest = [f.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
    first.save(path, save_all=True, append_images=rest, duration=round(2000 / FPS), loop=0, optimize=True)
    return path, len(frames), o


def others(out, hours=5.0):
    """Six that grew apart, three to a row."""
    tiles = []
    for seed in OTHERS:
        o, m, t = life.Organism(now=NOON, seed=seed), mind.Mind(why_not="turned off"), NOON
        m.rng = random.Random(seed)
        while t < NOON + hours * 3600:
            t = live(o, m, t, 0.5)
        while o.asleep() and t < NOON + (hours + 3) * 3600:      # pictured awake
            t = live(o, m, t, 0.5)
        for _ in range(4 * FPS):
            t = live(o, m, t, 1 / FPS)
        tiles.append(room.frame(o, t, t, 480, 240).convert("RGB"))
    gap = 8
    sheet = Image.new("RGB", (3 * 480 + 4 * gap, 2 * 240 + 3 * gap), BACK)
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (gap + (i % 3) * (480 + gap), gap + (i // 3) * (240 + gap)))
    path = os.path.join(out, "organisms.png")
    sheet.save(path, optimize=True)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", nargs="?", default=OUT, metavar="DIR", help="where the two files go (demo/film/)")
    ap.add_argument("seed", nargs="?", type=int, default=23, metavar="SEED", help="the seed of the one filmed (23)")
    a = ap.parse_args()
    out = a.out
    try:
        os.makedirs(out, exist_ok=True)
    except OSError as e:
        sys.exit(f"Cannot make {out}: {e.strerror}.")
    path, n, o = film(a.seed, out)
    made = ", ".join(e["what"] for e in held(o))
    print(f"{path}: {n} frames, {os.path.getsize(path) // 1024} KB; it made {made}")
    print(others(out))


if __name__ == "__main__":
    main()
