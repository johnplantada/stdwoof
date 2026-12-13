"""The organism's room: a bare wall and floor, and whatever the organism has made of it.

frame() makes one picture of the moment, w by h pixels, in the same pixel art as the dog's room (mypet/scene.py):
drawn small and scaled up by a whole number. The room is 100 units tall, the wall meeting the floor at 60 and the
middle of its floor at 88: the organism stands anywhere from 64 by the wall to 96 at the front. What does not move
behind it (the backdrop: the wall or an open sky, the ground, and its still scenery) and each thing and piece it has
made are drawn once and kept; each frame adds what moves (a thing that sways, bobs or flickers, scenery that drifts),
the organism (body.py), the matter it was fed, the little effects, the air, the hour's light, and the bubble its
thought is written in (main.py writes the words). A room made before shapes could turn, move or be scenery is drawn
by the same code it always was, to the same pixels.

The picture closes in on what there is to see (aim): a small organism in a bare room is shown large, and the view
draws back as it grows and as it hangs things on its wall. Closed in, the bottom of the room is what is seen: the
floor stays where it is and the top of the wall is left out. Places across the room are shares of its width, so
its things keep their places from side to side. The line the organism goes along (and what it was fed, which lies
on it) is drawn in from each end of the room as far as its own breadth needs, so that none of it is past the side
of the picture (stands); at a moment it reaches further than that, a narrow body is moved in for the moment. Two
things may still be cut at the side: a broad body, which is kept in only so far, and a large thing put at the very
end of the room. The view is the game's, not the organism's: nothing of it is saved.

Its wall may be open: a sky, a dark or a deep, its colour high up shading to another where the ground begins. Then
at least SKY of what is seen is sky, and the ground begins lower as the view closes in. Scenery is placed in what is
seen and sized to fit it: far off and in the sky (under an open wall only: a wall hides them), hanging overhead, on
the ground behind it, or along the bottom in front of it. A thing hung on the wall is slid down into what is seen,
so it never shrinks the organism; with no wall it hangs in the air over where the ground begins. One of the first
shapes, plain, hangs where it always did, so a room made before looks as it did. Nothing of where things are
drawn is saved; it is the view's.

Nothing here is the organism's to decide but what it made: a thing or a piece of scenery is the shapes the language
allows (language.check_thing, check_scenery), and the paint is a colour of matter it held and a pattern from a
short list. A wall is kept quieter than the organism: its paint is dulled, so what lives in it always stands out;
a sky may be bolder. What shines in its scenery shines at night only to be looked at: only a thing made to give
light, or its own glow, is light in its life.
"""

import colorsys
import json
import math
import time
import zlib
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
MOST = 2.4                 # the nearest the view closes in: the room is drawn this many times its plain size
WIDE = 90.0                # units of the room's width always in the picture, so that its things do not pile up
AIR = 6.0                  # units kept clear over the highest the organism is measured to come
EASE = 1.6                 # seconds the view takes to ease to a new zoom
KEPT_IN = 0.1              # the most of its way across the room that a broad body is kept in from each end
NARROW = 0.4               # a body narrower than this share of the picture is never let past its side
SET_DOWN = 30.0            # units a second it comes down at, when what held it in the air is cut short
SKY = 0.35                 # under an open wall, at least this share of what is seen is sky
LEAST = {"far": 0.2, "sky": 0.3, "top": 0.3}       # the smallest a piece is drawn to fit what is seen of its place
EASING_STEP, STEP = 4, 20  # scenery is drawn at k to the nearest 1/STEP, or 1/EASING_STEP while the view eases
HALOS, POOLS = 6, 36       # pools of light at night from scenery, and from things, at most
BACK = 64.0                # where feet stand against the wall (z 0), in units down the room: the one knob for the view
FRONT = 96.0               # where feet stand at the front edge (z 1)
SCALED = True              # whether what is nearer is drawn larger, in steps of a tenth (see size)
ALOFT = 2.0                # units off the floor over which it is up in the air, not standing at what it is by
STEPS = (0.0, 0.125, 0.375, 0.625, 0.875, 1.0)      # each end of the floor, and every z where size() steps up


def feet(z, back=BACK):
    """The line a place on the floor is drawn on, in units down the room: back at the wall, GROUND on the old line,
    FRONT at the front edge."""
    if z == lang.LINE:
        return GROUND
    if z < lang.LINE:
        return back + z / lang.LINE * (GROUND - back)
    return GROUND + (z - lang.LINE) / (1 - lang.LINE) * (FRONT - GROUND)


def back_of(wall, he):
    """Where feet stand at the back of the floor: BACK in front of a wall; with no wall, a little in front of where
    the ground begins (he), if that is lower. Never as far forward as the old line."""
    back = max(BACK, he + 3.0) if wall.get("kind") == "open" else BACK
    return min(GROUND - 4.0, back)


def _back(o):
    """The back of the floor as the last frame drew it, or as the view's first look would."""
    return getattr(o, "_back", None) or back_of(o.wall, view(o.wall, 0.0)[0])


def size(z):
    """How large what stands at a place on the floor is drawn (lang.near), or 1 if SCALED is off."""
    return lang.near(z) if SCALED else 1.0


def _ko(o, k):
    """Pixels a unit the organism is drawn at, where it stands: larger nearer, but never past body.PIXEL for that."""
    return min(k * size(o.z), max(k, body.PIXEL))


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


def aired(c):
    """A colour of matter as a sky or open ground: it may be bolder and darker than paint on a wall."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c))
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, min(s, 0.62), max(0.12, min(0.9, v))))


def toned(name, tone=0):
    """A colour of matter, each step of tone 22% paler (up) or darker (down)."""
    c = lang.rgb(name)
    return _lift(c, 0.22 * tone) if tone > 0 else _shade(c, -0.22 * tone) if tone < 0 else c


def mix(a, b, by):
    return tuple(round(x + (y - x) * by) for x, y in zip(a, b))


def paints(wall, floor):
    """The room's colours, as it is painted: (behind it high up, behind it low down, the ground)."""
    open_ = wall.get("kind") == "open"
    if not wall.get("colour"):
        high = low = BARE_WALL
    elif open_:
        high = aired(toned(wall["colour"], wall.get("tone", 0)))
        low = aired(toned(wall["low"], wall.get("low_tone", 0)))
    else:
        high = low = quiet(toned(wall["colour"], wall.get("tone", 0)))
    if not floor.get("colour"):
        return high, low, BARE_FLOOR
    return high, low, (aired if open_ else quiet)(toned(floor["colour"], floor.get("tone", 0)))


# ------------------------------------------------------------------ the shell ----

def view(wall, topu):
    """Where the ground begins in a picture whose top is topu units down the room, and how far down what hangs
    overhead may come, in units. Under an open wall at least SKY of what is seen is sky."""
    seen = 100 - topu
    if wall.get("kind") == "open":
        he = min(80.0, max(float(wall.get("horizon", FLOOR)), topu + SKY * seen))
        return he, he
    return float(FLOOR), max(float(FLOOR), topu + SKY * seen)


