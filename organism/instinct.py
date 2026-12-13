"""What the organism does with no mind to judge for it: chance, within its language.

The organism is meant to be its own author, with Claude as its judgement. When Claude cannot be asked (not
installed, signed out, turned off, or three failures in a row), the organism still lives: it picks what to do by
its needs and leanings (life.Organism.choose), has a bare thought from THOUGHTS, and now and then makes something
by chance (life.Organism.by_chance). Every making here is written as raw data and goes through the same checker as
one its mind wrote (language.check), so this is also what the tests use to make bodies of every kind. Things,
scenery and paint are written as figures (a lamp post, a wood, snow) whose numbers are rolled, so that a room made
by chance alone still looks like a place.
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


def _shape(p, x, y, w, h, colour, lit=False, tone=0, turn=0, n=1, dx=0.0, dy=0.0, pts=()):
    """A shape as its mind would write it, every field filled."""
    return {"p": p, "x": x, "y": y, "w": w, "h": h, "colour": colour, "tone": tone, "lit": lit, "turn": turn, "n": n,
            "dx": dx, "dy": dy, "pts": list(pts)}


def raw_thing(rng, held, use=None):
    """A thing: two times in three a figure for its use (any figure for one with no use), else a few shapes thrown
    together as they first were."""
    if rng.random() < 1 / 3:
        return _thrown(rng, held)
    c, c2, u, S = rng.choice(held), rng.choice(held), rng.uniform, _shape
    figures = {
        "rest": [lambda: ([S("dome", 0, 0, u(14, 24), u(4, 7), c),                         # a mound
                           S("blob", u(-4, 4), 3, u(6, 10), 3, c2, tone=1)], "still"),
                 lambda: ([S("oval", 0, 0, u(16, 24), 4, c2, tone=1),                      # a nest
                           S("arc", 0, 0, u(18, 26), u(8, 12), c)], "still")],
        "feed": [lambda: ([S("blob", 0, 0, 12, 5, c, tone=-1),                             # a tuft
                           S("line", -4.4, 4, 1.5, u(7, 12), c2, n=5, dx=2.2),
                           S("oval", -4.4, 14, 2.5, 2.5, c2, True, 1, n=5, dx=2.2)], "sways"),
                 lambda: ([S("line", 0, 0, 2, u(10, 18), c),                               # a post with drops
                           S("drop", 0, 12, 6, 7, c2, tone=1, turn=180, n=2, dx=5)], "bobs")],
        "light": [lambda: ([S("line", 0, 0, 1.5, u(10, 22), c, tone=-1),                   # a lamp post
                            S(rng.choice(("oval", "drop", "star")), 0, 14, 6, 7, c2, True, 1)], "flickers"),
                  lambda: ([S("poly", 0, 0, u(8, 12), u(10, 18), c, True,                  # a lit crystal
                              pts=(.2, 0, .8, 0, 1, .55, .5, 1, 0, .6))], "still")],
        "play": [lambda: ([S("blob", -8, 0, 5, 4, c, n=4, dx=5.5), S("ring", 0, 4, 10, 10, c2)], "still"),
                 lambda: ([S("rect", 0, 0, 8, 6, c), S("rect", 0, 6, 6, 5, c2),            # a totem
                           S("tri", 0, 11, 8, 6, c, tone=1)], "bobs"),
                 lambda: ([S("arc", 0, 0, u(14, 22), u(10, 16), c), S("oval", 0, 0, 4, 4, c2, tone=1)], "still")]}
    shapes, moves = rng.choice(figures.get(use) or [f for fs in figures.values() for f in fs])()
    return {"name": a_name(rng), "on": "floor", "x": rng.uniform(0.1, 0.9), "y": 30, "shapes": shapes,
            "front": rng.randint(max(0, len(shapes) - 1), len(shapes)), "moves": moves}


def _thrown(rng, held):
    n = rng.randint(1, 4)
    shapes = [{"p": rng.choice(lang.OLD_PRIMS), "x": rng.uniform(-8, 8), "y": rng.uniform(0, 10),
               "w": rng.uniform(3, 20), "h": rng.uniform(2, 14), "colour": rng.choice(held),
               "lit": rng.random() < 0.2} for _ in range(n)]
    return {"name": a_name(rng), "on": rng.choice(("floor", "floor", "wall")), "x": rng.uniform(0.1, 0.9),
            "y": rng.uniform(14, 44), "shapes": shapes, "front": rng.randint(0, n)}


def raw_scenery(rng, held, size="large"):
    """A piece of scenery: one of a few figures, its numbers rolled. A small one is a figure that needs few copies.
    Each figure is (place, deep, shapes, copies, spread, loose, moves)."""
    c, c2, u, S = rng.choice(held), rng.choice(held), rng.uniform, _shape
    tone = rng.randint(-2, 1)
    figures = {
        "hills": lambda: ("far", u(.6, 1), [S("dome", 0, 0, u(60, 110), u(8, 20), c, tone=tone)],
                          rng.randint(3, 5), 1.0, u(.3, .7), "still"),
        "peaks": lambda: ("far", u(.5, 1), [S("tri", 0, 0, u(22, 40), u(16, 40), c, tone=tone),
                                            S("tri", u(8, 14), 0, u(12, 20), u(8, 18), c, tone=tone - 1)],
                          rng.randint(4, 6), 1.0, u(.5, 1), "still"),
        "ridge": lambda: ("far", u(.4, 1), [S("ridge", 0, 0, u(80, 120), u(6, 20), c, tone=tone)],
                          4, 1.0, u(0, .4), "still"),
        "wood": lambda: ("far", u(.2, .6), [S("line", 0, 0, 1.5, u(5, 10), c2, tone=-1),
                                            S(rng.choice(("oval", "tri", "drop", "blob")), 0, 5, u(5, 9), u(6, 12), c,
                                              tone=tone)],
                         rng.randint(6, 12), u(.5, 1), u(.6, 1), rng.choice(("still", "sways"))),
        "stones": lambda: ("far", u(0, .4), [S("blob", 0, 0, u(8, 18), u(4, 9), c, tone=tone)],
                           rng.randint(2, 5), u(.3, 1), 1.0, "still"),
        "orb": lambda: ("sky", u(.3, .9), [S("oval", 0, 0, (d := u(10, 26)), d, c, True, 1)]
                        + ([S("ring", 0, 0, d + 6, d + 6, c2)] if rng.random() < .5 else []), 1, 0, 0, "still"),
        "stars": lambda: ("sky", u(.5, .9), [S(rng.choice(("star", "oval")), 0, 0, (d := u(1.5, 3)), d, c, True, 2)],
                          12, 1.0, 1.0, "flickers"),
        "clouds": lambda: ("sky", u(.5, 1), [S("blob", 0, 0, u(20, 36), u(5, 8), c, tone=2),
                                             S("blob", u(-8, 8), 3, u(10, 18), u(4, 6), c, tone=2)],
                           rng.randint(2, 5), 1.0, 1.0, "drifts"),
        "flock": lambda: ("sky", u(.4, .8), [S("poly", 0, 0, 6, 3, c, tone=-2,
                                               pts=(0, 1, .25, .6, .5, 0, .75, .6, 1, 1, .5, .45))],
                          3, u(.1, .3), .8, "drifts"),
        "teeth": lambda: ("top", 0, [S("tri", 0, 0, u(5, 9), u(8, 20), c, tone=tone),
                                     S("tri", u(3, 6), 0, u(3, 5), u(5, 10), c, tone=tone + 1)],
                          rng.randint(8, 12), 1.0, 1.0, "still"),
        "lamps": lambda: ("top", 0, [S("line", 0, 0, 1, (ln := u(8, 20)), c2, tone=-2),
                                     S(rng.choice(("oval", "drop", "ring")), 0, ln, u(3, 5), u(4, 6), c, True, 1)],
                          rng.randint(5, 9), u(.7, 1), u(.5, 1), "sways"),
        "roof": lambda: ("top", 0, [S("rect", 0, 0, 120, u(3, 6), c, tone=tone),
                                    S("ridge", 0, 3, 60, u(6, 14), c, tone=tone, n=2, dx=60)], 4, 1.0, 0.0, "still"),
        "vines": lambda: ("top", 0, [S("line", 0, 0, 1, u(10, 28), c, tone=tone, turn=rng.choice((-15, 0, 15)),
                                       n=3, dx=2.5)], rng.randint(6, 10), 1.0, 1.0, "sways"),
        "pools": lambda: ("ground", u(.1, .6), [S("oval", 0, 0, u(20, 40), u(3, 5), c, tone=1),
                                                S("ring", u(-6, 6), .5, u(8, 14), 3, c2, tone=2)],
                          rng.randint(1, 3), u(.3, .8), 1.0, "still"),
        "patches": lambda: ("ground", u(.1, .8), [S("blob", 0, 0, u(14, 30), u(2, 4), c, tone=tone)],
                            rng.randint(3, 6), 1.0, 1.0, "still"),
        "posts": lambda: ("ground", u(.2, .7), [S("line", -6, 0, 1.5, (ln := u(6, 12)), c, tone=tone, n=4, dx=4),
                                                S("oval", -6, ln, 3, 2, c2, n=4, dx=4)],
                          rng.randint(2, 4), u(.5, 1), .5, "still"),
        "reeds": lambda: ("front", 0, [S("line", 0, 0, 1, u(5, 9), c, tone=tone, turn=rng.choice((-15, 0, 15)),
                                         n=rng.randint(2, 4), dx=2.0)], rng.randint(7, 12), 1.0, 1.0, "sways"),
        "rocks": lambda: ("front", 0, [S("blob", 0, 0, u(10, 18), u(5, 8), c, tone=-1)],
                          rng.randint(3, 6), 1.0, 1.0, "still"),
        "spikes": lambda: ("front", 0, [S("tri", 0, 0, u(5, 8), u(6, 10), c, tone=tone)],
                           rng.randint(5, 8), 1.0, .9, "still"),
    }
    name = rng.choice(("orb", "pools", "stones", "flock", "rocks") if size == "small" else sorted(figures))
    place, deep, shapes, copies, spread, loose, moves = figures[name]()
    return {"name": a_name(rng), "place": place, "x": 0.5 if copies > 2 else u(.15, .85), "deep": deep,
            "shapes": shapes, "copies": copies, "spread": spread, "loose": loose, "moves": moves}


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
    """The wall (open half the time), the floor (now and then water, rarely nothing) or the air (one of five)."""
    c = rng.choice(held)
    if where == "air":
        return rng.choice((
            {"shape": "flake", "colour": c, "tone": 2, "lit": False, "much": rng.uniform(.5, .9), "fall": .3,
             "drift": rng.uniform(-.2, .2), "sway": .6},                                            # snow
            {"shape": "streak", "colour": c, "tone": 1, "lit": False, "much": rng.uniform(.5, .8), "fall": 1.0,
             "drift": rng.uniform(-.3, .3), "sway": 0},                                             # rain
            {"shape": "dot", "colour": c, "tone": 1, "lit": True, "much": rng.uniform(.2, .4), "fall": -.2,
             "drift": .05, "sway": .8},                                                             # embers
            {"shape": "dot", "colour": c, "tone": 0, "lit": False, "much": rng.uniform(.2, .5), "fall": 0.0,
             "drift": .1, "sway": 1.0},                                                             # spores
            {"shape": "ring", "colour": c, "tone": 1, "lit": False, "much": rng.uniform(.1, .25), "fall": -.3,
             "drift": 0, "sway": .5}))                                                              # bubbles
    if where == "floor":
        patterns = [p for p in lang.ROOM_PATTERNS["floor"] if p != "void"] * 3 + ["void"]
        return {"colour": c, "tone": rng.randint(-1, 1), "pattern": rng.choice(patterns)}
    if rng.random() < .5:
        return {"kind": "wall", "colour": c, "tone": 0, "low": held[0], "low_tone": 0,
                "pattern": rng.choice(lang.ROOM_PATTERNS["wall"]), "horizon": 60}
    return {"kind": "open", "colour": c, "tone": rng.randint(-2, 1),
            "low": c if rng.random() < .33 else rng.choice(held), "low_tone": rng.randint(-1, 2), "pattern": "plain",
            "horizon": rng.randint(58, 76)}


def raw(what, rng, held, hosts=("body",), things=(), size=None):
    """Something to make, by chance, as its mind would have written it: unchecked. size is the making's; None is
    large."""
    group = lang.WHATS[what].group
    if group == lang.PARTS:
        return raw_part(rng, what, held, hosts)
    if group == lang.BODY:
        return raw_body(rng, held)
    if group == lang.THINGS:
        return raw_thing(rng, held, what[:-len("-thing")])
    if group == lang.ABILITIES:
        return raw_ability(rng, things)
    if group == lang.SCENE:
        return raw_scenery(rng, held, size or "large")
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
