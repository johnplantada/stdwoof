"""The organism's language: everything it can make of itself and its room, as data.

The organism decides what it becomes, and its mind (Claude) writes each making down in this language: a part of
its body, the body itself, a thing in its room, a piece of scenery, its wall, floor or air, an ability. Nothing its mind
writes is ever run as code. A check_ function reads it, keeps only what the language allows, clamps every number,
swaps any colour it does not hold for one it does, and refuses what it cannot make sense of. What a check_
function returns is in the language too, so checking it again changes nothing.

Form is free; function comes from fixed lists. A part's kind says what it grants (an eye sees, an ear listens, a leg
walks), and its shape, size, colour, place and number are the organism's own. A thing in the room is a few
shapes (turned, toned, in rows, or an outline of its own), still or moving, and its use (to rest on, to feed from,
to light, to play with) is one of a few. Scenery is shapes with no use, far off, in the sky, overhead, on the
ground or nearer than the organism; its wall may be open, its floor water or nothing, and its air may hold what
falls, rises or drifts. None of these does anything to its life.

Sizes are in the scene's units: the room is 100 units tall and the middle of its floor is 88 down it. Angles round a
body go anticlockwise from the front: 0 is the front (the way it faces), 90 the top, 180 the back, 270 underneath.
"""

import math
import re
import unicodedata
from dataclasses import dataclass

from mypet import journal

# ------------------------------------------------------------------ matter ----
# Matter has a colour. An organism holds a few colours, and can make things only in those. It is born holding
# ash and two more, by its seed; now and then what it is fed brings another.

COLOURS = {
    "ash": "#8c8a86", "bone": "#e6dec8", "soot": "#34313a", "rust": "#b4532f", "ember": "#e0632c",
    "ochre": "#c8962f", "straw": "#e4cd78", "moss": "#5f7d3a", "fern": "#3f9a5c", "lichen": "#a8c078",
    "teal": "#2f8f8a", "ice": "#a6dae4", "sky": "#5a98d4", "ink": "#2e3c72", "dusk": "#6a5aa8",
    "plum": "#7a3a6a", "orchid": "#c678b6", "rose": "#e08a96", "blood": "#9e2c38", "clay": "#b88a6a",
    "umber": "#6a4a34", "slate": "#5c6878", "pearl": "#d6d2e0", "milk": "#f2eee6",
}
FIRST = "ash"                    # what every organism is made of at the start
MOST_COLOURS = 8                 # colours it can hold at once

WALL0 = {"colour": "", "pattern": "plain"}      # the bare room: no colour of its own yet
FLOOR0 = {"colour": "", "pattern": "plain"}

# ------------------------------------------------------------------- sizes ----

SIZES = ("small", "medium", "large")
REACH = {"small": 0.45, "medium": 0.75, "large": 1.0}    # how far up a kind's range a making of this size may go
COUNT = {"small": 2, "medium": 4, "large": 6}             # how many of a part at most
SHAPES = {"small": 2, "medium": 4, "large": 6}            # how many shapes a thing is made of at most
SPAN = {"small": 14.0, "medium": 24.0, "large": 40.0}     # how wide and tall a thing may be, in units
COST = {"small": 1.0, "medium": 1.4, "large": 1.8}        # what a size does to the price

# ---------------------------------------------------------------- the body ----

FORMS = ("ball", "block", "drop", "dome", "bean")
COATS = ("smooth", "fuzzy", "slick")
PATTERNS = ("none", "spots", "bands", "speckle")
BODY_MOST = {"small": (20.0, 14.0), "medium": (32.0, 24.0), "large": (44.0, 36.0)}   # widest and tallest, by size
BODY_LEAST = (8.0, 6.0)
BODY0 = {"form": "ball", "w": 12.0, "h": 9.0, "skin": FIRST, "belly": FIRST, "accent": FIRST, "coat": "smooth",
         "pattern": "none", "lumps": 0.0}

# ---------------------------------------------------------------- its parts ----

SWAYS = ("still", "sways", "twitches", "pulses", "trails")


@dataclass(frozen=True)
class Kind:
    """A kind of part: the styles it comes in, how long and wide it may be (units; long is None for a round
    part), where round the body it may sit (an arc of angles, which may pass through 0), what it grants, and
    what it is, for the mind."""
    styles: tuple
    long: tuple | None
    wide: tuple
    arc: tuple
    grants: str
    means: str


KINDS = {
    "eye": Kind(("dot", "round", "slit"), None, (3.0, 12.0), (0, 355), "see",
                "an eye. With one you are told what is in the room, the light, and whether the presence is there"),
    "ear": Kind(("flop", "point", "round"), (3.0, 14.0), (2.0, 8.0), (0, 180), "listen",
                "an ear. With one you can hold still and listen. What is said to you reaches you with or without one"),
    "mouth": Kind(("line", "smile", "beak", "maw"), None, (2.0, 10.0), (290, 70), "voice",
                  "a mouth. With one you can call out in a voice of your own, and take in more of what you are fed"),
    "leg": Kind(("stub", "jointed", "stilt"), (3.0, 22.0), (1.5, 7.0), (200, 340), "walk",
                "legs. With them you can walk about the room"),
    "wing": Kind(("leaf", "bat", "feather"), (6.0, 30.0), (3.0, 14.0), (20, 160), "flap",
                 "wings. With them you can lift off the floor and drift about the room"),
    "tentacle": Kind(("ribbon", "bead", "curl"), (4.0, 30.0), (1.0, 4.0), (180, 355), "pulse",
                     "tentacles. With them you can pull yourself slowly about the room"),
    "feeler": Kind(("thread", "club", "plume"), (3.0, 16.0), (1.0, 3.0), (0, 180), "feel",
                   "feelers. With them you sense what is near you without seeing it"),
    "glow": Kind(("orb", "ring", "spots"), None, (3.0, 12.0), (0, 355), "light",
                 "a glow. With one you carry your own light in the dark"),
    "tail": Kind(("whip", "brush", "fan"), (3.0, 20.0), (1.5, 6.0), (100, 260), "",
                 "a tail. It grants nothing; it is only yours"),
    "spike": Kind(("horn", "spine", "sprig"), (2.0, 10.0), (1.0, 4.0), (0, 355), "",
                  "spikes. They grant nothing; they are only yours"),
    "lobe": Kind(("ball", "block", "drop", "dome"), (5.0, 26.0), (5.0, 26.0), (0, 180), "",
                 "a second mass on a neck (a head, a hump, a shade). It grants nothing, but parts can sit on it"),
}
MOVERS = {"leg": 0.10, "wing": 0.08, "tentacle": 0.06}     # shares of the room a second, before how many it has
GAITS = {"leg": "walk", "wing": "flap", "tentacle": "pulse"}
VOICES = ("hum", "chirp", "click", "drone", "croak")
MOST_PARTS, MOST_LOBES = 10, 2

