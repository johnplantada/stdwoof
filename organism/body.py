"""The organism's body, drawn from what it has made of itself.

A body is a mass (its form, size, colours and coat) and the parts it has made, each of a kind and in a style of
its own (see language.py). draw() turns any such body and a pose into a picture: from the side, facing right, in
the dog's pixel-art look, with flat colours, light along the top, shade underneath and a dark line all round.
pose_for() makes the pose for what the organism is doing.

Everything is worked out in units as points, x forward from its centre line and y up from the floor: a mass is an
outline, a limb is a band along a spine from its root, an eye is a few discs. A pose squashes, leans, lifts,
rolls and turns all of those points together, so nothing comes apart. Then they are filled in on a small picture
in which each pixel says what it is made of and how near it is, and paint() colours that the way mypet/dog.py
colours the dog.
"""

import json
import math
import random
import zlib
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from mypet.dog import ease, env, lerp
from . import language as lang
from .acts import MOVING, Do

LAYER_W, LAYER_H = 128, 104      # the layer the creature is drawn in, in units
ORIGIN_X, ORIGIN_Y = 64, 84      # its centre line, and the floor line, in the layer (units from left, top)
PIXEL = 3.0                      # at most this many pixels a unit: past it the picture is scaled up crisply
FIT = (50.0, 64.0)               # how far to each side of its centre line, and how tall, a plain body may be
BARE = ((204, 200, 192), (148, 142, 134))        # the wall and floor of a room nothing has painted (as room.py)
HOVER = 6.0                      # how far off the floor wings hold a body with no legs
LEAN = 12.0                      # the furthest a lean throws the top of a body, in units
N = 48                           # points round the outline of a mass
HEAD = ORIGIN_Y - 3.0            # how high above the floor the layer goes, less a little

# A pose: every key with the least and most it may be. REST is the pose with each at its plain value. t is the
# clock, in seconds: parts sway on it by their own sway.
LIMITS = {"squash": (-0.4, 0.4), "lean": (-30.0, 30.0), "lift": (0.0, 24.0), "roll": (-360.0, 360.0),
          "turn": (-1.0, 1.0), "dx": (-24.0, 24.0), "sink": (0.0, 1.0), "breath": (0.0, 1.0), "swing": (0.0, 1.0),
          "phase": (0.0, 1.0), "reach": (0.0, 1.0), "spread": (-1.0, 1.0), "wiggle": (0.0, 1.0),
          "nod": (-30.0, 30.0), "look": (-1.0, 1.0), "blink": (0.0, 1.0), "mouth": (0.0, 1.0), "glow": (0.0, 1.0),
          "t": (-1e12, 1e12)}
REST = dict({k: 0.0 for k in LIMITS}, turn=1.0, look=0.6)

LIMBS = ("leg", "wing", "tentacle", "feeler", "tail", "spike", "ear")     # what grows out from a root
OVER = ("wing", "ear")           # limbs whose near one lies over the mass it is on; the rest come from behind it
ROUND = ("eye", "mouth", "glow")                 # what sits on a mass, and is kept small enough to fit on it
WHITE, BLACK, FAR = (255, 255, 255), (0, 0, 0), (22, 16, 44)
SCLERA, PUPIL, TOOTH = (244, 240, 230), (22, 18, 28), (240, 234, 216)
SOLID = [0] + [255] * 255


