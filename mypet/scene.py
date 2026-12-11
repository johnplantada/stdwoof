"""Where the dog lives: a room with a window that follows the real time of day, and a park for walks.

frame() makes one picture of the moment, w by h pixels. The room and the park are drawn once for a
size and an hour and kept; each frame only adds the dog, the ball and the little effects (Zs while it
sleeps, hearts when it is petted). The scene is 100 units tall, whatever its size in pixels.

It is pixel art: everything is drawn small, about ART_K pixels a unit, and scaled up by a whole number
without smoothing, so the room, the park and the dog share one grid of pixels.
"""

import colorsys
import json
import math
import time
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from . import brain, chippy, dog, learned, motion, things
from .things import phase

GROUND = 88            # where feet stand, in units from the top
FLOOR = 60             # where the wall meets the floor
MARGIN = 10            # units kept clear at each side of the room
ART_K = 2.0            # pixels a unit the scene is drawn at, before it is scaled up
LAMP_X = things.LAMP_X # the floor lamp, as a share of the width

HUD_W, HUD_H = 36, 26   # how much of the top corner the meters take, in units (about)

PAPER = (250, 246, 236)          # what words are written on
PAPER_EDGE = (92, 72, 58)


def sky(hour):
    """The colours through the window: (top, bottom, night)."""
    if 7 <= hour < 17:
        return (112, 172, 228), (198, 226, 244), False
    if 5 <= hour < 7 or 17 <= hour < 20:
        return (96, 104, 170), (246, 174, 124), False
    return (14, 20, 48), (40, 48, 92), True


# The room's colours. Everything in it is drawn from these, in flat steps: no smooth shading.
WALL, WALL_TOP, PANEL, PANEL_LINE, TRIM, TRIM_SHADE = ((236, 224, 200), (226, 212, 186), (222, 206, 176),
                                                       (204, 186, 154), (248, 240, 224), (212, 198, 172))
PLANKS, SEAM = ((184, 134, 90), (174, 124, 82)), (146, 100, 66)
DARK_WOOD, DARK_WOOD_LIT = (116, 78, 52), (150, 104, 70)
IRON, IRON_LIT = (62, 54, 52), (100, 90, 84)
RUG, RUG_EDGE, RUG_FIELD, RUG_LINE = (176, 82, 64), (138, 60, 52), (160, 70, 58), (228, 198, 142)
BED, BED_BACK, BED_LIT, CUSHION, CUSHION_SHADE = ((66, 88, 124), (88, 112, 150), (120, 146, 184), (230, 218, 194),
                                                  (198, 184, 160))
CURTAIN, CURTAIN_FOLD = (150, 174, 158), (122, 148, 134)
LEAVES = ((54, 110, 72), (76, 142, 86), (106, 170, 102))
POT, POT_LIT, POT_SHADE = (190, 108, 74), (210, 128, 90), (158, 84, 58)
DARK = (44, 26, 16)
SKIRTING = (236, 226, 206)


