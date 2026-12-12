"""The organism's language: everything it can make of itself and its room, as data.

The organism decides what it becomes, and its mind (Claude) writes each making down in this language: a part of
its body, the body itself, a thing in its room, the paint on the wall or floor, an ability. Nothing its mind
writes is ever run as code. A check_ function reads it, keeps only what the language allows, clamps every number,
swaps any colour it does not hold for one it does, and refuses what it cannot make sense of. What a check_
function returns is in the language too, so checking it again changes nothing.

Form is free; function comes from fixed lists. A part's kind says what it grants (an eye sees, an ear hears words,
a leg walks), and its shape, size, colour, place and number are the organism's own. A thing in the room is a few
plain shapes, and its use (to rest on, to feed from, to light, to play with) is one of a few.

Sizes are in the scene's units: the room is 100 units tall and the organism stands 88 down it. Angles round a body go
anticlockwise from the front: 0 is the front (the way it faces), 90 the top, 180 the back, 270 underneath.
"""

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
    "ear": Kind(("flop", "point", "round"), (3.0, 14.0), (2.0, 8.0), (0, 180), "hear",
                "an ear. With one, sound reaches you as the words in it"),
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
PRIMS = ("rect", "oval", "tri", "arc", "line")
MOST_THINGS = 6
ROOM_PATTERNS = {"wall": ("plain", "bands", "panel", "dots", "stripes"),
                 "floor": ("plain", "planks", "tiles", "moss", "sand")}
APART = 0.12                     # things stand at least this far apart, as a share of the room's width
EDGE = (0.06, 0.94)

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

PARTS, BODY, THINGS, ABILITIES, PAINT = "parts", "body", "things", "abilities", "paint"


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
WHATS["ability"] = What(ABILITIES, 10, "something you can do: a movement of your own, with what it does to you")
WHATS["wall"] = What(PAINT, 6, "the wall of your room: its colour and pattern")
WHATS["floor"] = What(PAINT, 6, "the floor of your room: its colour and pattern")
SIZED = {PARTS, BODY, THINGS}    # what comes in sizes; an ability or a coat of paint has one price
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


