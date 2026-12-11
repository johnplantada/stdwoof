"""The dog, as a puppet: body, legs, head, ear and tail drawn once each, then turned at their joints.

A pose is a handful of numbers (how the body tilts, the angle of each leg, the head, ear and tail, the
eyes and mouth, how the whole dog is lifted, squashed or rolled, and how full its chest is). A pose can
also aim the mouth at a point (aim, ax, ay): draw() then works out the head, the tilt and the front legs
that put it there, so the dog can reach into its bowl or rest its chin on its paws wherever they are. pose_for() makes one from what
the dog is doing and how far into it it is. draw() turns a pose into a picture with Pillow.

Coordinates are in units; y grows downwards and the ground is y = 0. Angles turn anticlockwise, as
Pillow's do: a leg at 0 points straight down, and a positive angle swings its foot forward.
"""

import math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageOps


# What each pixel of the dog is made of. A part is drawn in these, not in colours: the colours come
# last, from PALETTES, once the whole dog is posed and cut down to pixels.
(COAT, FAR, EAR_M, WHITE, WHITE_FAR, RUST_M, RUST_FAR, NOSE_M, PUPIL, IRIS_M, LID_M, MOUTH_M, TONGUE_M, BALL_M,
 GLINT) = range(1, 16)
# Which part a pixel belongs to, nearest last: where a nearer part crosses a farther one, an edge is drawn.
FAR_LEGS, TAIL, BODY, REAR, FRONT, HEAD, EAR, HELD, RAISED = range(1, 10)

# A Bernese mountain dog: a black coat, rust on the cheeks, brows and legs, and white on the blaze,
# muzzle, chest, paws and tail tip. Each material has four colours: plain, lit, shaded, and its outline.
PALETTES = ({
    COAT: ((40, 38, 48), (84, 86, 112), (23, 21, 29), (13, 11, 17)),
    FAR: ((29, 27, 36), (40, 38, 48), (19, 17, 24), (13, 11, 17)),
    EAR_M: ((31, 29, 39), (66, 66, 90), (19, 17, 24), (13, 11, 17)),
    WHITE: ((245, 241, 233), (255, 255, 255), (198, 192, 208), (98, 88, 104)),
    WHITE_FAR: ((214, 206, 200), (224, 217, 210), (172, 162, 166), (84, 74, 84)),
    RUST_M: ((192, 106, 48), (226, 144, 72), (142, 72, 36), (66, 32, 20)),
    RUST_FAR: ((142, 72, 36), (160, 84, 40), (108, 54, 30), (54, 26, 18)),
    NOSE_M: ((26, 21, 25), (78, 72, 86), (26, 21, 25), (13, 11, 17)),
    PUPIL: ((15, 11, 15), (15, 11, 15), (15, 11, 15), (13, 11, 17)),
    IRIS_M: ((122, 72, 36), (122, 72, 36), (96, 56, 30), (13, 11, 17)),
    LID_M: ((126, 120, 146), (126, 120, 146), (126, 120, 146), (13, 11, 17)),
    MOUTH_M: ((86, 30, 40), (86, 30, 40), (64, 22, 30), (40, 14, 20)),
    TONGUE_M: ((238, 118, 130), (250, 160, 168), (204, 88, 104), (120, 44, 60)),
    BALL_M: ((224, 72, 60), (248, 136, 112), (164, 44, 42), (92, 24, 28)),
    GLINT: ((255, 255, 255), (255, 255, 255), (255, 255, 255), (13, 11, 17)),
},)
COATS = PALETTES
BALL = PALETTES[0][BALL_M][0]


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
    """Sizes of this dog's parts in units. A puppy is a ball of fluff: a big round head with a short
    muzzle, a short body, and short thick legs."""

    def __init__(self, grown):
        y = 1 - grown
        self.young = round(y, 1)
        self.hk, self.bl, self.bd, self.lk = 1 + 0.26 * y, 1 - 0.24 * y, 1 - 0.04 * y, 1 - 0.15 * y
        self.rx, self.ry = 15 * self.bl, 9 * self.bd
        self.leg, self.legw = 13.5 * self.lk, 6.4 + 0.8 * y
        self.shoulder, self.hip = (9.5 * self.bl, 3.2), (-10 * self.bl, 3.2)
        self.neck, self.tail = (12 * self.bl, -5 * self.bd), (-14 * self.bl, -3.5 * self.bd)
        self.tail_len = 12 - y
        self.muzzle = 1 - 0.3 * y            # how long the muzzle is, against a grown dog's


# ----------------------------------------------------------------- parts ----
#
# Each part is drawn once, SS times larger than it will be shown, in materials. Shapes are smooth
# curves through a few points (a Catmull-Rom spline) with tufts of fur along their edges; markings are
# laid on top and kept inside the part's outline. Parts are turned and put together at that size, so
# turning does not chew their edges; then the whole dog is cut down to pixels and coloured (see paint).

