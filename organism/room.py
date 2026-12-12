"""The organism's room: a bare wall and floor, and whatever the organism has made of it.

frame() makes one picture of the moment, w by h pixels, in the same pixel art as the dog's room (mypet/scene.py):
drawn small and scaled up by a whole number, 100 units tall whatever its size, the wall meeting the floor at 60
and the organism standing at 88. The shell (wall and floor, as the organism has painted them) and each thing it has
made are drawn once and kept; each frame adds the organism (body.py), the matter it was fed, the little effects,
the hour's light, and the bubble its thought is written in (main.py writes the words).

Nothing here is the organism's to decide but what it made: a thing is the few plain shapes the language allows
(language.check_thing), and the paint is a colour of matter it held and a pattern from a short list. The room is
kept quieter than the organism: its paint is dulled, so what lives in it always stands out.
"""

import colorsys
import json
import math
import time
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageOps

from mypet import scene as art
from mypet.things import phase

from . import body
from . import language as lang
from .acts import Do
from .life import NEAR

GROUND, FLOOR, MARGIN = art.GROUND, art.FLOOR, art.MARGIN
PAPER = art.PAPER
BARE_WALL, BARE_FLOOR = (204, 200, 192), (148, 142, 134)      # the room before the organism paints it
DARK = (44, 40, 46)
STAND = 2.5                # units behind the organism's own line that a thing on the floor stands


def _x(share, w, k):
    return art._x(share, w, k)


def _shade(c, by):
    return tuple(max(0, min(255, round(v * (1 - by)))) for v in c)


def _lift(c, by):
    return tuple(max(0, min(255, round(v + (255 - v) * by))) for v in c)


