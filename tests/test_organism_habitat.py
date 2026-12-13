"""The life and the mind of its surroundings: what it is offered to make of where it is, what that costs and what
becomes of it (organism/life.py), how it is kept, and what its mind is told and asked (organism/mind.py).

    .venv/bin/python -m unittest tests.test_organism_habitat

Nothing here calls Claude or touches your own organism.
"""

import json
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from organism import instinct, life, mind  # noqa: E402
from organism import language as lang  # noqa: E402
from organism.acts import Do  # noqa: E402
from tests.test_organism import NOON, Answers, a_mind, grown, make  # noqa: E402
from tests.test_organism_surroundings import old_save  # noqa: E402
from tests.test_organism_view import HELD, Home  # noqa: E402


def S(p, x, y, w, h, colour, lit=False, tone=0, turn=0, n=1, dx=0.0, dy=0.0, pts=()):
    """A shape as a mind writes it, every field filled."""
    return {"p": p, "x": x, "y": y, "w": w, "h": h, "colour": colour, "tone": tone, "lit": lit, "turn": turn, "n": n,
            "dx": dx, "dy": dy, "pts": list(pts)}


def SC(name, place, x, deep, shapes, copies=1, spread=0.0, loose=0.0, moves="still"):
    return {"name": name, "place": place, "x": x, "deep": deep, "shapes": shapes, "copies": copies, "spread": spread,
            "loose": loose, "moves": moves}


def TH(name, on, x, shapes, front=None, y=30.0, moves="still"):
    return {"name": name, "on": on, "x": x, "y": y, "shapes": shapes, "front": len(shapes) if front is None else front,
            "moves": moves}


def open_wall(colour, tone, low, low_tone, horizon):
    return {"kind": "open", "colour": colour, "tone": tone, "low": low, "low_tone": low_tone, "pattern": "plain",
            "horizon": horizon}


def air(shape, colour, tone, lit, much, fall, drift, sway):
    return {"shape": shape, "colour": colour, "tone": tone, "lit": lit, "much": much, "fall": fall, "drift": drift,
            "sway": sway}


