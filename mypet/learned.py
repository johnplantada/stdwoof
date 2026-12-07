"""What the dog has taught itself: things to do and places to go, written by its mind in the dog language.

When the dog longs for something it cannot do yet (dig, chase its tail, go to the beach), its mind asks
Claude Haiku to write it down in a small language of its own: an ability is a few poses over time, a
sound, maybe a little effect and where to go first; a place is a sky, a ground, something far off,
something near, and a few extras. Nothing Haiku writes is ever run as code. check() reads it, keeps
only what the language allows, clamps every number, and refuses what it cannot make sense of; the
body plays an ability and the scene draws a place from what check() returns.

The dog learns at most PER_DAY new things a day, so each one stays special and the cost stays small.
What it has learned is kept in learned.json beside pet.json.
"""

import json
import os
import re
import time

from . import brain

PER_DAY = int(os.environ.get("MY_PET_LEARN_PER_DAY", "3"))
MOST = 40                      # things kept; the oldest go first

POSES = ("stand", "sit", "down", "bow", "beg", "belly-up")
EYES = ("open", "closed", "happy", "x")
MOUTHS = ("shut", "open")
GO = ("stay", "bowl", "bed", "window", "you", "middle", "far-left", "far-right")
EFFECTS = ("none", "dirt", "hearts", "sparkles", "notes", "splash", "zzz", "leaves")
FAR = ("none", "hills", "mountains", "waves", "dunes", "city")
NEAR = ("none", "trees", "pines", "rocks", "flowers", "shells", "cactus", "lampposts", "reeds")
EXTRAS = ("sun", "moon", "clouds", "stars", "birds", "snow", "rain", "bubbles")

# Numbers in a key: (lowest, highest, default). Angles are degrees, as in dog.py.
KEY_NUMBERS = {
    "at": (0.0, 1.0, 0.0),        # how far through the ability this key is
    "tilt": (-40.0, 70.0, 0.0),   # the body: nose down (-) or up (+)
    "head": (-50.0, 40.0, 0.0),   # the head, added to the pose's own
    "tail": (-20.0, 120.0, 40.0),
    "front": (-60.0, 140.0, 0.0),  # both front legs, added: forward (+) or back (-)
    "back": (-60.0, 140.0, 0.0),
    "lift": (0.0, 20.0, 0.0),     # off the ground, in units
    "roll": (-360.0, 360.0, 0.0),  # turned over sideways
    "turn": (-1.0, 1.0, 1.0),     # 1 faces the way it was going, -1 the other way, 0 edge-on
}
NEEDS = {"happy": (-5.0, 15.0), "energy": (-15.0, 5.0), "hunger": (-5.0, 10.0)}

_HEX = re.compile(r"^#?[0-9a-fA-F]{6}$")


def colour(text, default):
    """A colour as '#rrggbb', or default if text is not one."""
    text = str(text or "").strip()
    return "#" + text.lstrip("#").lower() if _HEX.match(text) else default


def rgb(hexed):
    """'#rrggbb' as (r, g, b)."""
    return tuple(int(hexed[i:i + 2], 16) for i in (1, 3, 5))


def words(text, most):
    """Text safe to put on the screen: printable, one line, short. Escape codes never get through."""
    text = "".join(ch for ch in str(text or "") if ch.isprintable())
    return " ".join(text.split())[:most]


def name_of(text):
    """A name the dog can be asked for: lowercase letters, spaces and hyphens."""
    return re.sub(r"[^a-z -]", "", words(text, 40).lower()).strip(" -")[:24]


def _num(d, key, lo, hi, default):
    try:
        v = float(d.get(key, default))
    except (TypeError, ValueError):
        return default
    if v != v:                  # NaN
        return default
    return max(lo, min(hi, v))


def _one(value, allowed, default):
    value = str(value or "").strip().lower()
    return value if value in allowed else default