PIXEL = 3.0                  # at most this many pixels a unit: past it the dog is scaled up crisply
SS = 4                       # how many times larger than its pixels the dog is put together
SOLID = [0] + [255] * 255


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
    """A square canvas for one part, its pivot in the middle. Draw on it in units with .poly, .oval,
    .line and .fur, in materials; marks drawn with mark=True stay inside what was drawn before them,
    and mark="top" goes over everything."""

    def __init__(self, radius, art, part):
        self.art, self.part = art, part << 4
        self.side = max(4, math.ceil(2 * radius * art) + 2)
        self.im, self.marks, self.top = (Image.new("L", (self.side, self.side), 0) for _ in range(3))

    def p(self, x, y):
        return (self.side / 2 + x * self.art, self.side / 2 + y * self.art)

    def _draw(self, mark):
        return ImageDraw.Draw({True: self.marks, False: self.im, "top": self.top}[mark])

    def poly(self, pts, mat, smooth=True, mark=False):
        self._draw(mark).polygon([self.p(*q) for q in (curve(pts) if smooth else pts)], fill=self.part | mat)

    def oval(self, cx, cy, rx, ry, mat, mark=False):
        (x0, y0), (x1, y1) = self.p(cx - rx, cy - ry), self.p(cx + rx, cy + ry)
        self._draw(mark).ellipse([x0, y0, x1, y1], fill=self.part | mat)

    def line(self, pts, mat, w=0.8, mark=False):
        self._draw(mark).line([self.p(*q) for q in pts], fill=self.part | mat, width=max(1, round(w * self.art)),
                              joint="curve")

    def fur(self, pts, n, depth, mat, lean=(0.0, 0.0), away=(0.0, 0.0)):
        """Tufts of fur along the line through pts, n to each stretch, pointing away from a point and
        leaning the way the coat lies."""
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = math.hypot(dx, dy) or 1
            nx, ny = -dy / ln, dx / ln
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if nx * (mx - away[0]) + ny * (my - away[1]) < 0:
                nx, ny = -nx, -ny
            for i in range(n):
                u0, u1 = i / n - 0.12, (i + 1) / n + 0.12
                m = (u0 + u1) / 2
                tip = (a[0] + dx * m + nx * depth + lean[0] * depth, a[1] + dy * m + ny * depth + lean[1] * depth)
                back = (a[0] + dx * m - nx * depth, a[1] + dy * m - ny * depth)
                self.poly([(a[0] + dx * u0, a[1] + dy * u0), tip, (a[0] + dx * u1, a[1] + dy * u1), back], mat,
                          smooth=False)

    def done(self):
        inside = ImageChops.multiply(self.marks.point(SOLID), self.im.point(SOLID))
        self.im.paste(self.marks, (0, 0), inside)
        self.im.paste(self.top, (0, 0), self.top.point(SOLID))
        return self.im


@lru_cache(maxsize=32)
def leg_part(art, length, width, rear, far, part):
    """A leg hanging from its pivot: coat at the top, a rust sock below, a big white paw; a rear leg has
    a thigh and a hock, and both are feathered behind."""
    L, w = length, width
    coat, sock, paw = (FAR, RUST_FAR, WHITE_FAR) if far else (COAT, RUST_M, WHITE)
    s = Sheet(L + w + 3, art, part)
    if rear:
        shape = [(-0.8 * w, -1.6), (0.05 * w, -2.6), (0.78 * w, -1.0), (0.7 * w, 0.3 * L), (0.42 * w, 0.56 * L),
                 (0.4 * w, 0.8 * L), (0.4 * w + 1.1, 0.86 * L), (0.44 * w + 1.3, L + 0.2), (-0.46 * w, L + 0.4),
                 (-0.46 * w, 0.8 * L), (-0.62 * w, 0.6 * L), (-0.88 * w, 0.3 * L)]
        s.fur([(-0.8 * w, -0.5), (-0.88 * w, 0.32 * L), (-0.6 * w, 0.64 * L)], 2, 1.4, coat, (-0.2, 0.5))
    else:
        shape = [(-0.5 * w, -1.5), (0.5 * w, -1.5), (0.5 * w, 0.45 * L), (0.42 * w, 0.8 * L),
                 (0.42 * w + 1.1, 0.86 * L), (0.46 * w + 1.3, L + 0.2), (-0.46 * w, L + 0.4), (-0.44 * w, 0.8 * L),
                 (-0.5 * w, 0.4 * L)]
        s.fur([(-0.5 * w, 0.0), (-0.48 * w, 0.52 * L)], 2, 1.3, coat, (-0.1, 0.6))
    s.poly(shape, coat)
    sock_top = 0.56 * L if rear else 0.5 * L
    s.poly([(-2 * w, sock_top + 0.6), (2 * w, sock_top - 0.6), (2 * w, L + 2), (-2 * w, L + 2)], sock, smooth=False,
           mark=True)
    s.poly([(-2 * w, 0.8 * L), (2 * w + 3, 0.77 * L), (2 * w + 3, L + 2), (-2 * w, L + 2)], paw, smooth=False,
           mark=True)
    return s.done()


JOINT = {False: 0.5, True: 0.56}      # where a front leg's elbow and a rear leg's hock are, down the leg
ANKLE = 0.8                           # and where its paw starts


@lru_cache(maxsize=96)
def leg_seg(art, length, width, rear, far, part, seg):
    """One piece of a leg (see leg_part): 0 its top, hanging from the leg's pivot; 1 its shin, hanging
    from the joint; 2 its paw, hanging from the ankle. Each is cut with round ends, so they turn on each
    other without a gap."""
    whole = leg_part(art, length, width, rear, far, part)
    side = whole.size[0]
    c, r = side / 2, 0.55 * width * art
    cuts = [None, c + JOINT[rear] * length * art, c + ANKLE * length * art, None]
    y0, y1 = cuts[seg], cuts[seg + 1]
    mask = Image.new("L", whole.size, 0)
    d = ImageDraw.Draw(mask)
    d.rectangle([0, y0 or 0, side, y1 or side], fill=255)
    for y in (y0, y1):
        if y is not None:
            d.ellipse([c - r, y - r, c + r, y + r], fill=255)
    out = Image.new("L", whole.size, 0)
    out.paste(whole, (0, 0), mask)
    if y0 is not None:
        out = ImageChops.offset(out, 0, -round(y0 - c))
    box = out.getbbox()                       # cut down to a square round its pivot: quicker to turn
    if box:
        half = math.ceil(max(abs(v - c) for v in box)) + 1
        i = round(c)
        out = out.crop((i - half, i - half, i + half, i + half))
    return out


