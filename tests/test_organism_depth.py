"""The floor has depth: the organism walks anywhere on it, toward the wall and away as well as across, and round
its things (organism/life.py); what is nearer is drawn in front and a little larger (organism/room.py).

    .venv/bin/python -m unittest tests.test_organism_depth

Nothing here calls Claude or touches your own organism: each test has a save folder of its own.
"""

import hashlib
import io
import json
import math
import os
import random
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageChops  # noqa: E402

from organism import body, instinct, life, mind, room  # noqa: E402
from organism import language as lang  # noqa: E402
from organism import main as screen  # noqa: E402
from organism.acts import Do  # noqa: E402
from tests.test_organism import make  # noqa: E402
from tests.test_organism_surroundings import old_aim  # noqa: E402
from tests.test_organism_view import HELD, NIGHT, NOON, Home, theirs  # noqa: E402

# Pinned from the code before the floor had depth (e0c05f6 and the fix on top of it), on 13 December 2026: a bare
# newborn, which cannot move, at noon and at night, fed two motes and not, at two sizes; and where theirs() without
# wings is after each tick of 1/15 s, walking along x from 0.3 to 0.9 until it stops (74 ticks).
BYTES = {("noon", 1500, False): "d9cc39cab3600bc5878d31800612675a95706e2a1c8b1023f586e4778801ac4d",
         ("noon", 1500, True): "1adf400d4b00bdfb47437e001beec68ba48a1cd5f7b45e7011f818208759ea41",
         ("noon", 600, False): "5de7addfef0b3d24620ee2a9e28cc19a89ce760e0397f92b0240a1fa8197930c",
         ("noon", 600, True): "7e719eeed8c80c92e0b1f58f964a33a6e72a9debad2f31845170afd9b2db9131",
         ("night", 1500, False): "ba43ac3f3eacfbb44b6ae005e04adf906755cc9de57c506f9c6e6bd5cac89fe3",
         ("night", 1500, True): "2ba2bf2f1191bfe6ff04c0d32fb5f65976abd31157e0e90b38cd167aa4572e68",
         ("night", 600, False): "eb839bde159fb95d718beb3c0bcd6ddf77c146b808edf75669ad568fee95f764",
         ("night", 600, True): "97e06b1ec2b67794c6bb54bbc43a0e5cabd7625211d55eda8ca76116f9f97757"}
# The same newborn with a thing that is all in front of it (front 0), which has no shadow, as it never had.
BOWL = {"name": "bowl", "on": "floor", "x": 0.44, "front": 0,
        "shapes": [{"p": "dome", "x": 0, "y": 0, "w": 10, "h": 5, "colour": "bone", "tone": 1, "turn": 180},
                   {"p": "oval", "x": 0, "y": 4, "w": 5, "h": 3, "colour": "straw", "lit": True, "tone": 2}]}
BOWLED = {("noon", 1500): "674faa16904b5f9ef89cbaddebc3020ed5cf055f8ae2b9b700f88324a499c2ec",
          ("noon", 600): "fb52c9b0ccdd057c86fc442d2364c6a58c5401f940ce28c2a09fadee471ba0e8",
          ("night", 1500): "9e7839e510c08f4867a2eaac735c2f91a2841fbc7b9add23890e3be4b5bf9d70",
          ("night", 600): "e55865f0c5dc8cb13d73df823e42f4b05c0baf3057e7d08146bf2230dacef8ca"}
XS = [0.303466666667, 0.309013333333, 0.315808, 0.323351466667, 0.331344213333, 0.339606528, 0.348030583467,
      0.356551683413, 0.365131010048, 0.373745272695, 0.382380496951, 0.39102829817, 0.399683645569, 0.408343520675,
      0.417006112405, 0.42567033411, 0.434335533799, 0.443001320279, 0.451667458834, 0.460333808634, 0.46900028518,
      0.477666837775, 0.486333435998, 0.495000061599, 0.503666703626, 0.512333355509, 0.521000013305, 0.52966667465,
      0.538333338123, 0.547000002874, 0.555666668391, 0.564333334368, 0.573000000621, 0.581666667039, 0.590333333557,
      0.599000000134, 0.607666666747, 0.616333333382, 0.625000000029, 0.633666666684, 0.642333333344, 0.651000000006,
      0.65966666667, 0.668333333336, 0.677000000001, 0.685666666667, 0.694333333334, 0.703, 0.711666666667,
      0.720333333333, 0.729, 0.737666666667, 0.746333333333, 0.755, 0.763666666667, 0.772333333333, 0.781,
      0.789666666667, 0.798333333333, 0.807, 0.815666666667, 0.824333333333, 0.833, 0.841666666667, 0.850333333333,
      0.859, 0.86748, 0.8751696, 0.881769792, 0.88718832384, 0.891464377037, 0.894712858792, 0.897195281178,
      0.899218067944]
POST = [{"p": "rect", "x": 0, "y": 0, "w": 6, "h": 40, "colour": "plum"}]
BED = [{"p": "rect", "x": 0, "y": 0, "w": 30, "h": 5, "colour": "plum"}]
BIG = {"form": "block", "w": 30, "h": 34}          # a body tall enough to cover what stands behind it


def floor_thing(name, x, z, shapes=POST, use="plain"):
    raw = {"name": name, "on": "floor", "x": x, "z": z, "shapes": shapes}
    return dict(lang.check_thing(raw, use, HELD, "large"), id=f"t-{name}")


