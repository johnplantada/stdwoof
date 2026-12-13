"""What the organism can make of where it is: shapes of every kind, things that move, scenery, an open wall, water,
a void and the air (organism/language.py), how they are drawn (organism/room.py) and what chance writes of them
(organism/instinct.py).

    .venv/bin/python -m unittest tests.test_organism_surroundings

Nothing here calls Claude or touches your own organism.
"""

import hashlib
import json
import math
import os
import random
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageChops, ImageDraw, ImageStat  # noqa: E402

from mypet import scene as art  # noqa: E402
from organism import body, instinct, life, room  # noqa: E402
from organism import language as lang  # noqa: E402
from tests.test_organism_view import HELD, NIGHT, NOON, Home, largest, theirs  # noqa: E402


def shape(p="rect", x=0.0, y=0.0, w=6.0, h=4.0, colour="ash", **more):
    return dict({"p": p, "x": x, "y": y, "w": w, "h": h, "colour": colour}, **more)


def thing(*shapes, on="floor", use="plain", size="large", **more):
    return lang.check_thing(dict({"name": "it", "on": on, "shapes": list(shapes)}, **more), use, HELD, size)


def piece(*shapes, place="sky", size="large", **more):
    return lang.check_scenery(dict({"name": "it", "place": place, "shapes": list(shapes)}, **more), HELD, size)


def drawn(shapes):
    return sum(s.get("n", 1) for s in shapes)


def today_settle(shapes):
    """How a thing on the floor settled before shapes could stand beside each other (a8c5f1f): each dropped or was
    lifted onto what was under it, and one over 40 was left out."""
    lain = []
    for s in sorted(shapes, key=lambda s: s["y"]):
        under = [o["y"] + o["h"] for o in lain if abs(o["x"] - s["x"]) < (o["w"] + s["w"]) / 2]
        y = round(max(under, default=0.0), 1)
        if y > 40:
            shapes.remove(s)
            continue
        s["y"] = y
        lain.append(s)


# An old save: a painted wall and floor and six things on the floor, as made before any of this, and a sha256 of the
# frames a8c5f1f drew of it, at noon and at night, at two sizes.
OLD = [("lamp", "light", 0.24, 2, [("line", 0, 0, 1, 8, "bone", False), ("oval", 0, 8, 5, 5, "straw", True)]),
       ("bed", "rest", 0.4, 1, [("rect", 0, 0, 20, 4, "plum", False), ("arc", 0, 4, 22, 8, "ice", False)]),
       ("tuft", "feed", 0.6, 1, [("tri", 0, 0, 8, 10, "ice", False), ("oval", 2, 10, 4, 3, "straw", True)]),
       ("stack", "play", 0.85, 3, [("rect", 0, 0, 10, 5, "sky", False), ("rect", 1, 5, 6, 6, "bone", False),
                                   ("oval", 0, 11, 6, 6, "plum", False)]),
       ("mark", "plain", 0.74, 1, [("rect", 0, 0, 12, 9, "ice", False)]),
       ("post", "plain", 0.08, 2, [("line", 0, 0, 2, 30, "ash", False), ("tri", 0, 30, 9, 7, "straw", False)])]
BEFORE = {("noon", 1500): "be31a0d97f53445a3d51a83f67eb73a07178c44cb66f7e34b6faf74c2c8e44c8",
          ("night", 1500): "a823d634b51e7a48943ec62eb4b86e024213c23b8ef8d395880396bc60f3a1f5",
          ("noon", 600): "18104b62031ba4fee4b272fce1d0f35131ed6a7b85c307dad9c1732589d32d72",
          ("night", 600): "9d1c493bb4b1181970defc1bd935991f47faa694975f01cdb8542abdef1f86da"}


def old_save(now):
    o = theirs(now)
    o.wall, o.floor = {"colour": "plum", "pattern": "bands"}, {"colour": "sky", "pattern": "planks"}
    keys = ("p", "x", "y", "w", "h", "colour", "lit")
    o.things = [{"name": n, "use": u, "on": "floor", "x": x, "y": 0.0, "front": f, "id": f"m{i}",
                 "shapes": [{k: float(v) if k in "xywh" else v for k, v in zip(keys, s)} for s in shapes]}
                for i, (n, u, x, f, shapes) in enumerate(OLD)]
    return o


def open_wall(colour="plum", low="ice", horizon=64):
    return lang.check_paint({"kind": "open", "colour": colour, "low": low, "horizon": horizon}, "wall", HELD)


SUN = piece(shape("oval", w=20, h=20, colour="straw", lit=True), shape("ring", w=26, h=26, colour="bone"),
            place="sky", deep=0.7, x=0.3)
CLOUDS = piece(shape("blob", w=30, h=6, colour="bone", tone=2), place="sky", copies=4, spread=1, loose=0.8,
               deep=0.5, moves="drifts")
STARS = piece(shape("star", w=3, h=3, colour="straw", lit=True), place="sky", copies=12, spread=1, loose=1, deep=0.8)
MOUNTAIN = piece(shape("tri", w=100, h=60, colour="sky"), shape("tri", y=42, w=30, h=18, colour="bone"), place="far",
                 deep=0.3)
ROOF = piece(shape("rect", w=120, h=5, colour="plum"), shape("tri", y=5, w=7, h=16, colour="plum", n=8, dx=15),
             place="top", copies=4, spread=1)
REEDS = piece(shape("line", w=1, h=8, colour="straw", turn=15, n=3, dx=3), place="front", copies=12, spread=1,
              loose=1, moves="sways")