# A 4x4 ordered (Bayer) dither: Mark Ferrari dithers in patterns, not at random, so a gradient reads
# smooth and even rather than noisy.
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _bands(im, box, top, bottom, n, seam=3.0):
    """A sky in n flat bands, from top to bottom, each band meeting the next in an ordered dither about
    seam pixels deep instead of at a hard line."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    if w < 1 or h < 2:
        return
    cols = [tuple(round(a + (b - a) * i / (n - 1)) for a, b in zip(top, bottom)) for i in range(n)]
    tile = Image.new("RGB", (4, h))
    px = tile.load()
    band = h / n
    for y in range(h):
        s = min(n - 1.0, max(0.0, (y + 0.5) / band - 0.5))     # 0 at the first band's middle, n - 1 at the last
        i = min(n - 2, int(s))
        g = min(1.0, max(0.0, (s - i - 0.5) * band / seam + 0.5))
        for x in range(4):
            px[x, y] = cols[i + 1] if g > (BAYER[(y0 + y) % 4][(x0 + x) % 4] + 0.5) / 16 else cols[i]
    row = Image.new("RGB", (w, h))
    for x in range(0, w, 4):
        row.paste(tile, (x, 0))
    im.paste(row, (x0, y0))


@lru_cache(maxsize=4)
def _checker(w, h):
    """Every other pixel, as a mask: a 50% ordered dither."""
    return Image.frombytes("L", (w, h), bytes(255 * ((x + y) & 1) for y in range(h) for x in range(w)))


def _dithered_ellipse(im, box, colour, seam):
    """A filled ellipse whose edge is a checkerboard seam pixels wide, so a pool of light steps down to
    the next one through a dither instead of a hard ring."""
    x0, y0, x1, y1 = box
    ring = Image.new("L", im.size, 0)
    ImageDraw.Draw(ring).ellipse([x0 - seam, y0 - seam / 2, x1 + seam, y1 + seam / 2], fill=255)
    im.paste(colour, (0, 0), ImageChops.multiply(ring, _checker(*im.size)))
    ImageDraw.Draw(im).ellipse(box, fill=colour)


def _cycle(im, mask, ramps, t, speed):
    """Mark Ferrari's colour cycling: the pixels in mask never move; each steps through a ramp of colours
    in a loop. A value v in mask (1 and up) is ramp (v - 1) // n, place (v - 1) % n in it, so pixels
    side by side can run through the same colours out of step, like the lights round a marquee."""
    n = len(ramps[0])
    shift = int(t * speed) % n
    flat = [0, 0, 0]
    for ramp in ramps:
        for j in range(n):
            flat += ramp[(j + shift) % n]
    p = Image.frombytes("P", mask.size, mask.tobytes())
    p.putpalette(flat + [0] * (768 - len(flat)))
    im.paste(p.convert("RGB"), (0, 0), mask.point(dog.SOLID))


def _shadow(d, cx, y, rx, ry, a=70):
    """The shadow of a thing where it stands on the floor."""
    d.ellipse([cx - rx, y - ry, cx + rx, y + ry], fill=DARK + (a,))


def _picture(d, k, cx, y0, y1, half, card):
    """A framed picture on the wall, lit from above, with its shadow on the wall."""
    d.rectangle([cx - half * k + 1, y0 * k + 2, cx + half * k + 1, y1 * k + 2], fill=DARK + (46,))
    d.rectangle([cx - half * k, y0 * k, cx + half * k, y1 * k], fill=DARK_WOOD)
    d.line([(cx - half * k, y0 * k), (cx + half * k, y0 * k)], fill=DARK_WOOD_LIT)
    d.rectangle([cx - (half - 1.5) * k, (y0 + 1.5) * k, cx + (half - 1.5) * k, (y1 - 1.5) * k], fill=card)
    d.line([(cx - (half - 1.5) * k, (y0 + 1.5) * k), (cx + (half - 1.5) * k, (y0 + 1.5) * k)],
           fill=tuple(int(v * 0.86) for v in card))


def _leaf(d, x, y, ang, ln, wide, colour, k):
    """A broad leaf from (x, y), ln long, pointing at an angle; a lighter rib down its middle."""
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = [(x + (u * ln * c - v * wide * s) * k, y + (u * ln * s + v * wide * c) * k)
           for u, v in ((0.15, 0), (0.4, 0.8), (0.7, 1.0), (1.0, 0), (0.7, -1.0), (0.4, -0.8))]
    d.polygon(pts, fill=colour)
    d.line([(x, y), (x + 0.2 * ln * c * k, y + 0.2 * ln * s * k)], fill=LEAVES[0])
    d.line([(x + 0.3 * ln * c * k, y + 0.3 * ln * s * k), (x + 0.85 * ln * c * k, y + 0.85 * ln * s * k)],
           fill=tuple(min(255, v + 26) for v in colour))


def _window_box(w, k):
    wx, ww = brain.WINDOW_X * w, 36 * k
    return (round(wx - ww / 2), round(10 * k), round(wx + ww / 2), round(42 * k))


# A star's twinkle, as a ramp to cycle through: mostly a steady glow, now and then a flash.
STAR = ((255, 255, 255), (226, 228, 250), (150, 156, 200), (150, 156, 200), (150, 156, 200), (226, 228, 250),
        (226, 228, 250), (226, 228, 250))


def _window_stars(w, k):
    box = _window_box(w, k)
    return [(round(box[0] + ((i * 53) % 31 + 2) * k), round(12 * k + ((i * 31) % 16) * k)) for i in range(11)]


@lru_cache(maxsize=2)
def window_cycle(w, h, hour):
    """The stars in the window at night, as a mask for _cycle, each at its own place in the twinkle."""
    if not sky(hour)[2]:
        return None
    mask = Image.new("L", (w, h), 0)
    for i, (x, y) in enumerate(_window_stars(w, h / 100)):
        mask.putpixel((min(w - 1, x), min(h - 1, y)), 1 + (i * 5) % len(STAR))
    return mask, (STAR,), 3.0


def _lamp_shade(w, k):
    lx = LAMP_X * w
    return [(lx - 4 * k, 12 * k), (lx + 4 * k, 12 * k), (lx + 7 * k, 23 * k), (lx - 7 * k, 23 * k)]


@lru_cache(maxsize=4)
def room(w, h, hour, lit=None):
    """The room with nothing moving in it. lit is whether the lamp is on; None is as the hour has it."""
    k = h / 100
    when = phase(hour)
    im = Image.new("RGB", (w, h), WALL)
    d = ImageDraw.Draw(im, "RGBA")

    # the wall: plain above, boards below a rail, and a skirting board
    d.rectangle([0, 0, w, 3 * k], fill=WALL_TOP)
    d.rectangle([0, 42 * k, w, FLOOR * k], fill=PANEL)
    for x in range(round(5 * k), w, max(4, round(9 * k))):
        d.line([(x, 43 * k), (x, 56 * k)], fill=PANEL_LINE)
    d.rectangle([0, 40 * k, w, 42 * k], fill=TRIM)
    d.line([(0, 42 * k + 1), (w, 42 * k + 1)], fill=PANEL_LINE)
    d.rectangle([0, 56 * k, w, FLOOR * k], fill=SKIRTING)
    d.line([(0, 56 * k), (w, 56 * k)], fill=TRIM_SHADE)

    # the floor: planks, wider as they come nearer
    rows = (FLOOR, 65, 71, 78, 87, 101)
    for i, (y0, y1) in enumerate(zip(rows, rows[1:])):
        d.rectangle([0, y0 * k, w, y1 * k], fill=PLANKS[i % 2])
        d.line([(0, y0 * k), (w, y0 * k)], fill=SEAM)
        for x in range(round(((i * 23) % 52) * k), w, round(52 * k)):
            d.line([(x, y0 * k), (x, y1 * k)], fill=SEAM)
    d.rectangle([0, FLOOR * k, w, FLOOR * k + max(1, round(0.8 * k))], fill=DARK + (90,))

    # a rug
    r0, r1, ry0, ry1 = w * 0.36, w * 0.86, (GROUND - 3) * k, (GROUND + 9) * k
    d.ellipse([r0, ry0 + 1, r1, ry1 + 2], fill=DARK + (60,))
    d.ellipse([r0, ry0, r1, ry1], fill=RUG_EDGE)
    d.ellipse([r0 + 1.5 * k, ry0 + 0.6 * k, r1 - 1.5 * k, ry1 - 0.8 * k], fill=RUG)
    d.ellipse([r0 + 5 * k, ry0 + 1.6 * k, r1 - 5 * k, ry1 - 1.8 * k], outline=RUG_LINE)
    d.ellipse([r0 + 9 * k, ry0 + 2.6 * k, r1 - 9 * k, ry1 - 2.8 * k], fill=RUG_FIELD)

    # the light the window throws across the floor
    box = _window_box(w, k)
    glow = {"day": (255, 244, 200, 62), "dusk": (255, 180, 110, 60), "night": (170, 190, 255, 44)}[when]
    for i in range(2):
        for j in range(2):
            x0 = box[0] + (box[2] - box[0]) * (i * 0.52)
            x1 = x0 + (box[2] - box[0]) * 0.48
            y0, y1 = 64 + j * 9.5, 72 + j * 9.5
            d.polygon([(x0 - (y0 - 50) * k, y0 * k), (x1 - (y0 - 50) * k, y0 * k), (x1 - (y1 - 50) * k, y1 * k),
                       (x0 - (y1 - 50) * k, y1 * k)], fill=glow)

    # the window: mountains outside, a wooden frame, a sill, and curtains tied back
    view = Image.new("RGB", (w, h))                   # what is outside, cut to the window afterwards
    out_d, room_d = ImageDraw.Draw(view), d
    d = out_d
    top, bottom, night = sky(hour)
    _bands(view, box, top, bottom, 5)
    bw = box[2] - box[0]
    if night:
        d.ellipse([box[2] - 12 * k, 14 * k, box[2] - 5 * k, 21 * k], fill=(244, 240, 214))
        d.ellipse([box[2] - 10.4 * k, 13.4 * k, box[2] - 4.6 * k, 19.2 * k], fill=top)        # a crescent
        for x, y in _window_stars(w, k):                  # they twinkle: see window_cycle
            d.point((x, y), fill=STAR[2])
    elif when == "day":
        d.ellipse([box[0] + 4 * k, 13 * k, box[0] + 11 * k, 20 * k], fill=(255, 238, 160))
        for cx, cy, r in ((20, 19, 3), (24, 17.6, 3.6), (28, 19.4, 2.8)):
            d.ellipse([box[0] + (cx - r) * k, (cy - r * 0.7) * k, box[0] + (cx + r) * k, (cy + r * 0.7) * k],
                      fill=(250, 252, 255))
    else:
        d.ellipse([box[0] + 6 * k, 27 * k, box[0] + 14 * k, 35 * k], fill=(255, 214, 150))
    far, snow, near = {"day": ((132, 156, 196), (244, 248, 252), (104, 152, 104)),
                       "dusk": ((112, 96, 150), (250, 208, 190), (70, 92, 96)),
                       "night": ((26, 34, 70), (86, 98, 150), (16, 26, 44))}[when]
    for px, py, half in ((0.3, 25, 0.3), (0.72, 22, 0.34)):                   # two peaks with snow on them
        x, y = box[0] + px * bw, py * k
        d.polygon([(x - half * bw, box[3]), (x, y), (x + half * bw, box[3])], fill=far)
        d.polygon([(x - 0.09 * bw, y + 4 * k), (x, y), (x + 0.09 * bw, y + 4 * k), (x + 0.03 * bw, y + 3 * k),
                   (x, y + 4.6 * k), (x - 0.04 * bw, y + 3 * k)], fill=snow)
    d.chord([box[0] - 0.2 * bw, 35 * k, box[0] + 0.7 * bw, 52 * k], 180, 360, fill=near)
    d.chord([box[0] + 0.4 * bw, 37 * k, box[2] + 0.3 * bw, 52 * k], 180, 360, fill=near)
    d = room_d
    im.paste(view.crop((box[0], box[1], box[2] + 1, box[3] + 1)), box[:2])
    edge = max(2, round(1.6 * k))
    d.rectangle([box[0], box[1], box[2], box[1] + edge + 1], fill=DARK + (60,))                 # the frame's shadow
    d.rectangle([box[0] - edge, box[1] - edge, box[2] + edge, box[3]], outline=TRIM, width=edge)
    wx, mid = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    d.rectangle([wx - edge // 2, box[1], wx + (edge - 1) // 2, box[3]], fill=TRIM)
    d.rectangle([box[0], mid - edge // 2, box[2], mid + (edge - 1) // 2], fill=TRIM)
    d.rectangle([box[0] - 5 * k, box[3], box[2] + 5 * k, box[3] + 2.4 * k], fill=TRIM)
    d.line([(box[0] - 5 * k, box[3] + 2.4 * k), (box[2] + 5 * k, box[3] + 2.4 * k)], fill=TRIM_SHADE)
    d.rectangle([box[0] - 4 * k, box[3] + 2.4 * k + 1, box[2] + 4 * k, box[3] + 3.4 * k + 1], fill=DARK + (34,))
    d.rectangle([box[0] - 10 * k, 6 * k, box[2] + 10 * k, 7 * k], fill=DARK_WOOD)                # the rod
    for side in (-1, 1):
        x = box[0] - edge if side < 0 else box[2] + edge
        out = x + side * 7 * k
        d.ellipse([out + side * 2 * k - k, 5.4 * k, out + side * 2 * k + k, 7.6 * k], fill=DARK_WOOD_LIT)
        d.polygon([(out, 7 * k), (x - side * 5 * k, 7 * k), (x - side * 3 * k, 20 * k), (x + side * 1 * k, 30 * k),
                   (x - side * 1 * k, 46 * k), (out + side * k, 46 * k)], fill=CURTAIN)
        for f in (0.2, 0.5, 0.8):
            fx = out + (x - out) * f
            d.line([(fx - side * 2 * k * (1 - f), 8 * k), (fx, 29 * k)], fill=CURTAIN_FOLD)
            d.line([(fx, 32 * k), (fx - side * 0.6 * k, 45 * k)], fill=CURTAIN_FOLD)
        d.rectangle([min(out, x + side * k), 29.4 * k, max(out, x + side * k), 31 * k], fill=RUG)   # the tie

    # a picture of a bone on the wall, and one of a paw print
    px = 0.16 * w
    _picture(d, k, px, 15, 31, 9, (244, 236, 214))
    for cx in (-4.5, 4.5):
        for cy in (-1.6, 1.6):
            d.ellipse([px + (cx - 1.6) * k, (23 + cy - 1.6) * k, px + (cx + 1.6) * k, (23 + cy + 1.6) * k],
                      fill=(204, 190, 166))
    d.rectangle([px - 4.5 * k, 21.8 * k, px + 4.5 * k, 24.2 * k], fill=(204, 190, 166))
    qx = 0.27 * w
    _picture(d, k, qx, 19, 31, 6, (208, 222, 206))
    d.ellipse([qx - 2.4 * k, 24.8 * k, qx + 2.4 * k, 28.6 * k], fill=DARK_WOOD)
    for tx, ty in ((-2.6, 23.4), (-0.9, 22.2), (0.9, 22.2), (2.6, 23.4)):
        d.ellipse([qx + (tx - 0.9) * k, (ty - 0.9) * k, qx + (tx + 0.9) * k, (ty + 0.9) * k], fill=DARK_WOOD)

    # a shelf with a few books and a ball on it
    sx, sy = 0.8 * w, 34 * k
    if w < 200 * k:             # no room for it beside the window
        sx = -99 * k
    d.rectangle([sx - 10 * k, sy + 1.6 * k + 1, sx + 10 * k, sy + 2.8 * k + 1], fill=DARK + (40,))
    d.rectangle([sx - 11 * k, sy, sx + 11 * k, sy + 1.6 * k], fill=DARK_WOOD_LIT)
    d.line([(sx - 11 * k, sy + 1.6 * k), (sx + 11 * k, sy + 1.6 * k)], fill=DARK_WOOD)
    for bx_ in (-8, 8):
        d.polygon([(sx + bx_ * k - k, sy + 1.6 * k), (sx + bx_ * k + k, sy + 1.6 * k), (sx + bx_ * k, sy + 4.4 * k)],
                  fill=DARK_WOOD)
    x = sx - 9 * k
    for wide, tall, colour in ((2.4, 7.5, RUG), (2.0, 8.5, BED), (2.8, 6.5, CURTAIN_FOLD), (2.2, 7.8, (214, 170, 96))):
        d.rectangle([x, sy - tall * k, max(x, x + wide * k - 1), sy - 1], fill=colour)
        d.line([(x, sy - tall * k), (x, sy - 1)], fill=tuple(min(255, v + 30) for v in colour))
        d.line([(x + 1, sy - tall * k * 0.7), (x + wide * k - 2, sy - tall * k * 0.7)], fill=TRIM)
        x += wide * k
    d.ellipse([sx + 3.6 * k, sy - 4.8 * k, sx + 8.4 * k, sy], fill=(196, 208, 92))
    d.arc([sx + 2.2 * k, sy - 4.4 * k, sx + 6.4 * k, sy - 0.2 * k], -50, 50, fill=TRIM)
    d.line([(sx + 4 * k, sy - 1), (sx + 8 * k, sy - 1)], fill=(150, 164, 66))

    # a floor lamp beside the window; lit when the day is over (see _light)
    lx = LAMP_X * w
    _shadow(d, lx + k, (FLOOR + 3.2) * k, 7 * k, 1.6 * k)
    d.rectangle([lx - 0.8 * k, 22 * k, lx + 0.8 * k, (FLOOR + 2) * k], fill=IRON)
    d.line([(lx - 0.8 * k, 23 * k), (lx - 0.8 * k, (FLOOR + 2) * k)], fill=IRON_LIT)
    d.ellipse([lx - 5.5 * k, (FLOOR + 0.6) * k, lx + 5.5 * k, (FLOOR + 3.4) * k], fill=IRON)
    d.arc([lx - 5.5 * k, (FLOOR + 0.6) * k, lx + 5.5 * k, (FLOOR + 3.4) * k], 180, 330, fill=IRON_LIT)
    shade = _lamp_shade(w, k)
    lit = when != "day" if lit is None else lit
    d.polygon(shade, fill=(255, 232, 164) if lit else (232, 212, 176))
    d.polygon([(lx - 1.6 * k, 12 * k), (lx + 1.6 * k, 12 * k), (lx + 2.8 * k, 23 * k), (lx - 2.8 * k, 23 * k)],
              fill=(255, 246, 208) if lit else (242, 226, 196))
    d.line([shade[0], shade[1]], fill=DARK_WOOD_LIT)
    d.line([shade[3], shade[2]], fill=DARK_WOOD_LIT)

    # a plant in a pot, at the far end of the room
    gx = things.PLANT_X * w
    _shadow(d, gx + k, (FLOOR + 6) * k, 8 * k, 1.8 * k)
    _plant(d, w, k)

    # the bed: a soft cushion inside a padded rim, higher at the back
    bx = _x(brain.BED_X, w, k)
    _shadow(d, bx, (GROUND + 3.4) * k, 34 * k, 3.4 * k, 64)
    d.ellipse([bx - 32 * k, (GROUND - 16) * k, bx + 32 * k, (GROUND + 5) * k], fill=BED_BACK)
    d.arc([bx - 32 * k, (GROUND - 16) * k, bx + 32 * k, (GROUND + 5) * k], 190, 350, fill=BED_LIT,
          width=max(1, round(0.8 * k)))
    d.ellipse([bx - 26 * k, (GROUND - 11) * k, bx + 26 * k, (GROUND + 1) * k], fill=CUSHION_SHADE)
    d.ellipse([bx - 25 * k, (GROUND - 8) * k, bx + 25 * k, (GROUND + 1) * k], fill=CUSHION)
    front = bed_front(w, h)
    im.paste(front, (0, 0), front)
    return im


def _plant(d, w, k):
    """The plant in its pot, without its shadow."""
    gx = things.PLANT_X * w
    root = (FLOOR - 6) * k
    for ang, ln, wide, tone in ((-150, 15, 3.4, 0), (-25, 16, 3.4, 0), (-100, 22, 3.8, 0), (-125, 19, 4.2, 1),
                                (-58, 20, 4.2, 1), (-80, 15, 3.6, 2), (-165, 11, 3.0, 2), (-10, 11, 3.0, 1)):
        _leaf(d, gx, root, ang, ln, wide, LEAVES[tone], k)
    d.polygon([(gx - 6 * k, (FLOOR - 5) * k), (gx + 6 * k, (FLOOR - 5) * k), (gx + 4.5 * k, (FLOOR + 6) * k),
               (gx - 4.5 * k, (FLOOR + 6) * k)], fill=POT)
    d.polygon([(gx + 2.5 * k, (FLOOR - 5) * k), (gx + 6 * k, (FLOOR - 5) * k), (gx + 4.5 * k, (FLOOR + 6) * k),
               (gx + 2 * k, (FLOOR + 6) * k)], fill=POT_SHADE)
    d.rectangle([gx - 6.8 * k, (FLOOR - 7) * k, gx + 6.8 * k, (FLOOR - 4.4) * k], fill=POT_LIT)
    d.line([(gx - 6.8 * k, (FLOOR - 4.4) * k), (gx + 6.8 * k, (FLOOR - 4.4) * k)], fill=POT_SHADE)


@lru_cache(maxsize=2)
def bed_front(w, h):
    """The bed's front rim, drawn over a sleeping dog so it lies in the bed."""
    k = h / 100
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bx = _x(brain.BED_X, w, k)
    d.chord([bx - 32 * k, (GROUND - 16) * k, bx + 32 * k, (GROUND + 5) * k], 4, 176, fill=BED + (255,))
    inner = [bx - 26 * k, (GROUND - 10.5) * k, bx + 26 * k, (GROUND + 0.4) * k]
    d.ellipse(inner, fill=(0, 0, 0, 0))                                # the hollow the dog lies in
    d.arc([inner[0] - 1, inner[1], inner[2] + 1, inner[3] + 1], 8, 172, fill=BED_LIT + (255,))
    return im


