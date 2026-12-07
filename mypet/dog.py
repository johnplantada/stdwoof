"""The dog, as a puppet: body, legs, head, ear and tail drawn once each, then turned at their joints.

A pose is a handful of numbers (how the body tilts, the angle of each leg, the head, ear and tail, the
eyes and mouth, and how the whole dog is lifted, squashed or rolled). pose_for() makes one from what
the dog is doing and how far into it it is. draw() turns a pose into a picture with Pillow.

Coordinates are in units; y grows downwards and the ground is y = 0. Angles turn anticlockwise, as
Pillow's do: a leg at 0 points straight down, and a positive angle swings its foot forward.
"""

import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageOps

SS = 4                       # parts are drawn this many times larger, then shrunk: smooth edges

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

def _canvas(radius, ppu):
    side = max(4, math.ceil(2 * radius * ppu))
    big = Image.new("RGBA", (side * SS, side * SS), (0, 0, 0, 0))
    k = ppu * SS

    def p(x, y):
        return (side * SS / 2 + x * k, side * SS / 2 + y * k)

    return big, ImageDraw.Draw(big), p, k, side


def _done(big, side):
    return big.resize((side, side), Image.Resampling.LANCZOS)


def _box(p, cx, cy, rx, ry):
    (x0, y0), (x1, y1) = p(cx - rx, cy - ry), p(cx + rx, cy + ry)
    return [x0, y0, x1, y1]


def _line_w(k):
    return max(1, round(0.55 * k))


def _darker(c, f=0.62):
    return tuple(int(v * f) for v in c)


@lru_cache(maxsize=64)
def leg_part(ppu, length, width, colour, rear, sock, paw):
    """A leg: colour at the top, a rust sock below, a white paw."""
    big, d, p, k, side = _canvas(length + width, ppu)
    ink = _darker(colour, 0.7)
    lw = _line_w(k)
    if rear:     # a thigh at the top
        d.ellipse(_box(p, -0.5, 1.5, width * 0.95, width * 1.05), fill=colour, outline=ink, width=lw)
    x0, y0 = p(-width / 2, 0)
    x1, y1 = p(width / 2, length)
    d.rounded_rectangle([x0, y0, x1, y1], radius=width * k / 2, fill=colour, outline=ink, width=lw)
    sx0, sy0 = p(-width / 2, length * 0.48)
    d.rounded_rectangle([sx0, sy0, x1, y1], radius=width * k / 2, fill=sock, outline=ink, width=lw)
    d.ellipse(_box(p, 0.8, length - 0.6, width * 0.62, width * 0.42), fill=paw, outline=_darker(paw, 0.7), width=lw)
    if rear:
        d.ellipse(_box(p, -0.5, 1.5, width * 0.95 - 0.5, width * 1.05 - 0.5), fill=colour)
    return _done(big, side)


@lru_cache(maxsize=16)
def body_part(ppu, rx, ry, coat):
    base, shade, light = COATS[coat]
    big, d, p, k, side = _canvas(rx + 1, ppu)
    d.ellipse(_box(p, 0, 0, rx, ry), fill=base, outline=_darker(shade, 0.8), width=_line_w(k))
    d.ellipse(_box(p, rx * 0.5, ry * 0.55, rx * 0.2, ry * 0.32), fill=RUST)    # rust at the elbow
    d.ellipse(_box(p, rx * 0.7, 0.0, rx * 0.26, ry * 0.7), fill=light)        # the white chest
    d.ellipse(_box(p, -rx * 0.25, -ry * 0.45, rx * 0.45, ry * 0.32), fill=_mix(base, (255, 255, 255), 0.1))
    return _done(big, side)


@lru_cache(maxsize=16)
def tail_part(ppu, length, coat):
    base, shade, light = COATS[coat]
    big, d, p, k, side = _canvas(length + 2, ppu)
    x0, y0 = p(-2.3, -length)
    x1, y1 = p(2.3, 1)
    d.rounded_rectangle([x0, y0, x1, y1], radius=2.3 * k, fill=base, outline=_darker(shade, 0.8), width=_line_w(k))
    d.ellipse(_box(p, 0, -length + 2.0, 2.0, 2.3), fill=light)     # the white tip
    return _done(big, side)