class Shapes(unittest.TestCase):
    def test_things_todays_chance_wrote_and_todays_code_checked_check_to_the_same_data(self):
        held = ["ash", "rust", "teal", "straw", "ink", "moss"]
        today = []
        with mock.patch.object(lang, "settle", today_settle):
            for i in range(300):                                # every size and use, on the floor and the wall
                raw = instinct._thrown(random.Random(i), held)
                today.append(lang.check_thing(raw, sorted(lang.USES)[i % 5], held, lang.SIZES[i % 3]))
        # The same 300 as a8c5f1f's own chance and checker made them:
        self.assertEqual("30d96020303556ebac672bb8d5437c034170bd919aabaeeafdfc5363bb9d891a",
                         hashlib.sha256(json.dumps(today, sort_keys=True).encode()).hexdigest())
        for i, old in enumerate(today):
            self.assertEqual(old, lang.check_thing(old, old["use"], held, lang.SIZES[i % 3]))
            self.assertEqual(old, lang.check_thing(old, old["use"], held, "large"))

    def test_whatever_is_written_checks_to_itself_and_stays_inside_every_bound(self):
        rng = random.Random(5)
        odd = (float("nan"), float("inf"), -float("inf"), 1e308, 10 ** 400, "7", "x", None, [1], {"a": 1}, -1e9, 77)
        r = lambda lo, hi: rng.choice(odd) if rng.random() < 0.15 else rng.uniform(lo, hi)     # noqa: E731
        for i in range(600):
            size = rng.choice(lang.SIZES)
            shapes = [{"p": rng.choice(lang.PRIMS + ("gun", 3)), "x": r(-80, 80), "y": r(-10, 90), "w": r(-5, 150),
                       "h": r(-5, 150), "colour": rng.choice(HELD + ["gold"]), "lit": rng.random() < 0.3,
                       "tone": r(-4, 4), "turn": r(-400, 400), "n": r(-2, 12), "dx": r(-60, 60), "dy": r(-5, 60),
                       "pts": rng.choice(([r(-1, 2) for _ in range(rng.randint(0, 20))], "0 0 1 1",
                                          [[r(0, 1), r(0, 1)] for _ in range(rng.randint(0, 9))]))}
                      for _ in range(rng.randint(0, 9))]
            try:
                if i % 2:
                    clean = lang.check_thing({"name": "x", "on": rng.choice(("floor", "wall", "roof")), "y": r(0, 90),
                                              "shapes": shapes, "moves": rng.choice(lang.MOVES + ("drifts",)),
                                              "front": r(-2, 9)}, rng.choice(list(lang.USES)), HELD, size)
                    self.assertEqual(clean, lang.check_thing(clean, clean["use"], HELD, size))
                    self.assertEqual(clean, lang.check_thing(clean, clean["use"], HELD, "large"))
                    top = lang.HUNG_TOP if clean["on"] == "wall" else lang.THING_TOP
                    if clean["on"] == "wall":
                        self.assertLessEqual(lang.top_of(clean["shapes"]) + 2, clean["y"])
                else:
                    clean = lang.check_scenery({"place": rng.choice(lang.PLACES + ("moon",)), "shapes": shapes,
                                                "copies": r(-3, 40), "spread": r(-1, 2), "loose": r(-1, 2),
                                                "x": r(-1, 2), "deep": r(-1, 2), "moves": "drifts"}, HELD, size)
                    self.assertEqual(clean, lang.check_scenery(clean, HELD, size))
                    self.assertEqual(clean, lang.check_scenery(clean, HELD, "large"))
                    top = lang.TALL[clean["place"]]
                    self.assertLessEqual(clean["copies"], lang.COPIES[size])
            except ValueError:
                continue
            self.assertLessEqual(drawn(clean["shapes"]), lang.DRAWN)
            for s in clean["shapes"]:
                left, right, bottom, high = lang.extent(s)
                self.assertGreaterEqual(bottom, 0.0, "under its foot")
                self.assertLessEqual(high, top + 1e-9, "over its height")
                self.assertTrue(all(math.isfinite(v) for v in (left, right, s["w"], s["h"])))

    def test_shapes_have_weight_but_what_is_joined_to_something_stays(self):
        trunk = shape("line", w=2, h=30)
        tree = thing(trunk, shape("line", x=4, y=15, w=6, h=1.5, turn=30), shape("oval", x=12, y=20, w=4, h=4))
        self.assertEqual(15.0, tree["shapes"][1]["y"])          # a branch half way up the trunk stays
        self.assertEqual(0.0, tree["shapes"][2]["y"])           # what is joined to nothing falls
        flag = thing(trunk, shape("rect", x=4, y=24, w=6, h=4))
        self.assertEqual(24.0, flag["shapes"][1]["y"])          # a flag beside its pole stays
        log = thing(shape("line", y=9, w=3, h=20, turn=90))["shapes"][0]
        self.assertEqual((0.0, 3.0), (log["y"], lang.extent(log)[3]))      # a log laid flat lies on the floor
        row = piece(shape("oval", y=55, w=3, h=3, n=8, dy=5), place="far")["shapes"][0]
        self.assertEqual(8, row["n"])                           # a row written high is lowered, not lost
        self.assertLessEqual(lang.extent(row)[3], 60.0)
        two = thing(shape("poly", pts=[0, 0, 1, 1, 0, 0]))["shapes"][0]
        self.assertEqual("blob", two["p"])
        self.assertNotIn("pts", two)
        three = thing(shape("poly", pts=[[0, 0], [1, 0], [0.5, 1]]))["shapes"][0]
        self.assertEqual([0.0, 0.0, 1.0, 0.0, 0.5, 1.0], three["pts"])

    def test_what_cannot_be_drawn_is_brought_inside_every_bound_or_refused(self):
        for raw in (shape(w=1e308, h=float("nan"), x=float("inf")), shape(n=10 ** 30, dx=10 ** 400, dy="far"),
                    shape("poly", pts="0 0 1 1"), shape(turn=77), shape(y=[1], tone="pale")):
            s = thing(raw)["shapes"][0]
            self.assertTrue(1 <= s["w"] <= 40 and 1 <= s["h"] <= 40 and -20 <= s["x"] <= 20)
            self.assertIn(s.get("turn", 0) % 15, (0,))
            self.assertLessEqual(s.get("n", 1), lang.ROW)
        self.assertEqual(75, thing(shape(turn=77))["shapes"][0]["turn"])
        many = thing(*[shape(n=8)] * 500)
        self.assertEqual(6, len(many["shapes"]))
        self.assertLessEqual(drawn(many["shapes"]), lang.DRAWN)
        self.assertEqual("far", piece(shape(), place="/etc/passwd")["place"])
        for raw in ([], "a chair", {"shapes": "rect"}, {"shapes": [1, 2]}):
            with self.assertRaises(ValueError):
                lang.check_scenery(raw, HELD)
            with self.assertRaises(ValueError):
                lang.check_thing(raw, "plain", HELD)

    def test_a_thing_that_moves_says_so_and_one_that_does_not_is_as_it_was(self):
        self.assertEqual("sways", thing(shape(), moves="sways")["moves"])
        self.assertNotIn("moves", thing(shape(), moves="still"))
        self.assertNotIn("moves", thing(shape(), moves="drifts"))
        schema = lang.thing_schema(HELD, "medium")
        self.assertEqual(list(lang.MOVES), schema["properties"]["moves"]["enum"])
        self.assertEqual(list(lang.PRIMS), schema["properties"]["shapes"]["items"]["properties"]["p"]["enum"])
        self.assertEqual(sorted(schema["properties"]["shapes"]["items"]["required"]),
                         sorted(schema["properties"]["shapes"]["items"]["properties"]))