def _x(share, w, k):
    """A place given as a share of the room's width, in pixels."""
    return MARGIN * k + share * (w - 2 * MARGIN * k)


KIBBLE = (176, 112, 62)


def _bowl(d, w, k, full, nudge=0.0):
    """The bowl and the food in it. Its front is drawn by _bowl_front: after the dog, when its nose is in."""
    bx = _x(brain.BOWL_X, w, k) + nudge
    _shadow(d, bx + 0.6 * k, (GROUND + 0.6) * k, 8.4 * k, 1.5 * k, 64)
    if full > 0:
        d.ellipse([bx - 6 * k, (GROUND - 4.6) * k, bx + 6 * k, (GROUND - 1.6) * k], fill=(140, 86, 48))
        for i in range(int(6 * full)):
            ox = ((i * 7) % 9 - 4) * k
            d.ellipse([bx + ox - 1.4 * k, (GROUND - 5.2 - full) * k, bx + ox + 1.4 * k, (GROUND - 3.2 - full) * k],
                      fill=KIBBLE)


def _bowl_front(d, w, k, nudge=0.0):
    bx = _x(brain.BOWL_X, w, k) + nudge
    d.polygon([(bx - 7.5 * k, (GROUND - 3.6) * k), (bx + 7.5 * k, (GROUND - 3.6) * k), (bx + 6 * k, (GROUND + 0.8) * k),
               (bx - 6 * k, (GROUND + 0.8) * k)], fill=(66, 122, 180))
    d.rectangle([bx - 6.2 * k, (GROUND - 0.4) * k, bx + 6.2 * k, (GROUND + 0.8) * k], fill=(48, 94, 146))
    d.rectangle([bx - 7.5 * k, (GROUND - 4.4) * k, bx + 7.5 * k, (GROUND - 3.2) * k], fill=(120, 176, 224))
    d.rectangle([bx - 3 * k, (GROUND - 2.4) * k, bx + 3 * k, (GROUND - 1.2) * k], fill=(244, 240, 228))   # a bone on it
    for ex in (-3, 3):
        d.ellipse([bx + ex * k - k, (GROUND - 2.9) * k, bx + ex * k + k, (GROUND - 0.7) * k], fill=(244, 240, 228))


# The things in the room the dog can do something with (things.py). Toys lie a little nearer than its feet.

ROPE, ROPE_PALE, DUCK, DUCK_SHADE, BILL = (222, 96, 80), (240, 230, 210), (246, 206, 72), (214, 164, 48), (232, 130, 52)
BONE, BONE_SHADE = (244, 236, 216), (206, 190, 164)
BLANKET, BLANKET_LIT, BLANKET_LINE = (92, 132, 116), (122, 162, 142), (226, 214, 180)
CARD, CARD_LIT, CARD_SHADE, CARD_IN = (196, 150, 98), (218, 176, 122), (160, 116, 72), (112, 78, 48)
BOX_HALF, BOX_H = 18, 15       # half the box's width and how high its front is, in units


