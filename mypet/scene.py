"""Where the dog lives: a room with a window that follows the real time of day, and a park for walks.

frame() makes one picture of the moment, w by h pixels. The room and the park are drawn once for a
size and an hour and kept; each frame only adds the dog, the ball and the little effects (Zs while it
sleeps, hearts when it is petted). The scene is 100 units tall, whatever its size in pixels.

It is pixel art: everything is drawn small, about ART_K pixels a unit, and scaled up by a whole number
without smoothing, so the room, the park and the dog share one grid of pixels.
"""

import json
import math
import time
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from . import brain, dog, learned

GROUND = 88            # where feet stand, in units from the top
FLOOR = 60             # where the wall meets the floor
MARGIN = 10            # units kept clear at each side of the room
ART_K = 2.0            # pixels a unit the scene is drawn at, before it is scaled up


def sky(hour):
    """The colours through the window: (top, bottom, night)."""
    if 7 <= hour < 17:
        return (118, 178, 232), (196, 226, 246), False
    if 5 <= hour < 7 or 17 <= hour < 20:
        return (92, 104, 172), (246, 170, 120), False
    return (14, 20, 48), (40, 48, 92), True


def tint(hour):
    """What the light does to the room: a multiplier per channel."""
    if 7 <= hour < 17:
        return None
    if 5 <= hour < 7 or 17 <= hour < 20:
        return (255, 226, 200)
    return (150, 160, 210)


def _grad(d, box, top, bottom):
    x0, y0, x1, y1 = box
    for y in range(int(y0), int(y1)):
        k = (y - y0) / max(1, (y1 - y0 - 1))
        d.line([(x0, y), (x1 - 1, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bottom)))


@lru_cache(maxsize=4)
def room(w, h, hour):
    """The room with nothing moving in it."""
    k = h / 100
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    _grad(d, (0, 0, w, FLOOR * k), (236, 222, 196), (222, 204, 174))           # the wall
    for x in range(0, w, max(4, round(14 * k))):                                # faint stripes
        d.line([(x, 0), (x, FLOOR * k - 8 * k)], fill=(230, 214, 186), width=max(1, round(3 * k)))
    d.rectangle([0, (FLOOR - 9) * k, w, FLOOR * k], fill=(196, 160, 118))       # the wainscot rail
    d.rectangle([0, (FLOOR - 9) * k, w, (FLOOR - 8) * k], fill=(214, 182, 140))
    _grad(d, (0, FLOOR * k, w, h), (176, 124, 82), (142, 96, 60))              # the floor
    for i, y in enumerate((64, 70, 78, 88)):
        d.line([(0, y * k), (w, y * k)], fill=(132, 88, 54), width=max(1, round(0.6 * k)))
        off = (i * 37) % 60
        for x in range(round(off * k), w, round(60 * k)):
            d.line([(x, y * k), (x, (y + (6 if i < 3 else 12)) * k)], fill=(132, 88, 54), width=max(1, round(0.5 * k)))
    d.ellipse([w * 0.36, (GROUND - 3) * k, w * 0.86, (GROUND + 9) * k], fill=(168, 70, 64))  # a rug
    d.ellipse([w * 0.38, (GROUND - 2) * k, w * 0.84, (GROUND + 8) * k], outline=(212, 168, 96), width=max(1, round(k)))

    # the window
    wx, ww = brain.WINDOW_X * w, 36 * k
    top, bottom, night = sky(hour)
    box = (wx - ww / 2, 10 * k, wx + ww / 2, 42 * k)
    _grad(d, box, top, bottom)
    if night:
        d.ellipse([box[2] - 12 * k, 14 * k, box[2] - 5 * k, 21 * k], fill=(244, 240, 210))
        for i in range(9):
            sx = box[0] + ((i * 53) % 29 + 2) * k
            sy = 13 * k + ((i * 31) % 22) * k
            d.point((sx, sy), fill=(230, 230, 250))
    elif 7 <= hour < 17:
        d.ellipse([box[0] + 4 * k, 14 * k, box[0] + 11 * k, 21 * k], fill=(255, 240, 170))
        d.ellipse([box[0] + 14 * k, 24 * k, box[0] + 30 * k, 30 * k], fill=(250, 252, 255))
    d.rectangle(box, outline=(250, 246, 236), width=max(2, round(2 * k)))
    d.line([(wx, box[1]), (wx, box[3])], fill=(250, 246, 236), width=max(1, round(1.4 * k)))
    d.line([(box[0], 26 * k), (box[2], 26 * k)], fill=(250, 246, 236), width=max(1, round(1.4 * k)))
    d.rectangle([box[0] - 3 * k, box[3], box[2] + 3 * k, box[3] + 2.5 * k], fill=(250, 246, 236))

    # a picture of a bone on the wall
    px = 0.16 * w
    d.rectangle([px - 9 * k, 16 * k, px + 9 * k, 32 * k], fill=(120, 80, 50))
    d.rectangle([px - 7.5 * k, 17.5 * k, px + 7.5 * k, 30.5 * k], fill=(244, 236, 214))
    for cx in (-4.5, 4.5):
        for cy in (-1.6, 1.6):
            d.ellipse([px + (cx - 1.6) * k, (24 + cy - 1.6) * k, px + (cx + 1.6) * k, (24 + cy + 1.6) * k],
                      fill=(214, 204, 186))
    d.rectangle([px - 4.5 * k, 22.8 * k, px + 4.5 * k, 25.2 * k], fill=(214, 204, 186))

    # the bed
    bx = _x(brain.BED_X, w, k)
    d.ellipse([bx - 26 * k, (GROUND - 9) * k, bx + 26 * k, (GROUND + 4) * k], fill=(78, 92, 140))
    d.ellipse([bx - 22 * k, (GROUND - 6) * k, bx + 22 * k, (GROUND + 2) * k], fill=(122, 140, 196))
    return im