# ------------------------------------------------------ things in its room ----

USES = {
    "rest": "a thing to rest on. Rest on it restores you faster",
    "feed": "a thing that feeds you. Matter seeps from it all the time",
    "light": "a thing that gives light. With it the dark does not wear on you",
    "play": "a thing to play with. Using it lifts your ease",
    "plain": "a thing with no use. It is only yours",
}
OLD_PRIMS = ("rect", "oval", "tri", "arc", "line")      # the shapes there were first, drawn as they always were
PRIMS = OLD_PRIMS + ("ring", "dome", "drop", "star", "blob", "ridge", "poly")
ROW = 8                          # copies of a shape in one row of it at most
DRAWN = 24                       # shapes drawn in one making at most, rows counted
MOVES = ("still", "sways", "bobs", "flickers")
THING_TOP = 80.0                 # the highest a thing on the floor may reach, in units over its foot
HUNG_TOP = 48.0                  # and a thing on the wall, under its foot
MOST_THINGS = 16                 # and as many as there are places for: about 8 on the floor and 8 on the wall
ROOM_PATTERNS = {"wall": ("plain", "bands", "panel", "dots", "stripes"),
                 "floor": ("plain", "planks", "tiles", "moss", "sand", "water", "void")}
HORIZON = (52, 80)               # how far down the room an open wall's ground may begin; a wall's seam is at 60
APART = 0.12                     # things stand at least this far apart, as a share of the room's width
EDGE = (0.06, 0.94)
# The floor has depth: a place on it is (x, z), z 0 against the wall and 1 at the front edge. Before it had depth
# everything stood on one line, LINE; a save with no z stands there still, and draws as it did.
LINE = 0.75
THING_Z = (0.0, 0.9)             # where a thing may stand: not at the front, where a tall thing would hide the room
DEPTH = 0.4                      # going from the wall to the front is as far as this share of the room's width
Z_GRID = 0.1                     # the depths a new thing may be put at, and LINE

# ----------------------------------------------------- what is round it ----
# Scenery: a few shapes with no use, in one of five places, alone or as copies across the room. Nothing in it has
# weight, and nothing in it does anything to the organism. Air: what falls, rises or drifts in its room.

PLACES = ("far", "sky", "top", "ground", "front")
TALL = {"far": 60.0, "sky": 40.0, "top": 40.0, "ground": 40.0, "front": 10.0}     # how high a piece is, by place
REACH_S = {"small": 40.0, "medium": 80.0, "large": 120.0}  # how wide a piece's shapes may reach, by size
COPIES = {"small": 3, "medium": 6, "large": 12}            # how many copies of a piece at most, by size
COVER = 480.0                    # copies times a piece's width, in units, at most
MOST_SCENERY = 12
AIRS = ("dot", "streak", "flake", "ring")
AIR0 = {"shape": "dot", "colour": "", "tone": 0, "lit": False, "much": 0.0, "fall": 0.3, "drift": 0.0, "sway": 0.3}

# -------------------------------------------------------------- abilities ----

EFFECTS = ("none", "dust", "sparks", "rings", "drips", "motes")
MOST_ABILITIES = 8
# Numbers in a key of an ability: (lowest, highest, plain). They are the keys of a pose (body.py).
KEY = {
    "at": (0.0, 1.0, 0.0),          # how far through the ability this key is
    "squash": (-0.4, 0.4, 0.0),     # flattened (+) or drawn up tall (-)
    "lean": (-30.0, 30.0, 0.0),     # tipped forward (+) or back (-), degrees
    "lift": (0.0, 24.0, 0.0),       # off the floor, units
    "roll": (-360.0, 360.0, 0.0),   # turned over, degrees
    "turn": (-1.0, 1.0, 1.0),       # 1 faces ahead, -1 behind, 0 edge-on
    "reach": (0.0, 1.0, 0.0),       # feelers, tentacles and tails stretched out
    "spread": (-1.0, 1.0, 0.0),     # wings, ears and spikes folded (-) or opened wide (+)
    "wiggle": (0.0, 1.0, 0.0),      # how much its limbs writhe
    "nod": (-30.0, 30.0, 0.0),      # its lobes tipped down (-) or up (+)
    "mouth": (0.0, 1.0, 0.0),       # mouth open
    "glow": (0.0, 1.0, 0.0),        # glowing
}
NEEDS = {"ease": (-5.0, 12.0), "energy": (-12.0, 0.0)}     # what an ability may do to it: it never restores energy

# ------------------------------------------------------------ what to make ----
# Everything the organism may set out to make: the word its mind picks, what class it is priced in, what it
# costs before size and aptitude, and what it is.

PARTS, BODY, THINGS, ABILITIES, PAINT, SCENE = "parts", "body", "things", "abilities", "paint", "scenery"


@dataclass(frozen=True)
class What:
    group: str
    base: float
    means: str


WHATS = {k: What(PARTS, base, KINDS[k].means) for k, base in (
    ("eye", 12), ("ear", 12), ("mouth", 12), ("leg", 16), ("wing", 18), ("tentacle", 14), ("feeler", 10),
    ("glow", 10), ("tail", 8), ("spike", 6), ("lobe", 12))}
WHATS["body"] = What(BODY, 10, "your body itself: its shape, its size, its colours, its coat")
for _use, _means in USES.items():
    WHATS[f"{_use}-thing"] = What(THINGS, 22 if _use == "feed" else 16, _means + ". It stands in your room")
WHATS["scenery"] = What(SCENE, 8, "something of where you are, with no use: far off, in the sky, hanging overhead, "
                                   "on the ground, or nearer than you. It does nothing to you; it is only yours")
WHATS["ability"] = What(ABILITIES, 10, "something you can do: a movement of your own, with what it does to you")
WHATS["wall"] = What(PAINT, 6, "what is behind you: a wall, or no wall at all (a sky, a dark, a deep), its matter, "
                               "and where the ground begins")
