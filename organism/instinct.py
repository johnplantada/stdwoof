"""What the organism does with no mind to judge for it: chance, within its language.

The organism is meant to be its own author, with Claude as its judgement. When Claude cannot be asked (not
installed, signed out, turned off, or three failures in a row), the organism still lives: it picks what to do by
its needs and leanings (life.Organism.choose), has a bare thought from THOUGHTS, and now and then makes something
by chance (life.Organism.by_chance). Every making here is written as raw data and goes through the same checker as
one its mind wrote (language.check), so this is also what the tests use to make bodies of every kind.
"""

import random

from . import language as lang

# Plain thoughts for a thing with no mind to word them: bare sensation.
THOUGHTS = ("…", "warm", "still", "heavy", "slow", "dark", "more", "here", "soft", "something", "again", "full",
            "thin", "wait", "near", "quiet")
_SYLLABLES = ("ba", "ko", "mi", "tu", "ne", "sha", "ro", "li", "ve", "do", "ka", "un", "po", "si", "ga", "el")


def a_name(rng, parts=2):
    """A made-up word."""
    return "".join(rng.choice(_SYLLABLES) for _ in range(parts))


def _within(rng, rng_pair):
    lo, hi = rng_pair
    return round(rng.uniform(lo, hi), 1)


def raw_part(rng, kind, held, hosts=("body",)):
    k = lang.KINDS[kind]
    lo, hi = k.arc
    at = rng.uniform(lo, hi) if lo <= hi else (lo + rng.uniform(0, (hi - lo) % 360)) % 360
    out = {"name": a_name(rng), "style": rng.choice(k.styles), "on": rng.choice(hosts), "at": at,
           "count": rng.randint(1, 4), "fan": rng.uniform(0, 110), "pair": rng.random() < 0.4,
           "colour": rng.choice(held), "wide": _within(rng, k.wide), "sway": rng.choice(lang.SWAYS)}
    if k.long:
        out["long"] = _within(rng, k.long)
    if kind == "lobe":
        out["neck"] = rng.uniform(0, 12)
    if kind == "mouth":
        out["voice"] = {"shape": rng.choice(lang.VOICES), "pitch": rng.uniform(100, 800), "slide": rng.uniform(-1, 1)}
    return out


def raw_body(rng, held):
    return {"form": rng.choice(lang.FORMS), "w": rng.uniform(10, 44), "h": rng.uniform(8, 36),
            "skin": rng.choice(held), "belly": rng.choice(held), "accent": rng.choice(held),
            "coat": rng.choice(lang.COATS), "pattern": rng.choice(lang.PATTERNS), "lumps": rng.uniform(0, 0.2)}


def raw_thing(rng, held):
    n = rng.randint(1, 4)
    shapes = [{"p": rng.choice(lang.PRIMS), "x": rng.uniform(-8, 8), "y": rng.uniform(0, 10),
               "w": rng.uniform(3, 20), "h": rng.uniform(2, 14), "colour": rng.choice(held),
               "lit": rng.random() < 0.2} for _ in range(n)]
    return {"name": a_name(rng), "on": rng.choice(("floor", "floor", "wall")), "x": rng.uniform(0.1, 0.9),
            "y": rng.uniform(14, 44), "shapes": shapes, "front": rng.randint(0, n)}


def raw_ability(rng, things=()):
    n = rng.randint(2, 5)
    keys = []
    for i in range(n):
        key = {"at": i / (n - 1)}
        for name, (lo, hi, plain) in lang.KEY.items():
            if name != "at":
                key[name] = rng.uniform(lo, hi) if rng.random() < 0.35 else plain
        keys.append(key)
    keys[1]["lift"] = rng.uniform(4, 16)                     # so that something in it always moves
    return {"name": a_name(rng), "words": "a movement of its own", "seconds": rng.uniform(2, 6), "keys": keys,
            "effect": rng.choice(lang.EFFECTS), "sound": rng.random() < 0.5,
            "at": rng.choice(("here",) + tuple(things)),
            "needs": {"ease": rng.uniform(0, 8), "energy": rng.uniform(-6, 0)}}


def raw_paint(rng, where, held):
    return {"colour": rng.choice(held), "pattern": rng.choice(lang.ROOM_PATTERNS[where])}


def raw(what, rng, held, hosts=("body",), things=()):
    """Something to make, by chance, as its mind would have written it: unchecked."""
    group = lang.WHATS[what].group
    if group == lang.PARTS:
        return raw_part(rng, what, held, hosts)
    if group == lang.BODY:
        return raw_body(rng, held)
    if group == lang.THINGS:
        return raw_thing(rng, held)
    if group == lang.ABILITIES:
        return raw_ability(rng, things)
    return raw_paint(rng, what, held)


def creature(seed, parts=6, kinds=None):
    """A whole body made by chance, checked: {"body": ..., "parts": [...]}, as body.draw takes it. For tests and
    demos. kinds, if given, are the parts it has, in order."""
    rng = random.Random(seed)
    held = rng.sample(sorted(lang.COLOURS), 4)
    body = lang.check_body(raw_body(rng, held), held)
    made = []
    for i, kind in enumerate(kinds or [rng.choice(sorted(lang.KINDS)) for _ in range(parts)]):
        if kind == "lobe" and sum(p["kind"] == "lobe" for p in made) >= lang.MOST_LOBES:
            continue
        part = lang.check_part(raw_part(rng, kind, held, lang.hosts_of(made)), kind, held, "large", lang.hosts_of(made))
        made.append(dict(part, id=f"p{i + 1}"))
    return {"body": body, "parts": made}