def quiet(c):
    """A colour of matter as paint: duller and neither very dark nor very light, so the organism stands out."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, min(s, 0.42), max(0.34, min(0.84, v))))


def paints(wall, floor):
    """The wall's and the floor's colours, as the room is painted."""
    return (quiet(lang.rgb(wall["colour"])) if wall.get("colour") else BARE_WALL,
            quiet(lang.rgb(floor["colour"])) if floor.get("colour") else BARE_FLOOR)


# ------------------------------------------------------------------ the shell ----

@lru_cache(maxsize=6)
def shell(w, h, wall_json, floor_json):
    """The room with nothing in it: the wall and the floor, as painted."""
    wall, floor = json.loads(wall_json), json.loads(floor_json)
    k = h / 100
    cw, cf = paints(wall, floor)
    im = Image.new("RGB", (w, h), cw)
    d = ImageDraw.Draw(im)
    ink, top = _shade(cw, 0.1), _shade(cw, 0.05)
    d.rectangle([0, 0, w, 3 * k], fill=top)
    pattern = wall.get("pattern", "plain")
    if pattern == "bands":
        for y in range(10, FLOOR - 6, 12):
            d.rectangle([0, y * k, w, (y + 5) * k], fill=ink)
    elif pattern == "panel":
        d.rectangle([0, 40 * k, w, FLOOR * k], fill=_shade(cw, 0.07))
        for x in range(round(5 * k), w, max(4, round(9 * k))):
            d.line([(x, 42 * k), (x, 56 * k)], fill=_shade(cw, 0.16))
        d.rectangle([0, 39 * k, w, 41 * k], fill=_lift(cw, 0.3))
    elif pattern == "dots":
        step = max(4, round(8 * k))
        for j, y in enumerate(range(round(8 * k), round((FLOOR - 6) * k), step)):
            for x in range(round((3 + 4 * (j % 2)) * k), w, step):
                d.rectangle([x, y, x + max(1, round(k)), y + max(1, round(k))], fill=ink)
    elif pattern == "stripes":
        step = max(4, round(10 * k))
        for x in range(0, w, step):
            d.rectangle([x, 3 * k, x + step // 2 - 1, FLOOR * k], fill=ink)
    d.rectangle([0, (FLOOR - 3.5) * k, w, FLOOR * k], fill=_lift(cw, 0.22))          # a skirting, in every room
    d.line([(0, (FLOOR - 3.5) * k), (w, (FLOOR - 3.5) * k)], fill=_shade(cw, 0.18))

    d.rectangle([0, FLOOR * k, w, h], fill=cf)
    seam, lit = _shade(cf, 0.14), _lift(cf, 0.08)
    pattern = floor.get("pattern", "plain")
    rows = (FLOOR, 65, 71, 78, 87, 101)
    if pattern == "planks":
        for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
            d.rectangle([0, y0 * k, w, y1 * k], fill=(cf, lit)[i % 2])
            d.line([(0, y0 * k), (w, y0 * k)], fill=seam)
            for x in range(round(((i * 23) % 52) * k), w, round(52 * k)):
                d.line([(x, y0 * k), (x, y1 * k)], fill=seam)
    elif pattern == "tiles":
        for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
            wide = max(6, round((14 + 5 * i) * k))
            for j, x in enumerate(range(-wide // 2 * (i % 2), w, wide)):
                d.rectangle([x, y0 * k, x + wide - 1, y1 * k], fill=(cf, lit)[(i + j) % 2])
            d.line([(0, y0 * k), (w, y0 * k)], fill=seam)
    elif pattern == "moss":
        for i in range(max(20, w // 4)):
            x, y = (i * 53) % w, (FLOOR + 2 + (i * 29) % 38) * k
            d.line([(x, y), (x + round(k), y - 2 * k)], fill=(lit, seam)[i % 2])
    elif pattern == "sand":
        for i in range(max(40, w // 2)):
            x, y = (i * 37) % w, (FLOOR + 1 + (i * 17) % 39) * k
            d.point((x, y), fill=(lit, seam)[i % 2])
    else:
        d.rectangle([0, (FLOOR + 10) * k, w, h], fill=lit)
    d.rectangle([0, FLOOR * k, w, FLOOR * k + max(1, round(0.8 * k))], fill=_shade(cf, 0.3))
    return im


# ------------------------------------------------------------------- things ----

def _shape(d, s, ox, oy, k):
    """One shape of a thing, with its foot at (ox, oy): filled, with a darker edge and a lighter top."""
    c = lang.rgb(s["colour"])
    fill = _lift(c, 0.35) if s["lit"] else c
    edge = fill if s["lit"] else _shade(c, 0.45)
    cx, base = ox + s["x"] * k, oy - s["y"] * k
    x0, x1, y0, y1 = cx - s["w"] * k / 2, cx + s["w"] * k / 2, base - s["h"] * k, base
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)           # never thinner than a pixel, however small the picture

    def inner(by, y_to=y1):
        """The box drawn in by so much, or None if there is no room in it."""
        box = [x0 + by, y0 + by, x1 - by, y_to - by]
        return box if box[2] - box[0] >= 1 and box[3] - box[1] >= 1 else None

    p = s["p"]
    if p == "oval":
        d.ellipse([x0, y0, x1, y1], fill=fill, outline=edge)
        if inner(1):
            d.arc(inner(1), 200, 340, fill=_lift(fill, 0.25))
    elif p == "tri":
        d.polygon([(x0, y1), (x1, y1), (cx, y0)], fill=fill, outline=edge)
    elif p == "arc":                                    # an arch: the top half of a ring, open below
        low = y1 + (y1 - y0)
        thick = max(1, min(round(min(s["w"], s["h"]) * k * 0.22), int((x1 - x0) / 2), int(y1 - y0)))
        d.arc([x0, y0, x1, low], 180, 360, fill=fill, width=thick)
        d.arc([x0, y0, x1, low], 180, 360, fill=edge)
        if inner(thick, low):
            d.arc(inner(thick, low), 180, 360, fill=edge)
    elif p == "line":
        half = max(0.5, min(s["w"], 3.0) * k / 2)
        d.rectangle([cx - half, y0, cx + half, y1], fill=fill, outline=edge)
    else:
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=edge)
        if inner(1):
            d.line([(x0 + 1, y0 + 1), (x1 - 1, y0 + 1)], fill=_lift(fill, 0.25))


@lru_cache(maxsize=24)
def thing_pictures(spec_json, k):
    """A thing as two pictures, what is behind the organism and what is in front of it, each with where its foot
    is in it: ((back, front), (ox, oy)). front is None when nothing is."""
    spec = json.loads(spec_json)
    span = lang.SPAN["large"]
    size = (round((span * 2 + 4) * k), round((span * 2 + 4) * k))
    ox, oy = size[0] / 2, size[1] - 2 * k
    out = []
    for shapes in (spec["shapes"][:spec["front"]], spec["shapes"][spec["front"]:]):
        if not shapes:
            out.append(None)
            continue
        im = Image.new("RGBA", size, (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for s in shapes:
            _shape(d, s, ox, oy, k)
        out.append(im)
    return tuple(out), (ox, oy)


def thing_foot(thing, w, k):
    """Where a thing's foot is in the picture, in pixels."""
    x = _x(thing["x"], w, k)
    return (x, thing["y"] * k) if thing["on"] == "wall" else (x, (GROUND - STAND) * k)