@lru_cache(maxsize=16)
def body_part(art, bl, bd):
    """The body, its centre the pivot: a level back, a deep chest with a white ruff, a round rump, and
    long fur under the belly."""
    s = Sheet(20, art, BODY)

    def b(x, y):
        return x * bl, y * bd

    shape = [b(12, -6.5), b(7, -9), b(0, -8.6), b(-8, -8.4), b(-13.5, -7), b(-16, -2.5), b(-15.5, 3), b(-11, 6.6),
             b(-3, 7), b(4, 8.2), b(10, 9.5), b(14.5, 6), b(16, 0.5), b(15, -4)]
    s.fur([b(-11, 6), b(-3, 6.4), b(5, 7.6)], 2, 1.7, COAT, (-0.4, 0.3))            # under the belly
    s.fur([b(-13.5, -6.4), b(-16, -2.5), b(-15.5, 3), b(-12, 6)], 1, 1.5, COAT, (-0.2, 0.6))   # the rump
    s.fur([b(7, -8.8), b(0, -8.4), b(-8, -8.2)], 2, 0.9, COAT, (-0.9, 0.0))           # along the back
    s.fur([b(16, -2), b(16, 2), b(14.5, 6.4), b(10.5, 9.6)], 1, 1.7, WHITE, (0.2, 0.7))   # the ruff on the chest
    s.poly(shape, COAT)
    s.poly([b(10.5, -4.5), b(15.5, -5.5), b(18, 0.5), b(16, 8), b(10.5, 11), b(8.4, 6.6), b(11.6, 1)], WHITE, mark=True)
    s.oval(*b(7.6, 6.4), 2.5 * bl, 1.9 * bd, RUST_M, mark=True)                       # the rust at the elbow
    return s.done()


@lru_cache(maxsize=16)
def tail_part(art, length):
    """A bushy plume of a tail pointing up from its root, feathered underneath, with a white tip."""
    L = length
    s = Sheet(L + 5, art, TAIL)
    s.fur([(-1.8, -0.05 * L), (-2.8, -0.45 * L), (-2.0, -0.9 * L)], 2, 1.6, COAT, (-0.2, 0.5))
    s.fur([(2.0, -0.2 * L), (3.0, -0.6 * L)], 1, 1.0, COAT, (0.2, 0.5))
    s.poly([(-1.8, 1.2), (1.8, 1.2), (3.2, -0.4 * L), (2.8, -0.8 * L), (0.6, -L - 1), (-1.6, -0.9 * L),
            (-2.8, -0.45 * L)], COAT)
    s.poly([(-6, -0.8 * L), (6, -0.86 * L), (6, -L - 5), (-6, -L - 5)], WHITE, smooth=False, mark=True)
    return s.done()


@lru_cache(maxsize=16)
def ear_part(art, hk):
    """A soft triangular ear hanging from its top, a little shaggy at the tip."""
    s = Sheet(11 * hk, art, EAR)

    def e(x, y):
        return x * hk, y * hk

    s.fur([e(3.4, 5.2), e(1.6, 9.4), e(-1.6, 8.8)], 1, 1.2 * hk, EAR_M, (0.0, 0.6), e(0, 4))
    s.poly([e(-3, 0), e(2.4, -0.6), e(3.9, 4.4), e(2.3, 8.6), e(0, 10), e(-2.1, 8.2), e(-3.5, 3.6)], EAR_M)
    return s.done()


@lru_cache(maxsize=64)
def head_part(art, hk, muzzle, young, eyes, mouth):
    """The head on its neck, the pivot where the neck meets the body. A Bernese head: a broad round
    skull, a clear stop, a white muzzle and blaze, rust cheeks and brows, and dark eyes."""
    s = Sheet(21 * hk, art, HEAD)

    def h(x, y):
        return (9 + (x - 9) * muzzle if x > 9 else x) * hk, y * hk

    s.fur([h(-5, -7), h(-4.6, -0.5), h(-2.2, 4.4)], 2, 1.6 * hk, COAT, (-0.3, 0.6), h(3, -6))    # the ruff of the neck
    s.fur([h(7, 1.6), h(6, 4.6), h(2.4, 5.6)], 1, 1.4 * hk, WHITE, (0.2, 0.7), h(3, -6))         # and of the throat
    s.poly([h(-3, 3.5), h(-5.2, -5), h(-4.4, -11.5), h(-0.5, -15.6), h(4.5, -16.8), h(8.4, -15), h(10.2, -11.4),
            h(13.5, -9.8), h(17, -8.4), h(17.6, -5.4), h(15.2, -2.4), h(10.8, -0.4), h(7.2, 1), h(6.4, 4), h(2, 5.2)],
           COAT)
    if mouth == "open":            # the jaw dropped
        s.poly([h(8.6, -1.4), h(14.8, -3.0), h(14.4, 0.8), h(9.6, 1.9)], WHITE)
    s.poly([h(10.6, -10.8), h(13.8, -9.8), h(17.8, -8.6), h(18.2, -5), h(15.2, -2), h(10.8, 0.2), h(8.6, -2.4),
            h(9.3, -6.6)], WHITE, mark=True)                                            # the white muzzle
    s.poly([h(11, -10.4), h(8.9, -10.4), h(6.2, -17.6), h(9.6, -17.6)], WHITE, smooth=False, mark=True)   # the blaze
    s.poly([h(3, 0.4), h(7.8, -0.8), h(7.6, 6), h(2.2, 6.6)], WHITE, mark=True)           # the white throat
    s.oval(*h(6.6, -4.2), 2.9 * hk, 2.3 * hk, RUST_M, mark=True)                          # the rust cheek
    s.oval(*h(6.0, -13.5), 1.6 * hk, 1.1 * hk, RUST_M, mark=True)                         # the rust brow
    s.poly([h(15.6, -9.4), h(18.2, -8.3), h(18.2, -5.8), h(15.4, -6.2)], NOSE_M, mark=True)    # the nose
    if mouth == "open":            # a dark mouth and a pink tongue hanging out
        s.poly([h(9.6, -1.5), h(14.8, -3.0), h(14.0, -0.9), h(10.2, -0.2)], MOUTH_M, smooth=False, mark="top")
        s.poly([h(10.6, -1.0), h(13.4, -1.6), h(13.6, 2.2), h(12.2, 3.2), h(10.8, 2.0)], TONGUE_M, mark="top")
    else:
        s.line([h(11.2, -1.9), h(15.4, -3.5)], LID_M, 0.7, mark=True)                    # the mouth
    ex, ey = 6.1, -10.0
    r = 1.35 + 0.15 * young
    if eyes == "open":
        s.oval(*h(ex, ey), (r + 0.5) * hk, (r + 0.5) * hk, IRIS_M, mark=True)
        s.oval(*h(ex + 0.15, ey), r * hk, r * hk, PUPIL, mark=True)
        s.oval(*h(ex + 0.55, ey - 0.6), 0.62 * hk, 0.62 * hk, GLINT, mark=True)        # the light in its eye
    elif eyes == "closed":
        s.line([h(ex - 1.7, ey - 0.2), h(ex, ey + 0.8), h(ex + 1.7, ey - 0.2)], LID_M, 0.8 * hk, mark=True)
    elif eyes == "happy":
        s.line([h(ex - 1.7, ey + 0.7), h(ex, ey - 0.7), h(ex + 1.7, ey + 0.7)], LID_M, 0.8 * hk, mark=True)
    elif eyes == "x":
        s.line([h(ex - 1.3, ey - 1.3), h(ex + 1.3, ey + 1.3)], LID_M, 0.7 * hk, mark=True)
        s.line([h(ex - 1.3, ey + 1.3), h(ex + 1.3, ey - 1.3)], LID_M, 0.7 * hk, mark=True)
    return s.done()