def check_thing(raw, use, held, size="large"):
    """A thing in the room, checked: a few plain shapes round a point on the floor or the wall. Its use is the one
    it was made for. Where it stands is settled by the room it goes into (place)."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if use not in USES:
        raise ValueError(f"there is no use called {use}")
    name = word(raw.get("name"))
    if len(name) < 2:
        name = "thing"
    span = SPAN.get(size, SPAN["large"])
    shapes = []
    for s in (raw.get("shapes") if isinstance(raw.get("shapes"), list) else [])[:SHAPES.get(size, 6)]:
        if not isinstance(s, dict):
            continue
        shapes.append({"p": _one(s.get("p"), PRIMS, "rect"),
                       "x": round(_num(s, "x", -span / 2, span / 2, 0.0), 1),
                       "y": round(_num(s, "y", 0.0, SPAN["large"], 0.0), 1),
                       "w": round(_num(s, "w", 1.0, span, 6.0), 1), "h": round(_num(s, "h", 1.0, span, 4.0), 1),
                       "colour": _colour(s.get("colour"), held), "lit": bool(s.get("lit"))})
    if not shapes:
        raise ValueError("a thing needs at least one shape")
    on = "floor" if use == "rest" else _one(raw.get("on"), ("floor", "wall"), "floor")
    y = 0.0
    if on == "floor":
        settle(shapes)
    else:                                                   # hung: its foot is low enough that all of it shows
        for sh in shapes:
            sh["y"] = min(sh["y"], span)
        y = round(_num(raw, "y", 12.0, 50.0, 30.0), 1)
        y = round(min(50.0, max(y, max(sh["y"] + sh["h"] for sh in shapes) + 2.0)), 1)
        for sh in shapes:
            sh["y"] = round(min(sh["y"], max(0.0, y - 2.0 - sh["h"])), 1)
    # Nothing on the wall is ever in front of the organism.
    front = len(shapes) if on == "wall" else int(_num(raw, "front", 0, len(shapes), len(shapes)))
    return {"name": name, "use": use, "on": on, "x": round(_num(raw, "x", EDGE[0], EDGE[1], 0.5), 2), "y": y,
            "front": front, "shapes": shapes}


def settle(shapes):
    """Things have weight: each shape of a thing on the floor drops until it lies on the floor, or on a shape
    under it. The lowest goes first; the order they are drawn in is kept. A pile is only so high: a shape that
    would lie over it is left out."""
    lain = []
    for s in sorted(shapes, key=lambda s: s["y"]):
        under = [o["y"] + o["h"] for o in lain if abs(o["x"] - s["x"]) < (o["w"] + s["w"]) / 2]
        y = round(max(under, default=0.0), 1)
        if y > SPAN["large"]:
            shapes.remove(s)
            continue
        s["y"] = y
        lain.append(s)


def spots(on, others, within=None):
    """Where a thing could stand on this side of the room (floor or wall), clear of the others there: every free
    place, left to right. within is (x, how far): only places that near x."""
    taken = [o["x"] for o in others if o.get("on") == on]
    grid = (round(EDGE[0] + i * 0.02, 2) for i in range(round((EDGE[1] - EDGE[0]) / 0.02) + 1))
    return [x for x in grid if all(abs(x - t) >= APART - 1e-9 for t in taken)
            and (within is None or abs(x - within[0]) <= within[1] + 1e-9)]


def place(thing, others, within=None):
    """A thing moved, if it must be, to where it stands clear of the others on its side of the room (floor or
    wall): the nearest free place to where it was put. Raises ValueError if there is none."""
    free = spots(thing["on"], others, within)
    if not free:
        raise ValueError("there is no room left for it")
    return dict(thing, x=min(free, key=lambda x: abs(x - thing["x"])))


def check_paint(raw, where, held):
    """The wall or the floor, checked."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    if where not in ROOM_PATTERNS:
        raise ValueError(f"there is no {where} to paint")
    if "colour" not in raw and "pattern" not in raw:
        raise ValueError("nothing is written in it")
    return {"colour": _colour(raw.get("colour"), held),
            "pattern": _one(raw.get("pattern"), ROOM_PATTERNS[where], "plain")}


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
    return PAINT, check_paint(raw, what, held)


# ------------------------------------------------------- what a body grants ----

def grants(parts):
    """What the organism's parts let it do and sense: see, hear, voice, feel and light as true or false; speed in
    shares of the room a second (0 if it cannot move); gait, the way it gets about, or ""."""
    kinds = [p.get("kind") for p in parts]
    out = {g: any(KINDS[k].grants == g for k in kinds if k in KINDS) for g in ("see", "hear", "voice", "feel", "light")}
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


def tremor(words):
    """What speech is to a thing with no ear: a tremor, told by its length and its punctuation alone. No word of
    what was said is in it."""
    words = str(words)
    letters = [c for c in words if c.isalpha()]
    long = "long" if len(words) > 40 else "short"
    sharp = "sharp" if "!" in words or (len(letters) > 2 and all(c.isupper() for c in letters)) else "soft"
    rising = "rising" if words.rstrip().endswith("?") else "flat"
    return f"a tremor in the air: {long}, {sharp}, {rising}"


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