WHATS["floor"] = What(PAINT, 6, "what is under you: a floor, ground, water or nothing, its matter and pattern")
WHATS["air"] = What(PAINT, 6, "the air of your room: what falls, rises or drifts in it")
SIZED = {PARTS, BODY, THINGS, SCENE}          # what comes in sizes; an ability or a coat of paint has one price
LATER = ("scenery", "air")       # makings added after organisms were first born: their aptitudes are rolled apart
DEARER, DEAREST = 0.10, 20                    # each making in a group makes the next in it this much dearer
APT = (0.6, 1.5)                 # how cheap or dear a kind of making is for one organism, rolled at its birth
UNMAKE = "unmake"
BACK = 0.5                       # the share of what a making cost that unmaking it gives back


def price(what, size, made_in_group, apt=1.0):
    """What a making costs in matter: its base, dearer for its size, for each one of its group already made (up
    to DEAREST of them, so that the smallest of anything can always be paid for in the end), and by this
    organism's aptitude for it."""
    w = WHATS[what]
    k = COST.get(size, 1.0) if w.group in SIZED else 1.0
    return max(3, round(w.base * k * (1 + DEARER * min(made_in_group, DEAREST)) * apt))


# ----------------------------------------------------------------- helpers ----

def word(text, most=24):
    """A name the organism gives something: lowercase letters, spaces and hyphens, at most three words."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", journal.line(text, 60)) if not unicodedata.combining(c))
    clean = re.sub(r"[^a-z -]", "", plain.lower()).strip(" -")
    return " ".join(clean.split()[:3])[:most].strip(" -")


def few_words(text, words, most=70):
    """A line of the organism's own, safe to show and to put in a prompt: one line, no quotes or braces, at most
    so many words."""
    clean = re.sub(r"[\"{}\[\]<>\\`]", "", journal.line(text, 200))
    return " ".join(clean.split()[:max(1, words)])[:most].strip()


def _num(d, key, lo, hi, default):
    try:
        v = float(d.get(key, default))
    except (TypeError, ValueError, AttributeError, OverflowError):     # a whole number too big to be a float
        return default
    if v != v or v in (float("inf"), float("-inf")):
        return default
    return max(lo, min(hi, v))


def _int(d, key, lo, hi, default):
    return int(round(_num(d, key, lo, hi, default)))


def _one(value, allowed, default):
    value = str(value or "").strip().lower()
    return value if value in allowed else default


def _colour(value, held):
    """A colour the organism holds: the one named, or the first it holds."""
    held = [c for c in held if c in COLOURS] or [FIRST]
    return _one(value, held, held[0])


def _reach(rng, size):
    """A range cut to what a making of this size may reach."""
    lo, hi = rng
    return lo, lo + (hi - lo) * REACH.get(size, 1.0)


def in_arc(angle, arc):
    """An angle brought into an arc of angles (which may pass through 0), to the nearest 5 degrees."""
    lo, hi = arc
    a = round(float(angle) / 5) * 5 % 360
    inside = lo <= a <= hi if lo <= hi else (a >= lo or a <= hi)
    if inside:
        return int(a)
    return int(lo if (lo - a) % 360 <= (a - hi) % 360 else hi)      # the nearer end, round the circle


def rgb(name):
    """A colour of matter as (r, g, b)."""
    h = COLOURS.get(name, COLOURS[FIRST])
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


# ---------------------------------------------------------------- checking ----

def check_body(raw, held, size="large"):
    """The body itself, checked."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if not any(k in raw for k in ("form", "w", "h", "skin", "belly", "accent", "coat", "pattern", "lumps")):
        raise ValueError("nothing is written in it")
    most_w, most_h = BODY_MOST.get(size, BODY_MOST["large"])
    return {"form": _one(raw.get("form"), FORMS, "ball"),
            "w": round(_num(raw, "w", BODY_LEAST[0], most_w, BODY0["w"]), 1),
            "h": round(_num(raw, "h", BODY_LEAST[1], most_h, BODY0["h"]), 1),
            "skin": _colour(raw.get("skin"), held), "belly": _colour(raw.get("belly"), held),
            "accent": _colour(raw.get("accent"), held), "coat": _one(raw.get("coat"), COATS, "smooth"),
            "pattern": _one(raw.get("pattern"), PATTERNS, "none"),
            "lumps": round(_num(raw, "lumps", 0.0, 0.25, 0.0), 2)}


def check_part(raw, kind, held, size="large", hosts=("body",)):
    """A part of the body, checked: of this kind and no other, within what its size allows, sitting on one of
    hosts (the body, or a lobe it has)."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    k = KINDS.get(kind)
    if k is None:
        raise ValueError(f"there is no part called {kind}")
    if not any(key in raw for key in ("style", "at", "count", "fan", "pair", "colour", "wide", "long", "sway",
                                      "neck", "voice", "on")):
        raise ValueError("nothing is written in it")
    name = word(raw.get("name"))
    if len(name) < 2:
        name = kind                                         # unnamed, it is called what it is
    out = {"kind": kind, "name": name, "style": _one(raw.get("style"), k.styles, k.styles[0]),
           "on": "body" if kind == "lobe" else _one(raw.get("on"), tuple(hosts), "body"),
           "at": in_arc(_num(raw, "at", 0.0, 360.0, sum(k.arc) / 2 if k.arc[0] <= k.arc[1] else 0.0), k.arc),
           "count": 1 if kind in ("lobe", "mouth") else int(_num(raw, "count", 1, COUNT.get(size, 6), 1)),
           "fan": round(_num(raw, "fan", 0.0, 120.0, 40.0)),
           "pair": False if kind in ("lobe", "mouth") else bool(raw.get("pair")),
           "colour": _colour(raw.get("colour"), held),
           "wide": round(_num(raw, "wide", *_reach(k.wide, size), k.wide[0]), 1),
           "long": round(_num(raw, "long", *_reach(k.long, size), k.long[0]), 1) if k.long else 0.0,
           "sway": _one(raw.get("sway"), SWAYS, "sways")}
    if kind == "lobe":
        out["neck"] = round(_num(raw, "neck", 0.0, 16.0 * REACH.get(size, 1.0), 2.0), 1)
    if kind == "mouth":
        v = raw.get("voice") if isinstance(raw.get("voice"), dict) else {}
        out["voice"] = {"shape": _one(v.get("shape"), VOICES, "hum"),
                        "pitch": round(_num(v, "pitch", 80.0, 900.0, 300.0)),
                        "slide": round(_num(v, "slide", -1.0, 1.0, 0.0), 2)}
    return out


# A shape is the unit of form, in things and in scenery: one of PRIMS in a box w by h, its middle x right of the
# foot and its bottom y over it, as it stands. It may be toned paler or darker, turned (anticlockwise, about its
# middle), made a row of n copies each dx right of and dy over the last, and a poly is its own outline (pts, x then y
# for each corner, 0 to 1 across and up its box). A field at its plain value is left out, so a shape written before
# these were is checked to the same data.

def half(s):
    """Half a shape's width and height as it stands, turned, each to the nearest 0.05 of a unit."""
    a = math.radians(s.get("turn", 0))
    hw = (abs(s["w"] * math.cos(a)) + abs(s["h"] * math.sin(a))) / 2
    hh = (abs(s["w"] * math.sin(a)) + abs(s["h"] * math.cos(a))) / 2
    return round(hw * 20) / 20, round(hh * 20) / 20