class Scenery(unittest.TestCase):
    def test_an_old_wall_and_floor_check_to_the_same_and_an_open_wall_to_itself(self):
        for where, patterns in (("wall", lang.ROOM_PATTERNS["wall"]), ("floor", lang.ROOM_PATTERNS["floor"][:5])):
            for p in patterns:
                self.assertEqual({"colour": "sky", "pattern": p}, lang.check_paint({"colour": "sky", "pattern": p},
                                                                                   where, HELD))
        sky = open_wall("sky", "gold", 99)
        self.assertEqual({"colour": "sky", "pattern": "plain", "kind": "open", "low": "sky", "low_tone": 0,
                          "horizon": 80}, sky)
        self.assertEqual(sky, lang.check_paint(sky, "wall", HELD))
        banded = lang.check_paint({"colour": "sky", "pattern": "bands", "tone": 1.6, "kind": "wall"}, "wall", HELD)
        self.assertEqual({"colour": "sky", "pattern": "bands", "tone": 2}, banded)
        for p in ("water", "void"):
            self.assertEqual(p, lang.check_paint({"colour": "sky", "pattern": p}, "floor", HELD)["pattern"])

    def test_a_piece_is_cut_to_its_size_and_made_smaller_to_fit_its_place(self):
        small = piece(*[shape(w=2)] * 6, copies=12, size="small")
        self.assertEqual((2, 3), (len(small["shapes"]), small["copies"]))
        self.assertEqual(4, piece(shape(w=120), copies=12)["copies"])       # only so much of it fits across
        reeds = piece(shape("line", w=1, h=26), shape("oval", y=26, w=3, h=4), place="front")
        stalk, head = reeds["shapes"]
        self.assertAlmostEqual(10.0, lang.top_of(reeds["shapes"]), delta=0.1)
        self.assertAlmostEqual(stalk["h"], head["y"], delta=0.1)            # its heads are still on top
        self.assertEqual(0.5, piece(shape(), x=0, spread=1, copies=3)["x"])
        self.assertEqual("still", piece(shape(), place="front", moves="bobs")["moves"])
        self.assertEqual("bobs", piece(shape(), place="ground", moves="bobs")["moves"])
        self.assertEqual("place", piece(shape(), name="")["name"])
        self.assertEqual(0.0, piece(shape(), place="top", deep=0.9)["deep"])

    def test_air_with_no_colour_or_none_of_it_is_clear(self):
        self.assertFalse(lang.has_air(lang.AIR0))
        self.assertFalse(lang.has_air(lang.check_paint({"colour": "sky", "much": 0}, "air", HELD)))
        snow = lang.check_paint({"shape": "flake", "colour": "bone", "much": 0.8, "fall": 9}, "air", HELD)
        self.assertTrue(lang.has_air(snow))
        self.assertEqual(1.0, snow["fall"])
        self.assertEqual(snow, lang.check_paint(snow, "air", HELD))
        with self.assertRaises(ValueError):
            lang.check_paint({"pattern": "bands"}, "air", HELD)
        im = Image.new("RGB", (200, 100))
        room.specks(ImageDraw.Draw(im, "RGBA"), dict(snow, much=0.0), 200, 0, 100, 2.0, 5.0, False)
        self.assertIsNone(im.getbbox())                         # much 0 draws nothing

    def test_the_forms_offer_far_off_and_the_sky_only_with_no_wall(self):
        walled = lang.scenery_schema(HELD, "large", ("top", "ground", "front"))
        self.assertEqual(["top", "ground", "front"], walled["properties"]["place"]["enum"])
        self.assertIn("make your wall anew, open", walled["properties"]["place"]["description"])
        self.assertEqual(list(lang.PLACES), lang.scenery_schema(HELD, "small")["properties"]["place"]["enum"])
        for where in ("wall", "floor", "air"):
            form = lang.paint_schema(where, HELD)
            self.assertEqual(sorted(form["required"]), sorted(form["properties"]))
        self.assertIn("void", lang.paint_schema("floor", HELD)["properties"]["pattern"]["enum"])