def lights(o, w, k, anchors, px):
    """Where light comes from in the room, as (x, y, radius) in pixels: the shapes that shine, and its own glow."""
    out = []
    for t in o.things:
        fx, fy = thing_foot(t, w, k)
        lit = [s for s in t["shapes"] if s["lit"]]
        if t["use"] == "light" and not lit:
            lit = t["shapes"][-1:]
        out += [(fx + s["x"] * k, fy - (s["y"] + s["h"] / 2) * k, (16 + max(s["w"], s["h"])) * k) for s in lit]
    for dx, up, r in anchors.get("glows", ()):
        out.append((px + dx * k * o.face, (GROUND - up) * k, (10 + 2.5 * r) * k))
    return out


@lru_cache(maxsize=8)
def _light(w, h, when, pools):
    """What the hour does to the room, as a picture to multiply it by: it dims at dusk and at night, but for a
    pool round each light."""
    night = when == "night"
    im = Image.new("RGB", (w, h), (112, 120, 176) if night else (232, 204, 184))
    steps = ((150, 152, 196), (198, 188, 196), (244, 230, 210)) if night else ((240, 216, 196), (248, 230, 210),
                                                                               (255, 244, 228))
    seam = max(2, round(h / 70))
    for share, c in zip((1.0, 0.68, 0.4), steps):
        for x, y, r in pools:
            art._dithered_ellipse(im, [x - r * share, y - r * share * 0.8, x + r * share, y + r * share * 0.8], c, seam)
    return im


# ------------------------------------------------------------------ effects ----

def _mote(d, x, y, k, colour, t):
    """A mote of matter: a small diamond in its colour, with a glint that comes and goes."""
    c, r = lang.rgb(colour), max(1.5, 1.3 * k)
    d.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], fill=c, outline=_shade(c, 0.4))
    if math.sin(t * 5 + x) > 0.6:
        d.point((x - r * 0.3, y - r * 0.3), fill=(255, 255, 255))


def _ring(d, x, y, ph, k, colour):
    """A ring spreading out and fading, ph of the way through."""
    if 0 <= ph < 1:
        r = (4 + 22 * ph) * k
        d.ellipse([x - r, y - r * 0.55, x + r, y + r * 0.55], outline=colour + (int(230 * (1 - ph)),),
                  width=max(1, round(0.6 * k)))


