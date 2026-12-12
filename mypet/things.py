"""The things in the room the dog can do something with, where they are, and what its mind may ask for.

Claude decides what the dog does next (mind.py), in up to MOST_STEPS steps. A step is either something to do
with a thing here (the thing, what to do with it and, for a carry, where to) or one of the dog's own
behaviours (brain.WANTS, and what it taught itself), which has no thing. check() keeps only the steps on the
list, so Claude picks and never writes behaviour. The body (brain.Pet.direct) then does them when it is
free: sleep, pressing needs and whatever its person starts all come first.

Toys lie where the dog leaves them, and the house is saved with the dog. Nothing here draws or calls Claude.
"""

import time

from .physics import Ball

BOX_X, WATER_X, LAMP_X, PLANT_X = 0.70, 0.97, 0.47, 0.90      # shares of the room's width

# What can be done with each thing, and how many seconds it takes. "carry" lasts as long as the way does.
THINGS = {
    "rope": {"shake": 3.0, "toss": 1.4, "carry": None},
    "duck": {"squeak": 3.0, "toss": 1.4, "carry": None},
    "bone": {"chew": 9.0, "carry": None},
    "blanket": {"snuggle": 14.0, "carry": None},
    "box": {"hide": 8.0},
    "water": {"drink": 4.0},
    "lamp": {"tug": 2.4},
    "plant": {"dig": 3.5},
}
HOME = {"bone": 0.40, "rope": 0.48, "duck": 0.57, "blanket": 0.84}     # where each toy lies to begin with
FIXED = {"box": BOX_X, "water": WATER_X, "lamp": LAMP_X, "plant": PLANT_X}
TO = ("bed", "box", "bowl", "window", "person")                        # where a toy can be carried
DOS = tuple(dict.fromkeys(do for dos in THINGS.values() for do in dos))
MOST_STEPS = 12                # steps in one answer. 30 calls an hour must each cover two minutes; with real Haiku
                               # (11 December 2026) a step lasted about 10 seconds, and 7 steps ran out early
MOST_TIMES = 2                 # times one answer may ask for the same behaviour, and never twice running
LATELY = 6                     # it is bored, for now, of what it used in its last this many steps (Haiku, only
                               # asked to vary them, went back to the duck every time)
EDGE = (0.04, 0.96)            # toys stay inside this share of the room

# Each act in words, for the news, its memory and its mind: (as it is done, as it was done).
WORDS = {"shake": ("shakes the rope", "shook the rope"), "squeak": ("squeaks the duck", "squeaked the duck"),
         "chew": ("chews the bone", "chewed the bone"),
         "snuggle": ("snuggles into the blanket", "snuggled into the blanket"),
         "hide": ("hides in the box", "hid in the box"), "drink": ("drinks some water", "drank some water"),
         "tug": ("tugs the lamp's cord", "tugged the lamp's cord"),
         "dig": ("digs in the plant pot", "dug in the plant pot")}
SOUNDS = {"squeak": "*squeak!*", "shake": "*grrr*", "chew": "*gnaw gnaw*", "drink": "*lap lap*"}
HAPPY = {"shake": 3, "toss": 3, "squeak": 3, "chew": 4, "snuggle": 3, "hide": 4, "drink": 1, "tug": 2, "dig": 3,
         "carry": 2}           # how much happier each makes it: design choices, well under a game with its person


def schema(names=tuple(THINGS), wants=()):
    """What its mind fills in to decide what it does, with only these things and behaviours to pick from."""
    return {"type": "array", "maxItems": MOST_STEPS,
            "description": "What the dog does next, in order.",
            "items": {"type": "object", "additionalProperties": False, "required": ["thing", "do", "to"],
                      "properties": {"thing": {"type": "string", "enum": list(names) + [""],
                                               "description": "The thing it does it with. Empty for a behaviour of its own."},
                                     "do": {"type": "string",
                                            "enum": list(wants) + [do for do in DOS if any(do in THINGS[t] for t in names)]},
                                     "to": {"type": "string", "enum": list(TO) + [""],
                                            "description": "Only for carry: where to. Else empty."}}}}


def phase(hour):
    return "day" if 7 <= hour < 17 else "dusk" if 5 <= hour < 7 or 17 <= hour < 20 else "night"


def words(step, past=False):
    """A step in a few words: 'squeaks the duck', or 'squeaked the duck'."""
    thing, do, to = step["thing"], step["do"], step["to"]
    if do == "carry":
        where = "its person" if to == "person" else f"the {to}"
        return f"{'carried' if past else 'carries'} the {thing} to {where}"
    if do == "toss":
        return f"{'tossed' if past else 'tosses'} the {thing}"
    return WORDS[do][past]