def walker(now=NOON, big=False):
    """One that can move: theirs() without its wings, so it walks."""
    o = theirs(now)
    o.parts = [p for p in o.parts if p["kind"] != "wing"]
    if big:
        o.body = lang.check_body(BIG, HELD, "large")
    o._grants = None
    return o


def still(now=NOON, big=False):
    """One that cannot move, standing still."""
    o = life.Organism(now=now, seed=1)
    if big:
        o.body = lang.check_body(BIG, HELD, "large")
    o.act = life.Act(Do.PULSE, now - 0.5, 4.0)
    return o


def grown_room(now=NOON):
    """A grown room: one that walks, five things on the floor at several depths and two on the wall."""
    o = walker(now)
    o.wall = lang.check_paint({"colour": "sky", "pattern": "panel"}, "wall", HELD)
    o.floor = lang.check_paint({"colour": "plum", "pattern": "planks"}, "floor", HELD)
    bed = [{"p": "rect", "x": 0, "y": 0, "w": 30, "h": 5, "colour": "plum"},
           {"p": "oval", "x": 6, "y": 5, "w": 12, "h": 4, "colour": "bone"}]
    lamp = [{"p": "line", "x": 0, "y": 0, "w": 2, "h": 30, "colour": "ash"},
            {"p": "dome", "x": 0, "y": 28, "w": 12, "h": 6, "colour": "straw", "lit": True}]
    ball = [{"p": "oval", "x": 0, "y": 0, "w": 7, "h": 7, "colour": "straw"}]
    plant = [{"p": "rect", "x": 0, "y": 0, "w": 8, "h": 8, "colour": "ice"},
             {"p": "blob", "x": 0, "y": 8, "w": 16, "h": 20, "colour": "sky"}]
    o.things = [floor_thing("bed", 0.2, 0.3, bed, "rest"), floor_thing("lamp", 0.78, 0.15, lamp, "light"),
                floor_thing("ball", 0.5, 0.9, ball, "play"), floor_thing("trough", 0.62, 0.55, bed, "feed"),
                floor_thing("plant", 0.38, 0.6, plant),
                dict(lang.check_thing({"name": "frame", "on": "wall", "x": 0.45, "y": 42, "shapes": POST[:1]},
                                      "plain", HELD, "large"), id="w1")]
    return o


def walk(o, x, z, now, ticks=600, dt=1 / 15, each=None):
    """Set it off to (x, z) and tick it with the game's own code until it stops there; returns the time."""
    o.choose = lambda now: None                         # so that, there, it stays there
    o._set_off(x, z)
    o.start(Do.WANDER, now)
    for _ in range(ticks):
        now += dt
        o.tick(now, dt)
        if each:
            each(now)
        if o.to is None:
            break
    return now


def inside(o, slack=1e-6):
    """Whether its middle is inside what stands on the floor."""
    return any(b[0] + slack < o.x < b[1] - slack and b[2] + slack < o.z < b[3] - slack for b in o.blocks())


class Floor(unittest.TestCase):
    def test_feet_stand_back_at_the_wall_on_ground_on_the_old_line_and_front_at_the_front(self):
        for back in (64.0, 79.0, 67.7):
            self.assertEqual(room.GROUND, room.feet(lang.LINE, back))
            self.assertEqual(back, room.feet(0.0, back))
        self.assertEqual(room.FRONT, room.feet(1.0))
        lines = [room.feet(i / 100) for i in range(101)]
        self.assertTrue(all(a < b for a, b in zip(lines, lines[1:])))

    def test_nearer_is_drawn_larger_in_five_steps_and_the_old_line_as_it_was(self):
        sizes = [room.size(i / 100) for i in range(101)]
        self.assertEqual({0.7, 0.8, 0.9, 1.0, 1.1}, {round(s, 9) for s in sizes})
        self.assertEqual(1.0, room.size(lang.LINE))
        for i, (a, b) in enumerate(zip(sizes, sizes[1:])):            # it steps only where STEPS says
            if a != b:
                self.assertTrue(any(i / 100 < s <= (i + 1) / 100 for s in room.STEPS), i)
        with mock.patch.object(room, "SCALED", False):
            self.assertEqual({1.0}, {room.size(i / 100) for i in range(101)})


class Saving(Home):
    def test_an_old_save_stands_on_the_line_and_a_new_one_where_it_was(self):
        o = walker()
        o.z = 0.37
        o.motes = [{"x": 0.5, "colour": "ash", "at": NOON, "worth": 1.0}]
        d = json.loads(json.dumps(o.to_dict(NOON)))
        back = life.Organism.from_dict(d, NOON)
        self.assertEqual(0.37, back.z)
        self.assertEqual(0.37, back.motes[0]["z"])                     # a saved mote with no z lies where it is
        del d["z"]
        self.assertEqual(lang.LINE, life.Organism.from_dict(d, NOON).z)
        for bad, want in ((None, lang.LINE), ("x", lang.LINE), (float("nan"), lang.LINE), (5, 1.0), (-1, 0.0)):
            self.assertEqual(want, life.Organism.from_dict(dict(d, z=bad), NOON).z, bad)

    def test_a_thing_is_as_it_was_on_the_line_and_the_making_form_has_no_depth(self):
        raw = {"name": "tuft", "on": "floor", "x": 0.6, "shapes": POST}
        old = lang.check_thing(raw, "plain", HELD, "large")
        self.assertNotIn("z", old)
        self.assertEqual(json.dumps(old), json.dumps(lang.check_thing(dict(raw, z=lang.LINE), "plain", HELD)))
        self.assertEqual(0.3, lang.check_thing(dict(raw, z=0.3), "plain", HELD)["z"])
        self.assertNotIn("z", lang.check_thing(dict(raw, on="wall", z=0.3), "plain", HELD))
        self.assertNotIn("z", lang.place({"on": "floor", "x": 0.5, "z": 0.74}, []))
        self.assertEqual(0.3, lang.place({"on": "floor", "x": 0.5, "z": 0.31}, [])["z"])
        free = lang.spots("floor", [])
        self.assertTrue(all(len(p) == 2 for p in free))
        self.assertIn((0.5, 0.0), free)
        self.assertIn((0.5, lang.LINE), free)
        for sides in (("floor", "wall"), ("floor",), ("wall",)):
            self.assertNotIn("z", lang.thing_schema(HELD, "large", sides=sides)["properties"], sides)