# Three rooms as a mind would write them, one making at a time: (what, size, what it writes).
ROOMS = {
    "tide": (["ash", "blood", "ember", "rose", "teal", "ice", "soot", "bone"], [
        ("wall", "", open_wall("blood", 0, "ember", 1, 66)),
        ("floor", "", {"colour": "teal", "tone": 0, "pattern": "water"}),
        ("air", "", air("ring", "ice", 1, False, 0.15, -0.3, 0.2, 0.5)),
        ("scenery", "medium", SC("low sun", "sky", 0.72, 0.1, [S("ring", 0, 0, 34, 34, "rose"),
                                                               S("oval", 0, 5, 24, 24, "bone", True, 1)])),
        ("scenery", "medium", SC("far reef", "far", 0.5, 0.7, [S("ridge", 0, 0, 80, 8, "soot"),
                                                               S("tri", -20, 0, 14, 16, "soot", n=3, dx=10)],
                                 4, 1.0, 0.4)),
        ("scenery", "medium", SC("pools", "ground", 0.4, 0.3, [S("oval", 0, 0, 40, 4, "ice"),
                                                               S("ring", 8, 0.5, 12, 3, "bone")], 3, 0.7, 0.8)),
        ("scenery", "medium", SC("wet stones", "front", 0.5, 0.0, [S("blob", 0, 0, 18, 8, "soot"),
                                                                   S("oval", 3, 6, 3, 1.5, "bone", tone=1)],
                                 6, 1.0, 0.9)),
        ("feed-thing", "medium", TH("anemone", "floor", 0.3, [S("blob", 0, 0, 14, 5, "soot", tone=1),
                                                              S("line", -5.5, 5, 1.5, 11, "rose", n=6, dx=2.2),
                                                              S("oval", -5.5, 16, 2.5, 2.5, "ember", True, 1, n=6,
                                                                dx=2.2)], 3, moves="sways")),
        ("rest-thing", "medium", TH("shell", "floor", 0.62, [S("arc", 0, 0, 24, 12, "bone"),
                                                             S("oval", 0, 0, 18, 4, "rose", tone=1)], 1))]),
    "cave": (["ash", "soot", "ink", "dusk", "straw", "ember", "pearl", "umber"], [
        ("wall", "", open_wall("soot", -1, "ink", -1, 72)),
        ("floor", "", {"colour": "umber", "tone": -1, "pattern": "sand"}),
        ("air", "", air("dot", "straw", 1, True, 0.3, -0.05, 0.05, 1.0)),
        ("scenery", "large", SC("back of cave", "far", 0.5, 0.9, [S("ridge", 0, 0, 100, 22, "dusk", tone=-1)],
                                4, 1.0, 0.3)),
        ("scenery", "large", SC("roof", "top", 0.5, 0.0, [S("rect", 0, 0, 120, 5, "soot", tone=-1),
                                                          S("ridge", 0, 4, 60, 12, "soot", tone=-1, n=2, dx=60)],
                                4, 1.0, 0.0)),
        ("scenery", "large", SC("teeth", "top", 0.5, 0.0, [S("tri", 0, 0, 7, 16, "dusk", tone=-1),
                                                           S("tri", 5, 0, 4, 9, "soot", tone=1)], 12, 1.0, 1.0)),
        ("scenery", "large", SC("hanging lights", "top", 0.5, 0.0, [S("line", 0, 0, 1, 16, "pearl", tone=-2),
                                                                    S("drop", 0, 16, 5, 7, "straw", True, turn=180)],
                                9, 0.95, 0.8, "sways")),
        ("scenery", "medium", SC("floor teeth", "front", 0.5, 0.0, [S("tri", 0, 0, 7, 9, "soot", tone=1)],
                                 6, 1.0, 0.9)),
        ("light-thing", "medium", TH("glow pool", "floor", 0.68, [S("oval", 0, 0, 22, 4, "straw", True),
                                                                  S("drop", -5, 4, 3, 5, "straw", True, 1, n=3,
                                                                    dx=5)], 2, moves="flickers")),
        ("rest-thing", "small", TH("moss bed", "floor", 0.3, [S("dome", 0, 0, 14, 5, "dusk")], 1))]),
    "snow": (["ash", "pearl", "milk", "slate", "umber", "moss", "ice", "soot"], [
        ("wall", "", open_wall("slate", 1, "pearl", 0, 64)),
        ("floor", "", {"colour": "milk", "tone": 0, "pattern": "sand"}),
        ("air", "", air("flake", "milk", 2, False, 0.9, 0.35, -0.15, 0.6)),
        ("scenery", "large", SC("far hills", "far", 0.5, 1.0, [S("dome", 0, 0, 110, 14, "slate", tone=1)],
                                4, 1.0, 0.6)),
        ("scenery", "medium", SC("far wood", "far", 0.5, 0.5, [S("tri", -21, 0, 5, 9, "slate", tone=-1, n=8, dx=6)],
                                 6, 1.0, 0.8)),
        ("scenery", "medium", SC("drifts", "ground", 0.5, 0.4, [S("oval", 0, 0, 40, 3, "pearl")], 5, 1.0, 1.0)),
        ("scenery", "large", SC("dry grass", "front", 0.5, 0.0, [S("line", -3, 0, 1, 7, "umber", 1, turn=15, n=3,
                                                                   dx=3),
                                                                 S("line", -1.5, 0, 1, 4, "umber", turn=-15, n=2,
                                                                   dx=3)], 9, 1.0, 1.0, "sways")),
        ("plain-thing", "large", TH("the tree", "floor", 0.7, [S("line", 0, 0, 3, 24, "umber", tone=-1),
                                                               S("line", -5, 14, 1.5, 14, "umber", tone=-1, turn=45),
                                                               S("line", 5, 16, 1.5, 14, "umber", tone=-1, turn=-45),
                                                               S("blob", -7, 30, 9, 3, "milk", tone=1, n=3, dx=7),
                                                               S("poly", 12, 0, 10, 5, "milk",
                                                                 pts=(0, 0, 1, 0, 0.7, 0.6, 0.3, 1))], 5)),
        ("light-thing", "small", TH("lantern", "floor", 0.42, [S("line", 0, 0, 1, 9, "soot"),
                                                               S("oval", 0, 9, 4, 4, "ice", True, 1)], 2,
                                    moves="flickers"))])}

