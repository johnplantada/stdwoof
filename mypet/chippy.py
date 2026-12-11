"""Chippy: a little man with a big head who, rarely and at random, scurries through the back of the room.

He is a joke in the background and no part of the dog's world: the dog does not see him, its mind is not told,
and nothing about him is saved. He goes by the clock on the wall (real seconds), not the game's, so --speed does
not hurry him. Chippy decides when he comes and what he does; picture() draws him; scene.py puts him in the room.

    ./pet --chippy        brings him a few seconds after the start, to see him
"""

import math
import random
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageDraw

# How rare he is, in real seconds: never sooner than AT_LEAST after the last time, then whenever, MORE on average.
AT_LEAST, MORE = 8 * 60.0, 20 * 60.0
LATER = (30.0, 180.0)      # nobody was looking when he was due: he tries again after this long
SOON = 4.0                 # for --chippy
JERK = 10                  # how many times a second he moves. Fewer than the game draws: he is a bad cutout

# What he does when he comes, as (seconds, from, to, how). A place is a share of the way across, 0 and 1 being just
# out of sight, or "plant", behind the plant, or "beside" it, on its left. Every one but the plant's may be done the other way round.
VISITS = {
    "dash": ((2.2, 0.0, 1.0, "run"),),
    "stare": ((1.0, 0.0, 0.42, "run"), (1.5, 0.42, 0.42, "stare"), (0.8, 0.42, 0.0, "run")),
    "again": ((1.9, 0.0, 1.0, "run"), (0.9, 1.0, 1.0, "run"), (1.6, 1.0, 0.0, "run")),
    "lost": ((0.8, 0.0, 0.35, "run"), (0.5, 0.35, 0.22, "run"), (0.6, 0.22, 0.5, "run"), (0.7, 0.5, 0.5, "stare"),
             (1.0, 0.5, 1.0, "run")),
    "plant": ((0.4, 1.0, "plant", "run"), (1.2, "plant", "plant", "stare"), (0.3, "plant", "beside", "run"),
              (1.3, "beside", "beside", "stare"), (0.6, "beside", 1.0, "run")),
}


LEFT_TO_RIGHT = {"beside": 0.8, "plant": 0.9}      # near enough to know which way he is going


class View(NamedTuple):
    """Him at one moment: u of the way from one place to another, what he is doing, for how long, which way."""
    start: object
    end: object
    u: float
    how: str
    age: float
    face: int


class Chippy:
    def __init__(self, now, rng=None, soon=False):
        self.rng = rng or random.Random()
        self.visit = self.began = None
        self.flip = False
        self.due = now + (SOON if soon else self._gap())

    def _gap(self):
        return AT_LEAST + self.rng.expovariate(1 / MORE)

    def step(self, now, seen=True):
        """Come, go or stay away. seen: whether the room is there to be looked at. Returns the visit's name as
        one starts, else None."""
        if self.visit:
            if now - self.began >= sum(leg[0] for leg in VISITS[self.visit]):
                self.visit, self.due = None, now + self._gap()
        elif now >= self.due:
            if not seen:                     # not the moment you come back, either
                self.due = now + self.rng.uniform(*LATER)
                return None
            self.visit, self.began = self.rng.choice(list(VISITS)), now
            self.flip = self.visit != "plant" and self.rng.random() < 0.5
            return self.visit
        return None

    def view(self, now):
        """Where he is and what he is doing, or None while he is away."""
        if not self.visit:
            return None
        age = math.floor((now - self.began) * JERK + 1e-6) / JERK
        for seconds, a, b, how in VISITS[self.visit]:
            if age < seconds:
                if self.flip:
                    a, b = 1 - a, 1 - b
                ahead = LEFT_TO_RIGHT.get(b, b) - LEFT_TO_RIGHT.get(a, a)
                return View(a, b, age / seconds, how, age, -1 if ahead < 0 else 1)
            age = round(age - seconds, 6)
        return None


# ------------------------------------------------------------- drawing him ----

WIDE, TALL, FEET = 34, 38, 36      # the picture he is drawn in, in units, and how far down it his feet are
FINE = 6                           # drawn this many times too big, then shrunk, so his face reads

SKIN, SKIN_SHADE, HAIR, HAIR_LIT = (222, 164, 118), (190, 128, 88), (48, 32, 26), (84, 58, 44)
BROW, BEARD, LIPS, THROAT, TONGUE = (20, 14, 14), (104, 70, 54), (150, 78, 70), (70, 24, 26), (196, 96, 92)
SHIRT, SHIRT_SHADE, SHORTS, SHOE = (244, 242, 238), (200, 198, 202), (70, 84, 122), (44, 34, 34)


def picture(view, k):
    """Him, as an RGBA picture WIDE by TALL units at k pixels a unit, his feet FEET down in the middle."""
    beat = round(view.age * JERK)
    return _picture(view.how, beat % 4 if view.how == "run" else min(beat, 20), view.face, round(k, 3))