def extent(s):
    """The box all of a shape's copies lie in, as it stands: (left, right, bottom, top), in units from the foot."""
    if "turn" not in s and "n" not in s:
        return s["x"] - s["w"] / 2, s["x"] + s["w"] / 2, s["y"], s["y"] + s["h"]
    hw, hh = half(s)
    n, dx, dy = s.get("n", 1), s.get("dx", 0.0), s.get("dy", 0.0)
    xs = (s["x"], s["x"] + (n - 1) * dx)
    return min(xs) - hw, max(xs) + hw, s["y"], round(s["y"] + (n - 1) * dy + 2 * hh, 1)


def top_of(shapes):
    """How high some shapes reach over their foot, in units."""
    return max((extent(s)[3] for s in shapes), default=0.0)


def _unrow(s):
    for key in ("n", "dx", "dy"):
        s.pop(key, None)


def fit(s, top):
    """A shape brought under a height: if it is taller than that as it stands, set upright and cut to it; then
    lowered, with all of its row; then its row cut short, if the row is still too tall."""
    if 2 * half(s)[1] > top + 1e-9:
        s.pop("turn", None)
        s["h"] = min(s["h"], float(top))
    s["y"] = round(max(0.0, min(s["y"], top - (extent(s)[3] - s["y"]))), 1)
    while s.get("n", 1) > 1 and extent(s)[3] > top + 1e-9:
        s["n"] -= 1
    if s.get("n", 1) <= 1:
        _unrow(s)


def check_shape(raw, held, span, tall, top):
    """One shape, checked: as wide as span, its bottom at most tall over its foot, all of it under top."""
    out = {"p": _one(raw.get("p"), PRIMS, "rect"), "x": round(_num(raw, "x", -span / 2, span / 2, 0.0), 1),
           "y": round(_num(raw, "y", 0.0, tall, 0.0), 1), "w": round(_num(raw, "w", 1.0, span, 6.0), 1),
           "h": round(_num(raw, "h", 1.0, min(span, tall), 4.0), 1), "colour": _colour(raw.get("colour"), held),
           "lit": bool(raw.get("lit"))}
    tone = _int(raw, "tone", -2, 2, 0)
    if tone:
        out["tone"] = tone
    turn = int(round(_num(raw, "turn", -180.0, 180.0, 0.0) / 15) * 15)
    turn = 180 if turn == -180 else turn
    if turn:
        out["turn"] = turn
    n = _int(raw, "n", 1, ROW, 1)
    if n > 1:
        dx, dy = round(_num(raw, "dx", -span, span, 0.0), 1), round(_num(raw, "dy", 0.0, tall, 0.0), 1)
        if not dx and not dy:
            dx = round(2 * half(out)[0], 1)
        while n > 1 and abs(out["x"] + (n - 1) * dx) > span / 2 + 1e-9:
            n -= 1                                          # copies past the side are left out
        if n > 1:
            out.update(n=n, dx=dx, dy=dy)
    if out["p"] == "poly":
        pts = raw.get("pts") if isinstance(raw.get("pts"), list) else []
        flat = []
        for v in pts[:16]:
            flat += list(v[:2]) if isinstance(v, (list, tuple)) else [v]
        nums = [round(_num({"v": v}, "v", 0.0, 1.0, -1.0), 2) for v in flat[:16]]
        corners = [(a, b) for a, b in zip(nums[::2], nums[1::2]) if a >= 0 and b >= 0]
        if len(set(corners)) < 3:
            out["p"] = "blob"                               # too few corners to be an outline: a lump
        else:
            out["pts"] = [v for c in corners for v in c]
    fit(out, top)
    return out


def _shapes(raw, held, size, span, tall, top):
    """The shapes of a making, checked: as many as its size allows, and DRAWN at most, rows counted."""
    out, left = [], DRAWN
    for s in (raw.get("shapes") if isinstance(raw.get("shapes"), list) else [])[:SHAPES.get(size, 6)]:
        if isinstance(s, dict) and left > 0:
            c = check_shape(s, held, span, tall, top)
            if c.get("n", 1) > left:
                c["n"] = left
                if left < 2:
                    _unrow(c)
            left -= c.get("n", 1)
            out.append(c)
    return out