class Walking(Home):
    def test_along_x_alone_it_moves_exactly_as_before(self):
        o = walker()
        o.start(Do.WANDER, NOON)
        o.choose = lambda now: None
        o.x, o.to, o.v = 0.3, 0.9, 0.0
        xs = []
        for i in range(200):
            o.tick(NOON + (i + 1) / 15, 1 / 15)
            xs.append(round(o.x, 12))
            if o.to is None:
                break
        self.assertEqual(XS, xs)                                        # setting off, going and arriving
        self.assertEqual(lang.LINE, o.z)
        self.assertIsNone(o.toz)

    def test_a_wander_picks_a_depth_and_gets_there_exactly(self):
        o = walker()
        o.choose = lambda now: None
        self.assertTrue(o._behave(Do.WANDER, "here", NOON, "itself"))
        self.assertIsNotNone(o.toz)
        toz, now = o.toz, NOON
        for _ in range(900):
            now += 1 / 15
            o.tick(now, 1 / 15)
            if o.to is None:
                break
        self.assertIsNone(o.to)
        self.assertEqual(toz, o.z)

    def test_straight_toward_the_wall_it_keeps_its_face_and_its_pace(self):
        o = walker()
        o.x, o.z, o.face = 0.5, 0.9, 1
        speed, seen = o.grants()["speed"], []

        def each(now):
            seen.append((o.face, o.at()))

        walk(o, 0.5, 0.0, NOON, each=each)
        self.assertEqual({1}, {f for f, _ in seen})
        self.assertEqual(0.0, o.z)
        for (_, p), (_, q) in zip(seen, seen[1:]):
            self.assertLessEqual(lang.apart(p, q) * 15, speed + 1e-9)

    def test_it_goes_round_a_thing_and_never_through_it(self):
        o = walker()
        o.things = [floor_thing("post", 0.5, 0.5)]
        box = o.blocks()[0]
        a, b = (0.5, 0.2), (0.5, 0.8)
        self.assertIsNotNone(life._crosses(a, b, box))
        way = o._route(a, b)
        self.assertGreater(len(way), 1)
        for p, q in zip([a] + way, way):
            self.assertIsNone(life._crosses(p, q, box), (p, q))
        o.x, o.z = a
        walk(o, *b, NOON, each=lambda now: self.assertFalse(inside(o), o.at()))
        self.assertAlmostEqual(b[0], o.x, delta=1e-3)                   # across, as near as it ever came
        self.assertEqual(b[1], o.z)                                     # in depth, exactly

    def test_by_chance_it_walks_the_whole_floor_and_never_through_its_things(self):
        o = grown_room()
        o.energy = 90.0
        boxes, now, xs, zs, act, deeper = o.blocks(), NOON, [], [], None, 0.0
        for _ in range(40 * 60 * 15):
            now += 1 / 15
            o.tick(now, 1 / 15)
            xs.append(o.x), zs.append(o.z)
            if o.moving():
                self.assertFalse(any(life._inside(o.at(), b) for b in boxes), o.at())
            if o.act is not act and o.act.name == Do.WANDER:          # a wander of its own goes deeper or nearer
                end = (o.way or [(o.to, o.toz)])[-1]
                deeper, act = max(deeper, abs(end[1] - o.z)), o.act
        self.assertGreater(deeper, 0.3)
        self.assertLessEqual(min(zs), 0.0)
        self.assertGreaterEqual(max(zs), 0.9)
        self.assertLessEqual(min(xs), 0.1)
        self.assertGreaterEqual(max(xs), 0.9)

    def test_what_it_is_fed_lands_near_it_in_front_or_behind_and_never_in_a_thing(self):
        o = grown_room()
        o.x, o.z = 0.5, 0.45
        zs = []
        for i in range(40):
            o.feed(NOON + i * 30)
            m = o.motes[-1]
            zs.append(m["z"])
            self.assertLessEqual(abs(m["z"] - o.z), 0.5 + 1e-9)
            self.assertFalse(any(life._inside((m["x"], m["z"]), b) for b in o.blocks()), m)
        self.assertGreater(max(abs(z - o.z) for z in zs), 0.1)

    def test_in_a_crowded_room_what_it_is_fed_and_where_it_wanders_are_never_in_a_thing(self):
        bad, total = 0, 0
        for seed in range(30):
            rng = random.Random(seed)
            o = walker()
            o.body = lang.check_body({"form": "block", "w": rng.choice([12, 24, 44]), "h": 20}, HELD, "large")
            things = []
            for i in range(16):
                raw = dict(instinct.raw("rest-thing", rng, list(HELD), ("body",), [t["name"] for t in things]),
                           on="floor", x=rng.uniform(0.06, 0.94), z=rng.choice([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]))
                try:
                    things.append(dict(lang.place(lang.check_thing(raw, "rest", HELD, "large"), things), id=f"t{i}"))
                except ValueError:
                    break
            o.things = things
            boxes = o.blocks()
            for _ in range(40):
                o.x, o.z = rng.uniform(0.06, 0.94), rng.uniform(0, 1)
                o.feed(NOON)
                m = o.motes[-1]
                for p in (o._wander_to(), (m["x"], m["z"])):
                    total += 1
                    bad += any(life._inside(p, b) for b in boxes)
        self.assertEqual(2400, total)
        self.assertEqual(0, bad)

    def test_one_that_cannot_move_reaches_only_what_is_near_it_on_the_floor(self):
        o = still()
        o.things = [floor_thing("far", o.x, 0.0)]
        self.assertFalse(o.can_reach(o.things[0]))
        o.motes = [{"x": o.x, "z": lang.LINE - 0.3, "colour": "ash", "at": NOON - 5, "worth": 1.0}]
        self.assertIsNone(o._mote(NOON))
        o.motes[0]["z"] = lang.LINE
        self.assertIsNotNone(o._mote(NOON))

    def test_it_uses_a_thing_on_the_wall_from_against_the_wall(self):
        o = walker()
        o.things = [dict(lang.check_thing({"name": "frame", "on": "wall", "x": 0.3, "shapes": POST}, "plain", HELD),
                         id="w1")]
        self.assertTrue(o._behave(Do.USE, "frame", NOON, "its mind"))
        self.assertEqual(Do.GO, o.act.name)
        self.assertEqual(0.0, o.toz)

    def test_it_uses_a_thing_on_the_wall_behind_a_thing_on_the_floor_from_in_front_and_never_inside_it(self):
        o = walker()
        frame = dict(lang.check_thing({"name": "frame", "on": "wall", "x": 0.28, "shapes": POST}, "plain", HELD),
                     id="w1")
        crate = floor_thing("crate", 0.3, 0.1)
        o.things = [frame, crate]
        box = o.blocks()[0]
        self.assertTrue(life._inside((0.28, 0.0), box))                 # under the frame, against the wall, is in it
        x, z = o._use_spot(frame)
        self.assertFalse(life._inside((x, z), box))
        self.assertGreater(z, box[3])                                   # in front of the crate
        o.x, o.z = 0.3, 0.6
        o.choose = lambda now: None
        self.assertTrue(o._behave(Do.USE, "frame", NOON, "its mind"))
        now = NOON
        for _ in range(600):
            now += 1 / 15
            o.tick(now, 1 / 15)
            self.assertFalse(inside(o), o.at())
            if o.act.name != Do.GO:
                break
        self.assertEqual(Do.USE, o.act.name)
        self.assertAlmostEqual(x, o.x, delta=2e-3)
        self.assertEqual(z, o.z)
        walk(o, 0.3, 0.0, now, each=lambda now: self.assertFalse(inside(o), o.at()))     # and away, round it

    def test_a_broad_body_uses_a_thing_beside_a_wide_one_without_standing_in_the_wide_one(self):
        o = walker()
        o.body = lang.check_body({"form": "block", "w": 44, "h": 20}, HELD, "large")
        bed = [{"p": "rect", "x": 0, "y": 0, "w": 30, "h": 5, "colour": "plum"}]
        a, b = floor_thing("rug", 0.4, 0.7, bed, "play"), floor_thing("mat", 0.52, 0.75, bed, "play")
        self.assertIn((0.52, 0.75), lang.spots("floor", [a]))
        o.things = [a, b]
        self.assertTrue(life._inside((0.4, 0.7), o.blocks()[1]))        # the rug's own spot is in the mat
        spot = o._use_spot(a)
        self.assertFalse(any(life._inside(spot, box) for box in o.blocks()), spot)
        self.assertEqual((0.52, 0.75), o._use_spot(b))                  # its own box never moves it
        o.x, o.z = 0.9, 0.95
        o.choose = lambda now: None
        self.assertTrue(o._behave(Do.USE, "rug", NOON, "its mind"))
        now = NOON
        for _ in range(900):
            now += 1 / 15
            o.tick(now, 1 / 15)
            self.assertFalse(inside(o), o.at())
            if o.act.name != Do.GO:
                break
        self.assertAlmostEqual(spot[0], o.x, delta=2e-3)                # across, as near as it ever comes
        self.assertEqual(spot[1], o.z)

    def test_a_way_to_a_place_inside_a_thing_ends_beside_it_and_not_in_it(self):
        o = walker()
        o.things = [floor_thing("post", 0.5, 0.5)]
        box = o.blocks()[0]
        b = ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
        way = o._route((0.5, 0.95), b)
        self.assertFalse(life._inside(way[-1], box), way)
        for p, q in zip([(0.5, 0.95)] + way, way):
            self.assertIsNone(life._crosses(p, q, box), (p, q))

    def test_a_way_to_a_place_between_a_thing_and_the_wall_goes_round_the_thing_not_through_it(self):
        o = walker()
        o.things = [floor_thing("lamp", 0.78, 0.15, BED)]
        box = o.blocks()[0]
        b = (0.78, 0.0)
        self.assertFalse(life._inside(b, box))                         # behind it, against the wall
        self.assertGreater(box[2], 0)
        way = o._route((0.38, 0.2), b)
        for p, q in zip([(0.38, 0.2)] + way, way):
            self.assertIsNone(life._crosses(p, q, box), (p, q))
        self.assertEqual(b, way[-1])                                    # along the wall, behind it

    def test_wedged_between_two_things_it_slips_out_along_the_gap_and_never_through_either(self):
        o = walker()
        o.things = [floor_thing("bench", 0.5, 0.6, BED), floor_thing("tub", 0.5, 0.75, BED)]
        boxes = o.blocks()
        a = (0.5, (boxes[0][3] + boxes[1][2]) / 2)                    # in the gap between them
        self.assertFalse(any(life._inside(a, box) for box in boxes))
        for b in ((0.5, 0.95), (0.5, 0.2)):
            way = o._route(a, b)
            for p, q in zip([a] + way, way):
                self.assertTrue(all(life._crosses(p, q, box) is None for box in boxes), (b, p, q))

    def test_a_way_found_before_the_picture_drew_its_things_broader_is_found_again(self):
        o = walker(big=True)
        o.things = [floor_thing("post", 0.5, 0.5)]
        o.x, o.z = 0.3, 0.9
        o.choose = lambda now: None
        o._set_off(0.62, 0.2)                                           # before any frame: ROOM_U units a share
        o.start(Do.WANDER, NOON)
        drawn(o, 200, 260)                                              # a narrow room draws the post broader
        box = o.blocks()[0]
        o.tick(NOON + 1 / 15, 1 / 15)
        way = [o.at(), (o.to, o.toz)] + o.way
        self.assertEqual(o._units, o._planned)
        for p, q in zip(way, way[1:]):
            self.assertIsNone(life._crosses(p, q, box), (p, q))
        walk(o, 0.62, 0.2, NOON + 1 / 15, each=lambda now: self.assertFalse(inside(o), o.at()))
        self.assertEqual(0.2, o.z)

    def test_its_boxes_are_as_broad_as_the_last_frame_drew_things_and_its_body_kept_in(self):
        o = walker(big=True)
        o.things = [floor_thing("post", 0.2, 0.3), floor_thing("tub", 0.8, 0.9, BED)]
        before = o.blocks()                                             # no frame yet: ROOM_U units a share
        w, h = 200, 260                                                 # a narrow room, as with the log beside it
        drawn(o, w, h)
        units, kept = o._units
        self.assertLess(units, 60)
        self.assertGreater(kept, 0)                                     # a broad body is kept in from the ends
        k = h / 100
        for t, box, old in zip(o.things, o.blocks(), before):
            half = (max(max(-e[0], e[1]) for e in map(lang.extent, t["shapes"])) + 0.7 * o.body["w"] / 2)
            half *= k * room.size(lang.z_of(t))
            self.assertAlmostEqual(room._x(t["x"], w, k) - half, room.stands(o, w, k, box[0]), delta=1e-6)
            self.assertAlmostEqual(room._x(t["x"], w, k) + half, room.stands(o, w, k, box[1]), delta=1e-6)
            self.assertGreater(box[1] - box[0], old[1] - old[0])

    def test_a_thing_it_makes_stands_as_deep_as_it_stood(self):
        o = walker()
        o.colours = list(HELD)
        o.z = 0.2
        raw = dict(instinct.raw("play-thing", random.Random(3), o.colours, ("body",), []), on="floor")
        entry, _ = make(o, NOON, "play-thing", raw=raw)
        self.assertTrue(entry)
        self.assertAlmostEqual(0.2, lang.z_of(o.things[-1]), delta=0.1)
        o = life.Organism(now=NOON, seed=1)                 # a newborn that never moved
        raw = dict(instinct.raw("play-thing", random.Random(3), o.colours, ("body",), []), on="floor")
        entry, _ = make(o, NOON, "play-thing", raw=raw)
        self.assertTrue(entry)
        self.assertEqual("floor", o.things[-1]["on"])
        self.assertNotIn("z", o.things[-1])

    def test_it_is_told_when_a_thing_is_nearer_the_wall_or_the_front(self):
        o = theirs()
        wall = floor_thing("stool", 0.8, 0.0)
        here = floor_thing("mat", o.x, lang.LINE)
        self.assertIn(", nearer the wall", mind.thing_words(o, wall))
        self.assertIn("right where you are", mind.thing_words(o, here))
        self.assertNotIn("right where you are", mind.thing_words(o, floor_thing("deep", o.x, 0.0)))
        self.assertIn(", nearer the front", mind.thing_words(dict_z(o, 0.1), floor_thing("near", 0.8, 0.9)))
        o.x, o.z, o.face = 0.5, 0.75, 1
        for z, side in ((0.5, "wall"), (0.0, "wall")):                  # straight toward the wall is not behind it
            words = mind.thing_words(o, floor_thing("stool", 0.5, z))
            self.assertIn(f"toward the {side} from you", words)
            self.assertNotIn("behind", words)
        o.z = 0.0
        self.assertIn("toward the front from you", mind.thing_words(o, floor_thing("stool", 0.52, 0.9)))