# What three seeds were born with before scenery and air could be made: the same seed is born the same.
BORN = {1: (["ash", "bone", "ochre"],
            {"eye": 0.72, "ear": 0.85, "mouth": 1.27, "leg": 1.0, "wing": 0.93, "tentacle": 1.3, "feeler": 1.45,
             "glow": 0.64, "tail": 1.28, "spike": 0.81, "lobe": 1.41, "body": 1.19, "rest-thing": 1.21,
             "feed-thing": 1.23, "light-thing": 0.69, "play-thing": 0.71, "plain-thing": 1.21, "ability": 1.04,
             "wall": 1.21, "floor": 1.38},
            {"stillness": 0.19, "inward": -0.75, "softness": -0.86, "dimness": -0.64, "one": -0.07}),
        4242: (["ash", "ice", "rose"],
               {"eye": 0.75, "ear": 1.03, "mouth": 1.25, "leg": 0.94, "wing": 0.82, "tentacle": 0.65, "feeler": 1.48,
                "glow": 0.89, "tail": 1.34, "spike": 0.9, "lobe": 1.14, "body": 1.33, "rest-thing": 0.67,
                "feed-thing": 0.92, "light-thing": 1.1, "play-thing": 1.14, "plain-thing": 0.81, "ability": 1.2,
                "wall": 0.72, "floor": 1.26},
               {"stillness": 0.67, "inward": -0.05, "softness": 0.22, "dimness": -0.5, "one": -0.9})}


class Writes(Answers):
    """The stand-in, set to make one making (make, size) and to write it down as raw."""

    def __call__(self, system, prompt, schema):
        ans = super().__call__(system, prompt, schema)
        if self.kind(schema) == "decide":
            ans["make"]["size"] = self.size
        return self.raw if self.kind(schema) == "write" else ans


def ready(o, t):
    """Free to make something now, with all the matter it can hold."""
    o.matter, o.energy, o.last_make, o.making = 100.0, 90.0, float("-inf"), None
    o.act = life.Act(Do.PULSE, t, 2.0)