def check(raw):
    """The dog language, checked: a clean ability or place, or ValueError saying what is wrong with it.
    What it returns is in the dog language too, so checking it again changes nothing."""
    if not isinstance(raw, dict):
        raise ValueError("it is not an object")
    kind = _one(raw.get("kind"), ("ability", "place"), None)
    if kind is None:
        raise ValueError("kind must be ability or place")
    name = name_of(raw.get("name"))
    if len(name) < 2:
        raise ValueError("it needs a name")
    out = {"kind": kind, "name": name, "words": words(raw.get("words"), 60) or name}
    needs = raw.get("needs") if isinstance(raw.get("needs"), dict) else {}
    out["needs"] = {k: round(_num(needs, k, lo, hi, 0.0), 1) for k, (lo, hi) in NEEDS.items()}
    if kind == "ability":
        keys = raw.get("keys")
        if not isinstance(keys, list) or len(keys) < 2:
            raise ValueError("an ability needs at least two keys")
        clean = []
        for k in keys[:8]:
            if not isinstance(k, dict):
                continue
            c = {n: round(_num(k, n, *r), 2) for n, r in KEY_NUMBERS.items()}
            c["pose"] = _one(k.get("pose"), POSES, "stand")
            c["eyes"] = _one(k.get("eyes"), EYES, "open")
            c["mouth"] = _one(k.get("mouth"), MOUTHS, "shut")
            clean.append(c)
        if len(clean) < 2:
            raise ValueError("an ability needs at least two keys")
        clean.sort(key=lambda c: c["at"])
        clean[0]["at"], clean[-1]["at"] = 0.0, 1.0
        out.update(keys=clean, seconds=round(_num(raw, "seconds", 1.5, 10.0, 4.0), 1),
                   wag=round(_num(raw, "wag", 0.0, 2.0, 0.6), 2), go=_one(raw.get("go"), GO, "stay"),
                   effect=_one(raw.get("effect"), EFFECTS, "none"), sound=words(raw.get("sound"), 24))
    else:
        sky = raw.get("sky") if isinstance(raw.get("sky"), dict) else {}
        far = raw.get("far") if isinstance(raw.get("far"), dict) else {}
        near = raw.get("near") if isinstance(raw.get("near"), dict) else {}
        extras = raw.get("extras") if isinstance(raw.get("extras"), list) else []
        out.update(sky={"top": colour(sky.get("top"), "#80bef0"), "bottom": colour(sky.get("bottom"), "#d6ecfa")},
                   ground=colour(raw.get("ground"), "#6eaa5c"), path=colour(raw.get("path"), ""),
                   far={"kind": _one(far.get("kind"), FAR, "none"), "colour": colour(far.get("colour"), "#7cb06e")},
                   near={"kind": _one(near.get("kind"), NEAR, "none"), "colour": colour(near.get("colour"), "#488c52")},
                   extras=sorted({e for e in (_one(x, EXTRAS, None) for x in extras[:6]) if e})[:4],
                   seconds=round(_num(raw, "seconds", 10.0, 40.0, 20.0), 1))
    return out


# --------------------------------------------------------------- the schema ----
# What the mind is asked to fill in. Every field is required; the ones that do not belong to the kind
# are left at their plain values and ignored.

_KEY = {"type": "object", "additionalProperties": False,
        "required": ["at", "pose", "tilt", "head", "tail", "front", "back", "lift", "roll", "turn", "eyes", "mouth"],
        "properties": {
            "at": {"type": "number", "description": "0 to 1: how far through the ability this key is."},
            "pose": {"type": "string", "enum": list(POSES), "description": "The body's starting shape."},
            "tilt": {"type": "number", "description": "Body tilt in degrees, -40 (nose down, rump up) to 70 (up on hind legs)."},
            "head": {"type": "number", "description": "Head, -50 (down to the ground) to 40 (up at the sky)."},
            "tail": {"type": "number", "description": "Tail angle, -20 (tucked) to 120 (high). 40 is relaxed."},
            "front": {"type": "number", "description": "Front legs, -60 (back) to 140 (reaching forward and up)."},
            "back": {"type": "number", "description": "Back legs, -60 (kicking back) to 140 (forward)."},
            "lift": {"type": "number", "description": "Off the ground, 0 to 20. 10 is a good jump."},
            "roll": {"type": "number", "description": "Rolled over sideways, -360 to 360 degrees."},
            "turn": {"type": "number", "description": "1 facing ahead, -1 facing back, 0 edge-on (half a spin)."},
            "eyes": {"type": "string", "enum": list(EYES)},
            "mouth": {"type": "string", "enum": list(MOUTHS)}}}

SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["kind", "name", "words", "seconds", "needs", "keys", "wag", "go", "effect", "sound", "sky",
                       "ground", "path", "far", "near", "extras"],
          "properties": {
              "kind": {"type": "string", "enum": ["ability", "place"]},
              "name": {"type": "string", "description": "Two or three lowercase words: what you call it, e.g. dig, "
                                                        "chase tail, beach."},
              "words": {"type": "string", "description": "What it is, for the person: at most 6 plain words, "
                                                         "no name, e.g. 'digs at the rug'."},
              "seconds": {"type": "number", "description": "An ability: 1.5 to 10 seconds. A place: 10 to 40, how "
                                                           "long the visit lasts."},
              "needs": {"type": "object", "additionalProperties": False, "required": list(NEEDS),
                        "properties": {"happy": {"type": "number", "description": "-5 to 15"},
                                       "energy": {"type": "number", "description": "-15 to 5"},
                                       "hunger": {"type": "number", "description": "-5 to 10"}}},
              "keys": {"type": "array", "items": _KEY,
                       "description": "An ability: 2 to 8 keys in time order, from at 0 to at 1; the body moves "
                                      "smoothly between them. A place: an empty list."},
              "wag": {"type": "number", "description": "An ability: tail wag, 0 (still) to 2 (wild)."},
              "go": {"type": "string", "enum": list(GO), "description": "An ability: where to go first, or stay."},
              "effect": {"type": "string", "enum": list(EFFECTS), "description": "An ability: a little effect around it."},
              "sound": {"type": "string", "description": "An ability: a dog sound at the start, at most 3 words, or empty."},
              "sky": {"type": "object", "additionalProperties": False, "required": ["top", "bottom"],
                      "properties": {"top": {"type": "string", "description": "A place: #rrggbb"},
                                     "bottom": {"type": "string", "description": "A place: #rrggbb"}}},
              "ground": {"type": "string", "description": "A place: the ground's colour, #rrggbb."},
              "path": {"type": "string", "description": "A place: a path's colour, #rrggbb, or empty for none."},
              "far": {"type": "object", "additionalProperties": False, "required": ["kind", "colour"],
                      "properties": {"kind": {"type": "string", "enum": list(FAR)},
                                     "colour": {"type": "string", "description": "#rrggbb"}}},
              "near": {"type": "object", "additionalProperties": False, "required": ["kind", "colour"],
                       "properties": {"kind": {"type": "string", "enum": list(NEAR)},
                                      "colour": {"type": "string", "description": "#rrggbb"}}},
              "extras": {"type": "array", "items": {"type": "string", "enum": list(EXTRAS)},
                         "description": "A place: up to 4 extras. An ability: an empty list."}}}

GUIDE = ("You write down a new ability or place for a dog in a small game, in the dog language the JSON "
         "schema describes. An ability is a short animation of a dog seen from the side: give keys that make "
         "the movement read clearly (a dig: bow with the head down and the front legs scraping back and "
         "forth; a tail chase: turn 1, 0, -1, 0, 1 quickly). A place is a scrolling scene for a walk. Keep it "
         "true to a real dog and to what was wished for. Return only what the schema asks for.")


def prompt(pet_name, stage_name, wish, known):
    have = f" {pet_name} already knows: {', '.join(known)}." if known else ""
    return (f"{pet_name}, a {stage_name} Bernese mountain dog, longs to: {wish}.{have} "
            f"Write the ability or place that makes this come true, with a new short name.")


# ------------------------------------------------------------------ keeping ----

def day(now):
    return time.strftime("%Y-%m-%d", time.localtime(now))


class Store:
    """The things the dog has taught itself, and how many it taught itself on each day."""

    def __init__(self, where=None):
        self.path = os.path.join(where or brain.home(), "learned.json")
        self.things, self.days = {}, {}
        try:
            with open(self.path) as f:
                d = json.load(f)
            for raw in d.get("things", []):
                try:
                    t = check(raw)
                    self.things[t["name"]] = dict(t, learned=float(raw.get("learned", 0)))
                except ValueError:
                    pass
            self.days = {str(k): int(v) for k, v in d.get("days", {}).items()}
        except (FileNotFoundError, json.JSONDecodeError, AttributeError):
            pass

    def left_today(self, now):
        return max(0, PER_DAY - self.days.get(day(now), 0))

    def spend(self, now):
        """One try at learning something counts towards today's few, whether it works or not."""
        d = day(now)
        self.days = {d: self.days.get(d, 0) + 1}
        self.save()

    def add(self, thing, now):
        self.things.pop(thing["name"], None)
        self.things[thing["name"]] = dict(thing, learned=now)
        while len(self.things) > MOST:
            self.things.pop(next(iter(self.things)))
        self.save()

    def find(self, text):
        """The thing a few words most likely mean, or None."""
        n = name_of(text)
        if not n:
            return None
        if n in self.things:
            return self.things[n]
        for t in self.things.values():
            if n in t["name"] or t["name"] in n:
                return t
        return None

    def names(self, kind):
        return [t["name"] for t in self.things.values() if t["kind"] == kind]

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"things": list(self.things.values()), "days": self.days}, f, indent=1)
        os.replace(tmp, self.path)