@lru_cache(maxsize=64)
def _picture(how, beat, face, k):
    s = k * FINE
    im = Image.new("RGBA", (round(WIDE * s), round(TALL * s)))
    d = ImageDraw.Draw(im)
    running = how == "run"
    swing = (-1, 0.35, 1, -0.35)[beat % 4] if running else 0.0
    bob = (0, -1.4, 0, -1.4)[beat % 4] if running else 0.0

    def at(x, y):
        return (WIDE / 2 + x) * s, (FEET + y) * s

    def blob(x, y, rx, ry, colour):
        d.ellipse([*at(x - rx, y - ry), *at(x + rx, y + ry)], fill=colour)

    def limb(points, thick, colour):
        pts = [at(*p) for p in points]
        d.line(pts, fill=colour, width=round(thick * s), joint="curve")
        for x, y in pts:
            r = thick * s / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=colour)

    # legs far too short for how fast they go
    for side in (-1, 1):
        kick = side * swing
        foot = (side * 1.6 + kick * 4.2, -0.9 - (2.2 if running and kick * face < 0 else 0))
        limb([(side * 2.0, -6.5 + bob), (side * 1.9 + kick * 2, -3.8 + bob / 2)], 3.2, SHORTS)
        limb([(side * 1.9 + kick * 2, -3.6 + bob / 2), foot], 2.0, SKIN)
        limb([(foot[0] - 0.4 * face, foot[1]), (foot[0] + 1.4 * face, foot[1])], 1.8, SHOE)

    # a white shirt, too big for him
    body = bob
    d.polygon([at(-3.6, -15 + body), at(3.6, -15 + body), at(5.4, -5.6 + body), at(-5.4, -5.6 + body)], fill=SHIRT)
    blob(0, -5.8 + body, 5.4, 1.2, SHIRT)
    d.polygon([at(1.6, -14 + body), at(3.6, -14 + body), at(5.4, -5.8 + body), at(3.0, -5.4 + body)], fill=SHIRT_SHADE)
    d.line([at(0, -12.5 + body), at(0.2, -9.5 + body)], fill=SHIRT_SHADE, width=round(0.5 * s))

    # arms: flapping as he runs, pawing at the air when he stops
    for side in (-1, 1):
        if running:
            up = side * swing
            elbow, hand = (side * 6.4, -11.2 - 1.5 * up + body), (side * 8.6, -11.5 - 5.0 * up + body)
        else:
            paw = math.sin(beat * 1.9 + side)
            elbow, hand = (side * 6.2, -8.4 + body), (side * 4.2, -10.6 + 1.3 * paw + body)
        limb([(side * 3.6, -13.4 + body), elbow], 3.0, SHIRT if side < 0 else SHIRT_SHADE)
        limb([elbow, hand], 1.9, SKIN)
        blob(*hand, 1.5, 1.5, SKIN)
        for a in (-0.7, 0.0, 0.7):                   # fingers, spread
            lean = a + (0 if running else -side * 1.0)
            limb([hand, (hand[0] + 2.5 * math.sin(lean), hand[1] - 2.5 * math.cos(lean))], 0.8, SKIN)

    head = _head(s, how, beat, face)
    tilt = (7, -5, -7, 5)[beat % 4] if running else 5 * math.sin(beat * 0.9) if how == "stare" else 0
    head = head.rotate(tilt, Image.Resampling.BICUBIC)
    x, y = at(1.0 * face if running else 0, -22 + body)
    im.alpha_composite(head, (round(x - head.width / 2), max(0, round(y - head.height / 2))))
    return im.resize((max(1, round(WIDE * k)), max(1, round(TALL * k))), Image.Resampling.BOX)


def _head(s, how, beat, face):
    """His face, always turned to you: one brow right across, a moustache and beard round a mouth that gapes."""
    half = 12
    im = Image.new("RGBA", (round(2 * half * s),) * 2)
    d = ImageDraw.Draw(im)

    def at(x, y):
        return (half + x) * s, (half + y) * s

    def blob(x, y, rx, ry, colour):
        d.ellipse([*at(x - rx, y - ry), *at(x + rx, y + ry)], fill=colour)

    def line(points, thick, colour):
        d.line([at(*p) for p in points], fill=colour, width=max(1, round(thick * s)), joint="curve")

    staring = how != "run"
    gape = 1.0 if how == "run" else 0.4 + 0.6 * (beat // 2 % 2)
    look = 0.5 * face if not staring else 0.0
    blob(0, -2.2, 8.0, 7.0, HAIR)
    blob(-7.5, 0.6, 1.4, 1.9, SKIN_SHADE)
    blob(7.5, 0.6, 1.4, 1.9, SKIN_SHADE)
    blob(0, 0.4, 7.3, 7.6, SKIN)
    blob(0, 4.2, 5.8, 4.2, SKIN)
    d.chord([*at(-7.6, -8.8), *at(7.6, 4.6)], 198, 342, fill=HAIR)            # the hair, and its fringe
    d.polygon([at(-7.0, -5.0), at(5.0, -5.6), at(0.6, -3.4), at(-6.8, -2.0)], fill=HAIR)
    line([(-5.0, -6.2), (-1.0, -7.4), (3.2, -6.6)], 0.5, HAIR_LIT)
    for x in (-2.9, 2.9):                                                     # eyes as wide as they go
        blob(x + look, 0.2, 2.1, 1.9 if staring else 1.6, (250, 248, 244))
        blob(x + 1.7 * look, 0.3, 0.95, 0.95, (24, 16, 14))
    up = -0.7 if staring else 0.0
    line([(-5.8, -1.5 + up), (-3.0, -2.7 + up), (0, -1.9 + up), (3.0, -2.7 + up), (5.8, -1.5 + up)], 1.3, BROW)
    blob(look * 0.6, 5.4, 3.7, 2.9, BEARD)
    blob(look, 2.2, 1.4, 0.9, SKIN_SHADE)
    blob(look - 0.2, 1.8, 1.0, 0.7, SKIN)
    blob(look * 0.6, 5.5, 2.4, 0.8 + 1.1 * gape, LIPS)
    blob(look * 0.6, 5.5, 1.8, 0.3 + 1.0 * gape, THROAT)
    if gape > 0.5:
        blob(look * 0.6, 6.1, 1.2, 0.5, TONGUE)
    return im