def effect(d, name, x, y, age, k, t, colour=(240, 232, 214)):
    """A little effect round the organism at (x, y), its foot: one of language.EFFECTS, or one the room shows of
    itself (gathering, bloom, touch, sound, unmake, rest)."""
    if name == "dust":
        for i in range(8):
            ph = (age * 1.4 + i / 8) % 1.0
            d.rectangle([x + ((i * 7) % 11 - 5) * 2.2 * k, y - ph * 9 * k, x + ((i * 7) % 11 - 5) * 2.2 * k + k,
                         y - ph * 9 * k + k], fill=(150, 140, 126, int(220 * (1 - ph))))
    elif name == "sparks":
        for i in range(6):
            ph = (t * 1.6 + i / 6) % 1.0
            sx, sy = x + ((i * 7) % 15 - 7) * 2 * k, y - (10 + (i * 5) % 16) * k
            a = int(255 * math.sin(math.pi * ph))
            d.line([(sx - k, sy), (sx + k, sy)], fill=colour + (a,))
            d.line([(sx, sy - k), (sx, sy + k)], fill=colour + (a,))
    elif name == "rings":
        for i in range(2):
            _ring(d, x, y - 9 * k, (age * 0.7 + i / 2) % 1.0, k, colour)
    elif name in ("touch", "sound"):                    # touched; or a sound in the air above it
        _ring(d, x, y - (24 if name == "sound" else 9) * k, age / 0.9, k, colour)
    elif name == "drips":
        for i in range(6):
            ph = (age * 1.1 + i / 6) % 1.0
            sx = x + ((i * 7) % 11 - 5) * 2.4 * k
            d.rectangle([sx, y - (18 - ph * 18) * k, sx + k, y - (18 - ph * 18) * k + 1.6 * k],
                        fill=(126, 176, 226, int(255 * (1 - ph * 0.5))))
    elif name == "motes":
        for i in range(7):
            ph = (age * 0.5 + i / 7) % 1.0
            sx = x + ((i * 9) % 13 - 6) * 3 * k + math.sin(t * 2 + i) * 2 * k
            d.rectangle([sx, y - (4 + ph * 26) * k, sx + k, y - (4 + ph * 26) * k + k],
                        fill=colour + (int(255 * math.sin(math.pi * ph)),))
    elif name == "gathering":                           # matter drawn in from all round, faster as it goes on
        n, rate = 12, 0.5 + min(1.5, age / 30)
        for i in range(n):
            ph = (age * rate + i / n) % 1.0
            ang = i * 2.399 + age * 0.4
            r = (34 * (1 - ph) + 3) * k
            sx, sy = x + math.cos(ang) * r, y - 8 * k - abs(math.sin(ang)) * r * 0.7
            d.rectangle([sx, sy, sx + k, sy + k], fill=colour + (int(90 + 165 * ph),))
    elif name == "bloom":                               # the moment a making appears: a ring going out, and sparks
        ph = min(1.0, age / 1.2)
        r = (6 + 34 * ph) * k
        d.ellipse([x - r, y - 10 * k - r * 0.7, x + r, y - 10 * k + r * 0.7], outline=(255, 250, 232, int(255 * (1 - ph))),
                  width=max(1, round(k)))
        effect(d, "sparks", x, y, age, k, t * 2, colour)
    elif name == "unmake":
        for i in range(10):
            ph = min(1.0, age / 1.4)
            sx = x + ((i * 7) % 13 - 6) * 2 * k
            d.rectangle([sx, y - (16 - 16 * ph) * k, sx + k, y - (16 - 16 * ph) * k + k],
                        fill=(120, 116, 110, int(255 * (1 - ph))))
    elif name == "rest":
        art._effect(d, "zzz", x, y, age, k, t)


# ---------------------------------------------------------------- the picture ----

def where(o, w, h):
    """Where the organism is, in pixels from the left, and the share of the width that is."""
    x = _x(o.x, w, h / 100)
    return x, x / w


def head(o, w, h):
    """About where the top of the organism is, in pixels: what its thoughts point at."""
    k = h / 100
    px, _ = where(o, w, h)
    dx, up = getattr(o, "_anchors", {}).get("top", (0.0, o.body["h"] + 2))
    return px + dx * k * o.face, (GROUND - up) * k