def dict_z(o, z):
    o.z = z
    return o


def drawn(o, w=600, h=300, now=NOON, t=NOON, without_body=False):
    """The room drawn small at a fixed size, so the view is held: (picture, k)."""
    if without_body:
        real = body.draw

        def none(spec, pose, ppu, against=None):
            layer, anchors = real(spec, pose, ppu, against)
            return Image.new("RGBA", layer.size), anchors

        with mock.patch.object(body, "draw", none):
            return room._frame(o, now, t, w, h, h), h / 100
    return room._frame(o, now, t, w, h, h), h / 100


def body_box(o, **kw):
    """Where its body is drawn: what is gone from the picture when it is not."""
    return ImageChops.difference(drawn(o, **kw)[0], drawn(o, without_body=True, **kw)[0]).getbbox()


class Drawing(Home):
    def test_what_is_nearer_is_drawn_over_what_is_further(self):
        o = still(big=True)
        o.things = [floor_thing("post", 0.5, lang.LINE)]
        o.x = 0.5
        im, k = drawn(o)
        fx, fy = room.thing_foot(o.things[0], 600, k, 0.0, room.hangs(o.wall), room.BACK)
        mid = (round(fx), round(fy - 20 * k))
        plum = lang.rgb("plum")
        o.z = 0.4
        self.assertEqual(plum, drawn(o)[0].getpixel(mid))               # behind the post
        o.z = 1.0
        self.assertNotEqual(plum, drawn(o)[0].getpixel(mid))            # in front of it

    def test_by_the_wall_it_is_drawn_at_seven_tenths_its_size_on_the_line(self):
        o = still()
        line = body_box(o, w=900, h=600)
        o.z = 0.0
        wall = body_box(o, w=900, h=600)
        self.assertAlmostEqual(0.7 * (line[3] - line[1]), wall[3] - wall[1], delta=2)

    def test_scenery_on_the_ground_nearer_than_it_is_drawn_over_it_and_never_in_a_room_made_before(self):
        bush = lang.check_scenery({"name": "bush", "place": "ground", "x": 0.5, "deep": 0.5,
                                   "shapes": [{"p": "blob", "x": 0, "y": 0, "w": 40, "h": 24, "colour": "ice"}]},
                                  HELD)
        o = still(big=True)
        o.wall = lang.check_paint({"kind": "open", "colour": "plum", "low": "ice", "horizon": 64}, "wall", HELD)
        o.x, o.z = 0.5, 0.1
        o.scenery = []
        plain, plain_bare = drawn(o)[0], drawn(o, without_body=True)[0]
        o.scenery = [bush]
        both, both_bare = drawn(o)[0], drawn(o, without_body=True)[0]
        its = ImageChops.difference(plain, plain_bare).convert("L").point(lambda v: 255 if v else 0)
        same = ImageChops.difference(both, both_bare).convert("L").point(lambda v: 0 if v else 255)
        covered = sum(ImageChops.multiply(its, same).histogram()[255:])
        self.assertGreater(covered, 100)                                # bush pixels over its body
        stones = lang.check_scenery({"name": "stones", "place": "ground", "x": 0.5, "deep": 0.0, "copies": 4,
                                     "spread": 1, "loose": 1, "shapes": [{"p": "oval", "x": 0, "y": 0, "w": 6,
                                                                          "h": 3, "colour": "ash"}]}, HELD)
        o.scenery, o.z = [bush, stones], lang.LINE
        o.things = [floor_thing("post", 0.3, lang.LINE)]
        real, only = room.paste_piece, []

        def paste(*a, **kw):
            only.append(kw.get("copies"))
            return real(*a, **kw)

        with mock.patch.object(room, "paste_piece", paste):
            for h in (282, 300, 333):
                drawn(o, w=2 * h, h=h)
        self.assertEqual({None}, set(only))

    def test_walking_past_a_thing_all_in_front_it_is_drawn_over_it_and_on_its_line_behind_it(self):
        o = still(big=True)
        o.x = 0.44
        o.things = [dict(lang.check_thing(BOWL, "plain", HELD, "large"), id="m1")]

        def covered():
            bare = drawn(o, without_body=True)[0]
            things, o.things = o.things, []
            its = ImageChops.difference(drawn(o)[0], drawn(o, without_body=True)[0])
            o.things = things
            its = its.convert("L").point(lambda v: 255 if v else 0)
            same = ImageChops.difference(drawn(o)[0], bare).convert("L").point(lambda v: 0 if v else 255)
            return sum(ImageChops.multiply(its, same).histogram()[255:])

        self.assertGreater(covered(), 20)                               # on its line the bowl is over its body
        for z in (0.82, 0.68):                                          # off it, only feet decide
            o.z = z
            self.assertEqual(0 if z > lang.LINE else covered(), covered(), z)
        o.z = 0.82
        self.assertEqual(0, covered())
        real = body.draw

        def aloft(spec, pose, ppu, against=None):                       # up in the air, over the bowl's line
            layer, anchors = real(spec, pose, ppu, against)
            return layer, dict(anchors, lift=room.ALOFT + 1)

        o.z = lang.LINE
        with mock.patch.object(body, "draw", aloft):
            self.assertEqual(0, covered())
        bowl = o.things[0]
        self.assertTrue(room._at(o, bowl))
        self.assertTrue(room._at(o, bowl, lift=room.ALOFT))
        self.assertFalse(room._at(o, bowl, lift=room.ALOFT + 1))      # flying over it, it is not at it
        o.z = lang.LINE + 0.05
        self.assertFalse(room._at(o, bowl))

    def test_what_it_was_fed_lies_where_it_fell_and_is_hidden_by_it_in_front(self):
        o = still(big=True)
        o.x, o.z = 0.5, 0.9
        o.motes = [{"x": 0.5, "z": 0.4, "colour": "straw", "at": NOON - 5, "worth": 1.0}]
        fed = drawn(o)[0]
        o.motes = []
        self.assertEqual(fed.tobytes(), drawn(o)[0].tobytes())          # under its body
        o.motes = [{"x": 0.5, "z": 0.4, "colour": "straw", "at": NOON - 5, "worth": 1.0}]
        self.assertNotEqual(drawn(o, without_body=True)[0].tobytes(), fed.tobytes())

    def test_its_body_is_never_drawn_past_body_pixel_a_unit_for_being_near(self):
        o = still()
        o.z = 1.0
        real, ppus = body.draw, []

        def draw(spec, pose, ppu, against=None):
            ppus.append(ppu)
            return real(spec, pose, ppu, against)

        with mock.patch.object(body, "draw", draw):
            room._frame(o, NOON, NOON, 1800, 720, 720)
        self.assertAlmostEqual(7.2, 720 / 100)
        self.assertLessEqual(ppus[-1], max(7.2, body.PIXEL))
        self.assertGreater(ppus[-1], 7.2)                               # it is still drawn larger, up to the cap

    def test_its_stride_is_fitted_to_the_floor_it_crosses_toward_the_wall(self):
        o = walker()
        o.x, o.z, o.to, o.toz, o.v = 0.5, 0.4, 0.5, 0.0, o.grants()["speed"]
        o.act = life.Act(Do.WANDER, NOON - 1.0, 30.0)
        real, told = body.pose_for, []

        def pose_for(*a, **kw):
            if len(a) == 8:
                told.append(a[7])
            return real(*a, **kw)

        with mock.patch.object(body, "pose_for", pose_for):
            drawn(o)
        self.assertAlmostEqual((room.FRONT - room.BACK) / lang.DEPTH / room.size(0.4), told[-1])
        o.wall = lang.check_paint({"kind": "open", "colour": "plum", "low": "ice", "horizon": 76}, "wall", HELD)
        with mock.patch.object(body, "pose_for", pose_for):             # under an open wall the floor is shorter
            drawn(o)
        back = o._back
        self.assertGreater(back, room.BACK)
        self.assertAlmostEqual((room.GROUND - back) / lang.LINE / lang.DEPTH / room.size(0.4), told[-1])

    def test_the_bare_newborn_draws_the_same_bytes_as_before(self):
        for (when, w, fed), digest in BYTES.items():
            now = NOON if when == "noon" else NIGHT
            o = life.Organism(now=now, seed=1)
            if fed:
                o.feed(now - 3.0)
                o.feed(now - 2.0)
            im = room.frame(o, now, now, w, {1500: 560, 600: 282}[w])
            self.assertEqual(digest, hashlib.sha256(im.tobytes()).hexdigest(), (when, w, fed))
        for (when, w), digest in BOWLED.items():
            now = NOON if when == "noon" else NIGHT
            o = life.Organism(now=now, seed=1)
            o.things = [dict(lang.check_thing(BOWL, "plain", HELD, "large"), id="m1")]
            im = room.frame(o, now, now, w, {1500: 560, 600: 282}[w])
            self.assertEqual(digest, hashlib.sha256(im.tobytes()).hexdigest(), ("a thing all in front", when, w))