def _toy(d, name, x, y, k, face=1, squash=0.0):
    """A toy with the bottom of it at (x, y) pixels. squash is how far it is squeezed flat, 0 to 1."""
    if name == "rope":
        for i in range(7):
            cx = x + (i - 3) * 2.2 * k
            d.ellipse([cx - 1.3 * k, y - 2.4 * k, cx + 1.3 * k, y], fill=ROPE if i % 2 else ROPE_PALE)
        for side in (-1, 1):
            d.line([(x + side * 7.8 * k, y - 1.2 * k), (x + side * 9.6 * k, y + 0.4 * k)], fill=ROPE_PALE,
                   width=max(1, round(0.6 * k)))
    elif name == "bone":
        d.rectangle([x - 4 * k, y - 2.6 * k, x + 4 * k, y - 0.8 * k], fill=BONE)
        for side in (-1, 1):
            for cy in (-2.6, -0.8):
                d.ellipse([x + (side * 4.4 - 1.3) * k, y + (cy - 1.2) * k, x + (side * 4.4 + 1.3) * k, y + (cy + 1.0) * k],
                          fill=BONE)
        d.line([(x - 4 * k, y - 0.8 * k), (x + 4 * k, y - 0.8 * k)], fill=BONE_SHADE)
    elif name == "duck":
        tall = 1 - 0.4 * squash
        wide = 1 + 0.2 * squash

        def at(ux, uy):
            return x + face * ux * wide * k, y - uy * tall * k

        def oval(ux, uy, r, r2, fill):
            cx, cy = at(ux, uy)
            d.ellipse([cx - r * wide * k, cy - r2 * tall * k, cx + r * wide * k, cy + r2 * tall * k], fill=fill)
        d.polygon([at(-5.6, 4.6), at(-2.6, 3.8), at(-3, 1)], fill=DUCK)                # its tail
        oval(0, 2.3, 4.2, 2.3, DUCK)
        oval(-0.6, 2.2, 2.2, 1.1, DUCK_SHADE)                                          # a wing
        oval(2.4, 5.6, 2.3, 2.2, DUCK)
        d.polygon([at(4.2, 6.2), at(6.8, 5.2), at(4.2, 4.4)], fill=BILL)
        ex, ey = at(3.1, 6.3)
        d.rectangle([ex - 0.3 * k, ey - 0.3 * k, ex + 0.3 * k, ey + 0.3 * k], fill=DARK)
    elif name == "blanket":
        d.ellipse([x - 15 * k, y - 4.4 * k, x + 15 * k, y], fill=BLANKET)
        d.ellipse([x - 12 * k, y - 5.2 * k, x + 8 * k, y - 1.4 * k], fill=BLANKET_LIT)
        for i in (-8, -2, 4):
            d.line([(x + i * k, y - 4.6 * k), (x + (i + 3) * k, y - 0.9 * k)], fill=BLANKET_LINE)
        d.arc([x - 13 * k, y - 4.2 * k, x + 13 * k, y - 0.7 * k], 15, 165, fill=BLANKET_LINE)


def _tucked_in(d, x, k, s, face, up):
    """The blanket over the back half of a dog snuggled into it. up is how far it has come over, 0 to 1."""
    if up <= 0:
        return
    floor, mid, half = (GROUND + 3.6) * k, x - face * 8 * s * k, 17 * s * k
    tall = (4 + 20 * s * up) * k

    def fold(part):                       # the line of the blanket over its back, part of the way up
        return [(mid + half * math.sin(a) * (1 + 0.16 * (1 - math.cos(a))), floor - tall * part * math.cos(a) ** 0.5)
                for a in (math.radians(v) for v in range(-90, 91, 10))]
    d.polygon(fold(1.0), fill=BLANKET)
    d.line(fold(1.0)[2:-2], fill=BLANKET_LIT, width=max(1, round(0.8 * k)))
    for part in (0.36, 0.24):             # two stripes along its hem
        d.line(fold(part)[3:-3], fill=BLANKET_LINE)


def _hung_blanket(d, x, y, k, face):
    """The blanket in the dog's mouth: a fold hanging down and trailing back along the floor."""
    floor = (GROUND + 3) * k
    d.polygon([(x - 1.5 * k, y), (x + 1.5 * k, y), (x + 3.4 * k, floor), (x - face * 16 * k, floor),
               (x - face * 11 * k, floor - 2.4 * k), (x - face * 3 * k, floor - 5 * k)], fill=BLANKET)
    d.line([(x, y + k), (x + face * 0.6 * k, floor - k)], fill=BLANKET_LIT, width=max(1, round(0.8 * k)))
    d.line([(x - face * 13 * k, floor - k), (x + 2 * k, floor - k)], fill=BLANKET_LINE)


def _toys(d, pet, w, k, near):
    """The toys where they lie: behind the dog (near False) the blanket, what is in the bed and what peeks out
    of the box; in front of it, the rest. The one in its mouth is drawn with it (_in_mouth)."""
    house = pet.house
    busy = _using(pet)
    for i, name in enumerate(("blanket", "bone", "rope", "duck")):
        if name == pet.holding or name == busy:
            continue
        x = _x(house.x(name), w, k)
        if name in house.boxed:
            if not near:
                _toy(d, name, _x(things.BOX_X, w, k) + (i - 2) * 8 * k, (GROUND - BOX_H + 3) * k, k)
            continue
        in_bed = abs(x - _x(brain.BED_X, w, k)) < 22 * k
        if near == (in_bed or name == "blanket"):
            continue
        up = house.flying[1].y if house.flying and house.flying[0] == name else 0.0
        y = (GROUND - 2 if in_bed else GROUND + 3 if name == "blanket" else GROUND + 5) * k
        if not in_bed:
            _shadow(d, x, y, (14 if name == "blanket" else 6) * k / (1 + up / 20), 0.9 * k, 60)
        _toy(d, name, x, y - up * k, k)


def _using(pet):
    """The toy it has its mouth on while that toy stays on the floor, or None."""
    step = pet.act.data.get("step") if pet.act.name == "use" else None
    return step["thing"] if step and step["do"] in ("squeak", "chew") else None


def _in_mouth(d, pet, mouth, k, t):
    """The toy it carries, or has its mouth on, drawn over it."""
    name = pet.holding or _using(pet)
    if not name:
        return
    x, y = mouth
    if name == "blanket":
        _hung_blanket(d, x, y, k, pet.face)
        return
    squash = 0.0
    if _using(pet):                       # it stays on the floor, under the mouth
        y = max(y + 1.5 * k, GROUND * k)
        squash = max(0.0, math.sin(t * 9)) if name == "duck" else 0.0
    else:
        y += {"duck": 4.0, "rope": 1.2, "bone": 1.7}[name] * k
    _toy(d, name, x, y, k, pet.face, squash)


def _box(d, w, k):
    """The cardboard box: its dark inside and its back flap. Its front goes on later (_box_front)."""
    x, top, floor = _x(things.BOX_X, w, k), (GROUND - BOX_H) * k, (GROUND + 3) * k
    _shadow(d, x + k, floor, (BOX_HALF + 3) * k, 1.6 * k, 60)
    d.polygon([(x - (BOX_HALF - 2) * k, top - 4 * k), (x + (BOX_HALF - 2) * k, top - 4 * k), (x + BOX_HALF * k, top),
               (x + BOX_HALF * k, top + 3 * k), (x - BOX_HALF * k, top + 3 * k), (x - BOX_HALF * k, top)], fill=CARD_IN)
    for side in (-1, 1):                  # a flap folded out at each side
        d.polygon([(x + side * BOX_HALF * k, top), (x + side * (BOX_HALF - 2) * k, top - 4 * k),
                   (x + side * (BOX_HALF + 3) * k, top + 0.5 * k), (x + side * (BOX_HALF + 5) * k, top + 4.5 * k)],
                  fill=CARD_LIT if side < 0 else CARD_SHADE)


def _box_front(d, w, k):
    x, top, floor = _x(things.BOX_X, w, k), (GROUND - BOX_H) * k, (GROUND + 3) * k
    d.rectangle([x - BOX_HALF * k, top, x + BOX_HALF * k, floor], fill=CARD)
    d.line([(x - BOX_HALF * k, top), (x + BOX_HALF * k, top)], fill=CARD_LIT, width=max(1, round(0.6 * k)))
    d.rectangle([x - BOX_HALF * k, floor - 1.2 * k, x + BOX_HALF * k, floor], fill=CARD_SHADE)
    d.rectangle([x - 1.6 * k, top, x + 1.6 * k, top + 6 * k], fill=CARD_LIT)                    # a strip of tape
    for i in (0, 1):                      # this way up
        ax, ay = x + (9 + i * 4) * k, top + 5 * k
        d.line([(ax, ay), (ax, ay + 5 * k)], fill=CARD_SHADE)
        d.line([(ax - 1.2 * k, ay + 1.4 * k), (ax, ay), (ax + 1.2 * k, ay + 1.4 * k)], fill=CARD_SHADE)


WATER = (150, 206, 232)


def _water(d, w, k, t, lapping):
    """The water bowl, with a ring running across it while the dog drinks."""
    x = _x(things.WATER_X, w, k)
    _shadow(d, x + 0.6 * k, (GROUND + 0.6) * k, 7.4 * k, 1.4 * k, 64)
    d.ellipse([x - 6 * k, (GROUND - 5) * k, x + 6 * k, (GROUND - 2.4) * k], fill=WATER)
    if lapping:
        r = (t * 2 % 1.0) * 5 * k
        d.arc([x - r, (GROUND - 4.6) * k, x + r, (GROUND - 2.8) * k], 180, 360, fill=WHITE_)


def _water_front(d, w, k):
    x = _x(things.WATER_X, w, k)
    d.polygon([(x - 6.6 * k, (GROUND - 3.6) * k), (x + 6.6 * k, (GROUND - 3.6) * k), (x + 5.4 * k, (GROUND + 0.8) * k),
               (x - 5.4 * k, (GROUND + 0.8) * k)], fill=(196, 202, 208))
    d.rectangle([x - 5.6 * k, (GROUND - 0.4) * k, x + 5.6 * k, (GROUND + 0.8) * k], fill=(150, 156, 168))
    d.rectangle([x - 6.6 * k, (GROUND - 4.2) * k, x + 6.6 * k, (GROUND - 3.2) * k], fill=(232, 236, 240))