def frame(o, now, t, w, h, bubble=None):
    """The whole picture of this moment, as an RGB image w by h: drawn small and scaled up."""
    n = art.pixel(h)
    if n == 1:
        return _frame(o, now, t, w, h, bubble)
    small = _frame(o, now, t, -(-w // n), -(-h // n), bubble)
    return small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST).crop((0, 0, w, h))


def _things(im, o, w, k, front):
    for thing in o.things:
        (back, fore), (ox, oy) = thing_pictures(json.dumps(thing, sort_keys=True), k)
        pic = fore if front else back
        if pic is None or (front and thing["on"] == "wall"):
            continue
        fx, fy = thing_foot(thing, w, k)
        if not front and thing["on"] == "floor":
            span = max((abs(s["x"]) + s["w"] / 2 for s in thing["shapes"]), default=4)
            art._shadow(ImageDraw.Draw(im, "RGBA"), fx, fy + 0.4 * k, span * k, max(1.0, 1.4 * k), 50)
        im.paste(pic, (round(fx - ox), round(fy - oy)), pic)


def _frame(o, now, t, w, h, bubble=None):
    k = h / 100
    wall_json, floor_json = json.dumps(o.wall, sort_keys=True), json.dumps(o.floor, sort_keys=True)
    im = shell(w, h, wall_json, floor_json).copy()
    _things(im, o, w, k, front=False)
    d = ImageDraw.Draw(im, "RGBA")

    px, _ = where(o, w, h)
    act, age = o.act, o.act.age(now)
    speed = o.grants()["speed"]
    moving = o.moving()
    pace = max(0.3, min(1.0, abs(o.v) / speed)) if moving and speed else 0.0
    pose = body.pose_for(o.spec(), act.name, age, t, moving, pace, act.data)
    layer, anchors = body.draw(o.spec(), pose, k, against=paints(o.wall, o.floor))
    o._anchors = anchors
    if o.face < 0:
        layer = ImageOps.mirror(layer)
    lift = anchors.get("lift", 0.0)
    far = 1 / (1 + lift / 20)
    art._shadow(d, px, (GROUND + 0.3) * k, max(3.0, anchors["half_w"]) * k * far, max(1.0, 1.6 * k * far), int(64 * far))
    ox = body.ORIGIN_X if o.face > 0 else body.LAYER_W - body.ORIGIN_X
    im.paste(layer, (round(px - ox * k), round(GROUND * k - body.ORIGIN_Y * k)), layer)
    _things(im, o, w, k, front=True)
    d = ImageDraw.Draw(im, "RGBA")

    for m in o.motes:                                   # what it was fed: falling, then lying where it fell
        fall = min(1.0, (now - m["at"]) / 0.8)
        _mote(d, _x(m["x"], w, k), (GROUND - 1.5 - 70 * (1 - fall) ** 2) * k, k, m["colour"], t)
    foot = (px, GROUND * k)
    glow = _lift(lang.rgb(o.body["skin"]), 0.6)
    if act.name == Do.MAKE:
        effect(d, "gathering", *foot, age, k, t, glow)
    elif act.name == Do.GATHER:
        effect(d, "motes", *foot, age, k, t, glow)
    elif act.name == Do.DO:
        effect(d, act.data["ability"]["effect"], *foot, age, k, t, glow)
    elif o.asleep():
        effect(d, "rest", px, (GROUND - anchors.get("height", 8) + 17) * k, age, k, t)     # just over its top
    if o.flash:
        effect(d, o.flash[0], *foot, now - o.flash[1], k, t, glow)

    when = phase(time.localtime(now).tm_hour)
    if when != "day":
        pools = tuple((round(x / 4) * 4, round(y / 4) * 4, round(r)) for x, y, r in lights(o, w, k, anchors, px))
        im = ImageChops.multiply(im, _light(w, h, when, pools))
        d = ImageDraw.Draw(im, "RGBA")
    if bubble:
        art._bubble(d, bubble, w, h, k)
    return im