def fullest(t=NOON):
    """As much as a body and a room may hold, all made long ago for a reason: 10 parts, 16 things (8 on the floor and
    8 on the wall), 12 pieces of scenery, 8 abilities, air and an open wall."""
    o = life.Organism(now=t - 99999, seed=4)
    o.colours = sorted(lang.COLOURS)[:8]
    rng, c = random.Random(4), o.colours

    def add(what, clean, held):
        o.serial += 1
        held.append(dict(clean, name=o._unique(clean.get("name", what)), id=f"m{o.serial}"))
        o.made.append({"id": f"m{o.serial}", "what": what, "name": held[-1]["name"], "size": "large", "paid": 20.0,
                       "at": t - 9000, "why": "to know what is near me in the dark", "moved_by": "restless",
                       "by": "its mind"})

    for kind in ("eye", "ear", "mouth", "leg", "wing", "tentacle", "feeler", "glow", "tail", "spike"):
        hosts = lang.hosts_of(o.parts)
        add(kind, lang.check_part(instinct.raw(kind, rng, c, hosts), kind, c, "large", hosts), o.parts)
    for i in range(16):
        on, use = ("floor", "wall")[i // 8], ("feed", "light", "play", "plain", "rest" if i < 8 else "plain")[i % 5]
        raw = dict(instinct.raw(f"{use}-thing", rng, c), on=on, x=0.06 + 0.12 * (i % 8))
        add(f"{use}-thing", lang.check_thing(raw, use, c), o.things)
    for _ in range(lang.MOST_SCENERY):
        add("scenery", lang.check_scenery(instinct.raw_scenery(rng, c), c), o.scenery)
    for _ in range(lang.MOST_ABILITIES):
        names = [x["name"] for x in o.things]
        add("ability", lang.check_ability(instinct.raw_ability(rng, names), names, True), o.abilities)
    o.wall = lang.check_paint({"kind": "open", "colour": "ash", "low": "bone", "horizon": 64}, "wall", c)
    o.floor = lang.check_paint({"colour": "clay", "pattern": "water"}, "floor", c)
    o.air = lang.check_paint({"shape": "flake", "colour": "bone", "much": 0.5}, "air", c)
    o.named("vessa", "a low slow thing that keeps to itself, and listens, and makes a place to be in", "more of it")
    ready(o, t)
    o._grants = None
    return o, t


class Offered(Home):
    def test_one_with_no_way_to_move_makes_scenery_anywhere_and_a_thing_only_beside_it(self):
        o, t = grown(4, whats=())
        self.assertFalse(o.grants()["speed"])
        piece = SC("far stone", "ground", 0.9, 0.5, [S("blob", 0, 0, 12, 6, "ash")])
        entry, t = make(o, t, "scenery", raw=piece)
        self.assertEqual(0.9, o.scenery[-1]["x"])
        entry, t = make(o, t, "plain-thing", raw=TH("far post", "floor", 0.9, [S("line", 0, 0, 2, 12, "ash")]))
        self.assertLessEqual(abs(o.things[-1]["x"] - o.x), life.NEAR + 1e-9)

    def test_scenery_and_air_are_always_offered_and_the_wall_and_floor_say_what_they_may_be(self):
        o, t = fullest()
        can = o.affordable(t)
        self.assertTrue({"scenery", "air", "wall", "floor"} <= set(can))
        self.assertEqual(set(lang.SIZES), set(can["scenery"]))
        self.assertIn("no wall at all", lang.WHATS["wall"].means)
        self.assertIn("water or nothing", lang.WHATS["floor"].means)


class Living(Home):
    def test_the_thirteenth_piece_fades_the_first_and_was_named_beforehand(self):
        o, t = grown(4, whats=("leg",))
        for i in range(lang.MOST_SCENERY):
            _, t = make(o, t, "scenery", raw=SC(f"stone {i}", "ground", 0.5, 0.5, [S("blob", 0, 0, 9, 4, "ash")]))
        first = o.scenery[0]
        paid = next(e["paid"] for e in o.made if e["id"] == first["id"])
        ready(o, t)
        self.assertIn(f"Your oldest, {first['name']}, will fade to make room, for half its matter back.",
                      mind.decide_prompt(o, t)[0])
        price = o.price("scenery", "small")
        self.assertEqual(lang.price("scenery", "small", lang.MOST_SCENERY, o.apt["scenery"]), price)
        self.assertTrue(o.begin_making("scenery", "small", "", "restless", t))
        self.assertTrue(o.finish_making(SC("new stone", "ground", 0.5, 0.5, [S("blob", 0, 0, 9, 4, "ash")]), t + 1))
        self.assertEqual(lang.MOST_SCENERY, len(o.scenery))
        self.assertNotIn(first["id"], [s["id"] for s in o.scenery])
        self.assertAlmostEqual(100.0 - price + lang.BACK * paid, o.matter)
        self.assertEqual(t + 1, next(e for e in o.made if e["id"] == first["id"])["unmade"])
        self.assertIn(f"Its {first['name']} faded to make room.", o.news)
        self.assertIn(f"your {first['name']} faded to make room", [w for _, w, _ in o.timeline(t + 2)])
        self.assertEqual(price, o.price("scenery", "small"))          # the next costs the same again

    def test_a_piece_that_cannot_be_named_fades_nothing(self):
        o, t = fullest()
        for th, name in zip(o.things, ["rock"] + [f"rock {n}" for n in life.NUMBERS]):     # every name it could have
            th["name"] = name
        before = (json.dumps(o.scenery), o.matter, json.dumps(o.made), list(o.news))
        self.assertTrue(o.begin_making("scenery", "small", "", "restless", t))
        self.assertIsNone(o.finish_making(SC("rock", "ground", 0.5, 0.5, [S("blob", 0, 0, 9, 4, "ash")]), t + 1))
        self.assertEqual(before[:3], (json.dumps(o.scenery), o.matter, json.dumps(o.made)))
        self.assertIn("it already has enough called rock", o.news[-1])
        self.assertFalse([n for n in o.news[len(before[3]):] if "faded" in n])

    def test_a_large_piece_costs_by_the_pieces_it_holds_and_a_thing_by_the_things(self):
        o, t = fullest()
        self.assertEqual(lang.price("scenery", "large", 12, o.apt["scenery"]), o.price("scenery", "large"))
        self.assertEqual(lang.price("plain-thing", "small", 16, o.apt["plain-thing"]), o.price("plain-thing"))
        self.assertTrue(o.unmake(o.scenery[0]["name"], t))
        self.assertEqual(lang.price("scenery", "large", 11, o.apt["scenery"]), o.price("scenery", "large"))
        self.assertEqual(32, lang.price("scenery", "large", 12))

    def test_a_second_air_takes_the_place_of_the_first(self):
        o, t = grown(4, whats=())
        o.colours = ["ash", "milk", "ice"]
        _, t = make(o, t, "air", raw=air("flake", "milk", 2, False, 0.9, 0.35, -0.15, 0.6))
        _, t = make(o, t, "air", raw=air("ring", "ice", 1, False, 0.15, -0.3, 0.2, 0.5))
        self.assertEqual(lang.check_paint(air("ring", "ice", 1, False, 0.15, -0.3, 0.2, 0.5), "air", o.colours), o.air)
        self.assertEqual(["air", "air"], [e["name"] for e in o.made])
        self.assertIn("It made its air anew.", [n.split(" (")[0] for n in o.news])

    def test_a_seed_is_born_with_the_colours_aptitudes_and_leanings_it_was_before(self):
        for seed, (colours, apt, leanings) in BORN.items():
            o = life.Organism(now=1e9, seed=seed)
            self.assertEqual(colours, o.colours)
            self.assertEqual(apt, {w: v for w, v in o.apt.items() if w not in lang.LATER})
            self.assertEqual(leanings, o.leanings)
            self.assertTrue(all(lang.APT[0] <= o.apt[w] <= lang.APT[1] for w in lang.LATER))

    def test_a_full_room_is_still_offered_a_thing_to_unmake(self):
        o, t = fullest()
        names = o.unmakeable(t)
        self.assertEqual(life.UNMAKE_TOLD, len(names))
        for held in (o.parts, o.things, o.scenery, o.abilities):
            self.assertTrue(any(m["name"] in names for m in held))
        self.assertTrue(o.unmake(next(n for n in names if o.thing(n)), t))

    def test_sixteen_things_called_thing_are_all_named(self):
        o, t = grown(4, whats=("leg",))
        for i in range(16):
            _, t = make(o, t, "plain-thing", raw=TH("thing", ("floor", "wall")[i // 8], 0.06 + 0.12 * (i % 8),
                                                    [S("rect", 0, 0, 6, 4, "ash")]))
        self.assertEqual(["thing"] + [f"thing {n}" for n in life.NUMBERS], [x["name"] for x in o.things])
        with self.assertRaises(ValueError):
            o._unique("thing")
        self.assertEqual("air two", o._unique("air"))

    def test_ten_feed_things_seep_as_three_do(self):
        def seeped(n):
            o = life.Organism(now=NOON, seed=1)
            o.things = [lang.check_thing(TH("tuft", "floor", 0.5, [S("blob", 0, 0, 6, 4, "ash")]), "feed", ["ash"])] * n
            o.matter = 0.0
            o.needs(600.0, NOON)
            return o.matter
        self.assertEqual(seeped(3), seeped(10))
        self.assertGreater(seeped(3), seeped(2))

    def test_play_on_five_play_things_in_a_row_is_halved_each_time(self):
        o = life.Organism(now=NOON, seed=1)
        toys = [dict(lang.check_thing(TH(f"toy {i}", "floor", 0.1 + 0.2 * i, [S("ring", 0, 0, 6, 6, "ash")]), "play",
                                      ["ash"]), id=f"x{i}") for i in range(5)]
        o.things, gained = toys, []
        for i, toy in enumerate(toys):
            o.ease = 0.0
            o._ended(life.Act(Do.USE, NOON + i, 6.0, thing=toy), NOON + i)
            gained.append(o.ease)
        self.assertEqual([life.PLAY / 2 ** i for i in range(5)], gained)

    def test_a_feed_thing_now_and_then_brings_a_colour_and_never_past_eight(self):
        tuft = dict(lang.check_thing(TH("tuft", "floor", 0.5, [S("blob", 0, 0, 6, 4, "ash")]), "feed", ["ash"]), id="f")
        took = 0
        for seed in range(400):
            o = life.Organism(now=NOON, seed=seed)
            o.things = [tuft]
            o._ended(life.Act(Do.USE, NOON, 5.0, thing=tuft), NOON)
            took += len(o.colours) == 4
            o._ended(life.Act(Do.USE, NOON + 10, 5.0, thing=tuft), NOON + 10)     # again soon: nothing more
            self.assertLessEqual(len(o.colours), 4)
        self.assertTrue(0.28 < took / 400 < 0.42, took)
        o.colours = sorted(lang.COLOURS)[:lang.MOST_COLOURS]
        for i in range(60):
            o._ended(life.Act(Do.USE, NOON + 999 * i, 5.0, thing=tuft), NOON + 999 * i)
        self.assertEqual(lang.MOST_COLOURS, len(o.colours))
        for seed in range(50):
            o = life.Organism(now=NOON, seed=seed)
            o._ended(life.Act(Do.USE, NOON, 5.0, thing=tuft), NOON)
            if len(o.colours) == 4:
                break
        self.assertIn(f"you took in {o.colours[-1]} at your tuft, a colour you did not hold",
                      " ".join(w for _, w, _ in o.timeline(NOON)))
        self.assertIn(f"It holds {o.colours[-1]} now.", o.news)


class Kept(Home):
    def test_a_file_that_says_too_much_loads_inside_the_bounds(self):
        o, t = fullest()
        d = json.loads(json.dumps(o.to_dict(t)))
        d["scenery"] = [dict(d["scenery"][i % 12], id=f"s{i}", shapes=d["scenery"][0]["shapes"] * 60)
                        for i in range(30)]
        d["things"] = [dict(d["things"][i % 16], id=f"t{i}") for i in range(40)]
        back = life.Organism.from_dict(d, t)
        self.assertEqual((16, lang.MOST_SCENERY), (len(back.things), len(back.scenery)))
        for s in back.scenery:
            self.assertLessEqual(len(s["shapes"]), lang.SHAPES["large"])
            self.assertEqual(s, dict(lang.check_scenery(s, back.colours), name=s["name"], id=s["id"]))
        self.assertEqual(len(set(m["name"] for m in back.things + back.scenery)), len(back.things + back.scenery))

    def test_air_is_kept_only_if_it_was_made(self):
        o, t = fullest()
        d = o.to_dict(t)
        self.assertEqual(o.air, life.Organism.from_dict(d, t).air)
        for clear in (dict(o.air, much=0.0), dict(o.air, much="lots"), dict(o.air, colour=""), "snow", None):
            self.assertEqual(lang.AIR0, life.Organism.from_dict(dict(d, air=clear), t).air, clear)
        self.assertEqual(lang.AIR0, life.Organism.from_dict({k: v for k, v in d.items() if k != "air"}, t).air)

    def test_a_thing_saved_as_air_keeps_its_name_and_what_is_done_at_it(self):
        o = life.Organism(now=NOON, seed=2)
        o.things.append(dict(lang.check_thing({"name": "air", "shapes": [{"p": "rect"}]}, "plain", o.colours),
                             name="air", id="m1"))
        ability = lang.check_ability(dict(instinct.raw_ability(random.Random(1), ["air"]), at="air"), ["air"], True)
        o.abilities.append(dict(ability, id="m2"))
        d = {k: v for k, v in json.loads(json.dumps(o.to_dict(NOON))).items() if k not in ("scenery", "air")}
        back = life.Organism.from_dict(d, NOON)
        self.assertEqual(("air", "air"), (back.things[0]["name"], back.abilities[0]["at"]))
        self.assertEqual("air two", back._unique("air"))   # a new making is never called air

    def test_an_old_save_loads_to_the_same_things_wall_and_floor(self):
        o = old_save(NOON)
        o.colours = list(HELD)
        d = {k: v for k, v in json.loads(json.dumps(o.to_dict(NOON))).items() if k not in ("scenery", "air")}
        back = life.Organism.from_dict(d, NOON)
        self.assertEqual((o.things, o.wall, o.floor), (back.things, back.wall, back.floor))
        self.assertEqual(([], lang.AIR0), (back.scenery, back.air))

    def test_an_old_save_is_kept_beside_the_new_one_once_and_only_once(self):
        path, before = (os.path.join(self.home, f) for f in ("organism.json", "organism.before-surroundings.json"))
        o = old_save(NOON)
        o.colours = list(HELD)
        d = {k: v for k, v in o.to_dict(NOON).items() if k not in ("scenery", "air")}
        with open(path, "w") as f:
            json.dump(d, f)
        old = open(path, "rb").read()
        o = life.load(NOON + 10)
        life.save(o, NOON + 10)
        self.assertEqual(old, open(before, "rb").read())
        self.assertIn("scenery", json.load(open(path)))
        o.matter = 3.0
        life.save(o, NOON + 20)
        life.save(life.load(NOON + 30), NOON + 30)
        self.assertEqual(old, open(before, "rb").read())
        self.assertFalse(os.path.exists(before + ".bak"))
        os.remove(before)
        life.save(life.load(NOON + 40), NOON + 40)                   # a file saved with surroundings is not copied
        self.assertFalse(os.path.exists(before))

    def test_who_it_is_names_only_the_last_eight_it_unmade(self):
        o, t = fullest()
        for i in range(10):
            o.made.append({"id": f"g{i}", "what": "scenery", "name": f"gone {i}", "size": "small", "paid": 8.0,
                           "at": t - 5000, "why": "", "moved_by": "", "by": "its mind", "unmade": t - 100})
        said = mind.who_prompt(o, t)
        self.assertNotIn("gone 1,", said)
        self.assertIn("gone 2, gone 3", said)
        self.assertIn("gone 9.", said)


class Told(Home):
    def test_the_scenery_form_offers_far_off_and_the_sky_only_with_no_wall(self):
        o, t = grown(4, whats=("leg",))
        ready(o, t)
        o.begin_making("scenery", "large", "", "restless", t)
        prompt, schema = mind.write_prompt(o, t)
        self.assertIn(mind.WRITE[lang.SCENE], prompt)
        place = schema["properties"]["place"]
        self.assertEqual(["top", "ground", "front"], place["enum"])
        self.assertIn("make your wall anew, open", place["description"])
        o.wall = lang.check_paint({"kind": "open", "colour": "ash"}, "wall", o.colours)
        self.assertEqual(list(lang.PLACES), mind.write_prompt(o, t)[1]["properties"]["place"]["enum"])

    def test_what_it_is_told_of_its_room(self):
        o, t = fullest()
        o.wall = {"colour": "clay", "pattern": "bands"}
        told = "\n".join(mind.what_i_am(o, t))
        self.assertIn("- its wall: clay, bands", told)
        self.assertIn("- its floor: clay, water", told)
        self.assertIn("- in the air: bone flakes, falling", told)
        far = next(s for s in o.scenery if s["place"] in ("far", "sky"))
        self.assertIn(f"{far['name']} {mind.PLACED[far['place']]} (hidden behind your wall)", told)
        for old in o.things[:-mind.FULL]:
            self.assertIn(f"- {mind.thing_words(o, old)}\n", told)              # older things: a short line
        o.wall = lang.check_paint({"kind": "open", "colour": "blood", "low": "ember"}, "wall", o.colours)
        told = "\n".join(mind.what_i_am(o, t))
        self.assertIn("- behind you: no wall. blood above, ember where the ground begins", told)
        self.assertNotIn("hidden behind", told)
        bare = life.Organism(now=NOON, seed=1)
        self.assertIn("Your room is bare", "\n".join(mind.what_i_am(bare, NOON)))
        bare.air = dict(o.air)
        self.assertNotIn("Your room is bare", "\n".join(mind.what_i_am(bare, NOON)))

    def test_the_fullest_organism_is_told_all_it_is_in_under_ten_thousand_characters(self):
        o, t = fullest()
        prompt, schema = mind.decide_prompt(o, t)
        self.assertLess(len(prompt), 10000)
        self.assertIn("There is no place left in your room for another thing", prompt)
        self.assertIn("Your room is yours to make into any place you like", mind.SYSTEM)


class Chance(Home):
    def test_with_no_mind_what_it_makes_by_chance_always_holds_and_can_be_seen(self):
        for seed in range(300):
            o, t = life.Organism(now=NOON, seed=seed), NOON
            for n in range(30):
                ready(o, t)
                self.assertTrue(o.by_chance(t, 1.0))
                what = o.making["what"]
                self.assertTrue(o.finish_making(o.making["raw"], t, by="instinct"), (seed, n, what))
                if what == "scenery" and o.wall.get("kind") != "open":           # a wall hides far and sky
                    self.assertIn(o.scenery[-1]["place"], ("top", "ground", "front"))
                if any(s["place"] in ("far", "sky") for s in o.scenery):           # so with them, no wall is made
                    self.assertEqual("open", o.wall.get("kind"), (seed, n, what))
                t += life.COOL + 1
            self.assertLessEqual(len(o.scenery), lang.MOST_SCENERY)

    def test_with_twelve_pieces_chance_never_makes_scenery(self):
        o, t = fullest()
        for i in range(200):
            ready(o, t)
            o.by_chance(t, 1.0)
            self.assertNotEqual("scenery", (o.making or {}).get("what"))

    def test_the_stand_in_writes_the_three_example_rooms_and_pays_what_was_listed(self):
        for name, (colours, makings) in ROOMS.items():
            o, t = grown(4, whats=("leg",))
            o.colours = list(colours)
            m, a = a_mind(o, cls=Writes)
            for what, size, raw in makings:
                ready(o, t)
                a.make, a.size, a.raw = what, size or "small", raw
                listed = o.affordable(t)[what][a.size]
                prompt, schema = mind.decide_prompt(o, t)
                m.offered = o.pressures(t)
                m._decided(a(mind.SYSTEM, prompt, schema), o, t, 1.0)
                m.step(o, t + 1)
                self.assertEqual(listed, o.made[-1]["paid"], (name, what))
                if what == "scenery":
                    self.assertIn(raw["place"], a.asked[-1][3]["properties"]["place"]["enum"])
                t += life.COOL + 1
            want = {"wall": None, "floor": None, "air": None, "things": [], "scenery": []}
            for what, size, raw in makings:
                group, clean = lang.check(what, raw, o.colours, size or "small")
                if group == lang.SCENE:
                    want["scenery"].append(clean)
                elif group == lang.THINGS:
                    want["things"].append(clean)
                else:
                    want[what] = clean
            self.assertEqual((want["wall"], want["floor"], want["air"]), (o.wall, o.floor, o.air), name)
            self.assertEqual(want["scenery"], [{k: v for k, v in s.items() if k != "id"} for s in o.scenery], name)
            self.assertEqual(want["things"], [{k: v for k, v in x.items() if k != "id"} for x in o.things], name)


if __name__ == "__main__":
    unittest.main()