@lru_cache(maxsize=2)
def bed_front(w, h):
    """The bed's front rim, drawn over a sleeping dog so it lies in the bed."""
    k = h / 100
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bx = _x(brain.BED_X, w, k)
    d.chord([bx - 26 * k, (GROUND - 9) * k, bx + 26 * k, (GROUND + 4) * k], 20, 160, fill=(78, 92, 140))
    d.chord([bx - 24 * k, (GROUND - 6) * k, bx + 24 * k, (GROUND + 3.4) * k], 40, 140, fill=(98, 114, 166))
    return im


def _x(share, w, k):
    """A place given as a share of the room's width, in pixels."""
    return MARGIN * k + share * (w - 2 * MARGIN * k)


def _bowl(d, w, k, full):
    bx = _x(brain.BOWL_X, w, k)
    if full > 0:
        d.ellipse([bx - 6 * k, (GROUND - 4.6) * k, bx + 6 * k, (GROUND - 1.6) * k], fill=(150, 92, 50))
        for i in range(int(6 * full)):
            ox = ((i * 7) % 9 - 4) * k
            d.ellipse([bx + ox - 1.4 * k, (GROUND - 5.2 - full) * k, bx + ox + 1.4 * k, (GROUND - 3.2 - full) * k],
                      fill=(170, 106, 58))
    d.chord([bx - 7.5 * k, (GROUND - 8) * k, bx + 7.5 * k, (GROUND + 1) * k], 0, 180, fill=(70, 130, 190))
    d.ellipse([bx - 7.5 * k, (GROUND - 5) * k, bx + 7.5 * k, (GROUND - 2) * k], outline=(110, 170, 220),
              width=max(1, round(0.8 * k)))


@lru_cache(maxsize=4)
def park_strip(w, h, layer):
    """One band of the park, three screens wide, for scrolling: sky, hills, trees or path."""
    k = h / 100
    W = w * 3
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if layer == "sky":
        _grad(d, (0, 0, W, h), (128, 190, 240), (214, 236, 250))
        for i in range(7):
            cx, cy = (i * 0.17 + 0.05) * W, (10 + (i * 7) % 18) * k
            for dx, r in ((-6, 5), (0, 7), (7, 5)):
                d.ellipse([cx + (dx - r) * k, cy - r * k, cx + (dx + r) * k, cy + r * k], fill=(252, 253, 255, 255))
    elif layer == "hills":
        pts = [(0, h)] + [(x, (52 + 6 * math.sin(x / (40 * k)) + 4 * math.sin(x / (17 * k))) * k)
                          for x in range(0, W + 1, 4)] + [(W, h)]
        d.polygon(pts, fill=(124, 176, 110))
    elif layer == "trees":
        for i in range(12):
            tx = (i / 12) * W + ((i * 29) % 13) * k
            r = (9 + (i * 5) % 6) * k
            d.rectangle([tx - 1.5 * k, 62 * k - r * 0.2, tx + 1.5 * k, 72 * k], fill=(110, 76, 52))
            d.ellipse([tx - r, 62 * k - r * 1.8, tx + r, 62 * k], fill=(72, 140, 82))
            d.ellipse([tx - r * 0.6, 62 * k - r * 1.7, tx + r * 0.2, 62 * k - r * 0.9], fill=(96, 166, 98))
        d.rectangle([0, 70 * k, W, h], fill=(110, 170, 92))
        d.rectangle([0, 80 * k, W, 96 * k], fill=(214, 190, 150))       # the path
        for i in range(60):
            gx = (i / 60) * W
            d.line([(gx, 80 * k), (gx + 2 * k, 77.5 * k)], fill=(86, 146, 72), width=max(1, round(0.6 * k)))
    return im