def shell(w, h, wall_json, floor_json):
    """The room with nothing in it, as it always was: the wall and the floor, as painted."""
    wall, floor = json.loads(wall_json), json.loads(floor_json)
    high, _, ground = paints(wall, floor)
    im = Image.new("RGB", (w, h), high)
    draw_wall(im, w, h / 100, high, wall.get("pattern", "plain"))
    draw_ground(im, w, h / 100, ground, floor.get("pattern", "plain"), FLOOR, _shade(high, 0.12))
    return im


@lru_cache(maxsize=6)
def backdrop(w, h, seen, wall_json, floor_json, still_json, step=STEP):
    """Everything behind the organism that does not move, for a picture whose bottom seen rows are seen: the wall,
    or the sky and what is far off; the ground from where it begins; the still scenery behind the first piece that
    moves (see _frame). With a wall and nothing round it, it is the shell."""
    wall, floor, still = json.loads(wall_json), json.loads(floor_json), json.loads(still_json)
    k, top = h / 100, h - seen
    he, low = view(wall, top / k)
    c_high, c_low, c_ground = paints(wall, floor)
    im = Image.new("RGB", (w, h), c_high)
    open_ = wall.get("kind") == "open"
    if open_:
        art._bands(im, [0, top, w - 1, max(top + 2, round(he * k))], c_high, c_low, 6, seam=max(2.0, 1.5 * k))
        for place in ("sky", "far"):
            for sc in sorted((s for s in still if s["place"] == place),
                             key=lambda s: -s["deep"] if place == "far" else s["deep"]):
                paste_piece(im, sc, w, k, top / k, he, low, c_low, 0.0, step=step)
    else:
        draw_wall(im, w, k, c_high, wall.get("pattern", "plain"))
    draw_ground(im, w, k, c_ground, floor.get("pattern", "plain"), he, c_low if open_ else _shade(c_high, 0.12))
    for sc in sorted((s for s in still if s["place"] == "ground"), key=lambda s: -s["deep"]):
        paste_piece(im, sc, w, k, top / k, he, low, c_low, 0.0, step=step)
    for sc in (s for s in still if s["place"] == "top"):
        paste_piece(im, sc, w, k, top / k, he, low, c_low, 0.0, step=step)
    return im


def draw_wall(im, w, k, cw, pattern):
    """A wall of colour cw down to the floor's seam at FLOOR, with its pattern and a skirting."""
    d = ImageDraw.Draw(im)
    ink, top = _shade(cw, 0.1), _shade(cw, 0.05)
    d.rectangle([0, 0, w, 3 * k], fill=top)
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