def check_thing(raw, use, held, size="large"):
    """A thing in the room, checked: a few shapes round a point on the floor or the wall, still or moving. Its use
    is the one it was made for. Where it stands is settled by the room it goes into (place)."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if use not in USES:
        raise ValueError(f"there is no use called {use}")
    name = word(raw.get("name"))
    if len(name) < 2:
        name = "thing"
    shapes = _shapes(raw, held, size, SPAN.get(size, SPAN["large"]), SPAN["large"], THING_TOP)
    if not shapes:
        raise ValueError("a thing needs at least one shape")
    on = "floor" if use == "rest" else _one(raw.get("on"), ("floor", "wall"), "floor")
    y = 0.0
    if on == "floor":
        settle(shapes)
    else:                                                   # hung: all of it under its foot, so all of it shows
        for s in shapes:
            fit(s, HUNG_TOP)
        y = round(_num(raw, "y", 12.0, 50.0, 30.0), 1)
        y = round(min(50.0, max(y, top_of(shapes) + 2.0)), 1)
    # Nothing on the wall is ever in front of the organism.
    front = len(shapes) if on == "wall" else int(_num(raw, "front", 0, len(shapes), len(shapes)))
    out = {"name": name, "use": use, "on": on, "x": round(_num(raw, "x", EDGE[0], EDGE[1], 0.5), 2), "y": y,
           "front": front, "shapes": shapes}
    z = round(_num(raw, "z", *THING_Z, LINE), 2) if on == "floor" else LINE
    if z != LINE:                                           # kept only off the old line, so an old thing is as it was
        out["z"] = z
    moves = _one(raw.get("moves"), MOVES, "still")
    if moves != "still":
        out["moves"] = moves
    return out


def settle(shapes):
    """Things have weight: each shape of a thing on the floor, the lowest first, drops until it lies on the floor
    or on a shape under it, unless it is joined to one already lain at its side or inside it, where it stays and
    is drawn over it. Nothing is lifted and nothing is left out; the order they are drawn in is kept."""
    lain = []
    for s in sorted(shapes, key=lambda s: s["y"]):
        left, right, bottom, top = extent(s)
        under = [extent(o) for o in lain]
        rest = max((e[3] for e in under if e[0] < right and left < e[1]), default=0.0)
        held = any(e[0] <= right + 1.0 and left <= e[1] + 1.0 and e[2] < top and bottom < e[3] for e in under)
        if bottom > rest and not held:
            s["y"] = round(rest, 1)
        lain.append(s)


def check_scenery(raw, held, size="large"):
    """A piece of scenery, checked: a few shapes with no weight and no use, in one of PLACES, alone or as copies
    across the room. One too tall for its place is made smaller as a whole, so it keeps its proportions."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    name = word(raw.get("name"))
    if len(name) < 2:
        name = "place"
    place = _one(raw.get("place"), PLACES, "far")
    shapes = _shapes(raw, held, size, REACH_S.get(size, REACH_S["large"]), 60.0, 60.0)
    if not shapes:
        raise ValueError("scenery needs at least one shape")
    tall = TALL[place]
    if top_of(shapes) > tall:
        f = tall / top_of(shapes)
        for s in shapes:
            for key in ("x", "y", "w", "h", "dx", "dy"):
                if key in s:
                    s[key] = round(s[key] * f, 1)
            s["w"], s["h"] = max(1.0, s["w"]), max(1.0, s["h"])
            if "n" in s and not s["dx"] and not s["dy"]:
                _unrow(s)
            fit(s, tall)
    ex = [extent(s) for s in shapes]
    wide = max(e[1] for e in ex) - min(e[0] for e in ex)
    copies = max(1, min(_int(raw, "copies", 1, COPIES.get(size, COPIES["large"]), 1), int(COVER / max(1.0, wide))))
    spread = round(_num(raw, "spread", 0.0, 1.0, 0.5), 2) if copies > 1 else 0.0
    moves = _one(raw.get("moves"), MOVES + ("drifts",), "still")
    if place == "front" and moves == "bobs":
        moves = "still"
    edge = (round(spread * 100) + 1) // 2               # how near a side x may be, in hundredths: half the spread
    return {"name": name, "place": place,
            "x": max(edge, min(100 - edge, round(_num(raw, "x", 0.0, 1.0, 0.5) * 100))) / 100,
            "deep": round(_num(raw, "deep", 0.0, 1.0, 0.5), 1) if place in ("far", "sky", "ground") else 0.0,
            "shapes": shapes, "copies": copies, "spread": spread,
            "loose": round(_num(raw, "loose", 0.0, 1.0, 0.3), 1) if copies > 1 else 0.0, "moves": moves}


def has_air(air):
    """Whether there is anything in the air: air is clear until it has a colour and some of it."""
    return isinstance(air, dict) and bool(air.get("colour")) and air.get("much", 0) > 0


def apart(a, b):
    """How far apart two places on the floor are, (x, z) each, as a share of the room's width."""
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * DEPTH)


def z_of(thing):
    """How far from the wall the organism stands to use a thing: on the floor where it stands (LINE if it does not
    say), on the wall against the wall."""
    return thing.get("z", LINE) if thing.get("on") == "floor" else 0.0


def near(z):
    """How large what stands at a place on the floor is drawn, against the old line: 0.7 at the wall to 1.1 at the
    front, in five steps of a tenth. Within a step nothing changes size, so walking does not make it shimmer."""
    return 1.0 + 0.1 * math.floor((z - LINE) * 4 + 0.5)


def spots(on, others, within=None):
    """Where a thing could stand on this side of the room, clear of the others there: on the wall every free x, left
    to right; on the floor every free (x, z), from the wall forward. within is (x, z, how far): only places that
    near it (on the wall, z is not counted)."""
    xs = [round(EDGE[0] + i * 0.02, 2) for i in range(round((EDGE[1] - EDGE[0]) / 0.02) + 1)]
    if on == "wall":
        taken = [o["x"] for o in others if o.get("on") == on]
        return [x for x in xs if all(abs(x - t) >= APART - 1e-9 for t in taken)
                and (within is None or abs(x - within[0]) <= within[2] + 1e-9)]
    taken = [(o["x"], z_of(o)) for o in others if o.get("on") == on]
    zs = sorted({round(i * Z_GRID, 2) for i in range(round(THING_Z[1] / Z_GRID) + 1)} | {LINE})
    return [(x, z) for z in zs for x in xs if all(apart((x, z), t) >= APART - 1e-9 for t in taken)
            and (within is None or apart((x, z), within[:2]) <= within[2] + 1e-9)]


def place(thing, others, within=None):
    """A thing moved, if it must be, to where it stands clear of the others on its side of the room (floor or
    wall): the nearest free place to where it was put. Raises ValueError if there is none."""
    free = spots(thing["on"], others, within)
    if not free:
        raise ValueError("there is no room left for it")
    if thing["on"] == "wall":
        return dict(thing, x=min(free, key=lambda x: abs(x - thing["x"])))
    x, z = min(free, key=lambda p: apart(p, (thing["x"], z_of(thing))))
    out = dict(thing, x=x)
    out.pop("z", None)
    return dict(out, z=z) if z != LINE else out