def check(steps, wants=()):
    """The steps that make sense, at most MOST_STEPS, each {thing, do, to}. wants are the behaviours that may
    be asked for; those have no thing. Anything else is left out."""
    out = []
    for s in steps if isinstance(steps, list) else []:
        if not isinstance(s, dict):
            continue
        thing, do, to = (str(s.get(key) or "").strip().lower() for key in ("thing", "do", "to"))
        if do in wants:
            step = {"thing": "", "do": do, "to": ""}
            if out.count(step) < MOST_TIMES and out[-1:] != [step]:
                out.append(step)
            continue
        if do not in THINGS.get(thing, ()):
            continue
        if do != "carry":
            to = ""
        elif to not in TO or (thing, to) == ("blanket", "box"):      # the blanket is too big for the box
            continue
        step = {"thing": thing, "do": do, "to": to}
        if step not in out:            # the same thing with the same toy once is enough for one answer
            out.append(step)
    return out[:MOST_STEPS]


class House:
    """Where the toys are, whether the lamp is lit, and what the dog has done with them."""

    def __init__(self):
        self.at = dict(HOME)           # toy -> where it lies, a share of the width
        self.boxed = set()             # the toys in the box
        self.flying = None             # (toy, physics.Ball) while a tossed toy is in the air or rolling
        self.lamp = None               # (lit, the part of the day the dog switched it in), or None
        self.used = {}                 # thing -> how many times the dog has done something with it
        self.lately = []               # the last few steps it did, oldest first

    def x(self, thing):
        return FIXED[thing] if thing in FIXED else BOX_X if thing in self.boxed else self.at[thing]

    def move(self, toy, x):
        """The toy is at x now, on the floor or in the dog's mouth: out of the box, and out of the air."""
        self.boxed.discard(toy)
        if self.flying and self.flying[0] == toy:
            self.flying = None
        self.at[toy] = round(min(EDGE[1], max(EDGE[0], x)), 4)

    def toss(self, toy, x, face):
        self.move(toy, x)
        self.flying = (toy, Ball(self.at[toy], 16.0, 0.16 * face, 62.0))

    def step(self, dt):
        """A tossed toy flies on."""
        if self.flying:
            toy, b = self.flying
            b.step(dt)
            self.at[toy] = round(min(EDGE[1], max(EDGE[0], b.x)), 4)
            if b.resting():
                self.flying = None

    def lit(self, now):
        """Whether the lamp is on. By itself it is lit once the day is over; the dog's tug holds until the
        next part of the day, so a lamp it put out does not stay out for good."""
        part = phase(time.localtime(now).tm_hour)
        return self.lamp[0] if self.lamp and self.lamp[1] == part else part != "day"

    def switch(self, now):
        self.lamp = (not self.lit(now), phase(time.localtime(now).tm_hour))

    def did(self, step):
        self.used[step["thing"]] = self.used.get(step["thing"], 0) + 1
        self.lately = (self.lately + [dict(step)])[-LATELY:]

    def bored_of(self):
        return {s["thing"] for s in self.lately}

    def offered(self):
        """The things its mind may send it to now: those it is not bored of."""
        return [t for t in THINGS if t not in self.bored_of()]

    def describe(self, liked=(), rng=None):
        """The room for the dog's mind: what is there that it is not bored of, what can be done with it, and what
        it did lately. rng mixes the order, so that being first on the list counts for nothing."""
        names = self.offered()
        if rng:
            rng.shuffle(names)
        bits = [f"{t}{' (in the box)' if t in self.boxed else ''}: {', '.join(THINGS[t])}" for t in names]
        out = f"Things in the room, and what can be done with each: {'; '.join(bits)}. Carry to: {', '.join(TO)}."
        if self.lately:
            out += f" Lately it {', '.join(words(s, past=True) for s in self.lately)}."
        if liked:
            out += f" It was rewarded before when it {', '.join(liked)}."
        return out

    # -- keeping

    def to_dict(self):
        return {"at": dict(self.at), "boxed": sorted(self.boxed), "lamp": list(self.lamp) if self.lamp else None,
                "used": dict(self.used), "lately": [dict(s) for s in self.lately]}

    @classmethod
    def from_dict(cls, d):
        """The house from a save file. An old file has none, and anything that cannot be read is as it began."""
        h = cls()
        if not isinstance(d, dict):
            return h

        def number(v):
            return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v

        at, boxed, lamp, used, lately = (d.get(key) for key in ("at", "boxed", "lamp", "used", "lately"))
        for toy, x in (at.items() if isinstance(at, dict) else ()):
            if toy in HOME and number(x):
                h.move(toy, x)
        h.boxed = {t for t in boxed if t in ("rope", "duck", "bone")} if isinstance(boxed, list) else set()
        if isinstance(lamp, list) and len(lamp) == 2 and isinstance(lamp[0], bool):
            h.lamp = (lamp[0], str(lamp[1]))
        if isinstance(used, dict):
            h.used = {t: int(n) for t, n in used.items() if t in THINGS and number(n)}
        if isinstance(lately, list):
            h.lately = [s for x in lately[-LATELY:] for s in check([x])]
        return h