@lru_cache(maxsize=4)
def ball_part(art):
    s = Sheet(2.8, art, HELD)
    s.oval(0, 0, 2.4, 2.4, BALL_M)
    return s.done()


# ----------------------------------------------------------------- poses ----

STAND = {"body": 0.0, "ff": 0.0, "nf": 0.0, "fr": 0.0, "nr": 0.0, "head": 6.0, "ear": 0.0, "tail": 38.0,
         "fdy": 0.0, "rdy": 0.0, "lift": 0.0, "roll": 0.0, "sx": 1.0, "rest": 0.0,
         "breath": 0.0,                  # 0 to 1: how full the chest is; the back rises, the belly stays put
         "aim": 0.0, "ax": 0.0, "ay": 0.0,   # how much the mouth reaches for (ax, ay): units from the body's
                                             # centre forward, and from the ground down; head is then on top
         "dx": 0.0,                      # a nudge forward, in units, to reach what the legs alone cannot
         "ffl": 1.0, "nfl": 1.0, "frl": 1.0, "nrl": 1.0}   # each leg's reach, hip to foot, against its
                                                           # length: under 1 it bends at its joint
SIT = dict(STAND, body=32, ff=-6, nf=-10, fr=92, nr=86, head=-14, tail=88, rdy=-1.0)
DOWN = dict(STAND, body=0, ff=86, nf=82, fr=78, nr=74, head=-6, tail=72, fdy=4.0, rdy=3.0)
BOW = dict(STAND, body=-24, ff=70, nf=64, fr=-14, nr=-8, head=8, tail=20, fdy=1.0)
BEG = dict(STAND, body=68, ff=112, nf=128, fr=96, nr=90, head=8, tail=40, rdy=-1.5)
BELLY_UP = dict(DOWN, ff=150, nf=165, fr=-150, nr=-165, roll=180, head=20, tail=60)


def blend(a, b, k):
    return {key: lerp(a[key], b[key], k) for key in a}


RUN = 3.5                  # past this many leg lengths a second, a dog trots with a flying step
STEPS = {False: (1.2, 2.2), True: (2.0, 3.4)}     # the fewest and most steps a second, walking and running


def gait(p, t, speed=9.0, swing=26.0, pace=1.0, stride=None, going=0.0, leg=13.5):
    """Legs walking under a body, in diagonal pairs. Each foot is planted and slides back under the body
    as it goes forward, then lifts and swings through to plant again ahead. speed is steps a second
    (times 2 pi) and swing how far the legs reach, in degrees; pace is how near its full speed it is
    going (0 to 1): a dog getting going takes short steps.

    Given a stride (motion.Stride) and going, how fast the dog is going in units a second (and leg, how
    long its legs are), it takes as many steps as a dog would, and reaches as far as it must for its
    planted feet to keep still on the ground: longer steps, not quicker ones, as it speeds up."""
    fast = swing > 30 or going > RUN * leg
    duty = 0.42 if fast else 0.6                  # how much of a step a foot is down: under half, it flies
    reach = math.radians(0.55 * (max(swing, 38) if fast else swing) * max(0.3, pace))
    if stride is None:
        cycle = t * speed / (2 * math.pi)
    else:
        natural = 2 * leg * math.cos(reach) * math.tan(reach) / duty      # how far one step goes
        lo, hi = STEPS[fast]
        rate = max(lo, min(hi, going / natural)) if going > 0 else 0.0
        if rate:                                  # as far as it must reach, within what a leg can
            half = going / rate * duty / (2 * leg)        # how far ahead of the hip a foot is put down
            want = math.atan(half / 0.97)
            if math.cos(want) < 0.97:
                want = math.asin(min(1.0, half))
            reach = min((2.0 if fast else 1.5) * reach, want)
        cycle = stride.at(t, rate)
    stand = min(0.97, math.cos(reach))
    ahead = math.tan(reach)                       # how far ahead a foot goes down, against how high the hip is
    p = dict(p)
    for name, at in (("nf", 0.0), ("fr", 0.0), ("ff", 0.5), ("nr", 0.5)):
        u = (cycle + at) % 1.0
        if u < duty:                              # down: the foot keeps still as the body goes over it
            a = math.atan(ahead * (1 - 2 * u / duty))
            up = 0.0
        else:                                     # up: it swings through, lifted most halfway
            v = (u - duty) / (1 - duty)
            a = math.atan(ahead * (2 * ease(v) - 1))
            up = (0.3 if fast else 0.2) * max(0.3, pace) * math.sin(math.pi * v)
        p[name] = math.degrees(a)
        p[name + "l"] = stand / math.cos(a) - up
    fly = (cycle % 0.5 - duty) / (0.5 - duty) if fast else -1.0    # both pairs up: it is in the air
    p["lift"] = 1.4 * pace * math.sin(math.pi * fly) if 0 < fly < 1 else 0.0
    p["head"] += 3 * math.sin(4 * math.pi * cycle)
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