def thing_schema(held, size, use="", sides=("floor", "wall")):
    """sides are those of the room (floor, wall) that have a place left for it."""
    span = SPAN[size]
    shape = _obj({"p": _enum(PRIMS, "rect, oval, tri (point up), arc (an arch, open below) or line (upright)."),
                  "x": _number(-span / 2, span / 2, "Its middle, units right of the thing's foot."),
                  "y": _number(0, span, "Its bottom, units above the thing's foot."),
                  "w": _number(1, span, "Width in units."), "h": _number(1, span, "Height in units."),
                  "colour": _enum(held), "lit": {"type": "boolean", "description": "Whether it shines."}})
    props = {"name": NAME,
             "on": _enum(("floor", "wall"), "Standing on the floor, or hung on the wall."),
             "x": _number(EDGE[0], EDGE[1], "Where along the room: 0 the left, 1 the right."),
             "y": _number(12, 50, "If on the wall: how far down it its foot is, in units from the top."),
             "shapes": {"type": "array", "items": shape,
                        "description": f"1 to {SHAPES[size]} shapes, drawn in order, the first at the back. On "
                                       f"the floor shapes have weight and rest on the floor or on each other; a "
                                       f"pile may rise {SPAN['large']:g} units, and a shape that would rest "
                                       f"higher is left out."},
             "front": {"type": "integer", "description": "If on the floor: shapes from this one on are drawn in "
                                                         "front of you when you are at it. The number of shapes "
                                                         "means none are."}}
    if use == "rest" or tuple(sides) == ("floor",):         # what it rests on stands on the floor
        props["on"] = _enum(("floor",), "It stands on the floor.")
        del props["y"]
    elif tuple(sides) == ("wall",):
        props["on"] = _enum(("wall",), "It hangs on the wall: there is no room left on the floor.")
    return _obj(props)


def paint_schema(where, held):
    return _obj({"colour": _enum(held), "pattern": _enum(ROOM_PATTERNS[where])})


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


def schema_for(what, held, size, hosts=("body",), things=(), voiced=False, sides=("floor", "wall")):
    """The schema for writing down one making."""
    group = WHATS[what].group
    if group == PARTS:
        return part_schema(what, held, size, hosts)
    if group == BODY:
        return body_schema(held, size)
    if group == THINGS:
        return thing_schema(held, size, what[:-len("-thing")], sides)
    if group == ABILITIES:
        return ability_schema(things, voiced)
    return paint_schema(what, held)


def decide_schema(acts, places, makes, sizes, pressures, unmakes, words):
    """What the mind fills in each time it thinks: a thought, what the organism does next, and what it makes, if
    anything. Only what it can do, pay for and truly feel pressed by is there to pick."""
    make = {"what": _enum(["nothing"] + list(makes) + ([UNMAKE] if unmakes else []),
                          "Usually nothing. Otherwise the one thing you set out to make now, from the list you were "
                          "given." + (" unmake takes back something you made." if unmakes else "")),
            "size": _enum(sizes or SIZES[:1], "How much of your matter to give it. Bigger costs more."),
            "moved_by": _enum(["nothing"] + list(pressures),
                              "What presses on you that this answers, exactly as listed."),
            "why": {"type": "string", "description": "If making: what you want it for, at most 8 words, in your "
                                                     "own voice. Else empty."}}
    if unmakes:
        make["target"] = _enum([""] + list(unmakes), "If unmaking: which. Else empty.")
    step = _obj({"do": _enum(acts), "at": _enum(["here"] + list(places), "Where: here, or at a thing of yours.")})
    return _obj({
        "thought": {"type": "string", "description": f"What it is like to be you now: as I, lowercase, at most "
                                                     f"{words} words."},
        "does": {"type": "array", "items": step,
                 "description": "Your next two minutes in order, 4 to 8 steps of about fifteen seconds each, only "
                                "from what you can do."},
        "make": _obj(make)})


WHO_SCHEMA = _obj({
    "name": {"type": "string", "description": "What you call yourself: one word, or empty if you have no name yet. "
                                              "Keep the one you have unless it no longer fits."},
    "who": {"type": "string", "description": "Who you are, as I, in one or two short sentences, at most 25 words. "
                                             "What kind of thing your makings and your doings show you to be, "
                                             "not a list of your parts or their sizes. Change what has changed; "
                                             "keep the rest."},
    "wants": {"type": "string", "description": "What you are becoming next, at most 10 words."}})