class View(Home):
    def test_one_that_can_move_is_fitted_to_the_whole_floor_at_every_step_of_size(self):
        o, w, h = walker(), 1500, 560
        o.things = []
        up, back = room._reach(o)[0], room.BACK
        need = max(100 - room.feet(z, back) + up * room.size(z) + room.AIR for z in room.STEPS)
        self.assertEqual(max(1.0, min(room.MOST, 100 / need, 100 * w / (room.WIDE * h))), room.aim(o, w, h))
        with mock.patch.object(room, "_reach", lambda o: (60.0, 10.0)):
            needs = {z: 100 - room.feet(z) + 60 * room.size(z) + room.AIR for z in room.STEPS}
            self.assertEqual(0.125, max(needs, key=needs.get))
            ends = 100 / max(needs[0.0], needs[1.0])
            self.assertAlmostEqual(100 / needs[0.125], room.aim(o, w, h))
            self.assertLess(room.aim(o, w, h), ends - 0.01)

    def test_one_that_cannot_move_is_fitted_where_it_stands(self):
        o, w, h = still(), 1500, 560
        o.things = [floor_thing("post", 0.3, lang.LINE)]
        self.assertEqual(old_aim(o, w, h), room.aim(o, w, h))
        self.assertEqual(old_aim(o, w, h, 0.4), room.aim(o, w, h, 0.4))
        o.z, o.things = 0.0, []
        up = room._reach(o)[0]
        need = 100 - room.BACK + up * 0.7 + room.AIR
        self.assertEqual(max(1.0, min(room.MOST, 100 / need, 100 * w / (room.WIDE * h))), room.aim(o, w, h))

    def test_the_view_holds_still_while_it_walks_to_the_wall_and_back(self):
        o, w, h = walker(), 1500, 560
        o.z = 0.0
        zooms = []
        now = walk(o, o.x, 1.0, NOON, each=lambda now: zooms.append(room.zoom(o, w, h, 0.0, now)))
        walk(o, o.x, 0.0, now, each=lambda now: zooms.append(room.zoom(o, w, h, 0.0, now)))
        self.assertEqual(0.0, o.z)
        self.assertGreater(len(zooms), 40)
        self.assertEqual(1, len(set(zooms)), (min(zooms), max(zooms)))

    def test_its_head_is_in_the_picture_and_higher_by_the_wall(self):
        o, w, h = walker(), 1500, 560
        heads = {}
        for z in (0.0, lang.LINE, 1.0):
            o.z = z
            room.frame(o, NOON, NOON, w, h)
            heads[z] = room.head(o, w, h)
            self.assertTrue(0 <= heads[z][0] <= w and 0 <= heads[z][1] <= h, (z, heads[z]))
        k = h * room.zoom(o, w, h) / 100                                # pixels a unit
        self.assertGreater(heads[lang.LINE][1] - heads[0.0][1], 0.5 * (room.GROUND - room.BACK) * k)

    def test_a_click_is_on_it_and_not_on_the_wall_above_it(self):
        o = walker()
        o.z = 1.0
        patch = mock.patch.object(screen.term, "term_size", lambda fd: (150, 40, 150 * 14, 40 * 28))
        patch.start()
        self.addCleanup(patch.stop)
        prefs = screen.Prefs(self.home)
        prefs.d["panel"] = False
        g = screen.Game(o, mind.Mind(why_not="turned off"), io.BytesIO(), None, "kitty", prefs=prefs, where=self.home)
        g.now = lambda: NOON + 1.0
        g.draw(), g.draw()
        a, y0, b, y1 = room.box(o, g.px_w, g.px_h, g.clear)
        col = int((a + b) / 2 * g.room)
        o.last_touch = float("-inf")
        g.click(col, g.band_top + int((y0 + y1) / 2 * g.band))
        self.assertGreater(o.last_touch, float("-inf"))
        o.last_touch = float("-inf")
        above = g.band_top + int(y0 * g.band) - 6
        self.assertGreaterEqual(above, g.band_top)
        g.click(col, above)
        self.assertEqual(float("-inf"), o.last_touch)