def breathing(t, rate=2.4, depth=0.5):
    """How full the chest is, for an awake dog: a slow in and out."""
    return depth * (0.5 + 0.5 * math.sin(t * rate))


def pose_for(act, age, t, moving, how="good", ball=False, grown=0.5, stride=None, going=0.0):
    """What the dog looks like doing act, age seconds in. t is the clock, for wagging and blinking. moving
    is whether it is going somewhere, or (0 to 1) how near its full speed; with a stride (motion.Stride)
    and going, its speed in units a second, its feet keep time with the ground."""
    f = Face(blink(t), ball=ball)
    pace = 1.0 if moving is True else max(0.0, min(1.0, float(moving or 0)))
    if act == "trick" and how:
        return None, f
    if act in ("wander", "go-eat", "go-bed", "sniff-bowl", "fetch", "go-watch", "go-beg", "cuddle", "zoomies",
               "go-do", "go-door", "go-sniff", "go-sneak", "go-greet", "go-thing", "go-put") and moving:
        fast = act in ("fetch", "zoomies", "go-greet")
        p = gait(STAND, t, 15 if fast else 9, 38 if fast else 24, pace, stride, going, Look(grown).leg)
        if act in ("sniff-bowl", "go-sniff", "go-sneak"):
            p["head"] = -20
        if act == "go-sneak":                 # low and quiet: tail down, no wag
            return dict(p, tail=96), Face(blink(t), "shut")
        return wag(p, t, 1.4 if fast else 0.8), Face(blink(t), "open" if fast and not ball else "shut", ball=ball)
    if act in ("walk", "visit"):
        p = gait(STAND, t, 10, 28, 1.0, stride, going, Look(grown).leg)
        return wag(p, t, 1.2), Face("happy" if (t % 3) < 1.2 else blink(t), "open")
    if act == "sit":
        return wag(dict(SIT, breath=breathing(t)), t, 0.4), f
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
        return wag(dict(DOWN, breath=breathing(t)), t, 0.3), f
    if act == "sleep":                        # chin on its paws, and only the chest moving: slow and deep
        breath = 0.5 + 0.5 * math.sin(t * 1.5)
        p = dict(DOWN, ear=14, tail=104, breath=breath, head=1.5 * breath, **chin_on_paws(grown))
        return p, Face("closed", zzz=True)
    if act == "stretch":
        k = env(age / 1.8, 0.3, 0.7)
        return blend(STAND, BOW, k), Face("closed" if k > 0.5 else "open", "open" if k > 0.5 else "shut")
    if act == "eat":                          # mouth in the bowl (the scene says where): lap, lap, chew
        lap = math.sin(t * 13)
        p = dict(STAND, aim=1.0, head=4 * lap, tail=50, ear=3 * lap)
        return wag(p, t, 1.2), Face("closed", "open" if lap > 0.3 else "shut")
    if act in ("sniff",):
        p = dict(STAND, head=-30 + 4 * math.sin(t * 16))
        return wag(p, t, 0.5), f
    if act == "happy":
        p = dict(STAND, head=12)
        p["lift"] = abs(math.sin(t * 9)) * 2.5
        return wag(p, t, 2.0, 50), Face("happy", "open", ball=ball)
    if act == "sneak":                        # licking the bowl, head down, glancing up now and then
        u = t % 3
        up = ease(u / 0.15) if u < 0.5 else 1 - ease((u - 0.5) / 0.15)
        lap = math.sin(t * 12)
        p = dict(STAND, aim=1 - up, head=lerp(4 * lap, -10, up), tail=96)
        return p, Face("open" if up > 0.5 else "closed", "shut" if up > 0.5 or lap < 0.3 else "open")
    if act == "greet":                        # jumps up, tail going, then leans in
        if age < 3.0:
            p = dict(STAND, head=20)
            p["lift"] = abs(math.sin(t * 6)) * 6
        else:
            p = dict(STAND, head=6)
        return wag(p, t, 2.6, 60), Face("happy", "open")
    if act == "pick":                         # down to a toy on the floor (the scene says where)
        return wag(dict(STAND, aim=1.0), t, 1.0), Face(blink(t), "open" if age < 0.5 else "shut")
    if act.startswith("use-"):
        return thing_pose(act[4:], age, t, grown)
    if act == "sad":
        p = dict(DOWN, head=-18, ear=-12, tail=100)
        return p, Face("open")
    p = dict(STAND, breath=breathing(t))
    return wag(p, t, 0.7), Face(blink(t), "open" if (t % 7) < 2 else "shut", ball=ball)