CORD_Y = 50            # how far down the lamp's cord hangs, in units: where a dog on its hind legs can reach


def _cord(d, w, k, to=None):
    """The lamp's pull cord and its knob: hanging, or drawn to the dog's mouth while it tugs."""
    x = LAMP_X * w + 3 * k
    x1, y1 = to or (x, CORD_Y * k)
    d.line([(x, 23 * k), (x1, y1)], fill=IRON_LIT)
    d.ellipse([x1 - k, y1 - 0.6 * k, x1 + k, y1 + 1.4 * k], fill=RUG)


# The park, as a place like the ones the dog teaches itself (see learned.py): the same few kinds of thing.
PARK = {"sky": {"top": "#6cace6", "bottom": "#d2eaf6"}, "ground": "#7cb264", "path": "#dcc498",
        "far": {"kind": "hills", "colour": "#8cbe7a"}, "near": {"kind": "trees", "colour": "#4c9260"},
        "extras": ["clouds", "sun"]}
WHITE_ = (255, 255, 255)


def park_strip(w, h, layer):
    """One band of the park, three screens wide, for scrolling: sky, hills or trees."""
    return place_strip(json.dumps(PARK, sort_keys=True), w, h, {"hills": "far", "trees": "near"}.get(layer, layer))


def _ridge(d, W, h, k, base, tall, wide, colour, shift=0.0):
    """A line of hills across a strip, lit along its top; returns how high it is at each x."""
    def top(x):
        u = x / k + shift
        return (base + tall * math.sin(u / wide) + tall * 0.6 * math.sin(u / (wide * 0.43) + 1.3)) * k
    pts = [(x, top(x)) for x in range(0, W + 4, 4)]
    d.polygon([(0, h)] + pts + [(W, h)], fill=colour)
    d.line(pts, fill=_lit(colour, 0.3))
    return top


def _blobs(d, x, y, r, blobs, colour):
    for dx, dy, s in blobs:
        d.ellipse([x + (dx - s) * r, y + (dy - s) * r, x + (dx + s) * r, y + (dy + s) * r], fill=colour)


def _tree(d, x, by, r, k, colour, ground):
    """A round tree standing on the grass at (x, by), its crown r across: three tones, lit from above."""
    d.ellipse([x - r, by - 1.4 * k, x + r, by + 1.4 * k], fill=_shade(ground, 0.22))
    d.rectangle([x - 1.6 * k, by - r * 1.1, x + 1.6 * k, by], fill=(122, 84, 56))
    d.rectangle([x + 0.3 * k, by - r * 1.1, x + 1.6 * k, by], fill=(96, 64, 44))
    cy = by - r * 1.55
    _blobs(d, x, cy, r, ((0, 0, 1.0), (-0.62, 0.34, 0.66), (0.62, 0.34, 0.66)), _shade(colour, 0.24))
    _blobs(d, x, cy, r, ((-0.12, -0.18, 0.8), (-0.62, 0.2, 0.5), (0.5, 0.12, 0.5)), colour)
    _blobs(d, x, cy, r, ((-0.3, -0.46, 0.42), (-0.72, 0.04, 0.24), (0.34, -0.14, 0.22)), _lit(colour, 0.28))


def _tufts(d, W, k, y0, y1, n, colour, seed=0):
    """Little blades of grass scattered over a band of ground."""
    for i in range(n):
        x = ((i * 7919 + seed * 131) % 9973) / 9973 * W
        y = (y0 + ((i * 37 + seed * 11) % 100) / 100 * (y1 - y0)) * k
        d.line([(x - 1, y - 1), (x, y), (x + 1, y - 2)], fill=colour)


def place_strip(spec, w, h, layer):
    """One band of a place (spec is its JSON, see learned.py), three screens wide: sky, far or near.
    Drawn from a handful of kinds, coloured as the place says, in flat steps like the room."""
    return _place(spec, w, h, layer)[0]


def place_cycle(spec, w, h, layer):
    """What in that band cycles its colours (see _cycle), as (mask, ramps, speed), or None."""
    return _place(spec, w, h, layer)[1]