@lru_cache(maxsize=16)
def ear_part(ppu, hk, coat):
    base, shade, light = COATS[coat]
    big, d, p, k, side = _canvas(9 * hk, ppu)
    d.ellipse(_box(p, -0.8 * hk, 4.6 * hk, 3.3 * hk, 6.0 * hk), fill=shade, outline=_darker(shade, 0.7),
              width=_line_w(k))
    return _done(big, side)


@lru_cache(maxsize=64)
def head_part(ppu, hk, coat, eyes, mouth):
    base, shade, light = COATS[coat]
    big, d, p, k, side = _canvas(19 * hk, ppu)
    lw = _line_w(k)
    ink = _darker(shade, 0.8)

    def h(x, y):
        return x * hk, y * hk

    def oval(cx, cy, rx, ry, **kw):
        x, y = h(cx, cy)
        d.ellipse(_box(p, x, y, rx * hk, ry * hk), **kw)

    oval(2, -1, 5, 5, fill=base)                                   # the neck, under the head
    oval(5.5, -0.5, 3.2, 3.6, fill=light)                         # the white throat
    oval(3, -8, 8, 7.6, fill=base, outline=ink, width=lw)         # the skull
    oval(5.8, -3.6, 3.4, 2.4, fill=RUST)                          # the rust cheek
    oval(10.5, -4.5, 5.6, 4.0, fill=light, outline=ink, width=lw)  # the white muzzle
    a, b = p(*h(9.6, -7.0)), p(*h(6.4, -13.3))                    # the white blaze up the forehead
    bw = 2.4 * hk * k
    d.line([a, b], fill=light, width=round(bw))
    for x, y in (a, b):
        d.ellipse([x - bw / 2, y - bw / 2, x + bw / 2, y + bw / 2], fill=light)
    oval(3.6, -12.4, 3.6, 2.4, fill=_mix(base, (255, 255, 255), 0.1))  # a shine on the crown
    oval(5.2, -12.7, 1.3, 0.85, fill=RUST)                        # the rust brow
    if mouth == "open":
        oval(12, 0.2, 1.7, 2.4, fill=TONGUE, outline=_darker(TONGUE, 0.7), width=lw)
        d.line([p(*h(8.6, -1.6)), p(*h(14.5, -1.6))], fill=ink, width=lw)
    else:
        d.line([p(*h(9.2, -1.6)), p(*h(13, -1.9))], fill=ink, width=lw)
    oval(15.6, -6.0, 2.0, 1.6, fill=NOSE)                          # the nose
    oval(15.0, -6.6, 0.6, 0.45, fill=(120, 110, 112))
    ex, ey = h(5.6, -10.0)
    r = 1.6 * hk
    if eyes == "open":           # a brown eye, so it shows on the black coat
        d.ellipse(_box(p, ex, ey, r, r * 1.15), fill=IRIS)
        d.ellipse(_box(p, ex + 0.15 * hk, ey, r * 0.62, r * 0.72), fill=EYE)
        d.ellipse(_box(p, ex + 0.45 * hk, ey - 0.55 * hk, r * 0.38, r * 0.38), fill=(255, 255, 255))
    elif eyes == "closed":
        d.arc(_box(p, ex, ey - 0.4 * hk, r, r), 20, 160, fill=LID, width=max(lw, round(0.5 * k)))
    elif eyes == "happy":
        d.arc(_box(p, ex, ey + 0.6 * hk, r, r), 200, 340, fill=LID, width=max(lw, round(0.5 * k)))
    elif eyes == "x":
        for a, b in (((-1, -1), (1, 1)), ((-1, 1), (1, -1))):
            d.line([p(ex + a[0] * r * 0.8, ey + a[1] * r * 0.8), p(ex + b[0] * r * 0.8, ey + b[1] * r * 0.8)],
                   fill=LID, width=max(lw, round(0.45 * k)))
    return _done(big, side)


@lru_cache(maxsize=8)
def ball_part(ppu):
    big, d, p, k, side = _canvas(2.6, ppu)
    d.ellipse(_box(p, 0, 0, 2.3, 2.3), fill=BALL, outline=_darker(BALL), width=_line_w(k))
    d.arc(_box(p, 0, 0, 1.6, 1.6), 200, 300, fill=(255, 220, 210), width=_line_w(k))
    return _done(big, side)