def thing_pose(do, age, t, grown):
    """What the dog looks like doing something with a thing in the room (see things.py). Biting, lapping and
    digging go by age, not t, so that their sounds (sound.WHILE) fall on them."""
    if do == "shake":                         # head whipping from side to side, braced on its feet
        return wag(dict(STAND, body=-4, ff=8, nf=8, head=2 + 22 * math.sin(t * 20)), t, 1.6), Face("happy")
    if do == "toss":                          # down, then a flick up
        k = ease((age - 0.8) / 0.4)
        return wag(dict(STAND, head=lerp(-26, 34, k), body=lerp(-6, 6, k)), t, 1.6), Face("open")
    if do == "squeak":                        # pouncing on it with its mouth, again and again
        bite = max(0.0, math.sin(age * 9))
        return wag(dict(STAND, aim=1.0, head=8 * (1 - bite)), t, 1.8), Face("happy", "shut" if bite > 0.4 else "open")
    if do == "drink":
        lap = math.sin(age * 13)
        return wag(dict(STAND, aim=1.0, head=3 * lap), t, 0.4), Face(blink(t), "open" if lap > 0 else "shut")
    if do == "chew":                          # lying down with it between its paws
        k, gnaw = ease(age / 0.6), math.sin(age * 8)
        p = blend(STAND, dict(DOWN, ear=3 * gnaw, breath=breathing(t), **chin_on_paws(grown)), k)
        p["head"] = lerp(STAND["head"], 4 * gnaw, k)      # on top of where its mouth is aimed
        return wag(p, t, 0.5), Face("happy" if t % 5 < 3 else "open", "open" if gnaw > 0.2 else "shut")
    if do == "snuggle":                       # round once, then down with its chin on its paws
        if age < 1.8:
            return dict(gait(STAND, t, 9, 20), sx=math.cos(2 * math.pi * ease(age / 1.8)), head=-12), Face()
        p = dict(DOWN, ear=10, tail=100, breath=breathing(t, 1.6), **chin_on_paws(grown))
        return p, Face("closed" if t % 6 < 4.5 else "open")
    if do == "hide":                          # down out of sight in the box, then up to look, and down again
        up = env((age % 2.8) / 2.8, 0.2, 0.75) if age > 0.8 else 0.0
        p = blend(dict(DOWN, rest=16.0), SIT, up)         # lower than the floor: the scene shows only what is in the box
        return wag(p, t, 1.0), Face("happy" if up > 0.7 else "open", "open" if up > 0.7 else "shut")
    if do == "tug":                           # up on its hind legs, pulling down
        k = env(age / 2.4, 0.3, 0.85)
        p = blend(STAND, dict(BEG, body=60, head=14 - 10 * max(0.0, math.sin(age * 8))), k)
        return wag(p, t, 1.2), Face("open", "open" if k < 0.9 else "shut")
    if do == "dig":                           # front paws scraping, rump up
        s = math.sin(age * 16)
        return wag(dict(BOW, ff=80 + 16 * s, nf=80 - 16 * s, ffl=0.8, nfl=0.8, head=-22), t, 1.8), Face("open")
    return STAND, Face()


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
    """Turn a part about its pivot and lay it on layer with its pivot at (x, y) pixels."""
    if angle:
        part = part.rotate(angle, resample=Image.Resampling.NEAREST)
    w, h = part.size
    layer.paste(part, (round(x - w / 2), round(y - h / 2)), part.point(SOLID))