def garden(now=NIGHT, things=6):
    """The fullest open sky: ten swaying pieces on the ground of twelve copies each, with what shines in them, two
    in front, and things at every depth."""
    rng = random.Random(5)
    o = walker(now)
    o.wall = lang.check_paint({"kind": "open", "colour": "plum", "low": "ice", "horizon": 64}, "wall", HELD)
    o.scenery = [lang.check_scenery({"name": f"bush{chr(97 + i)}", "place": "ground", "x": rng.random(),
                                     "deep": rng.random(), "copies": 12, "spread": 1, "loose": 1, "moves": "sways",
                                     "shapes": [{"p": "blob", "x": 0, "y": 0, "w": 12, "h": 10, "colour": "ice"},
                                                {"p": "oval", "x": 0, "y": 8, "w": 4, "h": 4, "colour": "straw",
                                                 "lit": True}]}, HELD) for i in range(10)]
    o.scenery += [lang.check_scenery({"name": f"grass{chr(97 + i)}", "place": "front", "x": 0.5, "copies": 12,
                                      "spread": 1, "shapes": [{"p": "blob", "x": 0, "y": 0, "w": 10, "h": 6,
                                                               "colour": "plum"}]}, HELD) for i in range(2)]
    o.things = []
    for i in range(things):
        t = lang.place(floor_thing(f"t{i}", rng.uniform(0.06, 0.94), (0.0, 0.3, 0.5, 0.75, 0.9)[i % 5]), o.things)
        o.things.append(t)
    return o