def _mix(a, b, k):
    return tuple(round(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _lum(c):
    """How light a colour is, 0 to 1."""
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255


def _apart(c, others, ways=(1, -1)):
    """c made lighter or darker (or only lighter, if ways is (1,)), by as little as will do, until it is as far
    in lightness from each of others (pairs of a colour and the least gap) as asked."""
    for k in sorted((s * i * 0.04 for i in range(17) for s in ways), key=abs):
        v = _mix(c, WHITE if k > 0 else BLACK, abs(k))
        if all(abs(_lum(v) - _lum(o)) >= gap for o, gap in others):
            break
    return v


@lru_cache(maxsize=512)
def _tones(rgb):
    """A colour as it is plain, lit and shaded: light warms what it falls on, and shadow cools it."""
    return rgb, _mix(rgb, (255, 246, 222), 0.34), _mix(rgb, (26, 16, 56), 0.32)


def _line_on(rgb, dark):
    """The colour of a line drawn on rgb: dark, unless what it is drawn on is too dark for that to show."""
    return dark if _lum(rgb) - _lum(dark) > 0.24 else _mix(rgb, WHITE, 0.62)


def _toward(h, target):
    """The shortest turn from heading h to target, in degrees."""
    return (target - h + 180) % 360 - 180


def _sign(v):
    return -1.0 if v < 0 else 1.0


def _shift(im, dx, dy):
    """A picture moved over. What goes off one edge is gone: it does not come round to the other."""
    out = Image.new(im.mode, im.size, 0)
    out.paste(im, (dx, dy))
    return out


def _trim(k):
    """The pixels of a mass without its strays: a tip one or two pixels wide on top of it, or a single pixel
    out to one side. They come and go as it breathes, and flicker."""
    lighter, darker, subtract = ImageChops.lighter, ImageChops.darker, ImageChops.subtract
    up, down, left, right = _shift(k, 0, 1), _shift(k, 0, -1), _shift(k, 1, 0), _shift(k, -1, 0)
    top = subtract(k, up)                                          # nothing over it
    a, b = subtract(top, left), subtract(top, right)               # the left and right ends of such a run
    tips = lighter(darker(a, b), lighter(darker(a, _shift(b, -1, 0)), darker(b, _shift(a, 1, 0))))
    sides = subtract(k, lighter(lighter(up, down), darker(left, right)))
    return subtract(k, lighter(tips, sides))


def _stroke(phase):
    """Where a wing is in its beat, 1 at the top and -1 at the bottom: a slow lift and a quick stroke down."""
    u = phase % 1
    return -math.cos(math.pi * u / 0.65) if u < 0.65 else math.cos(math.pi * (u - 0.65) / 0.35)


def _sway(how, t, seed):
    """How far a part has swung this moment by its own way of moving, -1 to 1: sways is a slow to and fro,
    twitches a quick flick now and then, pulses a steady swell, trails a slow drift."""
    if how == "sways":
        return math.sin(1.3 * t + seed)
    if how == "twitches":
        u = (0.8 * t + 0.61 * seed) % 2.9
        return math.sin(16 * u) * max(0.0, 1 - u / 0.5)
    if how == "pulses":
        return math.sin(2.6 * t + seed)
    if how == "trails":
        return 0.6 * math.sin(0.7 * t + seed)
    return 0.0


# ------------------------------------------------------------------ masses ----

@lru_cache(maxsize=128)
def _outline(form, lumps=0.0, seed=0):
    """The outline of a form: N points round it from the front, each -1 to 1 across and up, standing on -1.
    No point is at its very top, bottom, front or back, where one would stick out as a pixel by itself. A
    ball, a drop and a bean are fuller below than above, settled where they stand as soft things are. lumps
    wobble it above where it stands, the same way every time for one seed."""
    rng = random.Random(seed)
    waves = [(f, rng.uniform(0, 2 * math.pi), w) for f, w in ((2, 0.5), (3, 0.3), (5, 0.2))]
    pts = []
    for i in range(N):
        a = 2 * math.pi * (i + 0.5) / N
        c, s = math.cos(a), math.sin(a)
        if s < 0 and form not in ("block", "dome"):
            c, s = math.copysign(abs(c) ** 0.78, c), -abs(s) ** 0.78
        if form == "block":
            u, v = math.copysign(abs(c) ** 0.5, c), math.copysign(abs(s) ** 0.5, s)
        elif form == "drop":
            u, v = c * (1 - 0.62 * ((s + 1) / 2) ** 1.6), s + 0.16 * max(0.0, s) ** 6
        elif form == "dome":
            u, v = c, (2 * s - 1 if s > 0 else -1.0)
        elif form == "bean":
            u, v = c, (s * (1 - 0.62 * s ** 6) / 0.67 if s > 0 else s)
        else:
            u, v = c, s
        if lumps and s > -0.9 and not (form == "dome" and s <= 0):
            bump = 1 + lumps * min(1.0, 2 * (s + 0.9)) * sum(w * math.sin(f * a + ph) for f, ph, w in waves)
            u, v = u * bump, v * bump
        pts.append((u, max(v, -1.0)))
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    return tuple((u, -1 + 2 * (v - lo) / (hi - lo)) for u, v in pts)


class Mass:
    """A body or a lobe where it is this moment: its middle, half its width and height, its outline, how far
    it is tipped, and its colour."""

    def __init__(self, x, y, rx, ry, shape, tip=0.0, rgb=None):
        self.x, self.y, self.rx, self.ry, self.shape, self.tip, self.rgb = x, y, rx, ry, shape, tip, rgb
        self.c, self.s = math.cos(math.radians(tip)), math.sin(math.radians(tip))

    def put(self, u, v):
        """A place in the mass (-1 to 1 across and up it) as a point."""
        x, y = u * self.rx, v * self.ry
        return self.x + x * self.c - y * self.s, self.y + x * self.s + y * self.c

    def rim(self, angle, inward=0.0):
        """The point on its outline at an angle round it from the front, or inward of there by a share of the
        way to its middle."""
        f = (angle % 360) / 360 * N - 0.5
        i = math.floor(f)
        (u0, v0), (u1, v1) = self.shape[i % N], self.shape[(i + 1) % N]
        k = (f - i) * (1 - inward)
        return self.put(u0 * (1 - inward) + (u1 - u0) * k, v0 * (1 - inward) + (v1 - v0) * k)


# ------------------------------------------------------- a body, made ready ----

class Look:
    """A body ready to be drawn: its lengths brought down together if it would not fit the layer, its parts made
    to fit what they are on, its colours as they show against its room, and whatever else stays the same from
    pose to pose."""

    def __init__(self, spec, against, scale=1.0):
        b = dict(lang.BODY0, **(spec.get("body") or {}))
        self.seed = zlib.crc32(json.dumps(spec, sort_keys=True).encode())
        self.w, self.h = max(2.0, b["w"] * scale), max(2.0, b["h"] * scale)
        self.coat, self.pattern = b["coat"], b["pattern"]
        self.shape = _outline(b["form"], b["lumps"], self.seed)
        self.back = max(1.0, min(2.4, 0.14 * self.w))          # how far over a far twin is drawn
        self.parts, self.lobes = [], {}
        for i, part in enumerate(spec.get("parts") or []):
            if part.get("kind") not in lang.KINDS:
                continue
            q = dict(part, i=i, wide=max(1.0, part["wide"] * scale), long=part.get("long", 0.0) * scale)
            if q["kind"] == "lobe":
                if len(self.lobes) == lang.MOST_LOBES:
                    continue
                q.update(wide=max(2.0, q["wide"]), long=max(2.0, q["long"]), neck=part.get("neck", 0.0) * scale)
                self.lobes["lobe" if not self.lobes else f"lobe{len(self.lobes) + 1}"] = q
            elif q["kind"] in LIMBS:
                q["long"] = max(2.0, q["long"])
            self.parts.append(q)
        hosts = {"body": Mass(0.0, self.h / 2, self.w / 2, self.h / 2, self.shape)}
        hosts.update({name: Mass(0.0, 0.0, q["wide"] / 2, q["long"] / 2, _outline(q["style"]))
                      for name, q in self.lobes.items()})
        for q in self.parts:
            q["on"] = q["on"] if q.get("on") in self.lobes and q["kind"] != "lobe" else "body"
            self._fit(q, hosts[q["on"]])
        grants = lang.grants(self.parts)
        self.gait, self.eyes = grants["gait"], grants["see"]
        self.legs = max([q["long"] for q in self.parts if q["kind"] == "leg"] + [0.0])     # its longest legs
        self.ride = self._ride(hosts["body"])

        wall, floor = against
        self.name = b["skin"]
        self.skin = _apart(lang.rgb(b["skin"]), ((wall, 0.18), (floor, 0.12)))
        self.belly = None if b["belly"] == b["skin"] else _apart(lang.rgb(b["belly"]), ((self.skin, 0.07),))
        self.accent = _apart(self.skin if b["accent"] == b["skin"] else lang.rgb(b["accent"]), ((self.skin, 0.12),))
        # One dark line goes round all of it: a dark shade of its skin, or of a part of it that is darker still.
        made = [self.skin] + [lang.rgb(q["colour"]) for q in self.parts if q["colour"] != self.name]
        self.outline = _mix(min(made, key=_lum), (14, 9, 24), 0.74)
        rng = random.Random(self.seed)
        self.spots = [(rng.uniform(-0.75, 0.75), rng.uniform(-0.3, 0.8), rng.uniform(0.12, 0.26)) for _ in range(7)]
        self.speckle = [(rng.uniform(-0.9, 0.9), rng.uniform(-0.5, 0.9)) for _ in range(30)]

    def _fit(self, q, host):
        """A part made to fit what it is on, and told the angle of each of its copies (q["fans"]). An eye, a
        mouth or a glow is no wider than most of the way across its host, and its copies are small enough, and
        fanned widely enough, not to lie on one another. A leg is no wider than the gap to the next, nor than
        half its host."""
        n, room = q["count"], 0.55 * (host.rx + host.ry) / 2          # room: how far out from the middle it sits
        if q["kind"] in ROUND:
            each = 2.1 if q["pair"] else 1.0                           # one of a pair takes the room of two
            q["wide"] = max(2.0, min(q["wide"], 1.2 * min(host.rx, host.ry), 1.7 * host.rx / each))
            if n > 1:
                q["fan"] = max(q["fan"], min(240.0, math.degrees((q["wide"] * each + 1.2) / room) * (n - 1)))
                gap = math.radians(q["fan"]) / (n - 1) * room
                q["wide"] = max(2.0, min(q["wide"], (gap - 1.2) / each))
        q["fans"] = _fan(q, host)
        if q["kind"] == "leg":
            feet = sorted(host.rim(angle, 0.12)[0] for angle in q["fans"])
            gap = min([b - a for a, b in zip(feet, feet[1:])] + [host.rx * 1.4])
            q["wide"] = max(1.0, min(q["wide"], gap / 1.4))

    def _ride(self, stood):
        """How high off the floor the body is held: by its legs if it has them, else in the air by its wings,
        else over half the way up the tentacles that hang under it (the rest of them lies on the floor)."""
        need = {"leg": [], "tentacle": []}
        for q in self.parts:
            if q["kind"] in need and q["on"] == "body":
                for angle in q["fans"]:
                    down = 0.94 if q["kind"] == "leg" else 0.55 * max(0.0, -math.sin(math.radians(angle)))
                    need[q["kind"]].append(q["long"] * down - stood.rim(angle, 0.12)[1])
        if need["leg"]:
            return max(0.0, max(need["leg"]))
        if self.gait == "flap":
            return HOVER
        return max([0.0] + need["tentacle"])


def _fan(q, host):
    """The angle of each copy of a part: spread over its fan, evenly along the outline of what it is on. (Evenly
    by angle would bunch them at the corners of a block and the ends of a long body.)"""
    n, fan, lo = q["count"], q["fan"], q["at"] - q["fan"] / 2
    if n < 2 or not fan:
        return [q["at"]] * n
    walk, run = [host.rim(lo + fan * k / 24) for k in range(25)], [0.0]
    for (ax, ay), (bx, by) in zip(walk, walk[1:]):
        run.append(run[-1] + math.hypot(bx - ax, by - ay))
    out = []
    for j in range(n):
        far = run[-1] * j / (n - 1)
        k = max(i for i in range(24) if run[i] <= far + 1e-9)
        out.append(lo + fan * (k + (far - run[k]) / ((run[k + 1] - run[k]) or 1.0)) / 24)
    return out


_WIDEST = ({"squash": 0.19, "sink": 0.4, "spread": -0.8}, {"squash": 0.12, "spread": 1.0, "reach": 1.0},
           {"squash": 0.24, "wiggle": 1.0, "spread": 0.6}, {"squash": 0.0, "spread": -1.0, "sink": 1.0})


@lru_cache(maxsize=48)
def _look(key, against):
    spec = json.loads(key)
    look = Look(spec, against)
    wide, tall = Figure(look, REST).reach()
    for p in _WIDEST:                          # gathered, in bloom or touched it is wider than at rest
        for t in (0.0, 1.3, 2.9):
            wide = max(wide, Figure(look, dict(REST, t=t, **p)).reach()[0] * (1 + 0.6 * p["squash"]) / 1.1)
    scale = min(1.0, FIT[0] / wide, FIT[1] / tall)
    if scale < 1:
        look = Look(spec, against, scale)
        tall *= scale
    look.tall = tall
    return look


# ------------------------------------------------- one body in one pose ----

# A flap (a wing, a pointed ear) is a flat shape laid from its root: points as shares of its length along it and
# of its width to either side (+ is its trailing side). VEINS are the lines drawn on a wing.
FLAPS = {
    "leaf": ((0, 0), (0.18, -0.34), (0.5, -0.48), (0.82, -0.3), (1, 0), (0.8, 0.36), (0.5, 0.56), (0.2, 0.42)),
    "bat": ((0, -0.1), (0.5, -0.2), (1, 0), (0.86, 0.5), (0.74, 1.0), (0.58, 0.58), (0.42, 0.96), (0.26, 0.5),
            (0.1, 0.62), (0, 0.2)),
    "feather": ((0, -0.12), (0.4, -0.3), (0.8, -0.2), (1, 0.12), (0.9, 0.46), (0.78, 0.34), (0.72, 0.72),
                (0.58, 0.56), (0.5, 0.92), (0.36, 0.74), (0.24, 0.96), (0.06, 0.5)),
    "point": ((0, -0.5), (1, 0), (0, 0.5)),
    "inner": ((0.12, -0.24), (0.72, 0), (0.12, 0.24)),
}
VEINS = {"leaf": (((0, 0), (0.92, 0)),),
         "bat": (((0.3, -0.08), (0.74, 0.9)), ((0.3, -0.08), (0.42, 0.86)), ((0.3, -0.08), (0.96, 0.02))),
         "feather": (((0.1, 0.1), (0.84, 0.14)), ((0.16, 0.42), (0.64, 0.44)))}


@lru_cache(maxsize=512)
def _small_eye(across, style, gaze, down):
    """An eye too small to draw round, set out pixel by pixel: rows of letters, # for the dark line round it, o
    its white, i its iris, @ its pupil, - its lid, = the line of a shut lid, a space for nothing. across is how
    many pixels wide its white is (3 to 6); gaze is where it looks (-1 back, 0 out, 1 ahead: the pupil goes to
    that side, and white is left on the other); down is how many rows its lid has come. The pupil is never less
    than two pixels each way. A column to the right is nearer the front."""
    n = across
    white = {(c, r) for c in range(n) for r in range(n) if n < 5 or c not in (0, n - 1) or r not in (0, n - 1)}
    wide, tall = (2, n) if style == "slit" else (2, 2) if style == "round" or n < 5 else (3, 3)
    edge = n >= 5                                      # with the room, it keeps clear of the line round the eye
    c0, r0 = edge + math.floor((n - wide - 2 * edge) * (1 + gaze) / 2 + 0.5), (n - tall + 1) // 2
    bare = n - 1 if gaze < 0 else 0                    # the column that stays white
    rows = []
    for r in range(-1, n + 1):
        row = ""
        for c in range(-1, n + 1):
            if (c, r) not in white:
                row += "#" if {(c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)} & white else " "
            elif r < down:
                row += "=" if down >= n and r == n // 2 else "-"
            elif c0 <= c < c0 + wide and r0 <= r < r0 + tall:
                row += "@"
            elif c != bare and (style == "slit" or style == "round" and c0 - 1 <= c <= c0 + wide
                                and r0 - 1 <= r <= r0 + tall):
                row += "i"
            else:
                row += "o"
        rows.append(row)
    return tuple(rows)


class Figure:
    """One body in one pose, as shapes to fill in, the farthest first. Each shape is drawn in an ink: a number
    that stands for a colour on a part so near (see ink). art is how many pixels a unit will be, for the few
    things that are set out by the pixel."""

    def __init__(self, look, p, art=2.0):
        self.look, self.p, self.t, self.art = look, p, p["t"], art
        self.ops, self.ranks, self.rank = [], 0, 0
        self.inks, self.mats, self.mat_of, self.near_of, self.fleshy = {}, {}, [0] * 256, [0] * 256, set()
        self.mouth_at = self.eye_at = None
        self.glows, self.hung = [], set()        # hung: the shapes that only hang from it, and hold nothing up
        # A body with no glow of its own shines through its skin, a tone lighter or two.
        shine = 0.0 if any(q["kind"] == "glow" for q in look.parts) else round(2 * p["glow"]) / 2
        self.skin = _mix(look.skin, (255, 246, 222), 0.2 * shine)
        ry = look.h / 2 * (1 + 0.07 * p["breath"])             # a breath in draws it up, and so narrower
        rx = look.w / 2 * (1 - 0.04 * p["breath"])
        held = (1 + min(0.0, p["spread"])) if look.gait == "flap" else 1.0      # folded wings hold nothing up
        self.body = body = Mass(0.0, look.ride * (1 - p["sink"]) * held + ry, rx, ry, look.shape, rgb=self.skin)
        # Which way things hang and how far off the floor a point is, in the body's own frame: the pose may have
        # lifted it or rolled it over (then it lies on its lowest point, or on the floor it stood on).
        cr, sr = math.cos(math.radians(p["roll"])), math.sin(math.radians(p["roll"]))
        low = min([-cr * body.y] + [sr * x + cr * (y - body.y) for x, y in map(body.put, *zip(*look.shape))]
                  if p["roll"] else [-body.y]) - p["lift"] / (1 - p["squash"])
        self.down, self.level = 270 - p["roll"], (cr, sr)
        self.up = lambda x, y: sr * x + cr * (y - body.y) - low
        self.floor = -1e9 if p["roll"] else low + body.y         # nothing is drawn lower than this
        hosts = dict({"body": body}, **{name: self.lobe(q, body) for name, q in look.lobes.items()})
        on = {name: [q for q in look.parts if q["on"] == name and q["kind"] != "lobe"] for name in hosts}

        self.behind(on["body"], body)
        self.rank = self.ranks = self.ranks + 1
        skin = self.ink(self.skin)
        for name, q in look.lobes.items():
            if q["neck"] >= 0.5:                 # a neck is one with the body
                thick = 0.28 * min(q["wide"], q["long"], look.w, look.h)
                m = hosts[name]
                self.band([body.rim(q["at"], 0.35), (m.x, m.y)], [thick, 0.8 * thick], skin)
        self.mass(body, look.w + look.h, marks=True)
        self.front(on["body"], body)
        for name, q in look.lobes.items():
            self.behind(on[name], hosts[name])
            self.rank = self.ranks = self.ranks + 1
            self.mass(hosts[name], q["wide"] + q["long"])
            self.front(on[name], hosts[name])

    # ---- inks and shapes

    def rgb(self, name):
        """A colour of matter as this body shows it now: what is made of its skin's matter is as its skin is."""
        return self.skin if name == self.look.name else lang.rgb(name)

    def ink(self, rgb, flat=False):
        """The number that stands, in the layer, for this colour on the part being drawn now. A flat colour is
        never lit or shaded (an eye, a glow)."""
        key = (rgb, flat, self.rank)
        n = self.inks.get(key)
        if n is None:
            mat = self.mats.setdefault((rgb, flat), min(62, len(self.mats) + 1))
            n = self.inks[key] = min(255, len(self.inks) + 1)
            self.mat_of[n], self.near_of[n] = mat, self.rank
        return n

    def poly(self, pts, ink, kind="poly"):
        """A filled shape. Nothing is ever drawn under the floor."""
        self.ops.append((kind, ink, [(x, max(y, self.floor)) for x, y in pts]))

    def line(self, pts, ink, wide=0.0):
        low = self.floor + max(1, round(wide * self.art)) / (2 * self.art)
        self.ops.append(("line", ink, [(x, max(y, low)) for x, y in pts], wide))

    def disc(self, x, y, r, ink):
        self.ops.append(("disc", ink, [(x, max(y, self.floor + r))], r))

    def band(self, pts, halves, ink, notch=False):
        """A limb along pts, halves[i] thick to each side of each point; never thinner than a pixel. A notch
        cuts a V into its end."""
        left, right, last = [], [], len(pts) - 1
        for i, (x, y) in enumerate(pts):
            (ax, ay), (bx, by) = pts[max(0, i - 1)], pts[min(last, i + 1)]
            d = math.hypot(bx - ax, by - ay) or 1.0
            nx, ny = (ay - by) / d * halves[i], (bx - ax) / d * halves[i]
            left.append((x + nx, y + ny))
            right.append((x - nx, y - ny))
        if notch:
            left.append(((pts[-1][0] + pts[-2][0]) / 2, (pts[-1][1] + pts[-2][1]) / 2))
        self.poly(left + right[::-1], ink)
        self.line(pts, ink)

    def flap(self, x, y, heading, long, wide, shape):
        """A flat shape from FLAPS laid from a root along a heading."""
        c, s = math.cos(math.radians(heading)), math.sin(math.radians(heading))
        return [(x + a * long * c - b * wide * s, y + a * long * s + b * wide * c) for a, b in shape]

    def spine(self, x, y, heads, step, lie=None):
        """The points of a limb from its root: a step along each heading in turn. It never goes under the
        floor: it lies along it instead, away from the body. A tentacle says how far it may lie: once down it
        stays down, and past that far its tip curls up."""
        (cr, sr), pts, lain, ran, curl = self.level, [(x, y)], False, 0.0, 0
        way = side = _sign((x - self.body.x) * cr - (y - self.body.y) * sr)
        for h in heads:
            c, s = math.cos(math.radians(h)), math.sin(math.radians(h))
            run, rise, high = c * cr - s * sr, c * sr + s * cr, self.up(x, y) - 0.4       # along the floor, and up
            if not lain or lie is None:
                way = _sign(run) if abs(run) > (0.25 if lie is None else 0.6) else side
            if lie is not None and not lain and rise < 0 and high < 2 * step:   # nearing the floor, it turns to lie
                k = max(0.0, high) / (2 * step)
                run, rise = k * run + (1 - k) * way, k * rise
                run, rise = run / math.hypot(run, rise), rise / math.hypot(run, rise)
            if high + step * rise < (0.0 if lie is None else 0.1 * step) or lain and lie is not None:
                lain = True
                if lie is not None and ran >= lie:
                    curl, step = curl + 1, 0.72 * step
                    run, rise = way * math.cos(min(3.0, 1.05 * curl)), math.sin(min(3.0, 1.05 * curl))
                else:
                    rise = -max(0.0, min(1.0, high / step))
                    run = way * math.sqrt(1 - rise * rise)
                    ran += step * abs(run)
            x, y = x + step * (run * cr + rise * sr), y + step * (rise * cr - run * sr)
            pts.append((x, y))
        return pts

    def heads(self, q, j, heading, n, bend=0.0, curl=0.0, droop=0.0, wave=0.0, trail=0.0):
        """The heading of each of a limb's n steps from its root: bent steadily, curled at the tip, hanging
        under its own weight, streaming behind as it travels, then waved (each copy in its own time), swung by
        its own sway and by how much the pose writhes."""
        p, t, how, down = self.p, self.t, q["sway"], self.down
        swing = _sway(how, t, 1.7 * q["i"] + 0.9 * j) * {"sways": 14.0, "twitches": 26.0}.get(how, 0.0)
        fold = 50 * min(0.0, p["spread"]) * _sign(_toward(heading, down))      # drawn in, it curls under
        out = []
        for i in range(n):
            u = (i + 1) / n
            h = heading + (bend + swing - fold) * u + curl * u ** 3
            h += _toward(h, down) * min(1.0, droop * u)
            h += _toward(h, down - 90) * min(1.0, trail * u)
            h += wave * math.sin(1.5 * i + 2.4 * j + q["i"])
            if how == "trails":                  # a slow wave runs down it
                h += 24 * (0.3 + 0.7 * u) * math.sin(2.2 * t - 1.3 * i + j)
            if p["wiggle"]:
                h += 26 * p["wiggle"] * u * math.sin(7 * t + 1.3 * i + 2.1 * j)
            out.append(h)
        return out

    def throb(self, q, j):
        """How much longer than itself a limb is this moment: one that pulses swells and shrinks."""
        return 1 + 0.14 * _sway("pulses", self.t, 1.7 * q["i"] + 0.9 * j) if q["sway"] == "pulses" else 1.0

    def root(self, host, angle, inward, far):
        """Where a limb leaves its host; a far twin's is drawn a little over, as the far side of a body is."""
        x, y = host.rim(angle, inward)
        return (x + self.look.back, y + 0.35 * self.look.back) if far else (x, y)

    # ---- what is drawn in what order

    def behind(self, parts, host):
        """The far twins of a mass's limbs, then the limbs that come out from behind it."""
        for far in (True, False):
            for q in parts:
                if q["kind"] in LIMBS and (q["pair"] if far else q["kind"] not in OVER):
                    self.part(q, host, far)

    def front(self, parts, host):
        """What lies on a mass: its glows and mouth, its near wings and ears, and last its eyes, which nothing
        on it may hide."""
        for q in sorted(parts, key=lambda q: q["kind"] == "eye"):
            if q["kind"] in LIMBS and q["kind"] not in OVER:
                continue
            if q["kind"] in ("eye", "glow") and q["pair"]:
                self.part(q, host, True)
            self.part(q, host, False)

    def part(self, q, host, far):
        """Every copy of a part, fanned round where it sits. Copies take turns at two nearnesses, so that an
        edge shows where one crosses the next."""
        rgb = self.rgb(q["colour"])
        rgb = _mix(rgb, FAR, 0.3) if far else rgb
        draw = getattr(self, q["kind"])
        for j, angle in enumerate(q["fans"]):
            self.rank = self.ranks + 1 + j % 2
            draw(q, host, angle, j, far, rgb)
        self.ranks += 2

    def lobe(self, q, body):
        """Where a lobe is: held out from the body on its neck, nodding with the pose and by its own sway,
        hanging a little when the body has sunk to rest."""
        p, at = self.p, q["at"]
        s = _sway(q["sway"], self.t, 1.7 * q["i"])
        swell = 1 + 0.05 * s if q["sway"] == "pulses" else 1.0
        tip = (p["nod"] - 14 * p["sink"] + (0.0 if q["sway"] == "pulses" else 4 * s)) * (1 if at <= 90 else -1)
        rx, ry = q["wide"] / 2 * swell, q["long"] / 2 * swell
        x, y = body.rim(at)
        a = math.radians(at + tip)
        out = q["neck"] + 0.55 * min(rx, ry)
        return Mass(x + out * math.cos(a), max(ry, y + out * math.sin(a)), rx, ry, _outline(q["style"]), tip,
                    self.rgb(q["colour"]))

    def mass(self, m, girth, marks=False):
        """A body or a lobe (girth is its width and height together, at rest): its outline, with a bulge that
        goes slowly round it as the pose writhes; its coat; on the body its markings and its belly, kept inside
        it; and the shade along its underside."""
        look, p, rgb, skin = self.look, self.p, m.rgb, self.ink(m.rgb)
        amp, pts = min(0.1, 0.18 * p["wiggle"]), []
        for i, (u, v) in enumerate(m.shape):
            f = 1 + amp * (v + 1) / 2 * math.sin(4 * math.pi * i / N - 1.5 * self.t) if amp else 1.0
            pts.append(m.put(u * f, v * f))
        if look.coat == "fuzzy":                         # (a belly of another colour has no fringe of this one)
            self.poly(self.tufts(m, pts, girth, -0.3 if marks and look.belly else -2.0), skin)
        self.poly(pts, skin, "mass")                     # what is drawn on it from here stays inside it
        self.fleshy.add(skin)
        if marks:
            accent = self.ink(look.accent)
            self.fleshy.add(accent)
            lie = m.ry > 1.3 * m.rx                      # a tall body's bands go round it, not along it
            if look.pattern == "spots":
                for u, v, r in look.spots:
                    self.disc(*m.put(u, v), r * min(m.rx, m.ry) + 0.4, accent)
            elif look.pattern == "speckle":              # flecks: two pixels across, unless it is drawn small
                for u, v in look.speckle:
                    self.disc(*m.put(u, v), (1.0 if self.art >= 1.6 else 0.5) / self.art, accent)
            elif look.pattern == "bands":
                edge = [(-1.3 + 0.26 * i, 1 - 0.2 * (-1.3 + 0.26 * i) ** 2) for i in range(11)]
                for c in (-0.56, -0.02, 0.52):
                    side = [((c - 0.12) * k, v) for v, k in edge] + [((c + 0.12) * k, v) for v, k in edge[::-1]]
                    self.poly([m.put(v, u + 0.25) if lie else m.put(u, v) for u, v in side], accent)
            if look.belly:                               # all of it below a line that sags as its underside does
                self.fleshy.add(self.ink(look.belly))
                self.poly([m.put(u / 4, -0.3 - 0.24 * (1 - u * u / 16)) for u in range(-5, 6)]
                          + [m.put(1.3, -1.3), m.put(-1.3, -1.3)], self.ink(look.belly))
        rise = 0.12 * p["breath"]                        # the light on it rides up as it breathes in
        if look.coat == "slick":
            shine = self.ink(_mix(rgb, WHITE, 0.55), flat=True)
            self.poly([m.put(-0.36 + 0.3 * math.cos(a) - 0.1 * math.sin(a),
                             0.5 + rise + 0.13 * math.sin(a) + 0.1 * math.cos(a))
                       for a in (i * math.pi / 6 for i in range(12))], shine)
            self.disc(*m.put(0.08, 0.68 + rise), 0.06 * (m.rx + m.ry), shine)
        elif look.coat == "smooth":
            self.disc(*m.put(-0.34 - 0.5 * rise, 0.4 + rise), 1.0 / self.art, self.ink(_tones(rgb)[1], flat=True))
        self.ops.append(("unclip", 0, [], 0.26 * m.ry))

    def tufts(self, m, pts, girth, least):
        """The outline of a mass in a fuzzy coat: a saw-toothed edge of tufts about three pixels wide, each of
        its own length. There are none lower on it than least (-1 its foot, 1 its top)."""
        n, out = max(8, round(0.5 * girth * self.art)), []
        for k in range(2 * n):
            f = (k // 2 + 0.7 * (k % 2)) * N / n
            i = int(f)
            (x0, y0), (x1, y1) = pts[i % N], pts[(i + 1) % N]
            x, y = x0 + (x1 - x0) * (f - i), y0 + (y1 - y0) * (f - i)
            if k % 2 and y > 1.0 and m.shape[i % N][1] > least:
                d, long = math.hypot(x - m.x, y - m.y) or 1.0, (2.0 + 0.7 * (k * 3 % 8 % 3)) / self.art
                x, y = x + (x - m.x) / d * long, y + (y - m.y) / d * long
            out.append((x, y))
        return out

    def seat(self, q, host, angle, r, far):
        """Where an eye or a glow sits: on the mass, well inside its outline. One of a pair sits beside its
        twin, the far one nearer the front, with room between them for the line round each."""
        x, y = host.rim(angle, 0.45)
        if q["pair"]:
            x += 1.2 * r + 0.6 if far else -0.9 * r - 0.4
            d = math.hypot((x - host.x) / host.rx, (y - host.y) / host.ry)
            if d > 0.78:
                x, y = host.x + (x - host.x) * 0.78 / d, host.y + (y - host.y) * 0.78 / d
        return x, y

    # ---- the kinds of part: each draws one copy

    def leg(self, q, host, angle, j, far, rgb):
        """A leg: from its root down to a foot on the floor, stepping with the stride. A stub is a thick
        post, a jointed leg has a knee that folds, a stilt is a stiff stick that splays. A leg less than half
        as long as its longest cannot reach the floor: it hangs."""
        p, W, L, ink = self.p, q["wide"], q["long"], self.ink(rgb)
        x, y = self.root(host, angle, 0.12, far)
        floor = max(0.35 * self.look.back if far else 0.0, y - L if L < 0.5 * self.look.legs else 0.0)
        cyc = 2 * math.pi * (p["phase"] + 0.5 * ((q["i"] + j + far) % 2))
        fx = x + 0.15 * (x - host.x) + p["swing"] * min(0.4 * L, 5.0) * math.sin(cyc)
        fy = floor + p["swing"] * min(0.2 * L, 2.5) * max(0.0, math.cos(cyc))
        if q["style"] == "stilt":
            r = max(0.6, 0.28 * W)
            side = _sign(x - host.x) if abs(x - host.x) > 0.5 else (1.0 if j % 2 else -1.0)
            fx += side * math.sqrt(max(0.0, L * L - (y - fy) ** 2))
            self.band([(x, y), (fx, fy + r)], [max(0.3, 0.2 * W), max(0.2, 0.12 * W)], ink)
            self.disc(fx, fy + r, r, ink)
        elif q["style"] == "jointed":
            ax, ay = fx, fy + 0.3 * W
            d = math.hypot(ax - x, ay - y) or 1.0
            kink = max(0.12 * L, math.sqrt(max(0.0, L * L / 4 - d * d / 4)))
            knee = ((x + ax) / 2 + (ay - y) / d * kink, (y + ay) / 2 - (ax - x) / d * kink)
            self.band([(x, y), knee, (ax, ay)], [0.5 * W, 0.36 * W, 0.26 * W], ink)
            self.disc(*knee, 0.42 * W, ink)
            self.poly([(fx - 0.35 * W, fy), (fx + 0.8 * W + 0.5, fy), (fx + 0.5 * W, fy + 0.3 * W + 0.4),
                       (fx - 0.35 * W, fy + 0.35 * W + 0.4)], ink)
        else:
            self.band([(x, y), ((x + fx) / 2, (y + fy) / 2 + 0.2 * W), (fx, fy + 0.4 * W)],
                      [0.5 * W, 0.44 * W, 0.5 * W], ink)
            self.poly([(fx - 0.6 * W, fy), (fx + 0.72 * W, fy), (fx + 0.6 * W, fy + 0.5 * W),
                       (fx - 0.5 * W, fy + 0.5 * W)], ink)

    def tentacle(self, q, host, angle, j, far, rgb):
        """A tentacle: it hangs from its root under its own weight, and what reaches the floor lies a little
        way along it and turns up at the tip. A ribbon is a flat waving band, a bead a string of beads, a curl
        tapers to a coiled tip."""
        p, W, style, n, ink, first = self.p, q["wide"], q["style"], 8, self.ink(rgb), len(self.ops)
        L = q["long"] * (1 + 0.15 * p["reach"] + 0.35 * min(0.0, p["spread"])) * self.throb(q, j)
        x, y = self.root(host, angle, 0.1, far)
        curl = 240 * _sign(x - host.x) if style == "curl" else 0.0
        heads = self.heads(q, j, angle, n, curl=curl, droop=(0.9 if style == "curl" else 2.2) * (1 - 0.7 * p["reach"]),
                           wave=18.0 if style == "ribbon" else 7.0, trail=0.7 * p["swing"])
        pts = self.spine(x, y, heads, L / n, lie=L * (0.18 + 0.06 * (j % 3)))
        if style == "ribbon":
            self.band(pts, [0.5 * W * (1 - 0.65 * i / n) for i in range(n + 1)], ink)
        elif style == "bead":
            self.line(pts, ink)
            for i, (bx, by) in enumerate(pts[1:]):
                self.disc(bx, by, max(0.5, 0.5 * W * (1 - 0.5 * i / n)), ink)
        else:
            self.band(pts, [0.5 * W * (1 - i / n) for i in range(n + 1)], ink)
        self.hung.update(range(first, len(self.ops)))

    def feeler(self, q, host, angle, j, far, rgb):
        """A feeler: a fine stalk arching forward. A thread is only that, a club ends in a knob, a plume is
        barbed like a feather."""
        p, W, n, ink = self.p, q["wide"], 5, self.ink(rgb)
        L = q["long"] * (1 + 0.25 * p["reach"] + 0.35 * min(0.0, p["spread"])) * self.throb(q, j)
        heads = self.heads(q, j, angle, n, bend=32 * (1 - p["reach"]) * _sign(_toward(angle, 0)),
                           trail=0.4 * p["swing"])
        pts = self.spine(*self.root(host, angle, 0.08, far), heads, L / n)
        self.line(pts, ink, 0.3 * W)
        if q["style"] == "club":
            self.disc(*pts[-1], max(0.9, 0.7 * W), ink)
        elif q["style"] == "plume":
            for i in range(1, n + 1):
                (x, y), barb = pts[i], (0.9 * W + 0.9) * (1.15 - 0.5 * i / n)
                for side in (125, -125):
                    a = math.radians(heads[i - 1] + side)
                    self.line([(x, y), (x + barb * math.cos(a), y + barb * math.sin(a))], ink)

    def tail(self, q, host, angle, j, far, rgb):
        """A tail, curling up from the back. A whip tapers to nothing, a brush ends in a tuft, a fan spreads
        to a notched end."""
        p, W, n, ink = self.p, q["wide"], 6, self.ink(rgb)
        L = q["long"] * (1 + 0.15 * p["reach"] + 0.3 * min(0.0, p["spread"])) * self.throb(q, j)
        heads = self.heads(q, j, angle, n, bend=58 * _sign(_toward(angle, 90)) * (1 - 0.7 * p["reach"]),
                           trail=0.3 * p["swing"])
        pts = self.spine(*self.root(host, angle, 0.1, far), heads, L / n)
        if q["style"] == "brush":
            self.band(pts, [0.5 * W * k for k in (0.4, 0.4, 0.42, 0.55, 1.0, 1.3, 0.8)], ink)
        elif q["style"] == "fan":
            self.band(pts, [0.5 * W * (0.3 + 1.6 * i / n) for i in range(n + 1)], ink, notch=True)
        else:
            self.band(pts, [0.5 * W * (1 - 0.85 * i / n) for i in range(n + 1)], ink)

    def spike(self, q, host, angle, j, far, rgb):
        """A spike. A horn is a thick curved cone, a spine a straight needle, a sprig a twig with buds."""
        p, W, n, ink = self.p, q["wide"], 3, self.ink(rgb)
        L = q["long"] * (1 + 0.25 * p["spread"]) * (1.2 if q["style"] == "spine" else 1.0) * self.throb(q, j)
        back = _sign(_toward(angle, 180))
        heads = self.heads(q, j, angle + 40 * back * max(0.0, -p["spread"]), n,
                           bend=58 * back if q["style"] == "horn" else 0.0)
        pts = self.spine(*self.root(host, angle, 0.1, far), heads, L / n)
        if q["style"] == "horn":
            self.band(pts, [0.62 * W, 0.46 * W, 0.22 * W, 0.0], ink)
        elif q["style"] == "spine":
            self.band(pts, [0.22 * W, 0.15 * W, 0.08 * W, 0.0], ink)
        else:
            self.line(pts, ink, 0.25 * W)
            bud = max(0.7, 0.42 * W)
            for i, (x, y) in enumerate(pts[1:]):
                a = math.radians(heads[i] + (90 if i % 2 else -90))
                out = 0.0 if i == n - 1 else bud
                self.disc(x + out * math.cos(a), y + out * math.sin(a), bud, ink)

    def wing(self, q, host, angle, j, far, rgb):
        """A wing: a flat shape about its root. It beats with the stride, from well above the back to below
        it; it folds along the back and opens wide. A leaf is one blade, a bat wing a scalloped web on fingers,
        a feather wing stepped quills."""
        p, style = self.p, q["style"]
        beat = 22 + 48 * _stroke(p["phase"] + 0.08 * j)        # how far above the level it is in its stroke
        h = angle + p["swing"] * _toward(angle, 180 - beat if angle >= 90 else beat)
        h += 6 * _sway(q["sway"], self.t, 1.7 * q["i"] + 0.9 * j) - (14 if far else 0)
        h += _toward(h, 205) * 0.8 * max(0.0, -p["spread"]) - 22 * max(0.0, p["spread"])
        L = q["long"] * (1 - 0.2 * max(0.0, -p["spread"]))
        W = q["wide"] * (1 + 0.15 * p["spread"] - 0.15 * max(0.0, -p["spread"]))
        x, y = self.root(host, angle, 0.3, far)
        self.poly(self.flap(x, y, h, L, W, FLAPS[style]), self.ink(rgb))
        vein = self.ink(_mix(rgb, FAR, 0.38))
        for ends in VEINS[style]:
            self.line(self.flap(x, y, h, L, W, ends), vein)

    def ear(self, q, host, angle, j, far, rgb):
        """An ear. A flop comes out from the edge of what it is on and hangs down beside it; a point stands up
        sharp; a round one is a disc set into the edge. The last two show their inside."""
        p, W, L, ink = self.p, q["wide"], q["long"], self.ink(rgb)
        s = _sway(q["sway"], self.t, 1.7 * q["i"] + 0.9 * j)
        if q["sway"] == "pulses":
            L, s = L * (1 + 0.08 * s), 0.0
        open_ = max(0.0, p["spread"])
        if q["style"] == "flop":                # out from the edge and over; it lifts as it opens
            heads = self.heads(q, j, angle, 4, droop=1.5 * (1 - 0.8 * open_))
            self.band(self.spine(*self.root(host, angle, 0.14, far), heads, L / 4),
                      [0.5 * W * k for k in (0.6, 1.0, 1.05, 0.9, 0.5)], ink)
            return
        h = (angle + 8 * s - 14 * open_ * _sign(_toward(angle, 90))
             + 30 * min(0.0, p["spread"]) * _sign(_toward(angle, 180)))
        L *= 1 + 0.15 * p["spread"]
        inner = self.ink(_mix(rgb, (250, 214, 204), 0.42))
        x, y = self.root(host, angle, 0.14, far)
        if q["style"] == "point":
            self.poly(self.flap(x, y, h, L, W, FLAPS["point"]), ink)
            if not far:
                self.poly(self.flap(x, y, h, L, W, FLAPS["inner"]), inner)
        else:
            r = max(1.0, (W + L) / 4)
            x, y = x + 0.7 * r * math.cos(math.radians(h)), y + 0.7 * r * math.sin(math.radians(h))
            self.disc(x, y, r, ink)
            if not far:
                self.disc(x, y, 0.5 * r, inner)

    def eye(self, q, host, angle, j, far, rgb):
        """An eye: a light ball ringed in dark with a dark pupil, so it always reads; its colour is the iris
        and the lid. A dot is a bead of a pupil, a round eye has an iris, a slit an upright pupil. The far
        twin sits beside it, nearer the front, a little smaller. An eye too small to be drawn round is set
        out pixel by pixel instead (_small_eye)."""
        p, look, style, art = self.p, self.look, q["style"], self.art
        r = max(1.0, q["wide"] / 2)
        x, y = self.seat(q, host, angle, r, far)
        r *= 0.8 if far else 1.0
        s = _sway(q["sway"], self.t, 1.7 * q["i"] + 0.9 * j)
        beat, gaze = (1 + 0.22 * s, p["look"]) if q["sway"] == "pulses" else (1.0, p["look"] + 0.25 * s)
        lid, pupil = _mix(rgb, host.rgb, 0.35), self.ink(PUPIL, flat=True)
        if not far and self.eye_at is None:
            self.eye_at = (x, y)
        across = max(3, round(2 * r * art))
        if across <= 6:
            down = across if p["blink"] > 0.85 else round(p["blink"] * across) if p["blink"] > 0.05 else 0
            inks = {" ": 0, "#": look.outline, "o": SCLERA, "i": rgb, "@": PUPIL, "-": lid,
                    "=": _line_on(lid, look.outline)}
            rows = _small_eye(across, style, max(-1, min(1, round(1.6 * gaze))), down)
            self.ops.append(("stamp", [[self.ink(inks[c], flat=True) if c != " " else 0 for c in row] for row in rows],
                             [(x, max(y, self.floor + 0.5 * (across + 1) / art))]))
            return
        self.disc(x, y, r + 0.5, self.ink(look.outline, flat=True))
        if p["blink"] > 0.85:                    # shut: only the lid, and the line where it meets
            self.disc(x, y, r, self.ink(lid, flat=True))
            self.line([(x - 0.8 * r, y - 0.1 * r), (x, y - 0.4 * r), (x + 0.8 * r, y - 0.1 * r)],
                      self.ink(_line_on(lid, look.outline), flat=True))
            return
        self.disc(x, y, r, self.ink(SCLERA, flat=True))
        iris = r * (0.5 * beat if style == "dot" else 0.74 if style == "round" else 0.8)
        gaze *= (r - iris) * 0.9
        if style == "dot":                       # no pupil is less than four pixels across
            self.disc(x + gaze, y, max(iris, 2 / art), pupil)
        else:
            self.disc(x + gaze, y, iris, self.ink(rgb, flat=True))
            if style == "round":
                self.disc(x + 1.2 * gaze, y, max(0.42 * r * beat, 2 / art), pupil)
            else:
                w, h = max(1 / art, 0.2 * r * beat), 0.72 * r
                self.poly([(x + gaze - w, y - h), (x + gaze + w, y - h), (x + gaze + w, y + h), (x + gaze - w, y + h)],
                          pupil)
            self.disc(x + gaze - 0.4 * r, y + 0.42 * r, 0.12 * r, self.ink(WHITE, flat=True))
        if p["blink"] > 0.05:
            edge = y + r + 0.3 - (2 * r + 0.3) * p["blink"]
            self.poly([(x + (r + 0.2) * math.cos(a), max(edge, y + (r + 0.2) * math.sin(a)))
                       for a in (i * math.pi / 8 for i in range(16))], self.ink(lid, flat=True))

    def mouth(self, q, host, angle, j, far, rgb):
        """A mouth, opening with the pose. A line is a slit, a smile turns up, a beak is two hard wedges
        that stick out, a maw is a dark gape with teeth."""
        look, style, w = self.look, q["style"], q["wide"]
        gape = self.p["mouth"]
        hollow = self.ink(_mix(rgb, (30, 10, 24), 0.72), flat=True)
        x, y = host.rim(angle, 0.2 if style == "beak" else 0.45)
        self.mouth_at = (x + 0.4 * w, y)
        if style == "beak":
            g = 0.32 * w * gape
            self.poly([(x - 0.15 * w, y - 0.05 * w), (x + 0.8 * w, y - 0.08 * w - g), (x - 0.15 * w, y - 0.36 * w)],
                      self.ink(_mix(rgb, FAR, 0.25)))
            self.rank += 1
            self.poly([(x - 0.2 * w, y + 0.42 * w), (x + 1.05 * w, y + 0.04 * w + g), (x - 0.2 * w, y - 0.04 * w)],
                      self.ink(rgb))
            self.rank -= 1
            return
        arc = [(k / 4 - 0.5, (0.34 if style == "smile" else 0.0) * ((k / 2 - 1) ** 2 - 0.5)) for k in range(5)]
        if style == "maw":
            h = w * (0.16 + 0.42 * gape)
            self.poly([(x - 0.5 * w, y), (x - 0.38 * w, y + h), (x + 0.4 * w, y + h), (x + 0.5 * w, y),
                       (x + 0.4 * w, y - h), (x - 0.38 * w, y - h)], hollow)
            tooth, n = self.ink(TOOTH, flat=True), max(2, min(5, round(w / 1.8)))
            for k in range(n):
                tx, tw = x + w * (0.84 * (k + 0.5) / n - 0.42), 0.36 * w / n
                self.poly([(tx - tw, y + h), (tx + tw, y + h), (tx, y + 0.25 * h)], tooth)
                if gape > 0.3:
                    self.poly([(tx - tw, y - h), (tx + tw, y - h), (tx, y - 0.4 * h)], tooth)
        elif gape > 0.12:
            h = 0.5 * w * gape
            top = [(x + u * w, y + v * w + (0.0 if style == "smile" else h * (1 - 4 * u * u))) for u, v in arc]
            low = [(x + u * w, y + v * w - h * (1 - 4 * u * u) * (2.0 if style == "smile" else 1.0)) for u, v in arc]
            self.poly(top + low[::-1], hollow)
            if gape > 0.4:
                self.disc(x, low[2][1] + 0.3 * h, 0.3 * w * gape, self.ink(rgb, flat=True))
        else:                                    # shut: a lip in its own colour, clear of the skin, on a dark line
            lip = self.ink(_apart(rgb, ((host.rgb, 0.25),)), flat=True)
            for k, ink in enumerate((self.ink(look.outline, flat=True), lip, lip)[:3 if self.art >= 1.75 else 2]):
                self.line([(x + u * w, y + v * w + (k - 1) / self.art) for u, v in arc], ink)

    def glow(self, q, host, angle, j, far, rgb):
        """A glow, bright in its colour and brighter as the pose glows: always lighter than what it is on, and
        ringed in that thing's shade. An orb has a hot core, a ring a dark middle, spots are three small
        lights."""
        style = q["style"]
        s = _sway(q["sway"], self.t, 1.7 * q["i"] + 0.9 * j)
        lit = max(0.0, min(1.0, self.p["glow"] + (0.25 + 0.25 * s if q["sway"] == "pulses" else 0.1)))
        lit = round(4 * lit) / 4
        r = max(1.0, q["wide"] / 2)
        x, y = self.seat(q, host, angle, r, far)
        r *= (0.8 if far else 1.0) * (1 + 0.12 * lit)
        base = lang.rgb(q["colour"])
        bright = _apart(_mix(base, WHITE, 0.2 + 0.4 * lit), ((host.rgb, 0.1),), ways=(1,))
        core = self.ink(_mix(bright, WHITE, 0.5 + 0.5 * lit), True)
        ring, bright = self.ink(_tones(host.rgb)[2], True), self.ink(bright, True)
        if style == "spots":
            at = [(x + 0.55 * r * math.cos(math.radians(a)), y + 0.55 * r * math.sin(math.radians(a)))
                  for a in (90, 210, 330)]
            for k, ink in ((0.42 * r + 1 / self.art, ring), (0.42 * r, bright if lit < 0.75 else core)):
                for sx, sy in at:
                    self.disc(sx, sy, k, ink)
        else:
            self.disc(x, y, r + 1 / self.art, ring)
            self.disc(x, y, r, bright)
            if style == "ring":
                self.disc(x, y, 0.56 * r, self.ink(_mix(base, BLACK, 0.5 - 0.3 * lit), True))
            else:
                self.disc(x - 0.2 * r, y + 0.2 * r, 0.5 * r, core)
        self.glows.append((x, y, r * (1 + lit)))

    # ---- from shapes to a picture

    def seen(self):
        """Its shapes by number, but for the markings of a mass, which show only where the mass is."""
        inside = False
        for i, op in enumerate(self.ops):
            if not inside and op[2]:
                yield i, op
            inside = op[0] == "mass" or inside and op[0] != "unclip"

    def reach(self):
        """How far to either side of its centre line the figure goes, and how high."""
        pts = [pt for _, op in self.seen() for pt in op[2]]
        return max(abs(x) for x, _ in pts), max(y for _, y in pts)

    def span(self, d, e, f):
        """How low what it lies on comes, and how high any of it comes, turned over by a roll. What only hangs
        from it holds nothing up; the floor it stood on does, until it has turned away from it."""
        ys = [(i in self.hung, d * x + e * y + f, {"disc": 1.0, "line": 0.5}.get(op[0], 0.0) and op[3])
              for i, op in self.seen() for x, y in op[2]]
        return min([f] + [y - r for hung, y, r in ys if not hung]), max(y + r for _, y, r in ys)

    def fill(self, m, art, kx, ky):
        """The layer: every shape filled in with its ink, its points put through the pose (m takes units to
        pixels). Round things are drawn as whole pixels, so that a small one is still round."""
        a, b, c, d, e, f = m
        size = (round(LAYER_W * art), round(LAYER_H * art))
        layer, under, keep = Image.new("L", size, 0), None, None
        self.shade = Image.new("L", size, 0)
        pen = ImageDraw.Draw(layer)
        for op in self.ops:
            kind, ink = op[0], op[1]
            if kind == "poly":
                pen.polygon([(a * x + b * y + c, d * x + e * y + f) for x, y in op[2]], fill=ink)
            elif kind == "line":
                pen.line([(a * x + b * y + c, d * x + e * y + f) for x, y in op[2]], fill=ink,
                         width=max(1, round(op[3] * art)), joint="curve")
            elif kind == "disc":
                (x, y), r = op[2][0], op[3]
                w, h = max(1, round(2 * r * kx)), max(1, round(2 * r * ky))
                x0, y0 = round(a * x + b * y + c - (w - 1) / 2), round(d * x + e * y + f - (h - 1) / 2)
                (pen.rectangle if min(w, h) < 3 else pen.ellipse)([x0, y0, x0 + w - 1, y0 + h - 1], fill=ink)
            elif kind == "stamp":               # set out by the pixel; the other way round if it is turned about
                (x, y), rows = op[2][0], [row[::-1] for row in ink] if a < 0 else ink
                w, h = len(rows[0]), len(rows)
                bit = Image.frombytes("L", (w, h), bytes(v for row in rows for v in row))
                layer.paste(bit, (round(a * x + b * y + c - (w - 1) / 2), round(d * x + e * y + f - (h - 1) / 2)),
                            bit.point(SOLID))
            elif kind == "mass":                # a mass, trimmed of stray pixels; it hides the shade behind it
                keep = Image.new("L", size, 0)
                ImageDraw.Draw(keep).polygon([(a * x + b * y + c, d * x + e * y + f) for x, y in op[2]], fill=255)
                keep = _trim(keep)
                layer.paste(ink, (0, 0), keep)
                self.shade.paste(0, (0, 0), keep)
                under, layer = layer, Image.new("L", size, 0)      # what follows is kept only where it is
                pen = ImageDraw.Draw(layer)
            else:                               # and it is shaded along its underside, as deep as it is told
                under.paste(layer, (0, 0), ImageChops.darker(keep, layer.point(SOLID)))
                layer = under
                pen = ImageDraw.Draw(layer)
                below = _shift(keep, 0, -max(1, round(op[3] * ky)))
                self.shade = ImageChops.lighter(self.shade, ImageChops.subtract(keep, below))
        return layer

    def palette(self):
        """The colours of the layer once painted: each colour plain, lit and shaded, and the outline last."""
        flat = [0] * 768
        for (rgb, even), mat in self.mats.items():
            for tone, colour in enumerate((rgb,) * 3 if even else _tones(rgb)):
                flat[(tone * 64 + mat) * 3:(tone * 64 + mat) * 3 + 3] = colour
        flat[765:768] = self.look.outline
        return flat


def paint(px, fig, art):
    """Colour the layer. The light comes from above: the top of the creature is lit and its underside is in
    shade, a nearer part is lit along its top and shades what is beside and under it, and a dark line goes all
    round."""
    off, lighter, subtract = _shift, ImageChops.lighter, ImageChops.subtract
    mat, near, solid = px.point(fig.mat_of), px.point(fig.near_of), px.point(SOLID)
    deep = 2 if art >= 1.4 else 1
    lit = lighter(subtract(solid, off(solid, 0, deep)), subtract(near, off(near, 0, 1)).point(SOLID))
    low = lighter(subtract(solid, off(solid, 0, -deep)),
                  ImageChops.multiply(fig.shade, px.point([255 if v in fig.fleshy else 0 for v in range(256)])))
    for dx, dy in ((1, 0), (-1, 0), (0, 1)):                   # beside or under a nearer part
        low = lighter(low, subtract(off(near, dx, dy), near).point(SOLID))
    tone = Image.new("L", px.size, 0)
    tone.paste(128, (0, 0), ImageChops.multiply(low, solid))
    tone.paste(64, (0, 0), lit)
    flat = [0] * 256
    for (_, even), m in fig.mats.items():
        flat[m] = 255 if even else 0
    tone.paste(0, (0, 0), mat.point(flat))
    out = ImageChops.add(mat, tone)
    edge = solid
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        edge = lighter(edge, off(solid, dx, dy))
    out.paste(255, (0, 0), subtract(edge, solid))
    out.putpalette(fig.palette())
    rgba = out.convert("RGBA")
    rgba.putalpha(edge)
    return rgba


def _posed(pose):
    """A pose with every key there and inside what it may be; never quite edge-on."""
    p = {}
    for k, (lo, hi) in LIMITS.items():
        v = pose.get(k, REST[k])
        p[k] = max(lo, min(hi, float(v))) if v == v else REST[k]
    if abs(p["turn"]) < 0.02:
        p["turn"] = 0.02
    return p


def draw(spec, pose, ppu, against=None):
    """A body in a pose, as (an RGBA picture, anchors). spec is {"body": ..., "parts": [...]} as language.py
    checks them. The picture is LAYER_W by LAYER_H units at ppu pixels a unit: the creature faces right, stands on
    the row ORIGIN_Y units down and is centred on the column ORIGIN_X units across (before the pose's dx).
    against is the (wall, floor) colours of its room, which its skin is kept apart from; None is the bare room.

    anchors, in units from (its centre line, the floor): "top" (dx, up) just above its highest point, "mouth"
    and "eye" (dx, up) or None, "glows" [(dx, up, radius), ...] one for each light it carries, "half_w" half
    the width of its shadow (as wide as what is drawn within three units of its lowest point, and a share of
    what overhangs that), "lift" how far its lowest point is off the floor, "height" how tall it is.

    A pose that would take it out of the top of the layer is held to what fits: it is stretched and lifted
    only as far as there is room."""
    room = tuple(tuple(int(v) for v in c) for c in against) if against else BARE
    look = _look(json.dumps(spec, sort_keys=True), room)
    p = _posed(pose)
    art = min(float(ppu), PIXEL)
    fig = Figure(look, p, art)
    top = fig.reach()[1]
    if not p["roll"] and top * (1 - p["squash"]) + p["lift"] > HEAD:       # it would go out of the top of its
        p["squash"] = max(p["squash"], 1 - HEAD / top)                     # layer: the pose is held to what fits
        p["lift"] = max(0.0, min(p["lift"], HEAD - top * (1 - p["squash"])))
        fig = Figure(look, p, art)

    sx, sy = 1 + 0.6 * p["squash"], 1 - p["squash"]
    lean = max(-LEAN / look.tall, min(LEAN / look.tall, math.tan(math.radians(p["lean"]))))
    a, b, c, d, e, f = sx, lean, 0.0, 0.0, sy, p["lift"]
    if p["roll"]:                              # turned over about its middle, it lies on whatever is lowest now
        cr, sr = math.cos(math.radians(p["roll"])), math.sin(math.radians(p["roll"]))
        for last in (False, True):
            sx, sy = 1 + 0.6 * p["squash"], 1 - p["squash"]
            mx, my = fig.body.y * lean, fig.body.y * sy
            a, b, c, d, e = cr * sx, cr * lean - sr * sy, mx - cr * mx + sr * my, sr * sx, sr * lean + cr * sy
            rest = my - sr * mx - cr * my
            low, top = fig.span(d, e, rest)
            held = max(0.0, min(p["lift"], HEAD - top + low))
            f = rest - low + held
            if last or (held >= p["lift"] and top - low <= HEAD):
                break
            p["lift"] = held                   # it would go out of the top of its layer: held to what fits, as
            if top - low > HEAD:               # it is upright, and what hangs from it hangs from where it is
                p["squash"] = min(0.0, 1 - sy * HEAD / (top - low)) if p["squash"] < 0 else 0.0
            fig = Figure(look, p, art)
        if top - low > HEAD:                   # still too tall, lying as it does: all of it is drawn smaller
            k = HEAD / (top - low)
            a, b, c, d, e, sx, sy = a * k, b * k, c * k, d * k, e * k, sx * k, sy * k
            f = (rest - low) * k
    turn = p["turn"]

    def at(x, y):
        return (a * x + b * y + c) * turn + p["dx"], d * x + e * y + f

    m = (a * turn * art, b * turn * art, (ORIGIN_X + c * turn + p["dx"]) * art - 0.5,
         -d * art, -e * art, (ORIGIN_Y - f) * art - 0.5)
    layer = fig.fill(m, art, art * sx * abs(turn), art * sy)
    box = layer.getbbox() or (round(ORIGIN_X * art), round(ORIGIN_Y * art) - 1, round(ORIGIN_X * art) + 1,
                              round(ORIGIN_Y * art))
    peak = layer.crop((box[0], box[1], box[2], box[1] + 1)).getbbox() or (0, 0, box[2] - box[0], 1)
    foot = layer.crop((0, box[3] - max(2, round(3 * art)), layer.width, box[3])).getbbox() or box
    anchors = {"half_w": (0.65 * (foot[2] - foot[0]) + 0.35 * (box[2] - box[0])) / 2 / art,
               "top": ((box[0] + (peak[0] + peak[2]) / 2) / art - ORIGIN_X, ORIGIN_Y - box[1] / art + 1.5),
               "mouth": at(*fig.mouth_at) if fig.mouth_at else None,
               "eye": at(*fig.eye_at) if fig.eye_at else None,
               "glows": [at(x, y) + (r,) for x, y, r in fig.glows],
               "lift": max(0.0, ORIGIN_Y - box[3] / art),
               "height": (box[3] - box[1]) / art}
    out = paint(layer, fig, art)
    size = (round(LAYER_W * ppu), round(LAYER_H * ppu))
    return (out if out.size == size else out.resize(size, Image.Resampling.NEAREST)), anchors


# ------------------------------------------------------------------- poses ----

def _travel(p, gait, t, pace):
    """Getting about, by its gait: walking on its legs, flapping its wings in the air, or pulling itself along
    by its tentacles in pulses."""
    k = 0.4 + 0.6 * max(0.0, min(1.0, pace))
    if gait == "walk":
        phase = (t * (1.1 + 1.1 * k)) % 1
        p.update(swing=k, phase=phase, lean=4 * k, squash=0.035 * k * math.sin(4 * math.pi * phase))
    elif gait == "flap":
        phase = (t * 2.6) % 1                  # the body bobs against the wings: up as they come down
        p.update(swing=1.0, phase=phase, lean=7 * k, lift=1.0 - _stroke(phase))
    else:
        phase = (t * 0.8) % 1
        beat = math.sin(2 * math.pi * phase)
        p.update(swing=k, phase=phase, squash=0.15 * k * beat, lean=5 * k, reach=0.3 + 0.3 * beat)


def _bump(u, a, b):
    """A single smooth rise and fall while u goes from a to b; nothing outside."""
    return math.sin(math.pi * (u - a) / (b - a)) if a < u < b else 0.0


def _ability(p, a, age, t):
    """An ability the organism made: its keys, eased one into the next over its seconds."""
    keys = a["keys"]
    u = max(0.0, min(1.0, age / max(0.1, a.get("seconds", 4.0))))
    i = max(0, min(len(keys) - 2, next((j for j in range(len(keys) - 1) if u <= keys[j + 1]["at"]), len(keys) - 2)))
    k = ease((u - keys[i]["at"]) / max(1e-6, keys[i + 1]["at"] - keys[i]["at"]))
    for name, (_, _, plain) in lang.KEY.items():
        if name != "at":
            p[name] = lerp(keys[i].get(name, plain), keys[i + 1].get(name, plain), k)


def pose_for(spec, act, age, t, moving=False, pace=0.0, data=None):
    """The pose for an act (an acts.Do, or its string) age seconds in, at clock t. moving: it is travelling;
    pace, 0 to 1, how near its full speed. data is the act's own: {"ability": ...} for Do.DO, {"thing": ...}
    for Do.USE. An act it does not know is posed as PULSE."""
    look = _look(json.dumps(spec, sort_keys=True), BARE)
    act, data, seed = str(act), data or {}, look.seed % 97 / 9
    swell = math.sin(2 * math.pi * 0.35 * t + seed)
    p = dict(REST, t=t, breath=0.5 + 0.5 * math.sin(1.1 * t + seed))
    if act == Do.USE:
        use = (data.get("thing") or {}).get("use")
        act = {"rest": Do.REST, "play": "play", "feed": "feed"}.get(use, "attend")

    if act == Do.STILL:
        p["breath"] *= 0.35
    elif act == Do.GATHER:
        k = ease(age / 1.2)
        p.update(squash=k * (0.16 + 0.03 * swell), sink=0.4 * k, spread=-0.8 * k,
                 glow=k * (0.5 + 0.4 * math.sin(1.6 * t)))
    elif act == Do.REST:
        k = ease(age / 1.5)
        slow = math.sin(0.8 * t + seed)
        p.update(sink=k, blink=1.0 if k > 0.4 else 0.0, squash=k * (0.06 + 0.03 * slow), breath=0.5 + 0.5 * slow,
                 spread=-0.6 * k, look=0.0)
    elif act in MOVING and moving and look.gait:
        _travel(p, look.gait, t, pace)
    elif act in MOVING:
        p["look"] = 0.9
    elif act == "play":
        hop = abs(math.sin(4.2 * age))
        p.update(lift=5.5 * hop, squash=0.16 * (1 - hop) ** 3 - 0.08 * hop, wiggle=0.5, mouth=0.4, spread=0.5 * hop,
                 reach=0.5)
    elif act == "feed":
        p.update(lean=10 * ease(age / 0.6), nod=-6.0, mouth=0.5 + 0.5 * math.sin(7 * t), look=0.9)
    elif act == "attend":
        p.update(lean=6 * ease(age / 0.8), look=0.9, breath=0.35 * p["breath"])
    elif act == Do.WATCH:
        p.update(look=0.0, lean=-4 * ease(age / 0.8), nod=4.0)
    elif act == Do.LISTEN:
        p.update(spread=0.85 * ease(age / 0.5), lean=3.0, look=0.25, breath=0.3 * p["breath"])
    elif act == Do.CALL:
        cry = max(0.0, math.sin(2 * math.pi * 1.1 * age)) ** 0.6
        p.update(mouth=cry, breath=cry, squash=-0.07 * cry, nod=8 * cry, spread=0.4 * cry)
    elif act == Do.FEEL:
        p.update(reach=0.75 + 0.25 * math.sin(2.3 * t), wiggle=0.7, lean=4.0)
    elif act == Do.SHINE:
        k = ease(age / 0.8)
        p.update(glow=k * (0.7 + 0.3 * math.sin(1.5 * t)), squash=-0.04 * k, spread=0.3 * k)
    elif act == Do.DO and data.get("ability"):
        _ability(p, data["ability"], age, t)
        p["phase"] = (1.5 * t) % 1
    elif act == Do.MAKE:        # it draws up tight and trembles, its glow beating faster the longer it has been
        k, hot = ease(age / 1.5), min(1.0, age / 20)
        beat = math.sin(2 * math.pi * (age + 0.05 * age * age if age < 20 else 3 * age - 20))
        jolt = 1.0 if int(12 * t) * 0.618 % 1 < 0.5 else -1.0          # a tremble: a whole pixel to and fro
        p.update(squash=k * (-0.15 + 0.03 * hot * jolt), spread=-k, sink=0.3 * k, breath=0.5 + 0.5 * beat,
                 glow=k * (0.4 + 0.25 * hot + 0.3 * beat), dx=k * (0.4 + 0.2 * hot) * jolt,
                 wiggle=0.25 * k * (0.5 + 0.5 * hot))
    elif act == Do.BLOOM:
        u = min(1.0, age / 1.5)
        p.update(squash=-0.26 * _bump(u, 0.0, 0.45) + 0.12 * _bump(u, 0.45, 0.75), lift=1.5 * _bump(u, 0.0, 0.45),
                 breath=env(u, 0.2, 0.6), glow=env(u, 0.12, 0.3), spread=env(u, 0.2, 0.7), reach=env(u, 0.2, 0.7))
    elif act == Do.TOUCHED:
        u = min(1.0, age / 1.2)
        p.update(squash=0.24 * math.exp(-3.4 * age) * math.cos(2 * math.pi * 2.3 * age), wiggle=1 - ease(u),
                 look=0.0, spread=0.6 * (1 - u))
    elif act == Do.EAT:
        u = min(1.0, age / 1.5)
        p.update(lean=12 * env(u, 0.2, 0.7), nod=-8 * env(u, 0.2, 0.7), mouth=env(u, 0.18, 0.4) if u < 0.55 else 0.0,
                 squash=0.12 * math.sin(math.pi * max(0.0, min(1.0, (u - 0.5) / 0.35))), look=0.9)
    elif act == Do.WAKE:
        u = min(1.0, age / 1.5)
        p.update(sink=1 - ease(u / 0.35), squash=-0.2 * env(u, 0.45, 0.7), spread=0.7 * env(u, 0.4, 0.75),
                 reach=0.8 * env(u, 0.4, 0.75), blink=1.0 if u < 0.25 else 0.0)
    else:                       # PULSE: all a new blob can do. It swells and settles, and its edge is never still
        p.update(squash=-0.1 * swell, breath=0.5 + 0.5 * swell, wiggle=0.35, lean=1.5 * math.sin(0.5 * t + seed))

    if look.gait == "flap" and p["sink"] < 0.5 and not p["swing"]:     # held in the air, its wings keep beating,
        wide, phase = 1 + min(0.0, p["spread"]), (2.0 * t) % 1         # unless they are folded
        p.update(swing=0.55 * wide, phase=phase, lift=p["lift"] + 0.5 * wide * (1 - _stroke(phase)))
    if look.eyes and act != Do.REST and (t + seed) % 4.3 < 0.14:
        p["blink"] = 1.0
    for k, (lo, hi) in LIMITS.items():                                 # whatever was added up, a pose keeps to these
        if k in p:
            p[k] = max(lo, min(hi, p[k]))
    return p