def _pixels(layer):
    """The dog cut down to its pixels: each takes the material at its middle."""
    w, h = layer.width // SS, layer.height // SS
    box = layer.getbbox()
    small = Image.new("L", (w, h), 0)
    if not box:
        return small
    x0, y0 = max(0, box[0] // SS - 1), max(0, box[1] // SS - 1)
    x1, y1 = min(w, -(-box[2] // SS) + 1), min(h, -(-box[3] // SS) + 1)
    part = layer.crop((x0 * SS, y0 * SS, x1 * SS, y1 * SS))
    small.paste(part.resize((x1 - x0, y1 - y0), Image.Resampling.NEAREST), (x0, y0))
    return small


@lru_cache(maxsize=4)
def _palette(coat):
    flat = [0] * 768
    for mat, tones in PALETTES[coat].items():
        for tone, colour in enumerate(tones):
            flat[(tone * 16 + mat) * 3:(tone * 16 + mat) * 3 + 3] = colour
    return flat


MATERIAL = [v & 15 for v in range(256)]
PART = [(v >> 4) * 16 for v in range(256)]
EDGED = [255 if v >> 4 in (REAR, HEAD, EAR, HELD, RAISED) else 0 for v in range(256)]
FLAT = [255 if v in (PUPIL, IRIS_M, LID_M, GLINT) else 0 for v in range(256)]      # an eye is never shaded


def paint(px, coat):
    """Colour the dog's pixels. The light comes from above: the top of the dog is lit and its underside
    is in shadow, a nearer part is lit along its top and shades what is behind it, and a dark line goes
    all round."""
    off = ImageChops.offset
    mat, part = px.point(MATERIAL), px.point(PART)
    solid = px.point(SOLID)
    lit = ImageChops.subtract(solid, off(solid, 0, 2))
    low = ImageChops.subtract(solid, off(solid, 0, -2))
    above = off(part, 0, 1)                                    # the part of the pixel above each pixel
    edge = ImageChops.multiply(ImageChops.multiply(ImageChops.subtract(part, above).point(SOLID), above.point(SOLID)),
                               px.point(EDGED))
    behind = Image.new("L", px.size, 0)
    for dx, dy in ((1, 0), (-1, 0), (0, 1)):                   # beside or under a nearer part
        behind = ImageChops.lighter(behind, ImageChops.subtract(off(part, dx, dy), part).point(SOLID))
    behind = ImageChops.multiply(behind, solid)
    tone = Image.new("L", px.size, 0)
    tone.paste(16, (0, 0), lit)
    tone.paste(32, (0, 0), low)
    tone.paste(32, (0, 0), behind)
    tone.paste(16, (0, 0), edge)
    tone.paste(0, (0, 0), mat.point(FLAT))
    out = ImageChops.add(mat, tone)
    near = mat
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        near = ImageChops.lighter(near, off(mat, dx, dy))
    rim = ImageChops.subtract(near.point(SOLID), solid)
    out.paste(ImageChops.add(near, Image.new("L", px.size, 48)), (0, 0), rim)
    out.putpalette(_palette(coat))
    out.info.pop("transparency", None)
    rgba = out.convert("RGBA")
    rgba.putalpha(ImageChops.lighter(solid, rim))
    return rgba


LAYER_W, LAYER_H, ORIGIN_Y = 110, 86, 66     # the dog's own picture, in units, and where its ground is
MOUTH = (16.6, -3.6)                         # the front of the mouth, in the head's own units (see head_part)


class Layout:
    """Where the joints of a posed dog are, in units from its body's centre (x forward, y down); cy is
    how far the centre is below the ground line (negative: above it)."""

    def __init__(self, pose, grown):
        self.lk = lk = Look(grown)
        self.pose, a = pose, pose["body"]

        def at(pt, dy=0.0):
            return rot(pt[0], pt[1] + dy, a)

        sh, hp = at(lk.shoulder, pose["fdy"]), at(lk.hip, pose["rdy"])
        self.legs = {"ff": (sh[0] + 2.4, sh[1] - 0.8), "nf": sh, "fr": (hp[0] + 2.4, hp[1] - 0.8), "nr": hp}
        self.nk, self.tl = at(lk.neck), at(lk.tail)
        # how far down the lowest part reaches, so the dog stands on the ground
        half_h = math.hypot(lk.rx * math.sin(math.radians(a)), lk.ry * math.cos(math.radians(a)))
        lowest = max([half_h] + [self.foot(n)[1] for n in self.legs])
        hx, hy = rot(3 * lk.hk, 0, pose["head"])
        lowest = max(lowest, self.nk[1] + hy + 2.5 * lk.hk) if pose["head"] < -20 else lowest
        self.cy = -lowest - pose["lift"] + pose["rest"]

    def foot(self, name):
        px, py = self.legs[name]
        fx, fy = rot(0, self.lk.leg * self.reach(name), self.pose[name])
        return px + fx, py + fy + 0.45

    def reach(self, name):
        return max(0.5, min(1.0, self.pose.get(name + "l", 1.0)))

    def bones(self, name):
        """A leg's two bones: the top's angle, the joint's place and the bottom's angle. The joint bends
        backward (an elbow, a hock), however far the leg points."""
        rear = name in ("fr", "nr")
        L = self.lk.leg
        u, l = JOINT[rear] * L, (1 - JOINT[rear]) * L
        d = max(abs(u - l) + 0.01, min(u + l, L * self.reach(name)))
        a = self.pose[name]
        bend = math.degrees(math.acos(max(-1.0, min(1.0, (u * u + d * d - l * l) / (2 * u * d)))))
        top = a - bend
        hx, hy = self.legs[name]
        kx, ky = rot(0, u, top)
        fx, fy = rot(0, d, a)
        shin = math.degrees(math.atan2(fx - kx, fy - ky))
        ax, ay = rot(0, (ANKLE - JOINT[rear]) * L, shin)
        return top, (hx + kx, hy + ky), shin, (hx + kx + ax, hy + ky + ay)

    def mouth(self):
        """The front of the mouth: units forward of the body's centre, and down from the ground line."""
        lk = self.lk
        mx = (9 + (MOUTH[0] - 9) * lk.muzzle) * lk.hk
        x, y = rot(mx, MOUTH[1] * lk.hk, self.pose["head"])
        return self.nk[0] + x, self.cy + self.nk[1] + y


def _planted(pose, grown, tilt):
    """pose tilted nose-down by tilt degrees, its front feet staying where they stood and its elbows
    bending to take the drop."""
    p = dict(pose, body=tilt)
    if not tilt:
        return p
    stood = Layout(dict(pose, head=0.0), grown)
    lay = Layout(dict(p, head=0.0), grown)
    floor = lay.foot("nr")[1] - stood.foot("nr")[1]          # how far the ground has moved, against the body
    for leg in ("nf", "ff"):
        sx, sy = lay.legs[leg]
        fx, fy = stood.foot(leg)
        dx, dy = fx - sx, fy - 0.45 + floor - sy
        p[leg] = math.degrees(math.atan2(dx, dy))
        p[leg + "l"] = math.hypot(dx, dy) / lay.lk.leg
    return p


TILTS = (0, -4, -8, -12, -16)                    # nose-down tilts tried; past these it steps closer instead
REACH_KEYS = ("body", "ff", "nf", "fr", "nr", "fdy", "rdy", "lift", "rest", "ffl", "nfl", "frl", "nrl")   # what the reach depends on


@lru_cache(maxsize=512)
def _reach(key, grown, tx, ty):
    """The tilt, front legs and head angle that bring the mouth to the height ty, near tx, with the least
    strain: a head hanging about straight down, little tilt. What is left over in x is made up by a small
    step (dx). Returns (tilt, the front legs (ff, nf, ffl, nfl), head, how far short in x)."""
    pose = dict(STAND, **dict(zip(REACH_KEYS, key)))
    best = None
    for tilt in TILTS:
        p = _planted(pose, grown, tilt)
        for head in range(10, -126, -3):
            mx, my = Layout(dict(p, head=head), grown).mouth()
            cost = 1.5 * abs(my - ty) + 0.25 * abs(tx - mx) + 0.01 * abs(head + 90) + 0.25 * abs(tilt)
            if best is None or cost < best[0]:
                best = (cost, tilt, (p["ff"], p["nf"], p["ffl"], p["nfl"]), head, tx - mx)
    return best[1:]


def aimed(pose, grown):
    """pose with its mouth brought to (ax, ay), as far as aim says (0 to 1); its head is on top of that."""
    w = max(0.0, min(1.0, pose.get("aim", 0.0)))
    if w <= 0:
        return pose
    key = tuple(round(pose[k], 1 if k.endswith("l") else None) for k in REACH_KEYS)
    tilt, (ff, nf, ffl, nfl), head, short = _reach(key, round(grown, 2), round(pose["ax"], 1), round(pose["ay"], 1))
    p = dict(pose)
    p["body"] = lerp(pose["body"], pose["body"] + tilt, w)
    p["ff"], p["nf"] = lerp(pose["ff"], ff, w), lerp(pose["nf"], nf, w)
    p["ffl"], p["nfl"] = lerp(pose["ffl"], ffl, w), lerp(pose["nfl"], nfl, w)
    p["head"] = pose["head"] + lerp(STAND["head"], head, w)
    p["dx"] = pose["dx"] + w * max(-10.0, min(10.0, short))
    return p


def mouth_at(pose, grown):
    """Where the mouth of a posed dog is drawn: units from the body's centre (with its nudge) forward, and
    down from the ground line."""
    p = aimed(pose, grown)
    mx, my = Layout(p, grown).mouth()
    return mx + p["dx"], my


@lru_cache(maxsize=16)
def chin_on_paws(grown):
    """Where a lying dog's chin rests: on its front paws."""
    fx, fy = Layout(DOWN, grown).foot("nf")
    return {"aim": 1.0, "ax": fx - 1.5, "ay": -2.2}


def paw_angle(shin, leg):
    """A paw on the ground lies flat whatever its shin does; one held out (a leg pointing well off down)
    goes with it."""
    held = max(0.0, min(1.0, (abs(leg) - 30) / 30))
    return lerp(0.25 * shin, shin, held)


def draw(pose, face, ppu, grown, coat):
    """The dog alone, facing right, as an RGBA picture ppu pixels a unit whose ground line is ORIGIN_Y units
    down, and the place of its body's centre in that picture (in units). It is drawn as pixel art at
    ppu pixels a unit, or at PIXEL and scaled up without smoothing when ppu is more than that."""
    pose = aimed(pose, grown)
    lay = Layout(pose, grown)
    lk = lay.lk
    hk, bl, bd = round(lk.hk, 2), round(lk.bl, 2), round(lk.bd, 2)
    art = round(min(ppu, PIXEL), 2)
    hi = art * SS
    a = pose["body"]
    legs, nk, tl, cy = lay.legs, lay.nk, lay.tl, lay.cy
    breath = round(max(0.0, min(1.0, pose.get("breath", 0.0))) * 2) / 2    # a pixel or so: in, half, full
    chest = round(bd * (1 + 0.06 * breath), 3)
    rise = rot(0, -9 * (chest - bd), a)       # the body grows upward from its belly, not both ways

    W, H = round(LAYER_W * art), round(LAYER_H * art)
    layer = Image.new("L", (W * SS, H * SS), 0)
    ox, oy = LAYER_W / 2, ORIGIN_Y + cy

    def put(part, x, y, angle=0.0):
        _paste(layer, part, (ox + x) * hi, (oy + y) * hi, angle)

    leg_len, leg_w = round(lk.leg, 1), round(lk.legw, 1)

    def leg(name, width, rear, far, part):
        top, knee, shin, ankle = lay.bones(name)
        put(leg_seg(hi, leg_len, width, rear, far, part, 0), *legs[name], top)
        put(leg_seg(hi, leg_len, width, rear, far, part, 1), *knee, shin)
        put(leg_seg(hi, leg_len, width, rear, far, part, 2), *ankle, paw_angle(shin, pose[name]))

    leg("ff", leg_w * 0.95, False, True, FAR_LEGS)
    leg("fr", leg_w * 0.95, True, True, FAR_LEGS)
    put(tail_part(hi, round(lk.tail_len, 1)), *tl, pose["tail"] + a)
    put(body_part(hi, bl, chest), rise[0], rise[1], a)
    leg("nr", leg_w, True, False, REAR)
    raised = pose["nf"] > 100 and pose["body"] < 50
    if not raised:
        leg("nf", leg_w, False, False, FRONT)
    put(head_part(hi, hk, round(lk.muzzle, 2), lk.young, face.eyes, face.mouth), *nk, pose["head"])
    if raised:          # a paw held up goes in front of the face
        leg("nf", leg_w, False, False, RAISED)
    ex, ey = rot(-0.5 * lk.hk, -12.5 * lk.hk, pose["head"])
    put(ear_part(hi, hk), nk[0] + ex, nk[1] + ey, pose["head"] + pose["ear"] + 8 * math.sin(pose["lift"] * 0.3))
    if face.ball:
        bx, by = rot((9 + 4.5 * lk.muzzle) * lk.hk, -0.5 * lk.hk, pose["head"])
        put(ball_part(hi), nk[0] + bx, nk[1] + by)

    if pose["roll"]:
        layer = layer.rotate(pose["roll"], resample=Image.Resampling.NEAREST, center=(ox * hi, oy * hi))
        box = layer.getbbox()
        if box:         # turned over, it lies on whatever part is lowest now
            drop = round((ORIGIN_Y - pose["lift"]) * hi) - box[3]
            layer = ImageChops.offset(layer, 0, drop)
            oy += drop / hi
    sx = pose["sx"]
    if abs(sx) < 0.999:
        w = max(1, round(W * SS * max(0.12, abs(sx))))
        squeezed = layer.resize((w, H * SS), Image.Resampling.NEAREST)
        if sx < 0:
            squeezed = ImageOps.mirror(squeezed)
        layer = Image.new("L", (W * SS, H * SS), 0)
        layer.paste(squeezed, ((W * SS - w) // 2, 0))
    layer = paint(_pixels(layer), coat)
    if ppu > art:
        layer = layer.resize((max(1, round(LAYER_W * ppu)), max(1, round(LAYER_H * ppu))), Image.Resampling.NEAREST)
    return layer, (ox - pose.get("dx", 0.0), oy)
