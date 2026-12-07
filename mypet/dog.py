"""The dog, as a puppet: body, legs, head, ear and tail drawn once each, then turned at their joints.

A pose is a handful of numbers (how the body tilts, the angle of each leg, the head, ear and tail, the
eyes and mouth, and how the whole dog is lifted, squashed or rolled). pose_for() makes one from what
the dog is doing and how far into it it is. draw() turns a pose into a picture with Pillow.

Coordinates are in units; y grows downwards and the ground is y = 0. Angles turn anticlockwise, as
Pillow's do: a leg at 0 points straight down, and a positive angle swings its foot forward.
"""

import math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


# A Bernese mountain dog: a black coat, rust on the cheeks, brows and legs, and white on the blaze,
# muzzle, chest, paws and tail tip.
COATS = (                    # base, shade, light (blaze, muzzle, chest, paws)
    ((44, 42, 50), (26, 25, 31), (246, 244, 238)),
)
RUST, RUST_SHADE = (178, 98, 46), (128, 68, 32)
NOSE, EYE, IRIS, LID, TONGUE, BALL = ((28, 24, 26), (22, 18, 20), (104, 60, 30), (190, 170, 160), (232, 112, 120),
                                      (222, 72, 60))


def rot(x, y, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c + y * s, -x * s + y * c


def lerp(a, b, k):
    return a + (b - a) * k


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def env(u, a=0.22, b=0.82):
    """0 at the start, 1 while a pose is held, back to 0 at the end: u runs 0 to 1."""
    if u < a:
        return ease(u / a)
    if u > b:
        return ease((1 - u) / (1 - b))
    return 1.0


class Look:
    """Sizes of this dog's parts in units: a puppy has a big head and short legs."""

    def __init__(self, grown):
        y = 1 - grown
        self.hk, self.bk, self.lk = 1 + 0.32 * y, 1 - 0.08 * y, 1 - 0.18 * y
        self.rx, self.ry = 15 * self.bk, 8.5 * self.bk
        self.leg, self.legw = 13 * self.lk, 5.6
        self.shoulder, self.hip = (9 * self.bk, 2.5), (-9.5 * self.bk, 2.5)
        self.neck, self.tail = (12 * self.bk, -5 * self.bk), (-14 * self.bk, -3 * self.bk)
        self.tail_len = 11


# ----------------------------------------------------------------- parts ----
#
# Each part is drawn once, small and without smoothing, at `art` pixels a unit: pixel art. Shapes are
# smooth curves through a few points (a Catmull-Rom spline), filled flat; markings are painted on top
# and kept inside the part's outline. Shading is added after a part is turned for a pose, so the
# light always comes from above.

PIXEL = 3.0                  # at most this many pixels a unit: past it the dog is scaled up crisply


def _mix(a, b, k):
    return tuple(int(lerp(x, y, k)) for x, y in zip(a, b))


def _darker(c, f=0.62):
    return tuple(int(v * f) for v in c)


def curve(pts, steps=6):
    """A closed smooth curve through pts, as many points for a polygon."""
    out, n = [], len(pts)
    for i in range(n):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    return out


class Sheet:
    """A square canvas for one part, its pivot in the middle. Draw on .im in units with .poly and .oval;
    marks drawn with mark=True stay inside what was drawn before them."""

    def __init__(self, radius, art):
        self.art = art
        self.side = max(4, math.ceil(2 * radius * art) + 2)
        self.im = Image.new("RGBA", (self.side, self.side), (0, 0, 0, 0))
        self.marks = Image.new("RGBA", (self.side, self.side), (0, 0, 0, 0))
        self.top = Image.new("RGBA", (self.side, self.side), (0, 0, 0, 0))

    def p(self, x, y):
        return (self.side / 2 + x * self.art, self.side / 2 + y * self.art)

    def _draw(self, mark):
        return ImageDraw.Draw({True: self.marks, False: self.im, "top": self.top}[mark])

    def poly(self, pts, colour, smooth=True, mark=False):
        self._draw(mark).polygon([self.p(*q) for q in (curve(pts) if smooth else pts)], fill=colour)

    def oval(self, cx, cy, rx, ry, colour, mark=False):
        (x0, y0), (x1, y1) = self.p(cx - rx, cy - ry), self.p(cx + rx, cy + ry)
        self._draw(mark).ellipse([x0, y0, x1, y1], fill=colour)

    def line(self, a, b, colour, w=1, mark=False):
        self._draw(mark).line([self.p(*a), self.p(*b)], fill=colour, width=w)

    def tufts(self, a, b, n, depth, colour, out=1):
        """Fur along the edge from a to b: n little points sticking out to one side."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln * out, dx / ln * out
        for i in range(n):
            u0, u1 = i / n, (i + 1) / n
            m = (u0 + u1) / 2
            tip = (a[0] + dx * m + nx * depth, a[1] + dy * m + ny * depth)
            self.poly([(a[0] + dx * u0, a[1] + dy * u0), tip, (a[0] + dx * u1, a[1] + dy * u1)], colour, smooth=False)

    def done(self):
        alpha = self.im.getchannel("A")
        keep = ImageChops.multiply(self.marks.getchannel("A"), alpha)
        self.marks.putalpha(keep)
        self.im.alpha_composite(self.marks)
        self.im.alpha_composite(self.top)
        alpha = self.im.getchannel("A")
        self.im.putalpha(alpha.point(lambda v: 255 if v > 127 else 0))
        return self.im


def _rim_below(im, y):
    """A dark rim round a part, from y pixels down: a leg gets its own outline where it crosses the
    body, but none where it joins it."""
    a = im.getchannel("A")
    rim = ImageChops.subtract(a, a.filter(ImageFilter.MinFilter(3)))
    ImageDraw.Draw(rim).rectangle([0, 0, im.width, round(y)], fill=0)
    ink = Image.blend(im.convert("RGB"), Image.new("RGB", im.size, (0, 0, 0)), 0.72)
    out = Image.composite(ink, im.convert("RGB"), rim)
    out.putalpha(a)
    return out


def shade(part, rim_colour=None):
    """Pixel-art shading for the whole dog once it is posed: a lit band along its top, a shadowed band
    along its bottom, and a dark rim all round. Done once, so the parts meet without seams."""
    a = part.getchannel("A")
    below = ImageChops.offset(a, 0, 2)          # the part moved down: what is left uncovered is its top
    above = ImageChops.offset(a, 0, -2)
    top = ImageChops.subtract(a, below)
    bottom = ImageChops.subtract(a, above)
    rim = ImageChops.subtract(a, a.filter(ImageFilter.MinFilter(3)))
    rgb = part.convert("RGB")
    lit = Image.blend(rgb, Image.new("RGB", part.size, (255, 255, 255)), 0.16)
    dim = Image.blend(rgb, Image.new("RGB", part.size, (0, 0, 0)), 0.32)
    ink = Image.blend(rgb, Image.new("RGB", part.size, rim_colour or (0, 0, 0)), 0.7)
    rgb = Image.composite(lit, rgb, top)
    rgb = Image.composite(dim, rgb, bottom)
    rgb = Image.composite(ink, rgb, rim)
    rgb.putalpha(a)
    return rgb


@lru_cache(maxsize=32)
def leg_part(art, length, width, colour, rear, sock, paw):
    """A leg hanging from its pivot: colour at the top, a rust sock below, a white paw; a rear leg has a
    thigh and a hock, a front leg a little feathering behind."""
    L, w = length, width
    s = Sheet(L + w + 2, art)
    if rear:
        shape = [(-0.95 * w, -1.6), (0.2 * w, -2.4), (0.9 * w, -0.8), (0.72 * w, 0.32 * L), (0.36 * w, 0.55 * L),
                 (0.32 * w, 0.84 * L), (0.32 * w + 1.4, 0.9 * L), (0.36 * w + 1.9, L + 0.3), (-0.42 * w, L + 0.45),
                 (-0.44 * w, 0.8 * L), (-0.62 * w, 0.6 * L), (-1.0 * w, 0.3 * L)]
    else:
        shape = [(-0.5 * w, -1.2), (0.5 * w, -1.2), (0.44 * w, 0.5 * L), (0.36 * w, 0.84 * L),
                 (0.36 * w + 1.4, 0.9 * L), (0.4 * w + 1.9, L + 0.3), (-0.4 * w, L + 0.45), (-0.38 * w, 0.8 * L),
                 (-0.46 * w, 0.42 * L)]
        s.tufts((-0.5 * w, 0.05 * L), (-0.46 * w, 0.42 * L), 3, 1.1, colour)
    s.poly(shape, colour)
    if rear:            # a lit edge along the thigh, so it shows against the body
        lit = _mix(colour, (190, 200, 230), 0.32)
        s.poly([(-0.95 * w, 0.02 * L), (-0.5 * w, -1.9), (0.3 * w, -2.2), (0.85 * w, -1.0), (0.3 * w, -1.5),
                (-0.4 * w, -1.2)], lit, mark=True)
    sock_top = 0.55 * L if rear else 0.5 * L
    s.poly([(-2 * w, sock_top + 0.6), (2 * w, sock_top - 0.6), (2 * w, L + 2), (-2 * w, L + 2)], sock, smooth=False,
           mark=True)
    s.poly([(-2 * w, 0.88 * L), (2 * w + 2, 0.86 * L), (2 * w + 2, L + 2), (-2 * w, L + 2)], paw, smooth=False,
           mark=True)
    s.line((0.1 * w, L - 0.2), (0.1 * w, L + 0.4), _darker(paw, 0.8), mark=True)      # between the toes
    return _rim_below(s.done(), s.p(0, 0.3 * L)[1])


@lru_cache(maxsize=16)
def body_part(art, bk, coat):
    """The body, its centre the pivot: a level back, a deep chest, a belly tucked up towards the hips,
    feathering underneath, and the white chest and rust elbow of a Bernese."""
    base, shade_, light = COATS[coat]
    s = Sheet(17 * bk, art)

    def b(x, y):
        return x * bk, y * bk

    shape = [b(13, -5), b(8, -8.2), b(0, -8), b(-8, -7.6), b(-13.5, -6.6), b(-15.8, -3), b(-15, 2), b(-11, 5.2),
             b(-4, 5.6), b(3, 7.4), b(9, 8.6), b(13, 5.4), b(15, 0.5)]
    s.tufts(b(-9, 5.6), b(6, 8.4), 6, 1.3 * bk, base, out=-1)                # feathering under the belly
    s.poly(shape, base)
    s.poly([b(9.5, -5), b(14, -5.4), b(16.5, 0), b(13.5, 7), b(10, 9), b(9, 5), b(11, 0)], light, mark=True)
    s.oval(*b(8.2, 6.0), 2.2 * bk, 1.7 * bk, RUST, mark=True)              # the rust at the elbow
    s.tufts(b(10, 8.6), b(13.6, 6), 2, 1.2 * bk, light, out=-1)             # a ruff on the chest
    return s.done()


@lru_cache(maxsize=16)
def tail_part(art, length, coat):
    """A long bushy tail hanging from its root, feathered on one side, with a white tip."""
    base, shade_, light = COATS[coat]
    L = length
    s = Sheet(L + 4, art)
    s.tufts((1.6, -0.3 * L), (2.2, -0.85 * L), 4, 1.4, base)
    s.poly([(-1.6, 1.0), (1.4, 1.0), (2.6, -0.45 * L), (1.9, -0.9 * L), (0, -L - 0.6), (-1.8, -0.88 * L),
            (-2.2, -0.45 * L)], base)
    s.poly([(-4, -0.8 * L), (4, -0.84 * L), (4, -L - 4), (-4, -L - 4)], light, smooth=False, mark=True)
    return s.done()


@lru_cache(maxsize=16)
def ear_part(art, hk, coat):
    """A soft triangular ear hanging from its top."""
    base, shade_, light = COATS[coat]
    s = Sheet(9 * hk, art)
    s.poly([(-2.6 * hk, 0.0), (2.2 * hk, -0.4 * hk), (3.2 * hk, 4.6 * hk), (1.0 * hk, 8.4 * hk), (-1.6 * hk, 7.0 * hk),
            (-2.9 * hk, 3.2 * hk)], shade_)
    return s.done()


@lru_cache(maxsize=64)
def head_part(art, hk, coat, eyes, mouth):
    """The head on its neck, the pivot where the neck meets the body. A Bernese head: a broad skull, a
    clear stop, a white muzzle and blaze, rust cheeks and brows, and brown eyes."""
    base, shade_, light = COATS[coat]
    s = Sheet(19 * hk, art)

    def h(x, y):
        return x * hk, y * hk

    s.poly([h(-2.6, 3.0), h(-4.4, -6), h(-3.6, -11.5), h(-0.5, -14.8), h(3.5, -15.8), h(7, -14.6), h(9.4, -12.4),
            h(10.6, -9.6),
            h(14, -8.4), h(16.9, -7.0), h(16.8, -4.6), h(14.6, -2.6), h(11, -1.0), h(7.2, 0.4), h(6.4, 3.2),
            h(2, 4.4)], base)
    if mouth == "open":            # the jaw dropped
        s.poly([h(8.4, -1.4), h(14.4, -2.6), h(14.0, 0.4), h(9.4, 1.4)], light)
    s.poly([h(10.4, -9.6), h(13.8, -8.5), h(17.2, -7.2), h(17.2, -4.4), h(14.6, -2.4), h(11, -0.6), h(8.6, -2.2),
            h(9.0, -6.2)], light, mark=True)                                       # the white muzzle
    s.poly([h(10.8, -9.4), h(9.4, -9.6), h(5.2, -15.8), h(7.4, -16.0)], light, smooth=False, mark=True)  # the blaze
    s.poly([h(3.4, 0.4), h(7.6, -0.4), h(7.2, 4), h(2.6, 5)], light, mark=True)      # the white throat
    s.oval(*h(6.6, -4.6), 2.4 * hk, 1.9 * hk, RUST, mark=True)                       # the rust cheek
    s.oval(*h(6.4, -13.0), 1.2 * hk, 0.8 * hk, RUST, mark=True)                      # the rust brow
    s.poly([h(15.6, -8.0), h(17.4, -7.0), h(17.4, -5.0), h(15.4, -5.4)], NOSE, mark=True)   # the nose
    if mouth == "open":            # a dark mouth and a pink tongue hanging out
        s.poly([h(9.6, -1.4), h(14.4, -2.7), h(13.6, -1.0), h(10.2, -0.4)], (70, 26, 34), smooth=False, mark="top")
        s.poly([h(10.8, -1.0), h(13.0, -1.4), h(13.2, 1.8), h(12.0, 2.6), h(10.9, 1.6)], TONGUE, mark="top")
    else:
        s.line(h(11.2, -1.6), h(15.2, -3.0), _darker(light, 0.55), mark=True)       # the mouth
    ex, ey = 6.6, -10.4
    if eyes == "open":
        s.oval(*h(ex, ey), 1.3 * hk, 1.3 * hk, IRIS, mark=True)
        s.oval(*h(ex + 0.2, ey + 0.1), 0.7 * hk, 0.8 * hk, EYE, mark=True)
        s.oval(*h(ex + 0.5, ey - 0.5), 0.35 * hk, 0.35 * hk, (255, 255, 255), mark=True)
    elif eyes == "closed":
        s.line(h(ex - 1.3, ey + 0.2), h(ex + 1.3, ey + 0.2), LID, w=max(1, round(0.6 * hk * art)), mark=True)
    elif eyes == "happy":
        s.poly([h(ex - 1.4, ey + 0.6), h(ex, ey - 0.8), h(ex + 1.4, ey + 0.6), h(ex, ey - 0.1)], LID, smooth=False,
               mark=True)
    elif eyes == "x":
        w = max(1, round(0.45 * hk * art))
        s.line(h(ex - 1, ey - 1), h(ex + 1, ey + 1), LID, w, mark=True)
        s.line(h(ex - 1, ey + 1), h(ex + 1, ey - 1), LID, w, mark=True)
    return s.done()


@lru_cache(maxsize=4)
def ball_part(art):
    s = Sheet(2.6, art)
    s.oval(0, 0, 2.3, 2.3, BALL)
    s.oval(-0.7, -0.8, 0.8, 0.6, _mix(BALL, (255, 255, 255), 0.4), mark=True)
    return s.done()


# ----------------------------------------------------------------- poses ----

STAND = {"body": 0.0, "ff": 0.0, "nf": 0.0, "fr": 0.0, "nr": 0.0, "head": 6.0, "ear": 0.0, "tail": 38.0,
         "fdy": 0.0, "rdy": 0.0, "lift": 0.0, "roll": 0.0, "sx": 1.0, "rest": 0.0}
SIT = dict(STAND, body=32, ff=-6, nf=-10, fr=92, nr=86, head=-14, tail=88, rdy=-1.0)
DOWN = dict(STAND, body=0, ff=86, nf=82, fr=78, nr=74, head=-6, tail=72, fdy=4.0, rdy=3.0)
BOW = dict(STAND, body=-24, ff=70, nf=64, fr=-14, nr=-8, head=8, tail=20, fdy=1.0)
BEG = dict(STAND, body=68, ff=112, nf=128, fr=96, nr=90, head=8, tail=40, rdy=-1.5)
BELLY_UP = dict(DOWN, ff=150, nf=165, fr=-150, nr=-165, roll=180, head=20, tail=60)


def blend(a, b, k):
    return {key: lerp(a[key], b[key], k) for key in a}


def gait(p, t, speed=9.0, swing=26.0):
    """Legs walking under a body: speed is steps a second (times 2 pi), swing the stride in degrees."""
    s = math.sin(t * speed)
    p = dict(p)
    p["nf"], p["ff"], p["nr"], p["fr"] = swing * s, -swing * s, -swing * s * 0.9, swing * s * 0.9
    p["lift"] = abs(math.cos(t * speed)) * 0.9
    p["head"] += 3 * math.sin(t * speed * 2)
    return p


def wag(p, t, fast=1.0, around=None):
    p = dict(p)
    p["tail"] = (around if around is not None else p["tail"]) + 16 * math.sin(t * 9 * fast)
    return p


class Face:
    def __init__(self, eyes="open", mouth="shut", ball=False, zzz=False):
        self.eyes, self.mouth, self.ball, self.zzz = eyes, mouth, ball, zzz


def blink(t, seed=0.0):
    return "closed" if (t + seed) % 4.3 < 0.13 else "open"


def move(name, u, t):
    """A trick's pose, u from 0 to 1 through it. Returns (pose, face)."""
    e = env(u)
    f = Face(blink(t))
    if name == "sit":
        return wag(blend(STAND, SIT, e), t, 0.6, lerp(38, 88, e)), f
    if name == "down":
        return wag(blend(STAND, DOWN, e), t, 0.5, lerp(38, 72, e)), f
    if name == "paw":
        p = blend(STAND, SIT, env(u, 0.18, 0.88))
        up = env((u - 0.2) / 0.62, 0.25, 0.75) if 0.2 < u < 0.82 else 0.0
        p["nf"] = lerp(p["nf"], 72 + 8 * math.sin(t * 14), up)
        return wag(p, t, 1.0, lerp(38, 88, e)), Face("happy" if up > 0.5 else blink(t), "open" if up > 0.5 else "shut")
    if name == "high-five":
        p = blend(STAND, SIT, env(u, 0.18, 0.88))
        up = env((u - 0.2) / 0.62, 0.3, 0.7) if 0.2 < u < 0.82 else 0.0
        p["nf"] = lerp(p["nf"], 138, up)
        p["head"] = lerp(p["head"], 6, up)
        return wag(p, t, 1.2, lerp(38, 88, e)), Face("happy" if up > 0.6 else "open", "open")
    if name == "spin":
        p = gait(STAND, t, 14, 30)
        p["sx"] = math.cos(2 * math.pi * ease(u))
        return wag(p, t, 1.4), Face("happy", "open")
    if name == "speak":
        bark = max(0.0, math.sin(u * math.pi * 3)) ** 3
        p = dict(STAND, head=6 + 22 * bark, ff=-4 * bark, nf=-4 * bark)
        return wag(p, t, 1.2), Face("open", "open" if bark > 0.3 else "shut")
    if name == "jump":
        k = max(0.0, min(1.0, (u - 0.2) / 0.6))
        air = math.sin(math.pi * k)
        p = blend(STAND, dict(STAND, ff=48, nf=56, fr=-44, nr=-52, head=14, tail=70, body=8), min(1.0, air * 2))
        p["lift"] = 20 * air
        crouch = env(u / 0.2) if u < 0.2 else (env((u - 0.8) / 0.2) if u > 0.8 else 0.0)
        p["rest"] = 2.5 * crouch
        return p, Face("happy" if air > 0.2 else "open", "open")
    if name == "bow":
        return wag(blend(STAND, BOW, e), t, 1.6, lerp(38, 55, e)), Face("open" if e < 0.5 else "happy", "open")
    if name == "beg":
        return wag(blend(blend(STAND, SIT, ease(u / 0.2)), BEG, env((u - 0.15) / 0.85, 0.3, 0.8) if u > 0.15 else 0), t,
                   1.0), Face("open", "open")
    if name == "roll-over":
        down = env(u, 0.18, 0.86)
        p = blend(STAND, DOWN, down)
        k = ease((u - 0.25) / 0.45) if u > 0.25 else 0.0
        p["roll"] = -360 * k
        p["lift"] = 3 * math.sin(math.pi * k)
        p["ff"], p["nf"] = lerp(p["ff"], 40, math.sin(math.pi * k)), lerp(p["nf"], 30, math.sin(math.pi * k))
        return p, Face("happy" if 0 < k < 1 else "open", "open" if 0 < k < 1 else "shut")
    if name == "play-dead":
        down = env(u, 0.15, 0.9)
        p = blend(STAND, DOWN, down)
        k = env((u - 0.2) / 0.6, 0.2, 0.85) if 0.2 < u < 0.8 else 0.0
        p = blend(p, BELLY_UP, k)
        dead = 0.3 < u < 0.75
        return p, Face("x" if dead else blink(t), "open" if dead else "shut")
    return STAND, f


def pose_for(act, age, t, moving, how="good", ball=False):
    """What the dog looks like doing act, age seconds in. t is the clock, for wagging and blinking."""
    f = Face(blink(t), ball=ball)
    if act == "trick" and how:
        return None, f
    if act in ("wander", "go-eat", "go-bed", "sniff-bowl", "fetch", "go-watch", "go-beg", "cuddle", "zoomies",
               "go-do") and moving:
        fast = act in ("fetch", "zoomies")
        p = gait(STAND, t, 15 if fast else 9, 38 if fast else 24)
        if act == "sniff-bowl":
            p["head"] = -20
        return wag(p, t, 1.4 if fast else 0.8), Face(blink(t), "open" if fast and not ball else "shut", ball=ball)
    if act in ("walk", "visit"):
        p = gait(STAND, t, 10, 28)
        return wag(p, t, 1.2), Face("happy" if (t % 3) < 1.2 else blink(t), "open")
    if act == "sit":
        return wag(SIT, t, 0.4), f
    if act == "listen":
        tilt = 16 * math.sin(min(age, 1.2) * 1.3) if age < 1.2 else 16 + 3 * math.sin(t * 2)
        return wag(dict(SIT, head=-4 + tilt, ear=-tilt * 0.4), t, 0.5), Face("open")
    if act == "watch":
        return wag(dict(SIT, head=10 + 4 * math.sin(t * 0.7)), t, 0.25), f
    if act == "invite":
        k = env(age / 3.0, 0.15, 0.85)
        return wag(blend(STAND, BOW, k), t, 2.0, lerp(38, 60, k)), Face("happy" if k > 0.5 else "open", "open")
    if act == "sulk":
        return dict(DOWN, head=-14, ear=-10, tail=104), Face("closed" if (t % 5) < 3 else "open")
    if act == "lie":
        return wag(DOWN, t, 0.3), f
    if act == "sleep":
        breathe = math.sin(t * 1.6)
        p = dict(DOWN, head=-24, ear=10, tail=96, rest=0.5 * breathe)
        return p, Face("closed", zzz=True)
    if act == "stretch":
        k = env(age / 1.8, 0.3, 0.7)
        return blend(STAND, BOW, k), Face("closed" if k > 0.5 else "open", "open" if k > 0.5 else "shut")
    if act == "eat":
        p = dict(STAND, head=-48 + 6 * math.sin(t * 12), ff=-6, nf=-6, tail=50)
        return wag(p, t, 1.2), Face("closed")
    if act in ("sniff",):
        p = dict(STAND, head=-30 + 4 * math.sin(t * 16))
        return wag(p, t, 0.5), f
    if act == "happy":
        p = dict(STAND, head=12)
        p["lift"] = abs(math.sin(t * 9)) * 2.5
        return wag(p, t, 2.0, 50), Face("happy", "open", ball=ball)
    if act == "sad":
        p = dict(DOWN, head=-18, ear=-12, tail=100)
        return p, Face("open")
    p = dict(STAND)
    return wag(p, t, 0.7), Face(blink(t), "open" if (t % 7) < 2 else "shut", ball=ball)


def trick_pose(move_name, how, age, seconds, t):
    """A trick done as well as the dog can do it: a fumble gives up and looks puzzled, slow is slow,
    and a trick done well ends with a happy bounce."""
    from .brain import MOVES
    full = MOVES[move_name]
    if how == "fumble":
        part = full * 0.45
        if age < part:
            return move(move_name, (age / full) * 0.6, t)
        k = ease((age - part) / 0.6)
        p = blend(STAND, SIT, k)
        p["head"] = lerp(p["head"], -4, k) + 14 * k * math.sin(min(age - part, 1.5) * 2)
        return wag(p, t, 0.3, 88), Face("open")
    if how == "slow":
        full *= 1.4
    if age <= full:
        p, f = move(move_name, age / full, t)
        if how == "slow":
            p = dict(p)
            p["head"] += 2 * math.sin(t * 5)    # a little wobble: it is still thinking about it
        return p, f
    p = dict(STAND, head=12)
    p["lift"] = abs(math.sin((age - full) * 9)) * 3
    return wag(p, t, 2.0, 50), Face("happy", "open")


BASES = {"stand": STAND, "sit": SIT, "down": DOWN, "bow": BOW, "beg": BEG, "belly-up": BELLY_UP}


def _key_pose(k):
    p = dict(BASES[k["pose"]])
    p["body"] += k["tilt"]
    p["head"] += k["head"]
    p["tail"] = k["tail"]
    p["ff"] += k["front"]
    p["nf"] += k["front"]
    p["fr"] += k["back"]
    p["nr"] += k["back"]
    p["lift"] += k["lift"]
    p["roll"] += k["roll"]
    p["sx"] = k["turn"] if abs(k["turn"]) > 0.02 else 0.02
    return p


def learned_pose(thing, age, t):
    """A pose for an ability the dog taught itself (see learned.py): its keys, eased one into the next."""
    keys = thing["keys"]
    u = max(0.0, min(1.0, age / thing["seconds"]))
    i = max(0, min(len(keys) - 2, next((j for j in range(len(keys) - 1) if u <= keys[j + 1]["at"]), len(keys) - 2)))
    a, b = keys[i], keys[i + 1]
    span = max(1e-6, b["at"] - a["at"])
    k = ease((u - a["at"]) / span)
    p = blend(_key_pose(a), _key_pose(b), k)
    if thing["wag"] > 0:
        p["tail"] += 16 * thing["wag"] * math.sin(t * 9 * max(0.5, thing["wag"]))
    near = a if k < 0.5 else b
    eyes = blink(t) if near["eyes"] == "open" else near["eyes"]
    return p, Face(eyes, near["mouth"])


# ------------------------------------------------------------------ drawing ----

def _paste(layer, part, x, y, angle=0.0):
    """Turn a part about its pivot, shade it, and lay it on layer with its pivot at (x, y) pixels."""
    if angle:
        part = part.rotate(angle, resample=Image.Resampling.NEAREST)
    w, h = part.size
    _over(layer, part, round(x - w / 2), round(y - h / 2))


def _over(layer, part, x, y):
    """Lay part on layer with its top left at (x, y), clipped to the layer."""
    lw, lh = layer.size
    w, h = part.size
    sx0, sy0 = max(0, -x), max(0, -y)
    dx0, dy0 = max(0, x), max(0, y)
    sx1, sy1 = min(w, lw - x), min(h, lh - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    layer.alpha_composite(part, (dx0, dy0), (sx0, sy0, sx1, sy1))


LAYER_W, LAYER_H, ORIGIN_Y = 110, 86, 66     # the dog's own picture, in units, and where its ground is


def draw(pose, face, ppu, grown, coat):
    """The dog alone, facing right, as an RGBA picture ppu pixels a unit whose ground line is ORIGIN_Y units
    down, and the place of its body's centre in that picture (in units). It is drawn as pixel art at
    ppu pixels a unit, or at PIXEL and scaled up without smoothing when ppu is more than that."""
    lk = Look(grown)
    hk, bk = round(lk.hk, 2), round(lk.bk, 2)
    art = round(min(ppu, PIXEL), 2)
    base, shade_, light = COATS[coat]
    a = pose["body"]

    # where everything is, relative to the body's centre
    def at(pt, dy=0.0):
        x, y = rot(pt[0], pt[1] + dy, a)
        return x, y

    sh, hp = at(lk.shoulder, pose["fdy"]), at(lk.hip, pose["rdy"])
    sh_far, hp_far = (sh[0] + 2.2, sh[1] - 0.8), (hp[0] + 2.2, hp[1] - 0.8)
    nk, tl = at(lk.neck), at(lk.tail)
    legs = {"ff": sh_far, "nf": sh, "fr": hp_far, "nr": hp}

    def foot(name):
        px, py = legs[name]
        fx, fy = rot(0, lk.leg, pose[name])
        return px + fx, py + fy + 0.45

    # how far down the lowest part reaches, so the dog stands on the ground
    half_h = math.hypot(lk.rx * math.sin(math.radians(a)), lk.ry * math.cos(math.radians(a)))
    lowest = max([half_h] + [foot(n)[1] for n in legs])
    hx, hy = rot(3 * lk.hk, 0, pose["head"])
    lowest = max(lowest, nk[1] + hy + 2.5 * lk.hk) if pose["head"] < -20 else lowest
    cy = -lowest - pose["lift"] + pose["rest"]

    W, H = round(LAYER_W * art), round(LAYER_H * art)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = LAYER_W / 2, ORIGIN_Y + cy

    def put(part, x, y, angle=0.0):
        _paste(layer, part, (ox + x) * art, (oy + y) * art, angle)

    leg_len = round(lk.leg, 1)
    far_paw = _darker(light, 0.8)
    far_leg_f = leg_part(art, leg_len, lk.legw * 0.95, shade_, False, RUST_SHADE, far_paw)
    far_leg_r = leg_part(art, leg_len, lk.legw * 0.95, shade_, True, RUST_SHADE, far_paw)
    near_leg_f = leg_part(art, leg_len, lk.legw, base, False, RUST, light)
    near_leg_r = leg_part(art, leg_len, lk.legw, base, True, RUST, light)
    put(far_leg_f, *legs["ff"], pose["ff"])
    put(far_leg_r, *legs["fr"], pose["fr"])
    put(tail_part(art, lk.tail_len, coat), *tl, pose["tail"] + a)
    put(body_part(art, bk, coat), 0, 0, a)
    put(near_leg_r, *legs["nr"], pose["nr"])
    raised = pose["nf"] > 100 and pose["body"] < 50
    if not raised:
        put(near_leg_f, *legs["nf"], pose["nf"])
    put(head_part(art, hk, coat, face.eyes, face.mouth), *nk, pose["head"])
    if raised:          # a paw held up goes in front of the face
        put(near_leg_f, *legs["nf"], pose["nf"])
    ex, ey = rot(-0.5 * lk.hk, -12.5 * lk.hk, pose["head"])
    put(ear_part(art, hk, coat), nk[0] + ex, nk[1] + ey, pose["head"] + pose["ear"] + 8 * math.sin(pose["lift"] * 0.3))
    if face.ball:
        bx, by = rot(13.5 * lk.hk, -0.5 * lk.hk, pose["head"])
        put(ball_part(art), nk[0] + bx, nk[1] + by)

    if pose["roll"]:
        layer = layer.rotate(pose["roll"], resample=Image.Resampling.NEAREST, center=(ox * art, oy * art))
        box = layer.getchannel("A").getbbox()
        if box:         # turned over, it lies on whatever part is lowest now
            drop = round((ORIGIN_Y - pose["lift"]) * art) - box[3]
            moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            _over(moved, layer, 0, drop)
            layer, oy = moved, oy + drop / art
    sx = pose["sx"]
    if abs(sx) < 0.999:
        w = max(1, round(W * max(0.12, abs(sx))))
        squeezed = layer.resize((w, H), Image.Resampling.NEAREST)
        if sx < 0:
            squeezed = ImageOps.mirror(squeezed)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        layer.alpha_composite(squeezed, ((W - w) // 2, 0))
    layer = shade(layer)
    if ppu > art:
        layer = layer.resize((max(1, round(LAYER_W * ppu)), max(1, round(LAYER_H * ppu))), Image.Resampling.NEAREST)
    return layer, (ox, oy)