@lru_cache(maxsize=6)
def place_strip(spec, w, h, layer):
    """One band of a place the dog taught itself (spec is its JSON, see learned.py), three screens wide:
    sky, far or near. Drawn from a handful of kinds, coloured as the place says."""
    t = json.loads(spec)
    k = h / 100
    W = w * 3
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = learned.rgb
    if layer == "sky":
        top, bottom = c(t["sky"]["top"]), c(t["sky"]["bottom"])
        _grad(d, (0, 0, W, h), top, bottom)
        dark = sum(top) < 240
        ex = t["extras"]
        if "stars" in ex or dark:
            for i in range(60):
                d.point(((i * 97) % W, ((i * 53) % 46) * k), fill=(240, 240, 255))
        if "sun" in ex:
            d.ellipse([0.2 * W - 6 * k, 8 * k, 0.2 * W + 6 * k, 20 * k], fill=(255, 236, 150))
        if "moon" in ex:
            d.ellipse([0.55 * W - 5 * k, 8 * k, 0.55 * W + 5 * k, 18 * k], fill=(244, 240, 210))
        if "clouds" in ex:
            for i in range(7):
                cx, cy = (i * 0.17 + 0.05) * W, (10 + (i * 7) % 18) * k
                for dx, r in ((-6, 5), (0, 7), (7, 5)):
                    d.ellipse([cx + (dx - r) * k, cy - r * k, cx + (dx + r) * k, cy + r * k], fill=(252, 253, 255))
        if "birds" in ex:
            for i in range(6):
                bx, by = (i * 0.16 + 0.07) * W, (14 + (i * 11) % 20) * k
                d.line([(bx - 2 * k, by - k), (bx, by), (bx + 2 * k, by - k)], fill=(50, 50, 60), width=max(1, round(0.5 * k)))
    elif layer == "far":
        kind, col = t["far"]["kind"], c(t["far"]["colour"])
        if kind == "hills":
            pts = [(0, h)] + [(x, (52 + 6 * math.sin(x / (40 * k)) + 4 * math.sin(x / (17 * k))) * k)
                              for x in range(0, W + 1, 4)] + [(W, h)]
            d.polygon(pts, fill=col)
        elif kind == "mountains":
            pts = [(0, h)]
            for i in range(13):
                pts += [(i * W / 12, (58 - (18 + (i * 7) % 12) * (i % 2)) * k)]
            d.polygon(pts + [(W, 58 * k), (W, h)], fill=col)
            snow = _mix(col, (255, 255, 255), 0.75)
            for i in range(1, 13, 2):
                px_, py_ = i * W / 12, (58 - (18 + (i * 7) % 12)) * k
                d.polygon([(px_, py_), (px_ - 4 * k, py_ + 6 * k), (px_ + 4 * k, py_ + 6 * k)], fill=snow)
        elif kind == "waves":
            d.rectangle([0, 56 * k, W, h], fill=col)
            for row in range(3):
                y = (59 + row * 4) * k
                for x in range(0, W, round(12 * k)):
                    d.arc([x, y, x + 8 * k, y + 3 * k], 200, 340, fill=_mix(col, (255, 255, 255), 0.5),
                          width=max(1, round(0.5 * k)))
        elif kind == "dunes":
            pts = [(0, h)] + [(x, (58 + 5 * math.sin(x / (30 * k)) + 2 * math.sin(x / (11 * k))) * k)
                              for x in range(0, W + 1, 4)] + [(W, h)]
            d.polygon(pts, fill=col)
        elif kind == "city":
            for i in range(30):
                bw, bh = (6 + (i * 5) % 7) * k, (14 + (i * 13) % 26) * k
                x = i * W / 30
                d.rectangle([x, 66 * k - bh, x + bw, h], fill=col)
                for wy in range(round(66 * k - bh + 2 * k), round(64 * k), max(2, round(4 * k))):
                    d.point((x + bw / 2, wy), fill=_mix(col, (255, 230, 150), 0.6))
    elif layer == "near":
        kind, col = t["near"]["kind"], c(t["near"]["colour"])
        ground = c(t["ground"])
        for i in range(12):
            x = (i / 12) * W + ((i * 29) % 13) * k
            r = (8 + (i * 5) % 6) * k
            if kind == "trees":
                d.rectangle([x - 1.5 * k, 62 * k - r * 0.2, x + 1.5 * k, 72 * k], fill=(110, 76, 52))
                d.ellipse([x - r, 62 * k - r * 1.8, x + r, 62 * k], fill=col)
            elif kind == "pines":
                d.rectangle([x - k, 64 * k, x + k, 72 * k], fill=(96, 66, 46))
                d.polygon([(x, 62 * k - r * 2.2), (x - r, 66 * k), (x + r, 66 * k)], fill=col)
            elif kind == "rocks":
                d.ellipse([x - r * 0.7, 66 * k - r * 0.6, x + r * 0.7, 72 * k], fill=col)
            elif kind == "flowers":
                for j in range(4):
                    fx = x + (j - 2) * 3 * k
                    d.line([(fx, 72 * k), (fx, 67 * k)], fill=(70, 130, 70), width=max(1, round(0.5 * k)))
                    d.ellipse([fx - k, 66 * k - k, fx + k, 66 * k + k], fill=col)
            elif kind == "shells":
                d.pieslice([x - 2 * k, 90 * k, x + 2 * k, 94 * k], 180, 360, fill=col)
            elif kind == "cactus":
                d.rectangle([x - 1.5 * k, 56 * k, x + 1.5 * k, 72 * k], fill=col)
                d.rectangle([x + 1.5 * k, 62 * k, x + 4 * k, 63.5 * k], fill=col)
                d.rectangle([x + 2.5 * k, 58 * k, x + 4 * k, 63 * k], fill=col)
            elif kind == "lampposts" and i % 2 == 0:
                d.rectangle([x - 0.6 * k, 48 * k, x + 0.6 * k, 72 * k], fill=col)
                d.ellipse([x - 2 * k, 46 * k, x + 2 * k, 50 * k], fill=(255, 230, 150))
            elif kind == "reeds":
                for j in range(5):
                    rx = x + (j - 2) * 1.5 * k
                    d.line([(rx, 72 * k), (rx + k, 60 * k)], fill=col, width=max(1, round(0.5 * k)))
        d.rectangle([0, 70 * k, W, h], fill=ground)
        if t["path"]:
            d.rectangle([0, 80 * k, W, 96 * k], fill=c(t["path"]))
        if kind == "shells":
            for i in range(30):
                x = (i / 30) * W + ((i * 17) % 9) * k
                d.pieslice([x - 1.5 * k, 84 * k, x + 1.5 * k, 87 * k], 180, 360, fill=col)
    return im