@lru_cache(maxsize=6)
def _place(spec, w, h, layer):
    t = json.loads(spec)
    k = h / 100
    W = w * 3
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cyc = None
    c = learned.rgb
    top, bottom = c(t["sky"]["top"]), c(t["sky"]["bottom"])
    if layer == "sky":
        d.rectangle([0, 0, W, h], fill=bottom)
        _bands(im, (0, 0, W, 66 * k), top, bottom, 8, 4.0)
        dark = sum(top) < 240
        ex = t["extras"]
        if "stars" in ex or dark:               # each twinkles at its own time
            mask = Image.new("L", (W, h), 0)
            for i in range(60):
                x, y = (i * 97) % W, min(h - 1, round(((i * 53) % 46) * k))
                d.point((x, y), fill=STAR[1])
                mask.putpixel((x, y), 1 + (i * 3) % len(STAR))
            cyc = mask, (STAR,), 3.0
        if "sun" in ex:
            sx = 0.22 * W
            d.ellipse([sx - 10 * k, 5 * k, sx + 10 * k, 25 * k], fill=_mix(top, (255, 240, 170), 0.3))
            d.ellipse([sx - 6.5 * k, 8.5 * k, sx + 6.5 * k, 21.5 * k], fill=(255, 238, 160))
        if "moon" in ex:
            mx = 0.55 * W
            d.ellipse([mx - 5.5 * k, 8 * k, mx + 5.5 * k, 19 * k], fill=(244, 240, 214))
            d.ellipse([mx - 3 * k, 7 * k, mx + 7 * k, 17 * k], fill=top)
        if "clouds" in ex:
            cloud = _mix(top, WHITE_, 0.3) if dark else _mix(_mix(top, bottom, 0.5), WHITE_, 0.86)
            under = _mix(cloud, _mix(top, bottom, 0.5), 0.45)
            for i in range(7):
                cx, cy = (i + 0.5) / 7 * W, (14 + (i * 7) % 20) * k
                s = (0.8 + (i * 3 % 5) * 0.12) * k
                for colour, lift in ((under, 0), (cloud, 1.4 * s)):
                    for dx, r in ((-9, 4), (-3, 6.5), (4, 5.2), (10, 3.4)):
                        d.ellipse([cx + (dx - r) * s, cy - 1.7 * r * s - lift, cx + (dx + r) * s, cy - lift], fill=colour)
        if "birds" in ex:
            for i in range(6):
                bx, by = (i + 0.5) / 6 * W + ((i * 13) % 9) * k, (14 + (i * 11) % 20) * k
                d.line([(bx - 2 * k, by - k), (bx, by), (bx + 2 * k, by - k)], fill=(50, 50, 60))
    elif layer == "far":
        kind, col = t["far"]["kind"], c(t["far"]["colour"])
        haze = _mix(col, bottom, 0.5)
        if kind == "hills":
            _ridge(d, W, h, k, 51, 5, 46, haze, 80)
            _ridge(d, W, h, k, 57, 4, 31, col)
        elif kind == "mountains":
            for row, (base, tall, colour) in enumerate(((60, 20, haze), (64, 26, col))):
                for i in range(7):
                    x = (i + 0.5 + row * 0.5) / 7 * W % W
                    y = (base - tall - (i * 7 + row * 3) % 9) * k
                    half = (base * k - y) * 1.15
                    d.polygon([(x - half, base * k), (x, y), (x + half, base * k)], fill=colour)
                    d.polygon([(x, y), (x + half, base * k), (x + half * 0.2, base * k)], fill=_shade(colour, 0.14))
                    s = half * 0.26
                    d.polygon([(x - s, y + s * 0.87), (x, y), (x + s, y + s * 0.87), (x + s * 0.4, y + s * 0.6),
                               (x, y + s * 1.1), (x - s * 0.5, y + s * 0.6)], fill=_mix(colour, WHITE_, 0.8))
                d.rectangle([0, base * k, W, h], fill=colour)
        elif kind == "waves":
            d.rectangle([0, 56 * k, W, h], fill=col)
            d.rectangle([0, 56 * k, W, 57.4 * k], fill=_mix(col, bottom, 0.45))
            d.rectangle([0, 64 * k, W, h], fill=_mix(col, WHITE_, 0.14))
            # Foam on the swell, colour cycled: along each crest a glint of light runs and fades back
            # into the water, and the crests run out of step, so the sea moves with no frame drawn.
            mask, ramps = Image.new("L", (W, h), 0), []
            for row in range(4):
                y = round((59 + row * 3.4) * k)
                water = col if y < 64 * k else _mix(col, WHITE_, 0.14)
                foam = _mix(col, WHITE_, 0.62)
                ramps.append((water, _lit(water, 0.25), foam, _mix(foam, WHITE_, 0.6), foam, _lit(water, 0.25),
                              water, water))
                for i in range(W // max(1, round(14 * k)) + 1):
                    x = round(i * 14 * k + (row * 5 + (i * 7) % 5) * k)
                    for dx in range(round((3 + (i + row) % 4) * k) + 1):
                        if 0 <= x + dx < W and y < h:
                            d.point((x + dx, y), fill=foam)
                            mask.putpixel((x + dx, y), 1 + row * 8 + (dx // 2 + i * 3 + row * 2) % 8)
            cyc = mask, tuple(ramps), 7.0
        elif kind == "dunes":
            _ridge(d, W, h, k, 55, 4, 38, haze, 60)
            _ridge(d, W, h, k, 60, 4, 27, col)
        elif kind == "city":
            for row, colour in enumerate((haze, col)):
                for i in range(22):
                    bw, bh = (8 + (i * 5 + row * 3) % 8) * k, (12 + (i * 13 + row * 7) % 24 - row * 4) * k
                    x = (i + row * 0.5) / 22 * W
                    d.rectangle([x, 68 * k - bh, x + bw, h], fill=colour)
                    d.rectangle([x + bw * 0.7, 68 * k - bh, x + bw, h], fill=_shade(colour, 0.12))
                    if row:
                        for wy in range(round(68 * k - bh + 2 * k), round(66 * k), max(3, round(4 * k))):
                            for wx in (0.2, 0.45):
                                if (i + wy) % 3:
                                    d.rectangle([x + bw * wx, wy, x + bw * wx + 1, wy + 1], fill=_mix(colour, (255, 230, 150), 0.7))
    elif layer == "near":
        kind, col = t["near"]["kind"], c(t["near"]["colour"])
        ground = c(t["ground"])
        path = c(t["path"]) if t["path"] else None
        dim, lit = _shade(ground, 0.16), _lit(ground, 0.26)
        d.rectangle([0, 70 * k, W, h], fill=ground)
        d.line([(0, 70 * k), (W, 70 * k)], fill=lit)
        _tufts(d, W, k, 72, 79 if path else 99, 150 if path else 110, dim if path else _shade(ground, 0.08))
        _tufts(d, W, k, 72, 79 if path else 99, 60 if path else 40, lit, 5)
        if path:
            d.rectangle([0, 80 * k, W, 96 * k], fill=path)
            d.rectangle([0, 80 * k, W, 80 * k + max(1, round(0.5 * k))], fill=_shade(path, 0.2))
            d.line([(0, 96 * k), (W, 96 * k)], fill=_mix(path, WHITE_, 0.3))
            for i in range(110):                                # pebbles and scuffs
                x, y = ((i * 6151) % 9973) / 9973 * W, (82 + (i * 29) % 13) * k
                d.rectangle([x, y, x + 1 + i % 2, y], fill=_shade(path, 0.16) if i % 3 else _mix(path, WHITE_, 0.16))
            d.rectangle([0, 96 * k + 1, W, h], fill=dim)
            for i in range(W // max(1, round(9 * k)) + 1):      # grass growing over the path's edges
                x = i * 9 * k + ((i * 5) % 7) * k
                d.polygon([(x - 2 * k, 80 * k + 1), (x - k, 78 * k), (x, 80 * k), (x + k, 77.4 * k), (x + 2 * k, 80 * k + 1)],
                          fill=dim if i % 2 else ground)
                d.polygon([(x + 3 * k, 96 * k + 2), (x + 4 * k, 94.4 * k), (x + 5 * k, 96 * k + 2)], fill=dim)
        for i in range(12):
            x = (i + 0.5) / 12 * W + ((i * 29) % 13 - 6) * k
            r = (8 + (i * 5) % 6) * k
            by = (73.5 + (i * 3) % 4) * k
            if kind == "trees":
                _tree(d, x, by, r * 1.15, k, col, ground)
                bx = x + (22 + (i * 11) % 9) * k                 # and a bush between them
                _blobs(d, bx, by + k, 3.4 * k, ((0, 0, 1.0), (-1.0, 0.3, 0.75), (1.0, 0.3, 0.7)), _shade(col, 0.24))
                _blobs(d, bx, by + k, 3.4 * k, ((-0.2, -0.2, 0.75), (-1.0, 0.2, 0.5)), col)
            elif kind == "pines":
                d.ellipse([x - r * 0.8, by - 1.2 * k, x + r * 0.8, by + 1.2 * k], fill=_shade(ground, 0.22))
                d.rectangle([x - k, by - 5 * k, x + k, by], fill=(96, 66, 46))
                for j, (wide, y0) in enumerate(((1.0, 0.0), (0.8, 0.55), (0.58, 1.1))):
                    yb, yt = by - 3 * k - y0 * r, by - 3 * k - y0 * r - r * 1.1
                    d.polygon([(x, yt), (x - r * wide, yb), (x + r * wide, yb)], fill=col)
                    d.polygon([(x, yt), (x + r * wide, yb), (x + r * wide * 0.15, yb)], fill=_shade(col, 0.2))
                    d.line([(x, yt), (x - r * wide, yb)], fill=_lit(col, 0.25))
            elif kind == "rocks":
                d.ellipse([x - r * 0.8, by - 0.8 * k, x + r * 0.8, by + 1.4 * k], fill=_shade(ground, 0.22))
                d.chord([x - r * 0.7, by - r * 0.9, x + r * 0.7, by + r * 0.5], 180, 360, fill=col)
                d.chord([x + r * 0.05, by - r * 0.7, x + r * 0.7, by + r * 0.5], 180, 360, fill=_shade(col, 0.2))
                d.arc([x - r * 0.7, by - r * 0.9, x + r * 0.7, by + r * 0.5], 190, 280, fill=_mix(col, WHITE_, 0.4))
            elif kind == "flowers":
                for j in range(7):
                    fx, fy = x + ((j * 17 + i * 5) % 31 - 15) * k, (73 + (j * 5 + i) % 6) * k
                    d.line([(fx, fy), (fx, fy - 3 * k)], fill=_shade(ground, 0.3))
                    d.rectangle([fx - k, fy - 4.4 * k, fx + k, fy - 2.6 * k], fill=col if j % 3 else _mix(col, WHITE_, 0.5))
                    d.point((fx, fy - 3.5 * k), fill=(250, 220, 110))
            elif kind == "shells":
                for j in range(3):
                    sx, sy = x + (j * 19 - 16) * k, (84 + (j * 7 + i * 3) % 10) * k
                    d.pieslice([sx - 2 * k, sy - 2 * k, sx + 2 * k, sy + 2 * k], 180, 360, fill=col)
                    d.line([(sx - 2 * k, sy), (sx + 2 * k, sy)], fill=_shade(col, 0.25))
                    d.line([(sx, sy - 2 * k), (sx, sy)], fill=_mix(col, WHITE_, 0.5))
            elif kind == "cactus":
                d.ellipse([x - 4 * k, by - k, x + 5 * k, by + k], fill=_shade(ground, 0.2))
                for box in ([x - 1.8 * k, by - 17 * k, x + 1.8 * k, by], [x + 1.8 * k, by - 11 * k, x + 5 * k, by - 9 * k],
                            [x + 3.2 * k, by - 15 * k, x + 5 * k, by - 9 * k], [x - 4.6 * k, by - 8 * k, x - 1.8 * k, by - 6 * k],
                            [x - 4.6 * k, by - 12 * k, x - 3 * k, by - 6 * k]):
                    d.rounded_rectangle(box, radius=round(0.8 * k), fill=col)
                d.line([(x - 0.8 * k, by - 16 * k), (x - 0.8 * k, by - k)], fill=_lit(col, 0.3))
                d.line([(x + 1.2 * k, by - 16 * k), (x + 1.2 * k, by)], fill=_shade(col, 0.2))
            elif kind == "lampposts" and i % 2 == 0:
                d.ellipse([x - 3 * k, by - 0.8 * k, x + 3 * k, by + 0.8 * k], fill=_shade(ground, 0.22))
                d.rectangle([x - 0.7 * k, by - 25 * k, x + 0.7 * k, by], fill=col)
                d.rectangle([x - 1.6 * k, by - 2 * k, x + 1.6 * k, by], fill=col)
                d.ellipse([x - 4.5 * k, by - 31 * k, x + 4.5 * k, by - 22 * k], fill=(255, 236, 170, 70))
                d.ellipse([x - 2.2 * k, by - 28.6 * k, x + 2.2 * k, by - 24.4 * k], fill=(255, 236, 170))
                d.rectangle([x - 2.6 * k, by - 29.4 * k, x + 2.6 * k, by - 28.4 * k], fill=col)
            elif kind == "reeds":
                for j in range(6):
                    rx = x + (j - 3) * 1.6 * k
                    d.line([(rx, by), (rx + k, by - (10 + j % 3 * 2) * k)], fill=col)
                    if j % 2:
                        d.rectangle([rx + k - 1, by - (13 + j % 3 * 2) * k, rx + k, by - (10 + j % 3 * 2) * k], fill=(120, 84, 56))
    return im, cyc


def _mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


# Shading by hue as well as by value (Slynyrd's ramps): a shadow is darker and turns toward blue and
# a little richer; a light is brighter and turns toward yellow and paler. One step turns the hue at
# most 20 degrees, which Slynyrd gives as about the most a ramp should shift between neighbours.
SHADOW_HUE, LIGHT_HUE, MAX_TURN = 0.68, 0.14, 20.0


def _turn(h, target, k):
    d = (target - h + 0.5) % 1.0 - 0.5
    step = min(MAX_TURN, 60.0 * k) / 360.0
    return (h + max(-step, min(step, d))) % 1.0


def _shade(c, k):
    """c in shadow, k from 0 to 1: darker, bluer, a little more saturated (a grey stays grey)."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))
    if s > 0.04:
        h, s = _turn(h, SHADOW_HUE, k), min(1.0, s + (1 - s) * 0.3 * k)
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v * (1 - k)))


def _lit(c, k):
    """c in sunlight, k from 0 to 1: brighter, warmer, and paler, so high value never meets high saturation."""
    h, s, v = colorsys.rgb_to_hsv(*(x / 255 for x in c[:3]))
    if s > 0.04:
        h = _turn(h, LIGHT_HUE, k)
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s * (1 - 0.45 * k), v + (1 - v) * k))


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
    out = Image.new(strip.mode, (w, strip.height))
    out.paste(strip.crop((o, 0, W, strip.height)), (0, 0))
    out.paste(strip.crop((0, 0, w - (W - o), strip.height)), (W - o, 0))
    return out


BALL_R = 2.4           # the ball's radius, in units


def _ball(d, b, w, k):
    """The ball: its shadow shrinking as it flies, squashed for a moment when it lands, and turning as it
    rolls (a seam goes round), lit from above."""
    r = BALL_R * k
    bx = _x(b.x, w, k)
    far = 1 / (1 + max(0.0, b.y) / 20)
    _shadow(d, bx, (GROUND + 0.2) * k, r * 1.15 * far, r * 0.45 * far + 0.5, int(80 * far))
    sq = getattr(b, "squash", 0.0)
    rx, ry = r * (1 + 0.3 * sq), r * (1 - 0.3 * sq)
    cy = GROUND * k - ry - max(0.0, b.y) * k
    d.ellipse([bx - rx, cy - ry, bx + rx, cy + ry], fill=dog.BALL, outline=(150, 40, 30))
    turn = getattr(b, "roll", 0.0) * (w - 2 * MARGIN * k) / r          # how far round it has gone, in radians
    sx, sy = math.cos(turn), math.sin(turn)
    d.line([(bx + sx * rx * 0.8, cy + sy * ry * 0.8), (bx - sx * rx * 0.25, cy - sy * ry * 0.25)],
           fill=(252, 226, 200), width=max(1, round(0.7 * k)))
    d.ellipse([bx - rx * 0.55, cy - ry * 0.65, bx - rx * 0.15, cy - ry * 0.25], fill=(248, 136, 112))


def _kibble(d, w, k, t, face):
    """Now and then a piece of food hops out of the bowl, away from the dog's nose."""
    ph = (t % 1.3) / 0.6
    if ph >= 1:
        return
    bx = _x(brain.BOWL_X, w, k)
    x = bx + face * (3 + 7 * ph) * k
    y = (GROUND - 1 - (3.5 + 10 * ph - 13.5 * ph * ph)) * k
    d.ellipse([x - 0.9 * k, y - 0.7 * k, x + 0.9 * k, y + 0.7 * k], fill=KIBBLE)


def _heart(d, x, y, r, a):
    c = (232, 84, 104, a)
    d.ellipse([x - r, y - r * 0.6, x, y + r * 0.4], fill=c)
    d.ellipse([x, y - r * 0.6, x + r, y + r * 0.4], fill=c)
    d.polygon([(x - r * 0.95, y), (x + r * 0.95, y), (x, y + r * 1.2)], fill=c)


def _zed(d, x, y, s, a, w):
    c = (250, 250, 255, a)
    d.line([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], fill=c, width=w)


PUPPY_K, GROWN_K = 0.8, 1.0   # how large the dog is drawn, against its parts' own sizes in units


def dog_size(pet):
    """How large the dog is drawn. A grown dog is only a quarter larger than a puppy, so it still stands
    well under half the room's height and leaves the room around it to be seen."""
    return PUPPY_K + (GROWN_K - PUPPY_K) * pet.grown()


def head(pet, w, h):
    """About where the dog's head is, in pixels: what its words and thoughts point at."""
    k, s = h / 100, dog_size(pet)
    px, _ = where(pet, w, h)
    face = 1 if pet.act.name in brain.OUT else pet.face
    step = pet.act.data.get("step") if pet.act.name == "use" else None
    if pet.asleep() or pet.act.name in ("lie", "sleep") or (step and step["do"] in ("chew", "snuggle")):
        return px + 16 * k * s * face, (GROUND - 18 * s) * k
    return px + 16 * k * s * face, (GROUND - 34 * s) * k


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


def frame(pet, now, t, w, h, moving, hud=False, bubble=None, guest=None):
    """The whole picture of this moment, as an RGB image w by h: drawn small and scaled up. With hud, the
    meters are drawn in the top corner; bubble is a speech or thought bubble to draw (see _bubble);
    guest is a chippy.View, when he is about."""
    n = pixel(h)
    if n == 1:
        return _frame(pet, now, t, w, h, moving, hud, bubble, guest)
    small = _frame(pet, now, t, -(-w // n), -(-h // n), moving, hud, bubble, guest)
    return small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST).crop((0, 0, w, h))


def _guest(im, v, w, k):
    """Chippy, at the back of the room by the wall: behind everything but the lamp."""
    out = chippy.WIDE / 2 * k              # just out of sight at either side
    spots = {"plant": things.PLANT_X * w, "beside": things.PLANT_X * w - 17 * k}
    a, b = (spots[p] if p in spots else p * (w + 2 * out) - out for p in (v.start, v.end))
    x, y = a + (b - a) * v.u, (FLOOR + 4.5) * k
    d = ImageDraw.Draw(im, "RGBA")
    _shadow(d, x, y, 6 * k, 1.2 * k)
    him = chippy.picture(v, k)
    im.paste(him, (round(x - him.width / 2), round(y - chippy.FEET * k)), him)
    _plant(d, w, k)


def _pace(pet, moving, walking):
    """How near its full speed the dog is going, 0 to 1, or True when it just goes (out on a walk)."""
    if walking:
        return True
    if not moving:
        return False
    top = brain.SPEED.get(pet.act.name)
    if not top or not hasattr(pet, "v"):
        return True
    return max(0.3, min(1.0, abs(pet.v) / top))


def _moved(pet, pose, t, moving, walking, w, k, q):
    """The pose carried on from the last frame's (see motion.py): kept with the dog, not saved."""
    m = getattr(pet, "_motion", None)
    if m is None:
        m = pet._motion = motion.Motion()
    what = (pet.act.name, pet.act.t0, bool(moving or walking), pet.act.data.get("stage"))
    speed = 0.0 if walking else abs(getattr(pet, "v", 0.0)) * (w - 2 * MARGIN * k) / q
    return m.apply(pose, what, t, speed)


def _stride(pet):
    """Where the dog is in its steps (see motion.Stride): kept with the dog, not saved."""
    if getattr(pet, "_stride", None) is None:
        pet._stride = motion.Stride()
    return pet._stride


def _frame(pet, now, t, w, h, moving, hud=False, bubble=None, guest=None):
    k = h / 100
    hour = time.localtime(now).tm_hour
    walking = pet.act.name in brain.OUT
    place = pet.act.data["thing"] if pet.act.name == "visit" else None
    if walking:
        go = pet.act.age(now) * 26 * k
        spec = json.dumps(place or PARK, sort_keys=True)
        im = Image.new("RGB", (w, h))
        for n, speed in (("sky", 0.1), ("far", 0.35), ("near", 1.0)):
            part = _scrolled(place_strip(spec, w, h, n), w, go * speed)
            im.paste(part, (0, 0), part)
            cyc = place_cycle(spec, w, h, n)
            if cyc:
                _cycle(im, _scrolled(cyc[0], w, go * speed), cyc[1], t, cyc[2])
    else:
        lit = pet.house.lit(now)
        im = room(w, h, hour, lit).copy()
        cyc = window_cycle(w, h, hour)
        if cyc:
            _cycle(im, *cyc[:2], t, cyc[2])
        if guest:
            _guest(im, guest, w, k)
    d = ImageDraw.Draw(im, "RGBA")
    at_bowl = not walking and pet.act.name in ("eat", "sneak")
    nudge = 0.0
    step = pet.act.data.get("step") if not walking else None      # what it does with a thing in the room
    use = step["do"] if step and pet.act.name == "use" else None
    if not walking:
        if use != "tug":
            _cord(d, w, k)
        _box(d, w, k)
        _toys(d, pet, w, k, near=False)
        if use != "hide":
            _box_front(d, w, k)
        _water(d, w, k, t, use == "drink")
        if use != "drink":
            _water_front(d, w, k)
        eating = pet.act.name in ("go-eat", "eat")
        full = 1.0 if pet.act.name == "go-eat" else max(0.0, 1 - pet.act.age(now) / pet.act.seconds) if eating else 0.0
        nudge = 0.35 * k * max(0.0, math.sin(t * 13)) if at_bowl else 0.0      # it rocks as the dog laps
        _bowl(d, w, k, full, nudge)
        if not at_bowl:
            _bowl_front(d, w, k)

    s = dog_size(pet)
    q = k * s
    how = pet.act.data.get("how")
    if pet.act.name == "trick":
        pose, face = dog.trick_pose(pet.act.data["move"], how, pet.act.age(now), pet.act.seconds, t)
    elif pet.act.name == "do":
        pose, face = dog.learned_pose(pet.act.data["thing"], pet.act.age(now), t)
    else:
        carrying = pet.act.name == "fetch" and pet.act.data.get("stage") == "bring"
        speed = 26 / s if walking else abs(getattr(pet, "v", 0.0)) * (w - 2 * MARGIN * k) / q
        pose, face = dog.pose_for("use-" + use if use else pet.act.name, pet.act.age(now), t, _pace(pet, moving, walking), ball=carrying,
                                  grown=pet.grown(), stride=_stride(pet), going=speed)
    px, _ = where(pet, w, h)
    if at_bowl and pose["aim"] > 0:       # the mouth goes into the bowl, below its rim
        pose = dict(pose, ax=(_x(brain.BOWL_X, w, k) - px) * pet.face / q, ay=-2.2 / s)
    if use in ("squeak", "drink") or pet.act.name == "pick":      # its mouth to the toy, or the water
        thing = step["thing"]
        ahead = (_x(pet.house.x(thing), w, k) - px) * pet.face / q
        up = -2.6 if use == "drink" else 2 - BOX_H if thing in pet.house.boxed else -1.5
        pose = dict(pose, ax=max(12.0, ahead), ay=up / s)         # in a narrow room, what is under it is ahead
    pose = _moved(pet, pose, t, moving, walking, w, k, q)
    layer, (ox, oy) = dog.draw(pose, face, q, pet.grown(), pet.seed % len(dog.COATS))
    step = (dog.LAYER_W / 2 - ox) * q     # how far it has stepped forward to reach something
    if pet.face < 0 and not walking:      # out on a walk it always heads the way the ground goes by
        from PIL import ImageOps
        layer = ImageOps.mirror(layer)
        ox = dog.LAYER_W - ox
        step = -step
    lx, ly = round(px - ox * q), round(GROUND * k - dog.ORIGIN_Y * q)
    shadow_w = 17 * q * (0.7 if pose["roll"] else 1.0)
    lift = max(0.0, pose["lift"]) * q
    sx = px + step
    d.ellipse([sx - shadow_w, GROUND * k - 2 * q + lift * 0.05, sx + shadow_w, GROUND * k + 2 * q],
              fill=(40, 24, 10, max(30, int(70 - lift * 2))))
    if walking:                                       # the lead, up to your hand
        lk = dog.Look(pet.grown())                    # from the collar, up and back to you, with a little slack
        x0, y0 = px + 0.25 * lk.rx * q, GROUND * k - (lk.leg + 2.6 + lk.ry + pose["lift"]) * q
        x1, y1 = x0 - 46 * k, -2 * k
        line = [(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + 9 * k * math.sin(math.pi * u) * (1 - u)) for u in
                (i / 12 for i in range(13))]
        d.line(line, fill=(196, 62, 52, 255), width=max(1, round(0.6 * k)))

    if use == "hide":                     # only what is above the box's rim, or inside it, is seen
        x0, x1 = (round(_x(things.BOX_X, w, k) + side * BOX_HALF * k) for side in (-1, 1))
        rim, floor = round((GROUND - BOX_H) * k), round((GROUND + 3) * k)
        seen = Image.new("L", layer.size, 0)
        sd = ImageDraw.Draw(seen)
        sd.rectangle([0, 0, layer.width, rim - ly], fill=255)
        sd.rectangle([x0 - lx, 0, x1 - lx, floor - ly - 2], fill=255)
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), seen))
    im.paste(layer, (lx, ly), layer)
    if not walking:
        mx, my = dog.mouth_at(pose, pet.grown())
        mouth = (px + pet.face * mx * q, GROUND * k + my * q)
        _in_mouth(d, pet, mouth, k, t)
        if use == "tug":                  # the cord goes to its mouth once it is up there
            _cord(d, w, k, mouth if 0.5 < pet.act.age(now) < 1.9 else None)
        elif use == "hide":
            _box_front(d, w, k)
        elif use == "drink":
            _water_front(d, w, k)
        elif use == "dig":
            _effect(d, "dirt", px, GROUND * k, pet.act.age(now), k * s, t, pet.face)
        elif use == "snuggle":
            _tucked_in(d, px, k, s, pet.face, dog.ease((pet.act.age(now) - 1.8) / 0.8))
        _toys(d, pet, w, k, near=True)
    if at_bowl:                           # the bowl's near side hides the muzzle
        _bowl_front(d, w, k, nudge)
        if pet.act.name == "eat":
            _kibble(d, w, k, t, -pet.face)
    if pet.asleep() and abs(pet.x - brain.BED_X) < 0.03:
        front = bed_front(w, h)
        im.paste(front, (0, 0), front)

    if pet.ball and not walking:
        _ball(d, pet.ball, w, k)

    head_x, head_y = head(pet, w, h)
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

    light = None if walking else _light(w, h, hour, lit)
    if light:
        im = ImageChops.multiply(im, light)
    if hud:
        _hud(ImageDraw.Draw(im, "RGBA"), pet, w, k)
    if bubble:
        _bubble(ImageDraw.Draw(im, "RGBA"), bubble, w, h, k)
    return im


@lru_cache(maxsize=2)
def _light(w, h, hour, lit=True):
    """What the hour's light does to the room, as a picture to multiply it by: nothing by day; at dusk
    and at night the room dims, and the lamp, if it is lit, lights the wall round it and a pool of floor."""
    when = phase(hour)
    if when == "day":
        return None
    k = h / 100
    night = when == "night"
    im = Image.new("RGB", (w, h), (116, 126, 184) if night else (236, 204, 180))
    d = ImageDraw.Draw(im)
    steps = (((150, 152, 192), (194, 180, 188), (240, 222, 198)) if night else
             ((242, 214, 190), (248, 226, 202), (255, 242, 222)))
    lx = LAMP_X * w
    seam = max(2, round(1.5 * k))       # each pool of light steps down to the next through a dither
    wall = Image.new("RGB", (w, h), im.getpixel((0, 0)))
    if not lit:
        steps = ()
    for (rx, ry), c in zip(((34, 27), (24, 19), (14, 11)), steps):           # on the wall
        _dithered_ellipse(wall, [lx - rx * k, (20 - ry) * k, lx + rx * k, (20 + ry) * k], c, seam)
    for (rx, ry), c in zip(((52, 13), (37, 9), (22, 5.5)), steps):           # on the floor
        _dithered_ellipse(im, [lx - rx * k, (72 - ry) * k, lx + rx * k, (72 + ry) * k], c, seam)
    im.paste(wall.crop((0, 0, w, round(FLOOR * k))), (0, 0))
    if lit:
        d.polygon(_lamp_shade(w, k), fill=(255, 255, 255))
    box = _window_box(w, k)
    d.rectangle(box, fill=(232, 236, 255) if night else (255, 246, 240))
    return im


def _hud(d, pet, w, k):
    """How full, how happy and how rested the dog is, stacked in the top corner: a bowl, a ball and a bolt,
    each with five pips."""
    u = max(1, round(k))                       # one unit, in whole pixels, so the icons stay crisp
    pip_w, pip_h, gap, line = 3 * u, 3 * u, u, 7 * u
    x0 = w - 5 * u - (7 * u + 5 * (pip_w + gap))
    y0 = 4 * u
    d.rounded_rectangle([x0 - 3 * u, y0 - 3 * u, w - 3 * u, y0 + 3 * line - 2 * u], radius=3 * u,
                        fill=(60, 44, 32, 84))
    for i, (icon, v) in enumerate((("bowl", 100 - pet.hunger), ("ball", pet.happy), ("bolt", pet.energy))):
        x, cy = x0, y0 + i * line + 2 * u
        if icon == "bowl":
            d.ellipse([x + u, cy - 1.6 * u, x + 4 * u, cy], fill=(176, 110, 60))
            d.chord([x, cy - 2 * u, x + 5 * u, cy + 2.6 * u], 0, 180, fill=(90, 150, 210))
        elif icon == "ball":
            d.ellipse([x, cy - 2.4 * u, x + 4.8 * u, cy + 2.4 * u], fill=dog.BALL)
            d.rectangle([x + 1.2 * u, cy - 1.4 * u, x + 2 * u, cy - 0.6 * u], fill=(255, 220, 200))
        else:
            d.polygon([(x + 3.4 * u, cy - 2.8 * u), (x + 0.6 * u, cy + 0.4 * u), (x + 2.4 * u, cy + 0.4 * u),
                       (x + 1.6 * u, cy + 2.8 * u), (x + 4.6 * u, cy - 0.4 * u), (x + 2.8 * u, cy - 0.4 * u)],
                      fill=(250, 210, 90))
        filled = round(max(0, min(100, v)) / 100 * 5)
        on = (132, 196, 120) if v > 55 else (232, 176, 96) if v > 25 else (226, 120, 96)
        for j in range(5):
            px = x + 7 * u + j * (pip_w + gap)
            d.rectangle([px, cy - pip_h // 2, px + pip_w - 1, cy - pip_h // 2 + pip_h - 1],
                        fill=on if j < filled else (96, 88, 80))


def hud_fits(w, h):
    """Whether the meters fit in the picture's top corner, clear of the window."""
    return w / (h / 100) >= 150


def _bubble(d, b, w, h, k):
    """A speech or thought bubble: a box (fractions of the picture) and the head it comes from. The words
    themselves are written by the terminal, on top, in its own font."""
    x0, y0, x1, y1 = b["box"]
    x0, x1, y0, y1 = x0 * w, x1 * w, y0 * h, y1 * h
    tx, ty = b["to"]
    tx, ty = tx * w, ty * h
    u = max(1, round(k))
    if b["thought"]:
        for i, r in enumerate((2.6, 1.8, 1.1)):
            f = 0.3 + i * 0.28
            cx, cy = x0 + (x1 - x0) * 0.5 + (tx - (x0 + x1) / 2) * f, y1 + (ty - y1) * f
            d.ellipse([cx - r * k, cy - r * k, cx + r * k, cy + r * k], fill=PAPER, outline=PAPER_EDGE, width=u)
    else:
        bx = max(x0 + 4 * k, min(x1 - 4 * k, tx))
        d.polygon([(bx - 2.5 * k, y1 - u), (bx + 2.5 * k, y1 - u), (tx, ty)], fill=PAPER, outline=PAPER_EDGE)
    d.rounded_rectangle([x0, y0, x1, y1], radius=round(3 * k), fill=PAPER, outline=PAPER_EDGE, width=u)
    if not b["thought"]:              # the tail joins the box without a line across it
        bx = max(x0 + 4 * k, min(x1 - 4 * k, tx))
        d.polygon([(bx - 2.5 * k + u, y1 - u), (bx + 2.5 * k - u, y1 - u), (bx, y1 + 1.2 * k)], fill=PAPER)