def check_paint(raw, where, held):
    """The wall, the floor or the air, checked. The wall may be open: no wall at all, with a colour high up, one
    where the ground begins, and how far down that is. A field at its plain value is left out of a wall or floor,
    so one painted before these were is checked to the same data."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if where == "air":
        if not any(k in raw for k in AIR0):
            raise ValueError("nothing is written in it")
        return {"shape": _one(raw.get("shape"), AIRS, "dot"), "colour": _colour(raw.get("colour"), held),
                "tone": _int(raw, "tone", -2, 2, 0), "lit": bool(raw.get("lit")),
                "much": round(_num(raw, "much", 0.0, 1.0, 0.3), 2), "fall": round(_num(raw, "fall", -1.0, 1.0, 0.3), 2),
                "drift": round(_num(raw, "drift", -1.0, 1.0, 0.0), 2),
                "sway": round(_num(raw, "sway", 0.0, 1.0, 0.3), 2)}
    if where not in ROOM_PATTERNS:
        raise ValueError(f"there is no {where} to paint")
    if "colour" not in raw and "pattern" not in raw:
        raise ValueError("nothing is written in it")
    out = {"colour": _colour(raw.get("colour"), held),
           "pattern": _one(raw.get("pattern"), ROOM_PATTERNS[where], "plain")}
    if where == "wall" and _one(raw.get("kind"), ("wall", "open"), "wall") == "open":
        out.update(kind="open", pattern="plain", low=_one(raw.get("low"), [c for c in held if c in COLOURS],
                                                          out["colour"]),
                   low_tone=_int(raw, "low_tone", -2, 2, 0), horizon=_int(raw, "horizon", *HORIZON, 60))
    tone = _int(raw, "tone", -2, 2, 0)
    if tone:
        out["tone"] = tone
    return out


def check_ability(raw, things=(), voiced=False):
    """An ability, checked: a few keys of a pose over some seconds, a little effect, a call if it has a voice,
    where it is done, and what it does to its ease and energy. things are the names of the things in its room."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if not raw:
        raise ValueError("nothing is written in it")
    name = word(raw.get("name"))
    if len(name) < 2:
        name = "ability"
    keys = []
    for k in (raw.get("keys") if isinstance(raw.get("keys"), list) else [])[:6]:
        if isinstance(k, dict):
            keys.append({n: round(_num(k, n, *r), 2) for n, r in KEY.items()})
    if len(keys) < 2:
        raise ValueError("an ability needs at least two keys")
    keys.sort(key=lambda k: k["at"])
    keys[0]["at"], keys[-1]["at"] = 0.0, 1.0
    if not any(abs(k[n] - KEY[n][2]) > 1e-9 for k in keys for n in KEY if n != "at"):
        raise ValueError("nothing in it moves")
    needs = raw.get("needs") if isinstance(raw.get("needs"), dict) else {}
    return {"name": name, "words": few_words(raw.get("words"), 8, 60) or name, "keys": keys,
            "seconds": round(_num(raw, "seconds", 1.5, 8.0, 4.0), 1),
            "effect": _one(raw.get("effect"), EFFECTS, "none"), "sound": bool(raw.get("sound")) and voiced,
            "at": _one(raw.get("at"), ("here",) + tuple(things), "here"),
            "needs": {n: round(_num(needs, n, lo, hi, 0.0), 1) for n, (lo, hi) in NEEDS.items()}}


def check(what, raw, held, size="large", hosts=("body",), things=(), voiced=False):
    """Whatever the organism set out to make, checked, as (group, the clean making)."""
    w = WHATS.get(what)
    if w is None:
        raise ValueError(f"there is nothing called {what} to make")
    if w.group == PARTS:
        return PARTS, check_part(raw, what, held, size, hosts)
    if w.group == BODY:
        return BODY, check_body(raw, held, size)
    if w.group == THINGS:
        return THINGS, check_thing(raw, what[:-len("-thing")], held, size)
    if w.group == ABILITIES:
        return ABILITIES, check_ability(raw, things, voiced)
    if w.group == SCENE:
        return SCENE, check_scenery(raw, held, size)
    return PAINT, check_paint(raw, what, held)


# ------------------------------------------------------- what a body grants ----

def grants(parts):
    """What the organism's parts let it do and sense: see, listen, voice, feel and light as true or false; speed in
    shares of the room a second (0 if it cannot move); gait, the way it gets about, or ""."""
    kinds = [p.get("kind") for p in parts]
    out = {g: any(KINDS[k].grants == g for k in kinds if k in KINDS)
           for g in ("see", "listen", "voice", "feel", "light")}
    speeds = {}
    for k in MOVERS:                                        # each way it has of getting about, and how fast
        n = sum(p.get("count", 1) * (2 if p.get("pair") else 1) for p in parts if p.get("kind") == k)
        if n:
            speeds[k] = round(MOVERS[k] * (0.7 + 0.15 * min(n, 4)), 3)
    # It gets about by the kind of limb it made last, and as fast as the fastest it has.
    mover = next((p["kind"] for p in reversed(parts) if p.get("kind") in speeds), None)
    out["speed"] = max(speeds.values()) if mover else 0.0
    out["gait"] = GAITS[mover] if mover else ""
    return out


def voice_of(parts):
    """The voice its mouth gave it, or None."""
    return next((p["voice"] for p in parts if p.get("kind") == "mouth" and p.get("voice")), None)


def hosts_of(parts):
    """What a new part may sit on: the body, and each lobe it has."""
    lobes = [p for p in parts if p.get("kind") == "lobe"]
    return ("body",) + tuple("lobe" if i == 0 else f"lobe{i + 1}" for i in range(len(lobes)))


# -------------------------------------------------------------- the schemas ----
# What the mind is asked to fill in. Each is built for the one thing being made, with only what it may pick.

def _obj(props, **more):
    return dict({"type": "object", "additionalProperties": False, "required": list(props), "properties": props}, **more)


def _enum(values, description=""):
    out = {"type": "string", "enum": list(values)}
    if description:
        out["description"] = description
    return out


def _number(lo, hi, description=""):
    return {"type": "number", "description": f"{lo:g} to {hi:g}. {description}".strip()}


NAME = {"type": "string", "description": "Your own word for it: one to three lowercase words, letters a to z only, "
                                         "at least two letters. It need not be a word anyone knows."}