def _mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def _effect(d, name, x, y, age, k, t, face=1):
    """A little effect around the dog while it does something it taught itself. face is the way it looks."""
    if name == "dirt":                 # flung back from the front paws
        for i in range(10):
            ph = (age * 1.6 + i / 10) % 1.0
            dx = x + face * (9 - ph * 26) * k
            dy = y - (ph * 16 - ph * ph * 14) * k
            d.rectangle([dx, dy, dx + 1.6 * k, dy + 1.6 * k], fill=(78, 52, 30, 255))
    elif name == "hearts":
        for i in range(2):
            ph = (age * 0.6 + i / 2) % 1.0
            _heart(d, x + (i * 6 - 3) * k, y - 20 * k - ph * 14 * k, 2.2 * k, int(255 * (1 - ph)))
    elif name == "sparkles":
        for i in range(5):
            ph = (t * 1.5 + i / 5) % 1.0
            sx, sy = x + ((i * 7) % 15 - 7) * 2 * k, y - (14 + (i * 5) % 12) * k
            a = int(255 * math.sin(math.pi * ph))
            d.line([(sx - k, sy), (sx + k, sy)], fill=(255, 240, 150, a))
            d.line([(sx, sy - k), (sx, sy + k)], fill=(255, 240, 150, a))
    elif name == "notes":
        for i in range(2):
            ph = (age * 0.5 + i / 2) % 1.0
            nx, ny = x + (8 + ph * 8) * k, y - (22 + ph * 12) * k
            a = int(255 * (1 - ph))
            d.ellipse([nx - 1.2 * k, ny - k, nx + 1.2 * k, ny + k], fill=(40, 40, 60, a))
            d.line([(nx + 1.1 * k, ny), (nx + 1.1 * k, ny - 5 * k)], fill=(40, 40, 60, a), width=max(1, round(0.4 * k)))
    elif name == "splash":
        for i in range(10):
            ph = (age * 1.2 + i / 10) % 1.0
            sx = x + ((i * 7) % 11 - 5) * 2.4 * k
            sy = y - (ph * 12 - ph * ph * 14) * k
            d.rectangle([sx, sy, sx + k, sy + k], fill=(120, 180, 240, int(255 * (1 - ph))))
    elif name == "zzz":
        for i in range(3):
            phase = (t * 0.5 + i / 3) % 1.0
            _zed(d, x + (4 + phase * 10) * k, y - 20 * k - phase * 20 * k, (2.5 + 2.5 * phase) * k,
                 int(255 * math.sin(math.pi * phase)), max(1, round(0.7 * k)))
    elif name == "leaves":
        for i in range(6):
            ph = (age * 0.7 + i / 6) % 1.0
            lx = x + ((i * 9) % 13 - 6) * 3 * k + math.sin(t * 3 + i) * 2 * k
            ly = y - 30 * k + ph * 30 * k
            d.ellipse([lx - k, ly - 0.6 * k, lx + k, ly + 0.6 * k], fill=(200, 120, 40, int(255 * (1 - ph * 0.6))))


