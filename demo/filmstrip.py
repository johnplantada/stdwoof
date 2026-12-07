"""Film the dog doing one thing at a time, to judge how it moves: a GIF and a contact sheet each.

The game's own code runs on a game clock at the game's frame rate, so what you see is what the terminal
would show, frame for frame. Nothing calls Claude.

    .venv/bin/python demo/filmstrip.py                 every scene, into demo/film/
    .venv/bin/python demo/filmstrip.py eat sleep       just these
    .venv/bin/python demo/filmstrip.py --out DIR       somewhere else
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw  # noqa: E402

from mypet import brain, scene  # noqa: E402

FPS = 15
W, H = 960, 260                       # the room, in pixels: about a wide terminal window
NOON = time.mktime((2026, 12, 7, 13, 0, 0, 0, 0, -1))
CROP = (200, 130)                     # a cell of the contact sheet, in pixels of the room
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "film")


def _pet(grown=0.3, x=0.5):
    p = brain.Pet("Biscuit", brain.load_plan(brain.PLAN_FILE), now=NOON, seed=7)
    p.growth = grown * brain.STAGES[-1][1]
    p.energy, p.hunger, p.happy = 80.0, 40.0, 70.0
    p.x = x
    return p


def _fetch(p, t):
    p.play(t)


def _eat(p, t):
    p.feed(t)


def _sleep(p, t):
    p.x = brain.BED_X
    p.sleep(t, seconds=600)


def _sneak(p, t):
    p.x = 0.4
    p.to = brain.SPOTS["bowl"]
    p.start("go-sneak", t, None)


def _wander(p, t):
    p.to = 0.8
    p.start("wander", t, 8.0)


def _zoomies(p, t):
    p.to = 0.8
    p.start("zoomies", t, 5.0)


def _settle(p, t):
    """Trots off and stops, then sits: what a change of pose looks like."""
    p.to = 0.7
    p.start("wander", t, 2.0)


# name: (how it starts, seconds to film, how grown)
SCENES = {
    "fetch": (_fetch, 9.0, 0.3),
    "eat": (_eat, 8.0, 0.3),
    "eat-grown": (_eat, 8.0, 1.0),
    "sneak": (_sneak, 6.0, 0.3),
    "sleep": (_sleep, 6.0, 0.3),
    "wander": (_wander, 4.0, 0.3),
    "zoomies": (_zoomies, 4.0, 0.3),
    "settle": (_settle, 6.0, 0.3),
}


def film(name, out, every=3):
    begin, seconds, grown = SCENES[name]
    p = _pet(grown)
    t = NOON
    begin(p, t)
    frames, spots = [], []
    dt = 1 / FPS
    for _ in range(int(seconds * FPS)):
        t += dt
        p.tick(t, dt)
        if name in ("wander", "zoomies") and p.act.name != name:   # keep it at it for the whole strip
            p.to = 0.2 if p.x > 0.5 else 0.8
            p.start(name, t, 8.0)
        frames.append(scene.frame(p, t, t, W, H, p.moving()))
        spots.append(scene.where(p, W, H)[0])
    os.makedirs(out, exist_ok=True)
    gif = os.path.join(out, f"{name}.gif")
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=round(1000 / FPS), loop=0)
    picked = list(zip(frames, spots))[::every]
    cols = 6
    rows = -(-len(picked) // cols)
    cw, ch = CROP                      # each cell: the dog and what is round it, at twice the size
    tw, th = cw * 2, ch * 2
    sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (f, px) in enumerate(picked):
        x, y = (i % cols) * tw, (i // cols) * th
        left = max(0, min(W - cw, round(px - cw / 2)))
        cell = f.crop((left, H - ch, left + cw, H))
        sheet.paste(cell.resize((tw, th), Image.Resampling.NEAREST), (x, y))
        d.text((x + 4, y + 2), f"{i * every / FPS:.2f}s", fill=(255, 255, 0))
    png = os.path.join(out, f"{name}.png")
    sheet.save(png)
    return gif, png


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("scenes", nargs="*", choices=[[]] + list(SCENES), help="which to film (default: all)")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    for name in a.scenes or SCENES:
        gif, png = film(name, a.out)
        print(gif, png)


if __name__ == "__main__":
    main()