def draw_ground(im, w, k, cf, pattern, top, under):
    """The ground of colour cf from top units down to the bottom, with its pattern: the floor's rows, from the seam
    at FLOOR to the bottom, are fitted between the two. Water shades from pale to deep; a void is no ground at
    all, only under going on down."""
    d, h = ImageDraw.Draw(im), im.height
    m = (lambda y: y * k) if top == FLOOR else (lambda y: (top + (y - FLOOR) * (100 - top) / (100 - FLOOR)) * k)
    if pattern == "void":
        d.rectangle([0, m(FLOOR), w, h], fill=under)
        return
    d.rectangle([0, m(FLOOR), w, h], fill=cf)
    seam, lit = _shade(cf, 0.14), _lift(cf, 0.08)
    rows = (FLOOR, 65, 71, 78, 87, 101)
    if pattern == "water":
        for i, f in enumerate((0.0, 0.14, 0.32, 0.56, 0.8)):
            d.rectangle([0, m(FLOOR + 40 * f), w, h], fill=mix(_lift(cf, 0.3), _shade(cf, 0.25), i / 4))
        d.line([(0, m(FLOOR)), (w, m(FLOOR))], fill=_lift(cf, 0.45))
        return
    if pattern == "planks":
        for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
            d.rectangle([0, m(y0), w, m(y1)], fill=(cf, lit)[i % 2])
            d.line([(0, m(y0)), (w, m(y0))], fill=seam)
            for x in range(round(((i * 23) % 52) * k), w, round(52 * k)):
                d.line([(x, m(y0)), (x, m(y1))], fill=seam)
    elif pattern == "tiles":
        for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
            wide = max(6, round((14 + 5 * i) * k))
            for j, x in enumerate(range(-wide // 2 * (i % 2), w, wide)):
                d.rectangle([x, m(y0), x + wide - 1, m(y1)], fill=(cf, lit)[(i + j) % 2])
            d.line([(0, m(y0)), (w, m(y0))], fill=seam)
    elif pattern == "moss":
        for i in range(max(20, w // 4)):
            x, y = (i * 53) % w, m(FLOOR + 2 + (i * 29) % 38)
            d.line([(x, y), (x + round(k), y - 2 * k)], fill=(lit, seam)[i % 2])
    elif pattern == "sand":
        for i in range(max(40, w // 2)):
            x, y = (i * 37) % w, m(FLOOR + 1 + (i * 17) % 39)
            d.point((x, y), fill=(lit, seam)[i % 2])
    else:
        d.rectangle([0, m(FLOOR + 10), w, h], fill=lit)
    d.rectangle([0, m(FLOOR), w, m(FLOOR) + max(1, round(0.8 * k))], fill=_shade(cf, 0.3))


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


def _old_pictures(spec, k):
    """A thing of the first shapes as it was always drawn: each half on a canvas 84 units square, and where its
    foot is in it."""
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
    return out, (ox, oy)


# Every other shape, and every shape of a thing that moves, is an outline in its own box w by h (u from -0.5 to 0.5
# across, v from 0 to 1 up), turned about its middle and drawn at whole pixels. Nothing in it is chance: what is
# uneven (a blob, a ridge) is worked out from the shape's own numbers.

def _h(seed, i, j=0):
    """A number from 0 to 1 that is always the same for the same seed, i and j."""
    return (zlib.crc32(f"{seed}:{i}:{j}".encode()) & 0xFFFFFF) / 2 ** 24


def seed_of(spec):
    """What a making's motion and copies are worked out from: its data, but not its name or id."""
    return zlib.crc32(json.dumps({k: v for k, v in spec.items() if k not in ("id", "name", "z")},
                                 sort_keys=True).encode())


def _ell(cx, cy, rx, ry, a0=0, a1=360, n=20):
    angles = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + (0 if a1 - a0 == 360 else 1))]
    return [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in angles]


def _outline(s, fine):
    """A shape in its own box: (its outline to fill, or None; the line it is stroked along and how thick, as a
    share of its lesser side, or None). fine is how many corners a round one has."""
    p, seed = s["p"], f"{s['w']}:{s['h']}:{s['x']}"
    if p == "oval":
        return _ell(0, 0.5, 0.5, 0.5, n=fine), None
    if p == "tri":
        return [(-0.5, 0), (0.5, 0), (0, 1)], None
    if p == "dome":
        return _ell(0, 0, 0.5, 1, 0, 180, fine // 2), None
    if p == "drop":
        return [(0, 1)] + _ell(0, 0.36, 0.5, 0.36, 150, 390, fine // 2), None
    if p == "star":
        return [(0.5 * (1 if i % 2 == 0 else 0.42) * math.sin(math.pi * i / 5),
                 0.5 + 0.5 * (1 if i % 2 == 0 else 0.42) * math.cos(math.pi * i / 5)) for i in range(10)], None
    if p == "blob":                                     # uneven, then stretched to its box, so it sits on its foot
        pts = [((0.78 + 0.22 * _h(seed, i)) * math.cos(math.pi * i / 6),
                (0.78 + 0.22 * _h(seed, i, 1)) * math.sin(math.pi * i / 6)) for i in range(12)]
        us, vs = [u for u, _ in pts], [v for _, v in pts]
        return [((u - min(us)) / (max(us) - min(us)) - 0.5, (v - min(vs)) / (max(vs) - min(vs))) for u, v in pts], None
    if p == "ridge":                                    # an uneven skyline, as high at both ends, filled below
        return ([(-0.5, 0)] + [(-0.5 + i / 8, 0.5 if i in (0, 8) else 0.35 + 0.65 * _h(seed, i, 2)) for i in range(9)]
                + [(0.5, 0)]), None
    if p == "line":
        half = min(s["w"], 3.0) / s["w"] / 2
        return [(-half, 0), (half, 0), (half, 1), (-half, 1)], None
    if p == "arc":
        return None, (_ell(0, 0, 0.39, 0.89, 0, 180, fine // 2), 0.22)
    if p == "ring":
        e = _ell(0, 0.5, 0.41, 0.41, n=fine)
        return None, (e + e[:1], 0.18)
    if p == "poly":
        return [(a - 0.5, b) for a, b in zip(s["pts"][::2], s["pts"][1::2])], None
    return [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)], None


def draw_shape(d, s, ox, oy, k, paint=None, unlit=False, only_lit=False):
    """One shape, and each copy in its row, with its foot at (ox, oy): filled, with a darker edge, and a lighter top
    on an upright oval or rect, as the first shapes have. What shines is paler, with no edge. paint, if given, is
    done to every colour (far off, or nearer than the organism). A shape too thin for an edge has none."""
    if only_lit and not s["lit"]:
        return
    lit = s["lit"] and not unlit
    c = toned(s["colour"], s.get("tone", 0))
    fill = _lift(c, 0.35) if lit else c
    fill = paint(fill) if paint else fill
    thin = min(s["w"], s["h"]) * k < 3.5
    edge = fill if lit or thin else _shade(fill, 0.25 if paint else 0.45)
    fill_pts, stroke = _outline(s, max(16, min(96, round((s["w"] + s["h"]) * k / 2))))
    a = math.radians(s.get("turn", 0))
    ca, sa, hh = math.cos(a), math.sin(a), lang.half(s)[1]
    for i in range(s.get("n", 1)):
        cx, mid = s["x"] + i * s.get("dx", 0.0), s["y"] + hh + i * s.get("dy", 0.0)

        def at(u, v):
            x, y = u * s["w"], (v - 0.5) * s["h"]
            return round(ox + (cx + x * ca - y * sa) * k), round(oy - (mid + x * sa + y * ca) * k)

        if stroke:
            line, thick = stroke
            d.line([at(u, v) for u, v in line], fill=fill, width=max(1, round(thick * min(s["w"], s["h"]) * k)),
                   joint="curve")
            continue
        pts = [at(u, v) for u, v in fill_pts]
        if s["p"] == "ridge":
            d.polygon(pts, fill=fill)
            d.line(pts[1:-1], fill=edge)
        else:
            d.polygon(pts, fill=fill, outline=edge)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        upright = s["p"] in ("rect", "oval") and not s.get("turn") and not thin
        if upright and max(xs) - min(xs) > 2 and max(ys) - min(ys) > 2:
            box = [min(xs) + 1, min(ys) + 1, max(xs) - 1, max(ys) - 1]
            if s["p"] == "oval":
                d.arc(box, 200, 340, fill=_lift(fill, 0.25))
            else:
                d.line([(box[0], box[1]), (box[2], box[1])], fill=_lift(fill, 0.25))


def _picture(shapes, k, box=None, paint=None, lean=0, sway=False, hung=False, unlit=False, only_lit=False):
    """Some shapes as one picture cut to the box of box (or of their own), and where their foot is in it:
    (picture, (ox, oy)). One that sways has room at its sides to lean by lean (-1, 0 or 1): its rows are moved by
    whole pixels, none at its foot (or, hung, at its top), its tip 2 pixels at most."""
    left = right = up = 2.0
    for s in box or shapes:
        l, r, _, t = lang.extent(s)
        left, right, up = max(left, 1 - l), max(right, r + 1), max(up, t + 1)
    shear = min(0.12, 2.0 / max(1.0, (up - 1) * k)) if sway else 0.0
    pad = math.ceil(shear * (up - 1) * k) + 1 if sway else 0
    size = (max(1, math.ceil((left + right) * k) + 2 * pad), max(1, math.ceil((up + 1) * k)))
    ox, oy = round(left * k) + pad, round(up * k)
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for s in shapes:
        draw_shape(d, s, ox, oy, k, paint, unlit, only_lit)
    if lean:
        pivot = oy - (up - 1) * k if hung else oy
        im = im.transform(im.size, Image.Transform.AFFINE, (1, lean * shear, -lean * shear * pivot, 0, 1, 0),
                          Image.Resampling.NEAREST)
    return im, (ox, oy)


def is_old(thing):
    """Whether a thing is drawn as it always was: it does not move, and has only the first shapes, plain."""
    return "moves" not in thing and all(s["p"] in lang.OLD_PRIMS and not ({"tone", "turn", "n"} & set(s))
                                        for s in thing["shapes"])


@lru_cache(maxsize=96)
def thing_pictures(spec_json, k, lean=0, unlit=False):
    """A thing as two pictures, what is behind the organism and what is in front of it, and where its foot is:
    ((back, front), (ox, oy)). Each is (a picture, where its corner is from the foot's place) or None. An old
    thing is its picture as it always was, cut to its box, so it lands on the same pixels; a new one is drawn
    cut to its box, both halves in one box, so they share one foot."""
    spec = json.loads(spec_json)
    if is_old(spec):
        pics, foot = _old_pictures(spec, k)
        return tuple(None if im is None or not im.getbbox() else (im.crop(im.getbbox()), im.getbbox()[:2])
                     for im in pics), foot
    out, foot = [], (0, 0)
    for shapes in (spec["shapes"][:spec["front"]], spec["shapes"][spec["front"]:]):
        if shapes:
            im, foot = _picture(shapes, k, spec["shapes"], None, lean, spec.get("moves") == "sways",
                                spec["on"] == "wall", unlit)
            out.append((im, (0, 0)))
        else:
            out.append(None)
    return tuple(out), foot


def moved(moves, seed, i, t, k):
    """How a copy of something that moves is drawn at the clock t: (pixels it is raised by, its lean, whether
    what shines in it is out). Each copy is out of step with the others."""
    ph = _h(seed, i, 9)
    if moves == "sways":
        return 0, (0, 1, 0, -1)[int(t / 0.8 + 4 * ph) % 4], False
    if moves == "bobs":
        return round((0.6 + 0.6 * math.sin(2 * math.pi * (t / 2.6 + ph))) * k), 0, False
    if moves == "flickers":
        return 0, 0, _h(seed, int(3 * t + 7 * ph), i) < 0.3
    return 0, 0, False


def hangs(wall):
    """The lowest a thing on the wall is slid down to, in units: over the skirting, or with no wall, over where the
    ground begins."""
    return min(56.0, wall.get("horizon", FLOOR) - 2.0) if wall.get("kind") == "open" else 56.0


def thing_foot(thing, w, k, topu=0.0, lowest=56.0, back=BACK):
    """Where a thing's foot is in the picture, in pixels, when the top of what is seen is topu units down the room.
    One on the floor stands STAND behind where it is used from (feet, with back the back of the floor). One on the
    wall is slid down into what is seen, to lowest at most (see hangs); one of the first shapes, plain (is_old),
    hangs where it always did, so a room made before looks as it did."""
    x = _x(thing["x"], w, k)
    if thing["on"] != "wall":
        return x, (feet(lang.z_of(thing), back) - STAND) * k
    if is_old(thing):
        return x, thing["y"] * k
    return x, min(lowest, max(thing["y"], topu + lang.top_of(thing["shapes"]) + 2)) * k


def _pool(fx, fy, s, k):
    if "turn" not in s and "n" not in s:
        return fx + s["x"] * k, fy - (s["y"] + s["h"] / 2) * k, (16 + max(s["w"], s["h"])) * k
    left, right, bottom, top = lang.extent(s)
    return fx + (left + right) / 2 * k, fy - (bottom + top) / 2 * k, (16 + max(right - left, top - bottom)) * k


def lights(o, w, k, anchors, px, topu=0.0, halos=(), back=BACK):
    """Where light comes from in the room, as (x, y, radius) in pixels: the shapes of things that shine (the
    largest POOLS of them), the halos round what shines in its scenery, and its own glow. back is the back of the
    floor (back_of)."""
    out = []
    for t in o.things:
        fx, fy = thing_foot(t, w, k, topu, hangs(o.wall), back)
        lit = [s for s in t["shapes"] if s["lit"]]
        if t["use"] == "light" and not lit:
            lit = t["shapes"][-1:]
        kt = k * size(lang.z_of(t)) if t["on"] == "floor" else k
        out += [_pool(fx, fy, s, kt) for s in lit]
    if len(out) > POOLS:
        out = sorted(out, key=lambda p: -p[2])[:POOLS]
    out += list(halos)
    ko, line = _ko(o, k), feet(o.z, back)
    for dx, up, r in anchors.get("glows", ()):
        if ko == k:                                     # on its old line, to the same pixels as ever
            out.append((px + dx * k * o.face, (line - up) * k, (10 + 2.5 * r) * k))
        else:
            out.append((px + dx * ko * o.face, line * k - up * ko, (10 + 2.5 * r) * ko))
    return out


# ------------------------------------------------------------------ scenery ----
# Each piece is placed in what is seen, and sized to fit it, so it never draws the view back. Far off and the sky
# are behind an open wall only, over where the ground begins (he); what hangs overhead comes down to low at most.

@lru_cache(maxsize=384)
def piece_picture(shapes_json, k, hung=False, paint=None, lean=0, unlit=False, only_lit=False, mirrored=False):
    """A piece's shapes as one picture, and where its foot is in it: hung flips it top to bottom, mirrored side to
    side. paint is ("haze", colour, by) to mix it toward the colour where the ground begins, or ("dark", by)."""
    tint = None
    if paint and paint[0] == "haze":
        tint = lambda c: mix(c, paint[1], paint[2])     # noqa: E731
    elif paint:
        tint = lambda c: _shade(c, paint[1])            # noqa: E731
    im, (ox, oy) = _picture(json.loads(shapes_json), k, None, tint, lean, lean != 0, False, unlit, only_lit)
    if hung:
        im, oy = ImageOps.flip(im), im.height - 1 - oy
    if mirrored:
        im, ox = ImageOps.mirror(im), im.width - ox
    return im, (ox, oy)


def _step(v, least):
    return max(least, min(1.0, math.floor(v * 20) / 20))


def copies_at(sc, t, w, k, topu, he, low):
    """Each copy of a piece at the clock t, as (i, x, foot, size, mirrored): x and foot in pixels, size against
    its own. topu is the top of what is seen, he where the ground begins, low how far down what hangs may come."""
    seed, n, place = seed_of(sc), sc["copies"], sc["place"]
    ex = [lang.extent(s) for s in sc["shapes"]]
    high, halfw = max(e[3] for e in ex), (max(e[1] for e in ex) - min(e[0] for e in ex)) / 2
    out = []
    for i in range(n):
        share = sc["x"] + sc["spread"] * ((i + 0.5) / n - 0.5 + sc["loose"] * (_h(seed, i, 1) - 0.5) / n)
        size = (1.0, 0.85, 0.7)[min(2, int(3 * sc["loose"] * _h(seed, i, 2)))]
        chance = _h(seed, i, 4)
        if place == "sky":
            size *= _step((he - topu - 1) / (high * size), LEAST["sky"])
            foot = he - (0.1 + 0.8 * sc["deep"] + 0.3 * sc["loose"] * (chance - 0.5)) * (he - topu)
            foot = min(he, max(foot, topu + high * size + 1))
        elif place == "far":
            size *= _step((he - topu - 1) / (high * size), LEAST["far"])
            foot = he
        elif place == "top":
            size *= _step((low - topu - 1) / (high * size), LEAST["top"])
            foot = topu
        elif place == "ground":
            size *= 1 - 0.6 * sc["deep"]
            foot = min(GROUND - STAND, max(he, he + (GROUND - STAND - he) * (1 - sc["deep"])
                                           + 4 * sc["loose"] * (chance - 0.5)))
        else:
            foot = 100.0
        if sc["moves"] == "drifts":                     # across and round again, by its own width
            m = halfw * size * k / w + 0.02
            share = (share + m + t * 0.006 * (0.6 + 0.8 * _h(seed, i, 5))) % (1 + 2 * m) - m
        out.append((i, share * w, foot * k, size, _h(seed, i, 3) < sc["loose"] / 2))
    return out


def paste_piece(im, sc, w, k, topu, he, low, low_colour, t, only_lit=False, hole=False, step=STEP, copies=None,
                memo=None):
    """A piece pasted into im, each copy where it is at the clock t, cut where its place ends (see copies_at).
    only_lit: only what shines in it. hole: what it covers is cut out of im instead. copies: only these, as
    copies_at gave them, and memo a dict kept for one frame, so that pasting a copy again works out nothing twice.
    Its pictures are drawn at k to the nearest 1/step, so they are kept from frame to frame; its places use the
    true k."""
    known = memo.get(id(sc)) if memo is not None else None
    if known is None:
        known = seed_of(sc), json.dumps(sc["shapes"], sort_keys=True)
        if memo is not None:
            memo[id(sc)] = known
    place, (seed, shapes) = sc["place"], known
    paint = ("haze", low_colour, round(0.15 + 0.45 * sc["deep"], 2)) if place == "far" else \
        ("dark", 0.25) if place == "front" else None
    cut = round(he * k) if place in ("sky", "far") else round(low * k) if place == "top" else None
    for i, x, foot, size, mirrored in copies_at(sc, t, w, k, topu, he, low) if copies is None else copies:
        up, lean, unlit = moved(sc["moves"], seed, i, t, k)
        if only_lit and unlit:
            continue
        pic, (ox, oy) = piece_picture(shapes, round(round(k * step) / step * size, 2), place == "top", paint, lean,
                                      unlit, only_lit, mirrored)
        px, py = round(x - ox), round(foot - oy + (up if place == "top" else -up))
        if cut is not None and py + pic.height > cut:
            if cut <= py:
                continue
            pic = pic.crop((0, 0, pic.width, cut - py))
        im.paste((0, 0, 0, 0) if hole else pic, (px, py), pic)


# ---------------------------------------------------------------------- air ----

def speck(a, i, w, seen, k, t):
    """Where speck i of the air is at the clock t, in pixels across and down what is seen. Nothing in it is both the
    clock and the size of a unit, so it never jumps as the view eases."""
    sp = 0.6 + 0.8 * _h("air", i, 3)
    xs = (_h("air", i, 1) + a["drift"] * 0.08 * sp * t) % 1.0
    ys = (_h("air", i, 2) + a["fall"] * 0.35 * sp * t) % 1.0
    return int(xs * w + math.sin(0.8 * t + i) * a["sway"] * 2 * k) % w, int(ys * seen)


def specks(d, a, w, top, seen, k, t, lit):
    """What is in the air of the room at the clock t, over the seen rows from top: those that shine, or those that
    do not. Each speck is placed by a share of the picture, so none jumps as the view eases."""
    if not lang.has_air(a) or bool(a["lit"]) != lit:
        return
    c = toned(a["colour"], a["tone"])
    c = (_lift(c, 0.4) if a["lit"] else c) + (235,)
    for i in range(min(400, round(a["much"] * w * seen / 215))):
        x, y = speck(a, i, w, seen, k, t)
        y += top
        if a["shape"] == "streak":
            d.line([(x, y), (x - round(a["drift"] * 2), y - 3)], fill=c)
        elif a["shape"] == "flake":
            d.line([(x - 1, y), (x + 1, y)], fill=c)
            d.line([(x, y - 1), (x, y + 1)], fill=c)
        elif a["shape"] == "ring":
            d.ellipse([x - 2, y - 2, x + 2, y + 2], outline=c)
        else:
            d.rectangle([x, y, x + (i % 3 == 0), y + (i % 3 == 0)], fill=c)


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
            _pool_of_light(im, [x - r * share, y - r * share * 0.8, x + r * share, y + r * share * 0.8], c, seam)
    return im


def _pool_of_light(im, box, colour, seam):
    """mypet.scene._dithered_ellipse, to the same pixels, worked over only the part of im its edge covers: while
    the view eases at night every pool is drawn again each frame."""
    x0, x1 = int(box[0] - seam), int(box[2] + seam)     # whole pixels, as the drawing makes of them
    y0, y1 = int(box[1] - seam / 2), int(box[3] + seam / 2)
    left, top = max(0, x0 - 1), max(0, y0 - 1)
    right, bottom = min(im.width, x1 + 2), min(im.height, y1 + 2)
    if right > left and bottom > top:
        ring = Image.new("L", (right - left, bottom - top), 0)
        ImageDraw.Draw(ring).ellipse([x0 - left, y0 - top, x1 - left, y1 - top], fill=255)
        row = bytes((0, 255)) * ((right - left) // 2 + 2)      # every other pixel of the whole picture
        dots = b"".join(row[(left + top + y) & 1:][:right - left] for y in range(bottom - top))
        im.paste(colour, (left, top, right, bottom),
                 ImageChops.multiply(ring, Image.frombytes("L", ring.size, dots)))
    ImageDraw.Draw(im).ellipse(box, fill=colour)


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

# What it is doing when it comes highest, and how long into it: the poses its reach is measured in. It blooms
# stretched tall with everything spread, and it hops at play; nothing else it does comes near those two. Its parts
# sway by the clock, each in its own time, so each is posed at several moments: AIR covers what falls between them.
# To the side it comes furthest as it blooms and plays too, or leaning in to eat, or sunk in rest (WIDEST).
PEAKS = ((Do.BLOOM, 0.33), (Do.USE, 0.37))
WIDEST = ((Do.EAT, 1.0), (Do.REST, 3.0))
CLOCKS = (0.0, 0.45, 1.25, 2.1, 3.0, 4.2, 5.6, 7.3)


@lru_cache(maxsize=16)
def reach(spec_json, abilities_json):
    """How far the organism ever comes, in units, as (up, out): up from the floor, a little over its top, and out
    to one side of its centre line, a unit over its furthest. Stretched tall as it blooms, in a hop at play, in
    the air on its wings, leaning in to eat and sunk in rest, and through each ability it has made. Measured by
    posing it, so it is whatever body.py draws; kept, since it only changes when the organism does."""
    spec, abilities = json.loads(spec_json), json.loads(abilities_json)
    play = {"thing": {"use": "play"}}                   # what it uses matters only to USE
    poses = [body.pose_for(spec, act, age, clock, data=play) for act, age in PEAKS for clock in CLOCKS]
    poses += [body.pose_for(spec, Do.WANDER, 1.0, clock, True, 1.0) for clock in CLOCKS[:2]]      # as it travels
    poses += [body.pose_for(spec, act, age, clock) for act, age in WIDEST for clock in CLOCKS[:2]]
    for a in abilities:                                 # at each of its keys, and half way between them
        at = [key["at"] for key in a["keys"]]
        for u in at + [(p + q) / 2 for p, q in zip(at, at[1:])]:
            poses.append(body.pose_for(spec, Do.DO, u * a.get("seconds", 4.0), CLOCKS[0], data={"ability": a}))
    up = out = 0.0
    for pose in poses:
        layer, anchors = body.draw(spec, pose, 2.0)
        up, box = max(up, anchors["top"][1]), layer.getbbox()
        if box:
            out = max(out, body.ORIGIN_X - box[0] / 2.0, box[2] / 2.0 - body.ORIGIN_X)
    return up, out + 1.0


def _reach(o):
    return reach(json.dumps(o.spec(), sort_keys=True), json.dumps(o.abilities, sort_keys=True))


def aim(o, w, h, clear=0.0):
    """How far the view should close in on the room, 1 (all of it) to MOST: as far as still shows the whole
    organism at the highest it ever comes with AIR over it, every thing it has made whole, and WIDE units of the
    room across. clear is the share of the picture's height the screen wants free over the organism, for the words
    of a thought: half of AIR is kept under them, for what its reach was not measured at. A thing on the wall is
    slid down into what is seen (thing_foot), so it needs only to fit over where it is slid to, unless it hangs
    where it always did; one that bobs needs a little more. Scenery is fitted into whatever is seen, and needs
    nothing. One that can move is fitted wherever on the floor it may go, so the view holds still as it walks: at
    each end of the floor and wherever size() steps up, since within a step the most is needed at its start. One
    that cannot move is fitted where it stands. A thing on the floor is fitted at its own depth and size."""
    up, back = _reach(o)[0], back_of(o.wall, view(o.wall, 0.0)[0])
    need = 0.0
    for z in (STEPS if o.grants()["speed"] else (o.z,)):
        under, high = 100 - feet(z, back), up * size(z)
        need = max(need, under + high + AIR, (under + high + AIR / 2) / max(0.05, 1 - clear))
    for thing in o.things:
        bob = 1.2 if thing.get("moves") == "bobs" else 0.0
        floor = thing["on"] != "wall"
        foot = feet(lang.z_of(thing), back) - STAND if floor else thing["y"] if is_old(thing) else hangs(o.wall)
        grow = size(lang.z_of(thing)) if floor else 1
        need = max(need, 100 - foot + lang.top_of(thing["shapes"]) * grow + 2 + bob)
    return max(1.0, min(MOST, 100 / need, 100 * w / (WIDE * h)))


def zoom(o, w, h, clear=0.0, t=None):
    """How far the view is closed in now. It closes in by easing over EASE seconds of the clock t, which frame()
    gives: without one it is only read. It draws back at once, so that what the organism has just grown or made is
    never cut off at the top while the view catches up. A first look, or a picture of another size, starts where it
    aims."""
    want, key = aim(o, w, h, clear), (w, h, clear)
    v = getattr(o, "_view", None)
    if v is None or v["key"] != key:
        v = o._view = {"key": key, "z": want, "from": want, "to": want, "at": t, "now": t}
    if t is not None:
        # It grew, or made a thing; or the clock went back: the view sets off again from where it is.
        if want < v["z"]:                               # it needs more room than is shown: at once
            v.update({"z": want, "from": want, "to": want, "at": t})
        elif v["now"] is None or want != v["to"] or t < v["now"]:
            v.update({"from": v["z"], "to": want, "at": t})
        u = (t - v["at"]) / EASE
        v["z"], v["now"] = want if u >= 1 else v["from"] + (want - v["from"]) * u * u * (3 - 2 * u), t
    return v["z"]


def _lens(w, h, z):
    """A picture w by h closed in by z, as (n, w, h, tall): each pixel of the art is n of the screen's, the picture
    is w by h of them, and the whole room is tall of them high, of which the bottom h are seen. A pixel of the art
    is the size it is in the whole room, however far the view is closed in: closed in, everything is drawn with
    more pixels a unit, never fewer, and no ease changes the size of a pixel. (At most about 7.2, under body.PIXEL,
    so the body is drawn as fine as the room and never scaled up by itself.) tall is rounded down: the picture is
    never closed in further than z, so what aim() fits in it is in it."""
    n = art.pixel(h)
    return n, -(-w // n), -(-h // n), max(-(-h // n), int(h * z / n))


def _kept(o, w, k):
    """Where the ends of its way across are drawn, in pixels, and how far a broad body is kept in from each (see
    stands)."""
    lo, hi = _x(lang.EDGE[0], w, k), _x(lang.EDGE[1], w, k)
    return lo, hi, max(0.0, min(_reach(o)[1] * k - lo, KEPT_IN * (hi - lo)))


def stands(o, w, k, x=None):
    """Where the organism's centre line is across a room drawn w wide at k pixels a unit, in pixels; or, given x,
    where that place across the floor's width is (what it was fed lies there). Its place is a share of the room's
    width, as its things' are. One too broad to stand at the end of the room with all of it in the picture is kept
    in by what it lacks, at each end alike, and its places between are spread evenly over what is left: it crosses
    a little less floor, at one steady pace. It is kept in by KEPT_IN of the way at most, so the broadest still
    cross most of the room, and are cut at its ends as they always were."""
    lo, hi, by = _kept(o, w, k)
    x = o.x if x is None else x
    return lo + by + (x - lang.EDGE[0]) / (lang.EDGE[1] - lang.EDGE[0]) * (hi - lo - 2 * by)


def where(o, w, h, clear=0.0):
    """Where the organism is, in pixels from the left, and the share of the width that is."""
    n, sw, _, tall = _lens(w, h, zoom(o, w, h, clear))
    x = n * (stands(o, sw, tall / 100) + getattr(o, "_moved", 0.0) * tall / 100)     # as the last frame drew it
    return x, x / w


def head(o, w, h, clear=0.0):
    """About where the top of the organism is, in pixels: what its thoughts point at."""
    n, _, sh, tall = _lens(w, h, zoom(o, w, h, clear))
    k = n * tall / 100
    px, _ = where(o, w, h, clear)
    dx, up = getattr(o, "_anchors", {}).get("top", (0.0, o.body["h"] + 2))
    ko, line = _ko(o, k), feet(o.z, _back(o))
    if ko == k:                                         # on its old line, as it always was
        return px + dx * k * o.face, n * sh - (100 - line + up) * k
    return px + dx * ko * o.face, n * sh - (100 - line) * k - up * ko


def across(o, w, h, clear=0.0):
    """From where to where across the picture the organism is drawn, as shares of its width. It is as the last
    frame drew it; before any has, it is its body's width where it stands, as large as it is drawn there."""
    if getattr(o, "_across", None):
        return o._across
    x, half = where(o, w, h, clear)[0], (o.body["w"] / 2 + 1) * h * zoom(o, w, h, clear) / 100 * size(o.z)
    return (x - half) / w, (x + half) / w


def box(o, w, h, clear=0.0):
    """Where in the picture the organism is drawn, as shares of its width and height (x0, y0, x1, y1): what a click
    is on. As the last frame drew it; before any has, its body where it stands."""
    if getattr(o, "_box", None):
        return o._box
    a, b = across(o, w, h, clear)
    n, _, sh, tall = _lens(w, h, zoom(o, w, h, clear))
    k = n * tall / 100
    y1 = n * sh - (100 - feet(o.z, _back(o))) * k
    return a, (y1 - (o.body["h"] + 2) * k * size(o.z)) / h, b, y1 / h


def frame(o, now, t, w, h, bubble=None, clear=0.0):
    """The whole picture of this moment, as an RGB image w by h: drawn small and scaled up. clear is the share of
    its height to keep free over the organism (see aim)."""
    n, sw, sh, tall = _lens(w, h, zoom(o, w, h, clear, t))
    small = _frame(o, now, t, sw, tall, sh, bubble)
    if n == 1:
        return small
    return small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST).crop((0, 0, w, h))


CLEAR = (0, 0, 0, 0)


def _thing(im, o, thing, w, k, topu, t, void, shine, halves=(True, True), back=BACK):
    """One of its things as it moves at the clock t: its back half, its front half or both (halves), as large as
    where it stands is near, and its shadow with its back half if it stands on the floor and has one (as it always
    was: one all in front has none). What it covers is cut out of the shine."""
    floor = thing["on"] == "floor"
    kt = k * size(lang.z_of(thing)) if floor else k
    up, lean, unlit = moved(thing.get("moves", "still"), seed_of(thing), 0, t, kt)
    pics, (ox, oy) = thing_pictures(json.dumps(thing, sort_keys=True), kt, lean, unlit)
    fx, fy = thing_foot(thing, w, k, topu, hangs(o.wall), back)
    if halves[0] and pics[0] is not None and floor and not void:
        span = max((max(-e[0], e[1]) for e in map(lang.extent, thing["shapes"])), default=4)
        art._shadow(ImageDraw.Draw(im, "RGBA"), fx, fy + 0.4 * kt, span * kt, max(1.0, 1.4 * kt), 50)
    for pic in (p for p, want in zip(pics, halves) if want and p is not None):
        if not floor and pic is pics[1]:                # nothing on the wall is ever in front of it
            continue
        pic, (bx, by) = pic
        at = (round(fx - ox) + bx, round(fy - oy) - up + by)
        im.paste(pic, at, pic)
        if shine:
            shine.paste(CLEAR, at, pic)


def _at(o, thing, lift=0.0):
    """Whether it stands at a thing on the floor, on the very line it stands on to use it, and not up in the air
    (lift, how far its lowest point is off the floor, is ALOFT units or less):
    then what of the thing is written to be in front of it is drawn in front of it, and the rest behind, as on the
    old line. Anywhere else, only feet decide, so walking past a thing it is never drawn behind what it is nearer
    than, and a thing's front is never drawn on a body flying over it."""
    return thing["on"] == "floor" and abs(o.z - lang.z_of(thing)) <= 1e-6 and lift <= ALOFT


def _floor(o, back, ground=()):
    """What stands on the floor, in the order it is drawn, the deepest first: (line, kind, i, what) with kind -1 a
    copy of a piece of scenery on the ground (ground: (line, piece, copy)), 0 a thing, 1 the organism, 2 a mote.
    On one line a piece comes first, then a thing, then it, then what it was fed."""
    out = [(line, -1, i, (sc, c)) for i, (line, sc, c) in enumerate(ground)]
    out += [(feet(lang.z_of(t), back) - STAND, 0, i, t) for i, t in enumerate(o.things) if t["on"] == "floor"]
    out.append((feet(o.z, back), 1, 0, o))
    out += [(feet(m.get("z", o.z), back), 2, i, m) for i, m in enumerate(o.motes)]
    return sorted(out, key=lambda e: e[:3])


def _ordered(pieces, place):
    """The pieces in a place, in the order they are drawn: far off and on the ground the deepest first, in the
    sky the lowest first."""
    here = [s for s in pieces if s["place"] == place]
    if place in ("far", "ground"):
        return sorted(here, key=lambda s: -s["deep"])
    return sorted(here, key=lambda s: s["deep"]) if place == "sky" else here


def _halos(pieces, t, w, k, topu, he, low):
    """The pools of light round what shines in its scenery at night: the HALOS largest, each where its copy is."""
    out = []
    for sc in pieces:
        lit = [lang.extent(s) for s in sc["shapes"] if s["lit"]]
        if sc["moves"] == "drifts" or not lit:
            continue
        for _, x, foot, size, mirrored in copies_at(sc, t, w, k, topu, he, low):
            for left, right, bottom, top in lit:            # large enough as written, whatever size the copy is
                m, up = max(right - left, top - bottom) * size, (bottom + top) / 2 * size * k
                if m >= 6 * size:
                    out.append((x + (left + right) / 2 * k * size * (-1 if mirrored else 1),
                                foot + up if sc["place"] == "top" else foot - up, min(16 + m, 3 * m) * k))
    return sorted(out, key=lambda p: -p[2])[:HALOS]


def _frame(o, now, t, w, h, seen, bubble=None):
    """The room drawn w by h, and the bottom seen rows of it kept: the picture, before it is scaled up."""
    k, top = h / 100, h - seen
    topu = top / k
    open_, void = o.wall.get("kind") == "open", o.floor.get("pattern") == "void"
    he, low = view(o.wall, topu)
    c_high, c_low, c_ground = paints(o.wall, o.floor)
    shown = [s for s in getattr(o, "scenery", ()) if open_ or s["place"] not in ("sky", "far")]   # a wall hides them
    v = getattr(o, "_view", None)
    step = EASING_STEP if v and v["z"] != v["to"] else STEP     # easing, its pictures are kept from frame to frame
    if step != getattr(o, "_step", step):               # as an ease starts or ends every piece is drawn anew:
        piece_picture.cache_clear()                     # those kept from before are never used again
    o._step = step
    # Behind it, in the order they are drawn. The still pieces up to the first that moves are kept in the
    # backdrop; that one and all after it are pasted each frame, so a piece is as deep whether it moves or not.
    order = [sc for place in ("sky", "far", "ground", "top") for sc in _ordered(shown, place)]
    kept = next((i for i, sc in enumerate(order) if sc["moves"] != "still"), len(order))
    im = backdrop(w, h, seen, json.dumps(o.wall, sort_keys=True), json.dumps(o.floor, sort_keys=True),
                  json.dumps(order[:kept], sort_keys=True), step).copy()
    for sc in order[kept:]:
        paste_piece(im, sc, w, k, topu, he, low, c_low, t, step=step)
    when = phase(time.localtime(now).tm_hour)
    shine = None                                        # what shines in its scenery, pasted again after the night
    if when != "day" and any(s["lit"] for sc in shown for s in sc["shapes"]):
        shine, behind = Image.new("RGBA", im.size, CLEAR), False
        for sc in order:                                # each piece cuts the shine of those behind it
            if behind:
                paste_piece(shine, sc, w, k, topu, he, low, c_low, t, hole=True, step=step)
            if any(s["lit"] for s in sc["shapes"]):
                paste_piece(shine, sc, w, k, topu, he, low, c_low, t, only_lit=True, step=step)
                behind = True
    if o.floor.get("pattern") == "water":
        d, y0 = ImageDraw.Draw(im, "RGBA"), round(he * k)
        for i in range(max(6, w // 22)):                # glints on the water, sliding by the clock
            x = int(_h("glint", i, 1) * w + t * 2 * (1 + i % 3)) % w
            y = y0 + 2 + int(_h("glint", i, 2) * max(1, h - y0 - 3))
            d.line([(x, y), (x + round((1 + 3 * (y - y0) / max(1, h - y0)) * k), y)],
                   fill=_lift(c_ground, 0.4) + (150,))
    for thing in o.things:                              # on the wall, behind all that stands on the floor
        if thing["on"] == "wall":
            _thing(im, o, thing, w, k, topu, t, void, shine)
    back = o._back = back_of(o.wall, he)
    ko, line = _ko(o, k), feet(o.z, back)               # it is drawn as large as where it stands is near

    px = stands(o, w, k)
    lo, hi, by = _kept(o, w, k)                         # what life.blocks needs to fit its boxes to this picture
    o._units = ((hi - lo) / k / (lang.EDGE[1] - lang.EDGE[0]), by / (hi - lo))
    act, age = o.act, o.act.age(now)
    speed = o.grants()["speed"]
    moving = o.moving()
    pace = max(0.3, min(1.0, abs(o.v) / speed)) if moving and speed else 0.0
    floor = (stands(o, w, k, 1.0) - stands(o, w, k, 0.0)) / k         # units of floor a share of its way is
    if moving:                                          # toward the wall or the front, the floor it crosses is that
        gx, gz = o._gap()                               # drawn there: shorter under an open wall, behind the line
        far, z0, z1 = math.hypot(gx, gz) or 1.0, max(0.0, o.z - 0.02), min(1.0, o.z + 0.02)
        deep = (feet(z1, back) - feet(z0, back)) / (z1 - z0) / lang.DEPTH
        floor = abs(gx) / far * floor + abs(gz) / far * deep
    pose = body.pose_for(o.spec(), act.name, age, t, moving, pace, act.data, floor / size(o.z))
    # Cut short in the air (a touch, a new errand), it is set down at SET_DOWN, over about a quarter of a second,
    # and not in one frame. An ability of its own is left as written. Its own landing is about as quick, so that
    # is hardly changed.
    was, at = getattr(o, "_lift", (0.0, t))
    if act.name != Do.DO and 0 <= t - at < 1:
        pose["lift"] = max(pose["lift"], was - SET_DOWN * (t - at))
    o._lift = (pose["lift"], t)
    layer, anchors = body.draw(o.spec(), pose, ko, against=(c_low, c_ground))
    o._anchors = anchors
    if o.face < 0:
        layer = ImageOps.mirror(layer)
    # At a moment it reaches further to the side than stands() measured, a narrow body is moved in for that
    # moment, and its shadow, its effects, where() and head() with it.
    ox = body.ORIGIN_X if o.face > 0 else body.LAYER_W - body.ORIGIN_X
    left, box, by = round(px - ox * ko), layer.getbbox(), 0
    if box and box[2] - box[0] < NARROW * w:
        by = max(0, -(left + box[0])) - max(0, left + box[2] - w)
    left, px, o._moved = left + by, px + by, by / k
    lift = anchors.get("lift", 0.0)
    far = 1 / (1 + lift / 20)
    top_left = (left, round(line * k - body.ORIGIN_Y * ko))
    # What stands on the floor, the deepest first. Scenery on the ground is in the backdrop, behind all of it; a
    # copy of it nearer than something drawn here is pasted again over that, so it may walk behind a bush. In a
    # room made before, none is.
    ground = [(round(c[2] / k, 6), sc, c) for sc in _ordered(shown, "ground")
              for c in copies_at(sc, t, w, k, topu, he, low)]
    drawn, later, memo = False, [], {}                  # later: the front halves of what it stands at
    for _, kind, _, what in _floor(o, back, ground):
        if kind == -1:
            if drawn:
                sc, c = what
                paste_piece(im, sc, w, k, topu, he, low, c_low, t, step=step, copies=[c], memo=memo)
                if shine:
                    paste_piece(shine, sc, w, k, topu, he, low, c_low, t, hole=True, step=step, copies=[c], memo=memo)
                    paste_piece(shine, sc, w, k, topu, he, low, c_low, t, only_lit=True, step=step, copies=[c],
                                memo=memo)
            continue
        drawn = True
        if kind == 0 and later is not None and _at(o, what, lift):
            _thing(im, o, what, w, k, topu, t, void, shine, (True, False), back)
            later.append(what)
        elif kind == 0:
            _thing(im, o, what, w, k, topu, t, void, shine, back=back)
        elif kind == 1:
            if not void:
                art._shadow(ImageDraw.Draw(im, "RGBA"), px, (line + 0.3) * k, max(3.0, anchors["half_w"]) * ko * far,
                            max(1.0, 1.6 * ko * far), int(64 * far))
            im.paste(layer, top_left, layer)
            if shine:
                shine.paste(CLEAR, top_left, layer)
            for thing in later:
                _thing(im, o, thing, w, k, topu, t, void, shine, (False, True), back)
            later = None
        else:                                           # what it was fed: falling, then lying where it fell
            fall, z = min(1.0, (now - what["at"]) / 0.8), what.get("z", o.z)
            _mote(ImageDraw.Draw(im, "RGBA"), stands(o, w, k, what["x"]),
                  (feet(z, back) - 1.5 - 70 * (1 - fall) ** 2) * k, k * size(z), what["colour"], t)
    o._across = ((left + box[0]) / w, (left + box[2]) / w) if box else None
    o._box = ((left + box[0]) / w, (top_left[1] + box[1] - top) / seen, (left + box[2]) / w,
              (top_left[1] + box[3] - top) / seen) if box else None
    for sc in _ordered(shown, "front"):
        paste_piece(im, sc, w, k, topu, he, low, c_low, t, step=step)
        if shine:
            paste_piece(shine, sc, w, k, topu, he, low, c_low, t, hole=True, step=step)
            paste_piece(shine, sc, w, k, topu, he, low, c_low, t, only_lit=True, step=step)
    d = ImageDraw.Draw(im, "RGBA")

    foot = (px, line * k)
    glow = _lift(lang.rgb(o.body["skin"]), 0.6)
    if act.name == Do.MAKE:
        effect(d, "gathering", *foot, age, ko, t, glow)
    elif act.name == Do.GATHER:
        effect(d, "motes", *foot, age, ko, t, glow)
    elif act.name == Do.DO:
        effect(d, act.data["ability"]["effect"], *foot, age, ko, t, glow)
    elif o.asleep():                                    # just over its top
        height = anchors.get("height", 8)
        effect(d, "rest", px, (line - height + 17) * k if ko == k else line * k - (height - 17) * ko, age, ko, t)
    if o.flash:
        over = max(0.0, anchors["top"][1] + AIR - 24) if o.flash[0] == "sound" else 0.0    # a sound is over its head
        effect(d, o.flash[0], px, (line - over) * k if ko == k else line * k - over * ko, now - o.flash[1], ko, t,
               glow)
    air = getattr(o, "air", lang.AIR0)
    specks(d, air, w, top, seen, k, t, lit=False)

    if when != "day":
        halos = _halos(shown, t, w, k, topu, he, low)
        pools = tuple((round(x / 4) * 4, round(y / 4) * 4, round(r))
                      for x, y, r in lights(o, w, k, anchors, px, topu, halos, back))
        im = ImageChops.multiply(im, _light(w, h, when, pools))
        if shine:
            im.paste(shine, (0, 0), shine)
    specks(ImageDraw.Draw(im, "RGBA"), air, w, top, seen, k, t, lit=True)
    if seen < h:                                        # closed in: the top of the wall is left out
        im = im.crop((0, h - seen, w, h))
    if bubble:
        art._bubble(ImageDraw.Draw(im, "RGBA"), bubble, w, seen, seen / 100)    # at the picture's scale, not the room's
    return im