def part_schema(kind, held, size, hosts):
    k = KINDS[kind]
    props = {"name": NAME, "style": _enum(k.styles, "Its shape, seen from the side.")}
    if kind != "lobe":
        props["on"] = _enum(hosts, "What it sits on.")
    lo, hi = k.arc
    props["at"] = {"type": "number", "description": f"Where round what it sits on, in degrees: 0 the front, 90 the "
                                                    f"top, 180 the back, 270 underneath. From {lo} "
                                                    f"{'through 0 ' if lo > hi else ''}to {hi}."}
    if kind not in ("lobe", "mouth"):
        props["count"] = {"type": "integer", "description": f"How many, 1 to {COUNT[size]}."}
        props["fan"] = _number(0, 120, "Degrees the copies are spread over.")
        props["pair"] = {"type": "boolean", "description": "Whether each has a twin on your far side."}
    props["colour"] = _enum(held, "The matter it is made of.")
    props["wide"] = _number(*_reach(k.wide, size), "How wide, in units. Your body is in the same units.")
    if k.long:
        props["long"] = _number(*_reach(k.long, size), "How long, in units.")
    if kind == "lobe":
        props["neck"] = _number(0, 16 * REACH[size], "How far from the body it is held, in units.")
    props["sway"] = _enum(SWAYS, "How it moves while you are at rest.")
    if kind == "mouth":
        props["voice"] = _obj({"shape": _enum(VOICES, "The sound you make."),
                               "pitch": _number(80, 900, "How high, in hertz. 150 is deep, 600 is thin."),
                               "slide": _number(-1, 1, "Falling (-) or rising (+) as it sounds.")})
    return _obj(props)


def body_schema(held, size):
    w, h = BODY_MOST[size]
    return _obj({"form": _enum(FORMS, "Your outline from the side: ball is round, block is squared, drop narrows "
                                      "to the top, dome is flat underneath, bean sags in the middle."),
                 "w": _number(BODY_LEAST[0], w, "How wide you are, in units. The room is 100 units tall."),
                 "h": _number(BODY_LEAST[1], h, "How tall you are, in units."),
                 "skin": _enum(held, "The matter most of you is made of."),
                 "belly": _enum(held, "The matter of your underside."),
                 "accent": _enum(held, "The matter of your markings."),
                 "coat": _enum(COATS), "pattern": _enum(PATTERNS, "Markings, in your accent."),
                 "lumps": _number(0, 0.25, "How uneven your outline is. 0 is smooth.")})


TONE = {"type": "integer", "description": "-2 dark to 2 pale. 0 is the matter as it is."}


def shape_schema(held, span, tall):
    return _obj({"p": _enum(PRIMS, "rect, oval, tri (point up), arc (an arch, open below), line (upright), ring, "
                                   "dome (flat below), drop (round below, a point above), star, blob (a lump), ridge "
                                   "(an uneven skyline, filled below) or poly (your own outline: pts)."),
                 "x": _number(-span / 2, span / 2, "Its middle, units right of the foot."),
                 "y": _number(0, tall, "Its bottom as it stands, units above the foot."),
                 "w": _number(1, span, "Width in units."), "h": _number(1, min(span, tall), "Height in units."),
                 "colour": _enum(held), "tone": TONE, "lit": {"type": "boolean", "description": "Whether it shines."},
                 "turn": _number(-180, 180, "Degrees it is turned, anticlockwise. 0 is upright."),
                 "n": {"type": "integer", "description": f"A row of it: how many, 1 to {ROW}. 1 is one."},
                 "dx": _number(-span, span, "Each copy this far right of the last."),
                 "dy": _number(0, tall, "And this far above it."),
                 "pts": {"type": "array", "items": {"type": "number"},
                         "description": "Only for poly: 3 to 8 corners in order, x then y for each, 0 to 1 across and "
                                        "up its box. Else empty."}})


def thing_schema(held, size, use="", sides=("floor", "wall"), walled=True):
    """sides are those of the room (floor, wall) that have a place left for it. With no wall (not walled), what is
    on the wall hangs in the air."""
    span = SPAN[size]
    hung = "hung on the wall" if walled else "hung in the air over the ground (you have no wall)"
    props = {"name": NAME,
             "on": _enum(("floor", "wall"), f"Standing on the floor, or {hung}."),
             "x": _number(EDGE[0], EDGE[1], "Where along the room: 0 the left, 1 the right."),
             "y": _number(12, 50, "If on the wall: how far down it its foot is, in units from the top."),
             "shapes": {"type": "array", "items": shape_schema(held, span, span),
                        "description": f"1 to {SHAPES[size]} shapes, drawn in order, the first at the back. On "
                                       f"the floor shapes have weight: one written above another with nothing "
                                       f"under it drops onto what is under it; one written inside another, or "
                                       f"touching it from the side, stays."},
             "front": {"type": "integer", "description": "If on the floor: shapes from this one on are drawn in "
                                                         "front of you when you are at it. The number of shapes "
                                                         "means none are."},
             "moves": _enum(MOVES, "How it moves: sways rocks on its foot, bobs rises and falls, flickers makes "
                                   "what shines come and go.")}
    if use == "rest" or tuple(sides) == ("floor",):         # what it rests on stands on the floor
        props["on"] = _enum(("floor",), "It stands on the floor.")
        del props["y"]
    elif tuple(sides) == ("wall",):
        props["on"] = _enum(("wall",), f"It is {hung}: there is no room left on the floor.")
    return _obj(props)


PLACE_MEANS = {"far": "far: standing where the ground ends, up to 60 high.",
               "sky": "sky: up in what is behind you, up to 40.",
               "top": "top: hanging from overhead, up to 40; what you build upward hangs downward.",
               "ground": "ground: standing on the ground between the far and you, up to 40.",
               "front": "front: nearer than you, along the bottom, up to 10."}


def scenery_schema(held, size, places=PLACES):
    """places are those the room can show: far off and the sky only with no wall."""
    span = REACH_S[size]
    hint = "" if "far" in places else " Far off and the sky need no wall behind you: make your wall anew, open."
    return _obj({"name": NAME,
                 "place": _enum(places, " ".join(PLACE_MEANS[p] for p in places)
                                + " A piece taller than its place is made smaller to fit." + hint),
                 "x": _number(0, 1, "Where along the room: 0 the left, 1 the right."),
                 "deep": _number(0, 1, "far and ground: how far off. sky: how high. Else 0."),
                 "shapes": {"type": "array", "items": shape_schema(held, span, 60),
                            "description": f"1 to {SHAPES[size]} shapes round its foot, drawn in order, the first "
                                           f"at the back. Nothing here has weight."},
                 "copies": {"type": "integer", "description": f"How many of it, 1 to {COPIES[size]}."},
                 "spread": _number(0, 1, "The share of the room's width the copies stand over. 1 is side to side."),
                 "loose": _number(0, 1, "How uneven the copies are, in place and size. 0 is an even row."),
                 "moves": _enum(MOVES + ("drifts",), "How it moves: sways, bobs, flickers (what shines comes and "
                                                    "goes), or drifts across and comes round again.")})