class Speed(Home):
    def test_pasting_a_copy_on_the_ground_again_does_not_work_out_every_copy_again(self):
        o = garden()
        o.x, o.z = 0.5, 0.95
        calls, seeds = [], []
        real, real_seed = room.copies_at, room.seed_of

        def copies_at(*a, **kw):
            calls.append(a[0]["name"])
            return real(*a, **kw)

        def seed_of(spec):
            seeds.append(spec.get("name"))
            return real_seed(spec)

        drawn(o, now=NIGHT, t=NIGHT)
        with mock.patch.object(room, "copies_at", copies_at), mock.patch.object(room, "seed_of", seed_of):
            drawn(o, now=NIGHT, t=NIGHT + 0.5)
        ground = [sc["name"] for sc in o.scenery if sc["place"] == "ground"]
        self.assertTrue(ground)
        for name in ground:                     # pasted, its shine twice, the ground's order, its pools of light
            self.assertLessEqual(calls.count(name), 5, name)
            self.assertLessEqual(seeds.count(name), 10, name)       # not once more for each copy pasted again

    def test_a_frame_of_the_fullest_open_sky_at_night_takes_little_time(self):
        o, w, h = garden(), 1400, 560
        o.x, o.z = 0.1, 0.0
        took = []

        def each(now):
            start = time.perf_counter()
            room.frame(o, now, now, w, h)
            took.append(time.perf_counter() - start)

        walk(o, 0.9, 0.0, NIGHT, ticks=90, each=each)
        self.assertGreater(len(took), 20)
        self.assertLess(max(took[1:]), 0.040)

    def test_a_frame_and_a_way_round_sixteen_things_take_little_time(self):
        o, w, h = grown_room(), 1400, 560
        o.x, o.z = 0.5, lang.LINE
        took = []

        def each(now):
            start = time.perf_counter()
            room.frame(o, now, now, w, h)
            took.append(time.perf_counter() - start)

        now = walk(o, 0.45, 0.0, NOON, each=each)
        walk(o, 0.45, lang.LINE, now, each=each)
        self.assertGreater(len(took), 20)
        self.assertLess(max(took[1:]), 0.040)
        o.things = [floor_thing(f"post{i}", x, z) for i, (x, z) in
                    enumerate((x, z) for x in (0.2, 0.4, 0.6, 0.8) for z in (0.1, 0.35, 0.6, 0.85))]
        start = time.perf_counter()
        way = o._route((0.06, 0.0), (0.94, 1.0))
        self.assertLess(time.perf_counter() - start, 0.030)
        self.assertGreater(len(way), 1)


if __name__ == "__main__":
    unittest.main()