def _weather(d, extras, w, h, k, t):
    """Snow, rain or bubbles falling over a place, every frame."""
    for i in range(40):
        if "snow" in extras:
            x = ((i * 53) % w + math.sin(t + i) * 3 * k) % w
            y = ((i * 37) * k + t * 8 * k) % h
            d.rectangle([x, y, x + k * 0.8, y + k * 0.8], fill=(255, 255, 255, 230))
        if "rain" in extras:
            x = (i * 61) % w
            y = ((i * 29) * k + t * 60 * k) % h
            d.line([(x, y), (x - k, y + 3 * k)], fill=(170, 200, 240, 200))
        if "bubbles" in extras and i < 14:
            x = (i * 71) % w + math.sin(t * 2 + i) * 2 * k
            y = h - ((i * 23) * k + t * 10 * k) % h
            d.ellipse([x - k, y - k, x + k, y + k], outline=(220, 240, 255, 220))


def _scrolled(strip, w, offset):
    W = strip.width
    o = int(offset) % W
    if o + w <= W:
        return strip.crop((o, 0, o + w, strip.height))
    out = Image.new("RGBA", (w, strip.height))
    out.paste(strip.crop((o, 0, W, strip.height)), (0, 0))
    out.paste(strip.crop((0, 0, w - (W - o), strip.height)), (W - o, 0))
    return out


def _heart(d, x, y, r, a):
    c = (232, 84, 104, a)
    d.ellipse([x - r, y - r * 0.6, x, y + r * 0.4], fill=c)
    d.ellipse([x, y - r * 0.6, x + r, y + r * 0.4], fill=c)
    d.polygon([(x - r * 0.95, y), (x + r * 0.95, y), (x, y + r * 1.2)], fill=c)


def _zed(d, x, y, s, a, w):
    c = (250, 250, 255, a)
    d.line([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], fill=c, width=w)


def dog_size(pet):
    """How large the dog is drawn: a puppy is about two thirds of a grown dog."""
    return 0.62 + 0.38 * pet.grown()


def where(pet, w, h):
    """Where the dog stands, in pixels from the left, and the share of the width that is."""
    k = h / 100
    if pet.act.name in brain.OUT:
        return w * 0.45, 0.45
    x = _x(pet.x, w, k)
    return x, x / w


def pixel(h):
    """How many screen pixels each pixel of the art takes, for a picture h pixels tall."""
    return max(1, round(h / (100 * ART_K)))