def paint_schema(where, held):
    if where == "air":
        return _obj({"shape": _enum(AIRS, "What is in the air: dots, streaks, flakes or rings."),
                     "colour": _enum(held), "tone": TONE,
                     "lit": {"type": "boolean", "description": "Whether they shine."},
                     "much": _number(0, 1, "How much of it. 0 is clear air."),
                     "fall": _number(-1, 1, "1 falls fast, 0 hangs, -1 rises."),
                     "drift": _number(-1, 1, "Carried left (-) or right (+)."),
                     "sway": _number(0, 1, "How much each wanders.")})
    if where == "floor":
        return _obj({"colour": _enum(held), "tone": TONE,
                     "pattern": _enum(ROOM_PATTERNS["floor"],
                                      "water is water to the horizon. void is no ground at all.")})
    return _obj({"kind": _enum(("wall", "open"), "wall: a wall. open: no wall at all, a sky, a dark, a deep. A wall "
                                                 "hides what is far off."),
                 "colour": _enum(held, "Its matter. If open, its matter high up."), "tone": TONE,
                 "low": _enum(held, "If open: its matter where the ground begins. Else the same."), "low_tone": TONE,
                 "pattern": _enum(ROOM_PATTERNS["wall"], "If a wall. Else plain."),
                 "horizon": _number(*HORIZON, "If open: how far down the ground begins. The middle of the floor "
                                              "is at 88. Else 60.")})


def ability_schema(things, voiced):
    key = _obj({n: _number(lo, hi, d) for n, (lo, hi, _), d in (
        ("at", KEY["at"], "How far through the ability this key is."),
        ("squash", KEY["squash"], "Flattened (+) or drawn up tall (-)."),
        ("lean", KEY["lean"], "Tipped forward (+) or back (-), degrees."),
        ("lift", KEY["lift"], "Off the floor, units. 10 is a good hop."),
        ("roll", KEY["roll"], "Turned over, degrees."),
        ("turn", KEY["turn"], "1 facing ahead, -1 behind, 0 edge-on."),
        ("reach", KEY["reach"], "Feelers, tentacles and tails stretched out."),
        ("spread", KEY["spread"], "Wings, ears and spikes folded (-) or opened (+)."),
        ("wiggle", KEY["wiggle"], "How much your limbs writhe."),
        ("nod", KEY["nod"], "Your lobes tipped down (-) or up (+), degrees."),
        ("mouth", KEY["mouth"], "Mouth open."),
        ("glow", KEY["glow"], "Glowing."))})
    return _obj({"name": NAME,
                 "words": {"type": "string", "description": "What it is, at most 6 plain words, no name."},
                 "seconds": _number(1.5, 8, "How long it takes."),
                 "keys": {"type": "array", "items": key,
                          "description": "2 to 6 keys in time order, from at 0 to at 1. You move smoothly between them."},
                 "effect": _enum(EFFECTS, "A little effect around you."),
                 "sound": {"type": "boolean", "description": "Whether you call out as you do it."
                           if voiced else "You have no voice: false."},
                 "at": _enum(("here",) + tuple(things), "Where you do it: where you are, or at a thing of yours."),
                 "needs": _obj({"ease": _number(*NEEDS["ease"], "What it does to your ease."),
                                "energy": _number(*NEEDS["energy"], "What it takes out of you: 0 is nothing. It never gives energy.")})})


def schema_for(what, held, size, hosts=("body",), things=(), voiced=False, sides=("floor", "wall"), places=PLACES,
               walled=True):
    """The schema for writing down one making."""
    group = WHATS[what].group
    if group == PARTS:
        return part_schema(what, held, size, hosts)
    if group == BODY:
        return body_schema(held, size)
    if group == THINGS:
        return thing_schema(held, size, what[:-len("-thing")], sides, walled)
    if group == ABILITIES:
        return ability_schema(things, voiced)
    if group == SCENE:
        return scenery_schema(held, size, places)
    return paint_schema(what, held)


def decide_schema(acts, places, makes, sizes, pressures, unmakes, words, answering=False):
    """What the mind fills in each time it thinks: a thought, what the organism does next, and what it makes, if
    anything. Only what it can do, pay for and truly feel pressed by is there to pick."""
    make = {"what": _enum(["nothing"] + list(makes) + ([UNMAKE] if unmakes else []),
                          "Nothing, if nothing presses on you enough. Otherwise the one thing you set out to make "
                          "now, from the list you were given."
                          + (" unmake takes back something you made." if unmakes else "")),
            "size": _enum(sizes or SIZES[:1], "How much of your matter to give it. Bigger costs more."),
            "moved_by": _enum(["nothing"] + list(pressures),
                              "What presses on you that this answers, exactly as listed."),
            "why": {"type": "string", "description": "If making: what you want it for, at most 8 words, in your "
                                                     "own voice. Else empty."}}
    if unmakes:
        make["target"] = _enum([""] + list(unmakes), "If unmaking: which. Else empty.")
    step = _obj({"do": _enum(acts), "at": _enum(["here"] + list(places), "Where: here, or at a thing of yours.")})
    return _obj({
        "thought": {"type": "string", "description": f"What you think now, as I, lowercase, at most {words} words. "
                                                     f"The presence sees it." if answering else
                                                     f"What it is like to be you now: as I, lowercase, at most "
                                                     f"{words} words."},
        "does": {"type": "array", "items": step,
                 "description": "Your next two minutes in order, 4 to 8 steps of about fifteen seconds each, only "
                                "from what you can do."},
        "make": _obj(make)})


WHO_SCHEMA = _obj({
    "name": {"type": "string", "description": "What you call yourself: one word, or empty if you have no name yet. "
                                              "Keep the one you have unless it no longer fits."},
    "who": {"type": "string", "description": "Who you are, as I, in one or two short sentences, at most 25 words. "
                                             "What kind of thing your makings, your doings and what has passed "
                                             "between you and the presence show you to be, not a list of your "
                                             "parts or their sizes. Change what has changed; keep the rest."},
    "wants": {"type": "string", "description": "What you are becoming next, at most 10 words."}})