def old_aim(o, w, h, clear=0.0):
    """aim() as it was before the floor had depth: fitted to the old line only."""
    under, up = 100 - room.GROUND, room._reach(o)[0]
    need = max(under + up + room.AIR, (under + up + room.AIR / 2) / max(0.05, 1 - clear))
    for thing in o.things:
        bob = 1.2 if thing.get("moves") == "bobs" else 0.0
        foot = (room.GROUND - room.STAND if thing["on"] != "wall" else thing["y"] if room.is_old(thing)
                else room.hangs(o.wall))
        need = max(need, 100 - foot + lang.top_of(thing["shapes"]) + 2 + bob)
    return max(1.0, min(room.MOST, 100 / need, 100 * w / (room.WIDE * h)))


class Drawing(Home):
    def test_an_old_save_draws_the_same_bytes_as_before_at_noon_and_at_night(self):
        # It can move, so its view now fits the whole floor and draws back. Held where it was, all else is the
        # same bytes (test_organism_depth pins one that cannot move, with nothing held).
        for (when, w), digest in BEFORE.items():
            now = NOON if when == "noon" else NIGHT
            with mock.patch.object(room, "aim", old_aim):
                im = room.frame(old_save(now), now, now, w, {1500: 560, 600: 282}[w])
            self.assertEqual(digest, hashlib.sha256(im.tobytes()).hexdigest(), f"{when} at {w}")

    def test_the_shell_and_the_backdrop_are_the_same_for_every_old_wall_and_floor(self):
        rooms = [({"colour": "", "pattern": "plain"}, {"colour": "", "pattern": "plain"})]
        rooms += [({"colour": "plum", "pattern": wp}, {"colour": "sky", "pattern": fp})
                  for wp in lang.ROOM_PATTERNS["wall"] for fp in lang.ROOM_PATTERNS["floor"][:5]]
        for wall, floor in rooms:
            for w, h in ((120, 100), (333, 187), (750, 448), (400, 200)):
                a = json.dumps(wall, sort_keys=True), json.dumps(floor, sort_keys=True)
                self.assertEqual(room.shell(w, h, *a).tobytes(), room.backdrop(w, h, h // 2, *a, "[]").tobytes())

    def test_an_old_things_picture_lands_on_the_same_pixels_as_ever(self):
        o = old_save(NOON)
        for t in o.things:
            k = 3.3
            (pics, (ox, oy)), (cut, foot) = room._old_pictures(t, k), room.thing_pictures(json.dumps(t), k)
            for whole, part in zip(pics, cut):
                a, b = Image.new("RGBA", (400, 400)), Image.new("RGBA", (400, 400))
                if whole is not None:
                    a.paste(whole, (round(200 - ox), round(300 - oy)), whole)
                if part is not None:
                    b.paste(part[0], (round(200 - foot[0]) + part[1][0], round(300 - foot[1]) + part[1][1]), part[0])
                self.assertEqual(a.tobytes(), b.tobytes())

    def test_a_banded_wall_keeps_its_bands_with_a_tone_and_over_water(self):
        wall = lang.check_paint({"colour": "plum", "pattern": "bands", "tone": -1}, "wall", HELD)
        floor = lang.check_paint({"colour": "sky", "pattern": "water"}, "floor", HELD)
        im = room.backdrop(200, 200, 200, json.dumps(wall), json.dumps(floor), "[]")
        self.assertNotEqual(im.getpixel((5, 25)), im.getpixel((5, 16)))     # a band, and the wall between
        self.assertEqual(im.getpixel((5, 25)), im.getpixel((5, 49)))
        self.assertNotEqual(im.getpixel((5, 130)), im.getpixel((5, 190)))   # water shades from pale to deep

    def test_scenery_never_draws_the_view_back_and_is_fitted_into_what_is_seen(self):
        for o in (life.Organism(now=NOON, seed=1), largest()):
            for w, h in ((1500, 560), (2400, 1200)):
                bare = room.aim(o, w, h)
                o.wall, o.scenery = open_wall(), [SUN, CLOUDS, STARS, MOUNTAIN, ROOF, REEDS] * 2
                self.assertEqual(bare, room.aim(o, w, h))
                n, sw, sh, tall = room._lens(w, h, bare)
                k, topu = tall / 100, (tall - sh) / (tall / 100)
                he, low = room.view(o.wall, topu)
                self.assertGreaterEqual(he - topu, room.SKY * (100 - topu) - 1e-9)
                for sc in (SUN, CLOUDS, STARS):                 # every sky copy has all its rows in the picture
                    high = lang.top_of(sc["shapes"])
                    for _, x, foot, size, _ in room.copies_at(sc, NOON, sw, k, topu, he, low):
                        self.assertGreaterEqual(foot - high * size * k, topu * k - 1)
                        self.assertLessEqual(foot, he * k + 1e-6)
                o.wall, o.scenery = {"colour": "", "pattern": "plain"}, []

    def test_nothing_far_off_is_under_the_horizon_and_nothing_overhead_under_low(self):
        floor = json.dumps({"colour": "sky", "pattern": "plain"})
        for wall in (open_wall(horizon=58), open_wall(horizon=78)):
            for seen in (200, 120):
                k, topu = 2.0, (200 - seen) / 2.0
                he, low = room.view(wall, topu)
                empty = room.backdrop(300, 200, seen, json.dumps(wall), floor, "[]")
                for sc, edge in ((MOUNTAIN, he), (SUN, he), (ROOF, low)):
                    im = room.backdrop(300, 200, seen, json.dumps(wall), floor, json.dumps([sc]))
                    box = ImageChops.difference(im, empty).getbbox()
                    self.assertIsNotNone(box)
                    self.assertLessEqual(box[3], round(edge * k), sc["place"])
                    if sc is not MOUNTAIN:                      # what is far off may be cut at the top; not these
                        self.assertGreaterEqual(box[1], 200 - seen, sc["place"])

    def test_a_wall_hides_what_is_far_off_and_in_the_sky(self):
        o = life.Organism(now=NOON, seed=1)
        o.wall = {"colour": "plum", "pattern": "dots"}
        without = room.frame(o, NOON, NOON, 600, 282)
        o.scenery = [SUN, MOUNTAIN, STARS, CLOUDS]
        self.assertEqual(without.tobytes(), room.frame(o, NOON, NOON, 600, 282).tobytes())

    def test_what_is_nearer_than_it_is_low_along_the_bottom(self):
        o = life.Organism(now=NOON, seed=1)
        o.scenery = [REEDS]
        for t in (NOON, NOON + 0.8, NOON + 1.6):
            o._view = None
            im = room.frame(o, t, t, 600, 282)
            o.scenery = []
            o._view = None
            box = ImageChops.difference(im, room.frame(o, t, t, 600, 282)).getbbox()
            o.scenery = [REEDS]
            self.assertGreater(box[1], 282 - 12 * 282 * room.zoom(o, 600, 282) / 100)

    def test_a_drifting_piece_comes_round_again_and_is_not_cut_while_in_the_picture(self):
        w, k, last = 600, 2.0, None
        halfw = 15 * k / w                                      # half the cloud's width, as a share of the picture
        for step in range(3000):
            t = NOON + step * 2.0
            now = room.copies_at(CLOUDS, t, w, k, 0.0, 64.0, 64.0)[0][1] / w
            if last is not None and now < last:                 # it came round: it was gone at the right
                self.assertGreaterEqual(last - halfw * 1.0, 1.0 - 0.02)
                self.assertLessEqual(now + halfw, 0.02)
            last = now
        shares = [room.copies_at(CLOUDS, NOON + s * 2.0, w, k, 0.0, 64.0, 64.0)[0][1] for s in range(3000)]
        self.assertTrue(any(x < 0 for x in shares))


class Moving(Home):
    def test_a_turned_square_and_a_swaying_slab_are_whole_in_their_pictures(self):
        for t in (thing(shape(x=20, w=40, h=40, turn=45)), thing(shape(w=4, h=40), moves="sways")):
            for lean in (-1, 0, 1):
                (back, _), _ = room.thing_pictures(json.dumps(t), 3.0, lean)
                im = back[0]
                box = im.getbbox()
                self.assertTrue(box[0] > 0 and box[1] > 0 and box[2] < im.width, (t["shapes"], lean, box, im.size))

    def test_a_swaying_things_foot_stays_and_its_tip_moves_two_pixels_at_most(self):
        slab = thing(shape(w=4, h=40), moves="sways")
        pics = [room.thing_pictures(json.dumps(slab), 3.0, lean)[0][0][0] for lean in (-1, 0, 1)]
        _, oy = room.thing_pictures(json.dumps(slab), 3.0, 0)[1]
        rows = lambda im, y: [x for x in range(im.width) if im.getpixel((x, y))[3]]    # noqa: E731
        foot, tip = oy - 1, min(y for y in range(pics[1].height) if rows(pics[1], y))
        self.assertEqual(rows(pics[1], foot), rows(pics[0], foot))
        self.assertEqual(rows(pics[1], foot), rows(pics[2], foot))
        for im in (pics[0], pics[2]):
            self.assertLessEqual(abs(rows(im, tip)[0] - rows(pics[1], tip)[0]), 2)
        self.assertNotEqual(rows(pics[0], tip), rows(pics[2], tip))

    def test_a_bobbing_thing_is_never_under_where_it_rests(self):
        for i in range(200):
            up, lean, unlit = room.moved("bobs", 12345, 0, NOON + i * 0.37, 3.0)
            self.assertGreaterEqual(up, 0)
            self.assertLessEqual(up, round(1.2 * 3.0))

    def test_a_flickering_things_unlit_shapes_are_the_same_whether_it_is_lit_or_not(self):
        lamp = thing(shape("rect", x=-8, w=6, h=10, colour="plum"),
                     shape("oval", x=8, w=6, h=6, colour="straw", lit=True), moves="flickers")
        (on, _), _ = room.thing_pictures(json.dumps(lamp), 3.0, 0, False)
        (off, _), _ = room.thing_pictures(json.dumps(lamp), 3.0, 0, True)
        on, off = on[0], off[0]
        half = on.width // 2
        self.assertEqual(on.crop((0, 0, half, on.height)).tobytes(), off.crop((0, 0, half, off.height)).tobytes())
        self.assertNotEqual(on.tobytes(), off.tobytes())
        flicks = {room.moved("flickers", 9, 0, NOON + i / 15, 3.0)[2] for i in range(200)}
        self.assertEqual({True, False}, flicks)

    def test_every_thing_is_whole_at_the_zoom_aim_gives(self):
        w, h = 1500, 560
        things = [thing(shape("rect", w=8, h=40), shape("rect", y=40, w=6, h=40), x=0.3),
                  thing(shape("line", w=2, h=20, turn=30, n=8, dy=4), x=0.6, size="large"),
                  thing(shape("oval", w=6, h=6, n=4, dy=8), on="wall", y=12, x=0.8),
                  thing(shape("star", w=10, h=10, turn=45), on="wall", y=50, x=0.15, moves="bobs")]
        for t in things:
            o = life.Organism(now=NOON, seed=1)
            o.things = [dict(t, id="m1")]
            z = room.aim(o, w, h)
            with_it = room.frame(o, NOON, NOON, w, h)
            o.things = []
            with mock.patch.object(room, "aim", lambda *a, **k: z):
                o._view = None
                without = room.frame(o, NOON, NOON, w, h)
            box = ImageChops.difference(with_it, without).getbbox()
            self.assertGreater(box[1], 0, t["shapes"])

    def test_aim_is_the_same_as_ever_for_old_things_on_the_floor(self):
        o = old_save(NOON)
        o.parts = [p for p in o.parts if p["kind"] not in ("leg", "wing")]   # one that can move fits the whole floor
        o._grants = None
        for t in o.things:
            o.things = [t]
            need = max(100 - room.GROUND + room._reach(o)[0] + room.AIR,
                       100 - (room.GROUND - room.STAND) + max(s["y"] + s["h"] for s in t["shapes"]) + 2)
            self.assertEqual(max(1.0, min(room.MOST, 100 / need, 100 * 1500 / (room.WIDE * 560))),
                             room.aim(o, 1500, 560))


def lit_room(night_pieces):
    o = life.Organism(now=NIGHT, seed=1)
    o.wall, o.scenery = open_wall(), night_pieces
    return o


class Night(Home):
    def test_what_shines_in_its_scenery_shines_at_night_but_not_over_what_is_in_front_of_it(self):
        o = lit_room([STARS])
        day, night = room._frame(o, NOON, NOON, 600, 300, 300), room._frame(o, NIGHT, NOON, 600, 300, 300)
        he, low = room.view(o.wall, 0.0)
        for _, x, foot, size, _ in room.copies_at(STARS, NOON, 600, 3.0, 0.0, he, low):
            at = (round(x), round(foot - 1.5 * size * 3.0))
            self.assertEqual(day.getpixel(at), night.getpixel(at))       # as bright as by day
        glow = piece(shape("oval", w=30, h=10, colour="straw", lit=True), place="ground", deep=0.0, x=0.5)
        real = body.draw

        def unseen(spec, pose, ppu, against=None):
            layer, anchors = real(spec, pose, ppu, against)
            return Image.new("RGBA", layer.size), anchors

        with mock.patch.object(room, "HALOS", 0):
            o = lit_room([glow])
            with_it = room._frame(o, NIGHT, NOON, 600, 300, 300)
            with mock.patch.object(body, "draw", unseen):
                bare = room._frame(o, NIGHT, NOON, 600, 300, 300)
            o.scenery = []
            without = room._frame(o, NIGHT, NOON, 600, 300, 300)
        at = (round(room.stands(o, 600, 3.0)), round((room.GROUND - 4) * 3.0))
        self.assertEqual(without.getpixel(at), with_it.getpixel(at))       # it is not drawn over the organism
        self.assertNotEqual(bare.getpixel(at), with_it.getpixel(at))       # though it shines behind it
        self.assertFalse(lit_room([STARS] * 12).lit(NIGHT))

    def test_pools_of_light_from_things_are_as_ever_up_to_thirty_six_and_the_largest_past_that(self):
        o = life.Organism(now=NIGHT, seed=1)
        lamps = [shape("oval", x=-10 + 4 * i, y=i, w=2 + i, h=3, colour="straw", lit=True) for i in range(6)]
        o.things = [dict(thing(*lamps, x=0.1 + 0.12 * i), id=f"m{i}") for i in range(6)]
        pools = room.lights(o, 400, 2.0, {}, 200.0)
        self.assertEqual([room._pool(*room.thing_foot(t, 400, 2.0), s, 2.0) for t in o.things for s in t["shapes"]],
                         pools)                                 # today's, in today's order
        o.things.append(dict(thing(shape("oval", w=30, h=30, colour="straw", lit=True), x=0.9), id="m7"))
        pools = room.lights(o, 400, 2.0, {}, 200.0)
        self.assertEqual(36, len(pools))
        self.assertEqual((16 + 30) * 2.0, pools[0][2])         # the largest are kept

    def test_lit_air_is_brighter_than_unlit_air_and_specks_do_not_jump_as_the_view_eases(self):
        air = lang.check_paint({"shape": "flake", "colour": "slate", "much": 0.9, "fall": 0.35, "drift": -0.15,
                                "sway": 0.6}, "air", HELD)
        a, b = Image.new("RGB", (300, 150)), Image.new("RGB", (300, 150))
        room.specks(ImageDraw.Draw(a, "RGBA"), air, 300, 0, 150, 2.0, 1.8e9, False)
        room.specks(ImageDraw.Draw(b, "RGBA"), dict(air, lit=True), 300, 0, 150, 2.0, 1.8e9, True)
        self.assertGreater(ImageStat.Stat(b.convert("L")).sum[0], ImageStat.Stat(a.convert("L")).sum[0])
        t, moves = 1.8e9, []
        for i in range(300):
            x0, y0 = room.speck(air, i, 400, 187, 4.00, t)
            x1, y1 = room.speck(air, i, 400, 187, 4.02, t + 1 / 15)
            moves.append(math.hypot(min(abs(x1 - x0), 400 - abs(x1 - x0)), min(abs(y1 - y0), 187 - abs(y1 - y0))))
        self.assertLess(max(moves), 12)

    def test_the_fullest_room_draws_no_kept_picture_again_once_warm(self):
        o = life.Organism(now=NIGHT, seed=1)
        o.wall = open_wall()
        o.floor = lang.check_paint({"colour": "sky", "pattern": "water"}, "floor", HELD)
        o.air = lang.check_paint({"shape": "dot", "colour": "straw", "lit": True, "much": 1}, "air", HELD)
        rows = [shape(rng_p, x=-14, w=3, h=3 + i, colour=HELD[i], lit=i % 2 == 0, n=4, dx=8, dy=1)
                for i, rng_p in enumerate(("oval", "star", "drop", "tri", "blob", "ring"))]
        moves = ("still", "sways", "bobs", "flickers", "drifts")
        o.scenery = [piece(*rows, place=lang.PLACES[i % 5], copies=12, spread=1, loose=0.5, deep=0.5,
                           moves=moves[i % 5], x=0.5) for i in range(12)]
        o.things = [dict(thing(*rows, on=("floor", "wall")[i % 2], y=40, moves=lang.MOVES[i % 4], x=0.06 + i * 0.058),
                         id=f"m{i}") for i in range(16)]
        self.assertEqual([24] * 12, [drawn(sc["shapes"]) for sc in o.scenery])
        for i in range(40):
            room.frame(o, NIGHT, NIGHT + i / 15, 1500, 560)
        pieces, things = room.piece_picture.cache_info().misses, room.thing_pictures.cache_info().misses
        for i in range(40, 100):
            room.frame(o, NIGHT, NIGHT + i / 15, 1500, 560)
        self.assertEqual(pieces, room.piece_picture.cache_info().misses)
        self.assertEqual(things, room.thing_pictures.cache_info().misses)


class Mended(Home):
    def test_a_piece_is_as_deep_whether_it_moves_or_not(self):
        wood = piece(shape("tri", w=30, h=40, colour="plum"), place="far", deep=0.2, x=0.5)    # nothing in it shines,
        roof = piece(shape("rect", w=120, h=30, colour="sky"), place="top", copies=2, spread=1)  # so a flicker is
        tree = piece(shape("rect", w=8, h=40, colour="bone"), place="ground", deep=0.0, x=0.5)   # not seen in it
        o = life.Organism(now=NOON, seed=1)
        o.wall = open_wall()
        o.scenery = [roof, tree]
        without = room._frame(o, NOON, NOON, 600, 300, 300).tobytes()
        pictures = []
        for moves in ("still", "flickers"):
            o.scenery = [roof, dict(wood, moves=moves), tree]
            pictures.append(room._frame(o, NOON, NOON, 600, 300, 300).tobytes())
        self.assertNotEqual(without, pictures[0])
        self.assertEqual(pictures[0], pictures[1])          # behind the roof overhead and the tree on the ground

    def test_while_the_view_eases_scenery_is_drawn_at_a_few_sizes_and_only_what_is_drawn_is_kept(self):
        w, h = 1500, 560
        o = life.Organism(now=NOON, seed=1)
        o.wall = open_wall()
        o.scenery = [piece(shape("blob", w=20, h=10, colour="plum"), place="ground", deep=0.0, x=0.3, moves="sways")]
        want = room.aim(o, w, h)
        room.frame(o, NOON, 0.0, w, h)
        o._view = {"key": (w, h, 0.0), "z": 1.0, "from": 1.0, "to": want, "at": 10.0, "now": 10.0}
        real, ks = room.piece_picture, []

        def kept(shapes, k, *more):
            ks.append(k)
            return real(shapes, k, *more)

        kept.cache_clear = real.cache_clear

        with mock.patch.object(room, "piece_picture", kept):
            for i in range(1, 24):                          # 23 frames of the ease, each at a k of its own
                room.frame(o, NOON, 10 + i / 15, w, h)
        self.assertTrue(all(abs(k * 4 - round(k * 4)) < 1e-9 for k in ks), ks)
        ends = [room._lens(w, h, z)[3] / 100 for z in (1.0, want)]
        self.assertLessEqual(len(set(ks)), 4 * (ends[1] - ends[0]) + 2)
        for i in range(24, 80):                             # settled, and swaying through each lean
            room.frame(o, NOON, 10 + i / 15, w, h)
        self.assertEqual(want, room.zoom(o, w, h))
        self.assertLessEqual(room.piece_picture.cache_info().currsize, 3)

    def test_a_pool_of_light_is_drawn_to_the_same_pixels_as_ever(self):
        rng = random.Random(5)
        for i in range(60):
            a = Image.new("RGB", rng.choice(((500, 187), (400, 200), (37, 23))), (112, 120, 176))
            b = a.copy()
            x, y, r, share = rng.uniform(-60, 560), rng.uniform(-60, 260), rng.uniform(1, 120), rng.random()
            box, colour, seam = [x - r * share, y - r * share * 0.8, x + r * share, y + r * share * 0.8], (198, 188,
                                                                                                         196), 1 + i % 8
            art._dithered_ellipse(a, box, colour, seam)
            room._pool_of_light(b, box, colour, seam)
            self.assertEqual(a.tobytes(), b.tobytes(), (box, seam))

    def test_lit_scenery_lights_what_is_near_it_at_night_however_small_a_copy_is(self):
        lanterns = piece(shape("line", w=1, h=12, colour="bone"), shape("oval", y=12, w=6, h=6, colour="straw",
                                                                         lit=True), place="top", copies=5, spread=0.9,
                         loose=1.0)
        he, low = room.view({}, 0.0)
        copies = room.copies_at(lanterns, NIGHT, 600, 3.0, 0.0, he, low)
        self.assertTrue(any(size < 1 for _, _, _, size, _ in copies))
        self.assertEqual(5, len(room._halos([lanterns], NIGHT, 600, 3.0, 0.0, he, low)))
        self.assertEqual(room.HALOS, len(room._halos([dict(lanterns, copies=12)], NIGHT, 600, 3.0, 0.0, he, low)))
        self.assertEqual([], room._halos([dict(lanterns, moves="drifts")], NIGHT, 600, 3.0, 0.0, he, low))
        o = life.Organism(now=NIGHT, seed=1)
        o.scenery = [lanterns]
        lit = room._frame(o, NIGHT, NIGHT, 600, 300, 300)
        with mock.patch.object(room, "HALOS", 0):
            dark = room._frame(o, NIGHT, NIGHT, 600, 300, 300)
        self.assertGreater(ImageStat.Stat(lit.convert("L")).sum[0], ImageStat.Stat(dark.convert("L")).sum[0])

    def test_with_no_wall_a_thing_on_it_hangs_in_the_air_over_where_the_ground_begins(self):
        o = life.Organism(now=NOON, seed=1)
        o.wall = open_wall(horizon=52)
        lamp = thing(shape("oval", w=6, h=6, colour="straw", lit=True, tone=1), on="wall", y=50, x=0.7)
        o.things = [dict(lamp, id="m1")]
        for w, h in ((1500, 560), (600, 282), (400, 200)):
            n, sw, sh, tall = room._lens(w, h, room.aim(o, w, h))
            k = tall / 100
            topu = (tall - sh) / k
            foot = room.thing_foot(lamp, sw, k, topu, room.hangs(o.wall))[1] / k
            self.assertLessEqual(foot, 50.0)                # over where the ground begins
            self.assertGreaterEqual(foot - lang.top_of(lamp["shapes"]), topu - 1e-9)    # and all of it is seen
        on = lang.schema_for("plain-thing", HELD, "small", walled=False)["properties"]["on"]["description"]
        self.assertIn("hung in the air over the ground", on)

    def test_a_blob_sits_on_its_foot_and_fills_its_box(self):
        for w, h, x in ((14, 9, 0), (30, 6, 3), (5, 5, -2)):
            pts, _ = room._outline(shape("blob", w=w, h=h, x=x), 24)
            self.assertEqual((-0.5, 0.5, 0.0, 1.0), (min(u for u, _ in pts), max(u for u, _ in pts),
                                                     min(v for _, v in pts), max(v for _, v in pts)))
            im, (ox, oy) = room._picture([shape("blob", w=w, h=h, x=x, lit=False, tone=1)], 3.0)
            self.assertEqual(oy, im.getbbox()[3] - 1)       # its lowest row is its foot's

    def test_far_off_is_whole_however_close_the_view_is(self):
        o = life.Organism(now=NOON, seed=1)
        o.wall, o.scenery = open_wall(horizon=56), [MOUNTAIN]
        for w, h in ((1500, 560), (600, 282), (2400, 1200)):
            n, sw, sh, tall = room._lens(w, h, room.aim(o, w, h))
            k = tall / 100
            topu = (tall - sh) / k
            he, low = room.view(o.wall, topu)
            for _, x, foot, size, _ in room.copies_at(MOUNTAIN, NOON, sw, k, topu, he, low):
                self.assertGreaterEqual(foot / k - lang.top_of(MOUNTAIN["shapes"]) * size, topu, (w, h))

    def test_a_piece_spread_to_the_side_stays_inside_its_bound(self):
        for x in (0, 1):
            sc = piece(shape(), place="top", x=x, spread=0.15, copies=3)
            self.assertTrue(sc["spread"] / 2 <= sc["x"] <= 1 - sc["spread"] / 2, sc["x"])
            self.assertEqual(sc, piece(*sc["shapes"], **{k: v for k, v in sc.items() if k not in ("shapes", "name")}))


class Chance(unittest.TestCase):
    def test_what_chance_writes_of_its_surroundings_holds_and_can_be_seen(self):
        rng, figures = random.Random(8), set()
        held = ["ash", "rust", "teal", "straw", "ink", "moss"]
        for i in range(300):
            size = lang.SIZES[i % 3]
            raw = instinct.raw_scenery(rng, held, size)
            clean = lang.check_scenery(raw, held, size)
            self.assertEqual(clean, lang.check_scenery(clean, held, "large"))
            figures.add(json.dumps([s["p"] for s in raw["shapes"]]) + raw["place"])
            pic, _ = room.piece_picture(json.dumps(clean["shapes"], sort_keys=True), 2.0)
            self.assertGreaterEqual(sum(1 for a in pic.getchannel("A").getdata() if a), 6, raw)
            use = sorted(lang.USES)[i % 5]
            th = lang.check_thing(instinct.raw(f"{use}-thing", rng, held), use, held, size)
            self.assertEqual(th, lang.check_thing(th, use, held, "large"))
            for where in ("wall", "floor", "air"):
                paint = lang.check_paint(instinct.raw_paint(rng, where, held), where, held)
                self.assertEqual(paint, lang.check_paint(paint, where, held))
        self.assertGreaterEqual(len({f.split("]")[1] for f in figures}), 5)        # every place is written
        self.assertGreaterEqual(len(figures), 18)


if __name__ == "__main__":
    unittest.main()