def _mix(a, b, k):
    return tuple(int(lerp(x, y, k)) for x, y in zip(a, b))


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
    if act in ("wander", "go-eat", "go-bed", "sniff-bowl", "fetch", "go-watch", "go-beg", "cuddle", "zoomies") and moving:
        fast = act in ("fetch", "zoomies")
        p = gait(STAND, t, 15 if fast else 9, 38 if fast else 24)
        if act == "sniff-bowl":
            p["head"] = -20
        return wag(p, t, 1.4 if fast else 0.8), Face(blink(t), "open" if fast and not ball else "shut", ball=ball)
    if act == "walk":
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


# ------------------------------------------------------------------ drawing ----

def _paste(layer, part, x, y, angle=0.0):
    if angle:
        part = part.rotate(angle, resample=Image.Resampling.BICUBIC)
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
    """The dog alone, facing right, as an RGBA picture whose ground line is ORIGIN_Y units down,
    and the place of its body's centre in that picture (in units)."""
    lk = Look(grown)
    q = round(ppu, 2)
    hk = round(lk.hk, 2)
    base, shade, light = COATS[coat]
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
        return px + fx, py + fy + lk.legw * 0.4

    # how far down the lowest part reaches, so the dog stands on the ground
    half_h = math.hypot(lk.rx * math.sin(math.radians(a)), lk.ry * math.cos(math.radians(a)))
    lowest = max([half_h] + [foot(n)[1] for n in legs])
    hx, hy = rot(3 * lk.hk, 0, pose["head"])
    lowest = max(lowest, nk[1] + hy + 2.5 * lk.hk) if pose["head"] < -20 else lowest
    cy = -lowest - pose["lift"] + pose["rest"]

    W, H = round(LAYER_W * q), round(LAYER_H * q)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = LAYER_W / 2, ORIGIN_Y + cy

    def put(part, x, y, angle=0.0):
        _paste(layer, part, (ox + x) * q, (oy + y) * q, angle)

    far_paw = _darker(light, 0.82)
    far_leg_f = leg_part(q, lk.leg, lk.legw * 0.95, shade, False, RUST_SHADE, far_paw)
    far_leg_r = leg_part(q, lk.leg, lk.legw * 0.95, shade, True, RUST_SHADE, far_paw)
    near_leg_f = leg_part(q, lk.leg, lk.legw, base, False, RUST, light)
    near_leg_r = leg_part(q, lk.leg, lk.legw, base, True, RUST, light)
    put(far_leg_f, *legs["ff"], pose["ff"])
    put(far_leg_r, *legs["fr"], pose["fr"])
    put(tail_part(q, lk.tail_len, coat), *tl, pose["tail"] + a)
    put(body_part(q, round(lk.rx, 1), round(lk.ry, 1), coat), 0, 0, a)
    put(near_leg_r, *legs["nr"], pose["nr"])
    raised = pose["nf"] > 100 and pose["body"] < 50
    if not raised:
        put(near_leg_f, *legs["nf"], pose["nf"])
    put(head_part(q, hk, coat, face.eyes, face.mouth), *nk, pose["head"])
    if raised:          # a paw held up goes in front of the face
        put(near_leg_f, *legs["nf"], pose["nf"])
    ex, ey = rot(-0.5 * lk.hk, -12.5 * lk.hk, pose["head"])
    put(ear_part(q, hk, coat), nk[0] + ex, nk[1] + ey, pose["head"] + pose["ear"] + 8 * math.sin(pose["lift"] * 0.3))
    if face.ball:
        bx, by = rot(13.5 * lk.hk, -0.5 * lk.hk, pose["head"])
        put(ball_part(q), nk[0] + bx, nk[1] + by)

    if pose["roll"]:
        layer = layer.rotate(pose["roll"], resample=Image.Resampling.BICUBIC, center=(ox * q, oy * q))
        box = layer.getchannel("A").getbbox()
        if box:         # turned over, it lies on whatever part is lowest now
            drop = round((ORIGIN_Y - pose["lift"]) * q) - box[3]
            moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            _over(moved, layer, 0, drop)
            layer, oy = moved, oy + drop / q
    sx = pose["sx"]
    if abs(sx) < 0.999:
        w = max(1, round(W * max(0.12, abs(sx))))
        squeezed = layer.resize((w, H), Image.Resampling.BILINEAR)
        if sx < 0:
            squeezed = ImageOps.mirror(squeezed)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        layer.alpha_composite(squeezed, ((W - w) // 2, 0))
    return layer, (ox, oy)