def frame(pet, now, t, w, h, moving):
    """The whole picture of this moment, as an RGB image w by h: drawn small and scaled up."""
    n = pixel(h)
    if n == 1:
        return _frame(pet, now, t, w, h, moving)
    small = _frame(pet, now, t, -(-w // n), -(-h // n), moving)
    return small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST).crop((0, 0, w, h))


def _frame(pet, now, t, w, h, moving):
    k = h / 100
    hour = time.localtime(now).tm_hour
    walking = pet.act.name in brain.OUT
    place = pet.act.data["thing"] if pet.act.name == "visit" else None
    if walking:
        go = pet.act.age(now) * 26 * k
        if place:
            spec = json.dumps(place, sort_keys=True)
            layers = [place_strip(spec, w, h, n) for n in ("sky", "far", "near")]
        else:
            layers = [park_strip(w, h, n) for n in ("sky", "hills", "trees")]
        im = _scrolled(layers[0], w, go * 0.1).convert("RGB")
        for strip, speed in zip(layers[1:], (0.35, 1.0)):
            part = _scrolled(strip, w, go * speed)
            im.paste(part, (0, 0), part)
    else:
        im = room(w, h, hour).copy()
    d = ImageDraw.Draw(im, "RGBA")
    if not walking:
        eating = pet.act.name in ("go-eat", "eat")
        full = 1.0 if pet.act.name == "go-eat" else max(0.0, 1 - pet.act.age(now) / pet.act.seconds) if eating else 0.0
        _bowl(d, w, k, full)

    s = dog_size(pet)
    q = k * s
    how = pet.act.data.get("how")
    if pet.act.name == "trick":
        pose, face = dog.trick_pose(pet.act.data["move"], how, pet.act.age(now), pet.act.seconds, t)
    elif pet.act.name == "do":
        pose, face = dog.learned_pose(pet.act.data["thing"], pet.act.age(now), t)
    else:
        carrying = pet.act.name == "fetch" and pet.act.data.get("stage") == "bring"
        pose, face = dog.pose_for(pet.act.name, pet.act.age(now), t, moving or walking, ball=carrying)
    layer, (ox, oy) = dog.draw(pose, face, q, pet.grown(), pet.seed % len(dog.COATS))
    if pet.face < 0:
        from PIL import ImageOps
        layer = ImageOps.mirror(layer)
        ox = dog.LAYER_W - ox
    px, _ = where(pet, w, h)
    lx, ly = round(px - ox * q), round(GROUND * k - dog.ORIGIN_Y * q)
    shadow_w = 17 * q * (0.7 if pose["roll"] else 1.0)
    lift = max(0.0, pose["lift"]) * q
    d.ellipse([px - shadow_w, GROUND * k - 2 * q + lift * 0.05, px + shadow_w, GROUND * k + 2 * q],
              fill=(40, 24, 10, max(30, int(70 - lift * 2))))
    if walking:                                       # the lead, up to your hand
        nx = px + 11 * q * pet.face                   # from the collar, behind the dog
        d.line([(nx, (GROUND - 24 * s) * k), (w, 18 * k)], fill=(170, 40, 40, 255), width=max(1, round(0.8 * k)))

    im.paste(layer, (lx, ly), layer)
    if pet.asleep() and abs(pet.x - brain.BED_X) < 0.03:
        front = bed_front(w, h)
        im.paste(front, (0, 0), front)

    if pet.ball and not walking:
        bx = _x(pet.ball[0], w, k)
        by = (GROUND - 2.3 - pet.ball[1] * 30) * k
        d.ellipse([bx - 2.4 * k, by - 2.4 * k, bx + 2.4 * k, by + 2.4 * k], fill=dog.BALL, outline=(150, 40, 30))

    head_x = px + 16 * q * pet.face
    head_y = (GROUND - 34 * s) * k
    if pet.asleep():
        for i in range(3):
            phase = (t * 0.5 + i / 3) % 1.0
            a = int(255 * math.sin(math.pi * phase))
            sz = (2.5 + 2.5 * phase) * k
            _zed(d, head_x + (4 + phase * 10) * k, head_y - phase * 22 * k, sz, a, max(1, round(0.7 * k)))
    if pet.bubble and pet.bubble[0] == "♥":
        age = now - pet.bubble[1]
        for i in range(2):
            ph = min(1.0, max(0.0, age / 1.2 - i * 0.25))
            if 0 < ph < 1:
                _heart(d, head_x + (i * 6 - 3) * k, head_y - ph * 16 * k, 2.4 * k, int(255 * (1 - ph)))

    if pet.act.name == "do" and pet.act.data["thing"]["effect"] != "none":
        _effect(d, pet.act.data["thing"]["effect"], px, GROUND * k, pet.act.age(now), k * s, t, pet.face)
    if place and place["extras"]:
        _weather(d, place["extras"], w, h, k, t)

    t_ = tint(hour)
    if t_ and not walking:
        im = ImageChops.multiply(im, _flat(w, h, t_))
    return im


@lru_cache(maxsize=4)
def _flat(w, h, colour):
    return Image.new("RGB", (w, h), colour)
