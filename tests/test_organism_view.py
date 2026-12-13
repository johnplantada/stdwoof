"""The view of the organism's room: how far the picture closes in on what there is to see (organism/room.py), and
that the screen (organism/main.py) agrees with it.

    .venv/bin/python -m unittest tests.test_organism_view

Nothing here calls Claude or touches your own organism: each test has a save folder of its own.
"""

import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageChops  # noqa: E402

from mypet import scene  # noqa: E402
from organism import body, instinct, life, mind, room  # noqa: E402
from organism import language as lang  # noqa: E402
from organism import main as screen  # noqa: E402
from organism.acts import Do  # noqa: E402

NOON = time.mktime((2026, 6, 10, 12, 0, 0, 0, 0, -1))
NIGHT = time.mktime((2026, 6, 10, 23, 0, 0, 0, 0, -1))
HELD = ["ash", "sky", "bone", "ice", "plum", "straw"]

# The organism of the person who plays this, as it was when they said it was too small to see: a small ball with
# an eye, feelers, legs, wings, a glow, four more eyes, a tail, a mouth and spikes.
BODY = {"form": "ball", "w": 12.0, "h": 9.0, "skin": "ash", "belly": "ash", "accent": "ash", "coat": "smooth",
        "pattern": "none", "lumps": 0.0}
PARTS = [("eye", "dot", 0, 1, 0, False, "bone", 3.0, 0.0, "twitches"),
         ("feeler", "thread", 90, 2, 60, True, "sky", 1.0, 5.5, "twitches"),
         ("leg", "jointed", 270, 2, 40, True, "ice", 1.5, 6.0, "twitches"),
         ("wing", "feather", 90, 2, 60, True, "sky", 4.0, 10.0, "twitches"),
         ("glow", "orb", 90, 1, 0, False, "bone", 3.0, 0.0, "pulses"),
         ("eye", "slit", 180, 2, 40, True, "sky", 4.0, 0.0, "trails"),
         ("tail", "whip", 180, 1, 0, False, "ash", 2.0, 8.0, "trails"),
         ("mouth", "maw", 0, 1, 40, False, "plum", 3.0, 0.0, "twitches"),
         ("spike", "spine", 45, 2, 60, True, "straw", 1.2, 3.0, "twitches")]
FIELDS = ("kind", "style", "at", "count", "fan", "pair", "colour", "wide", "long", "sway")


def theirs(now=NOON):
    o = life.Organism(now=now, seed=7)
    o.body = dict(BODY)
    o.parts = [dict(zip(FIELDS, p), name=f"{p[0]}{i}", on="body", id=f"m{i}") for i, p in enumerate(PARTS)]
    o.parts[7]["voice"] = {"shape": "chirp", "pitch": 420, "slide": 0.4}
    o._grants = None
    return o


def largest(now=NOON):
    """As large as the language lets one be: the largest body on the longest legs, under a head on a long neck."""
    o = life.Organism(now=now, seed=7)
    o.body = lang.check_body({"form": "block", "w": 999, "h": 999}, HELD, "large")
    most = {"long": 999, "wide": 999, "neck": 999, "count": 2, "pair": True}
    head = lang.check_part(dict(most, name="head", style="block", at=90), "lobe", HELD, "large")
    legs = lang.check_part(dict(most, style="stilt", at=270), "leg", HELD, "large")
    wings = lang.check_part(dict(most, style="feather", at=90, on="head"), "wing", HELD, "large", ("body", "head"))
    o.parts = [dict(p, id=f"m{i}") for i, p in enumerate((head, legs, wings))]
    o._grants = None
    return o


def hung(y, tall, x=0.8, tone=0):
    """A thing on the wall: one block, its foot y units down the wall and its top tall units over that. With a tone
    it is not of the first shapes, plain, so it is slid down into what is seen."""
    raw = {"name": "mark", "on": "wall", "x": x, "y": y, "shapes": [{"p": "rect", "x": 0, "y": 0, "w": 10, "h": tall,
                                                                      "colour": "sky", "tone": tone}]}
    return dict(lang.check_thing(raw, "plain", HELD, "medium"), id="w1")


def tower(x=0.8):
    """A thing on the floor as tall as a pile may be: two blocks, one on the other."""
    raw = {"name": "tower", "on": "floor", "x": x, "shapes": [{"p": "rect", "x": 0, "y": 0, "w": 8, "h": 40,
                                                                "colour": "sky"},
                                                               {"p": "rect", "x": 0, "y": 40, "w": 6, "h": 40,
                                                                "colour": "ice"}]}
    return dict(lang.check_thing(raw, "plain", HELD, "large"), id="f1")


def found(o, now, t, w, h, clear=0.0):
    """The picture, and the box in it of the organism's own body: what is gone from it when its body is not drawn.
    Its shadow, the room and the little effects are in both pictures, so they are not in the box. The picture with
    its body is drawn first, so that how far it reaches is measured from it, and last, so that what the frame keeps
    of it (where a click is on it) is of that one."""
    room.frame(o, now, t, w, h, clear=clear)
    real = body.draw

    def no_body(spec, pose, ppu, against=None):
        layer, anchors = real(spec, pose, ppu, against)
        return Image.new("RGBA", layer.size), anchors

    with mock.patch.object(body, "draw", no_body):
        bare = room.frame(o, now, t, w, h, clear=clear)
    im = room.frame(o, now, t, w, h, clear=clear)
    return im, ImageChops.difference(im, bare).getbbox()


def shown_zoom(im):
    """How far a picture of a bare room is closed in, read off it: the floor is the bottom 40 units of the room."""
    edge = room._shade(room.BARE_FLOOR, 0.3)                # the dark line where the wall meets the floor
    px = im.load()
    y = next(y for y in range(im.height) if px[0, y] == edge)
    return (im.height - y) * 100 / ((100 - room.FLOOR) * im.height)


def unit(o, w, h, clear=0.0):
    """Pixels a unit of the room takes in the picture now."""
    return h * room.zoom(o, w, h, clear) / 100


class Home(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        old = {k: os.environ.get(k) for k in ("MY_ORGANISM_HOME", "MY_PET_HOME")}
        os.environ["MY_ORGANISM_HOME"] = os.environ["MY_PET_HOME"] = self.home
        self.addCleanup(lambda: [os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)
                                 for k, v in old.items()])


class View(Home):
    def test_a_new_blob_is_drawn_larger_than_in_the_whole_room_and_all_of_it_is_seen(self):
        w, h = 1500, 560
        near, far = life.Organism(now=NOON, seed=1), life.Organism(now=NOON, seed=1)
        im, box = found(near, NOON, 0.0, w, h)
        with mock.patch.object(room, "aim", lambda *a, **k: 1.0):          # the whole room, as it always was drawn
            whole, was = found(far, NOON, 0.0, w, h)
        z = room.zoom(near, w, h)
        self.assertGreater(z, 1.5)
        self.assertAlmostEqual(z, shown_zoom(im), delta=0.03)              # the picture is closed in by what it says
        self.assertAlmostEqual(1.0, shown_zoom(whole), delta=0.03)
        self.assertGreater(box[2] - box[0], 1.5 * (was[2] - was[0]))
        self.assertGreater(box[3] - box[1], 1.5 * (was[3] - was[1]))
        self.assertGreater(box[1], 2 * unit(near, w, h))                   # air over it
        self.assertLess(box[3], h - 4 * unit(near, w, h))                  # and floor under it
        self.assertTrue(0 < box[0] and box[2] < w)

    def whole(self, o, do, age, t, w, h, flying=False, **data):
        """It is drawn doing this, all of it, with air over it."""
        o.act = life.Act(do, NOON, 30.0, **data)
        o.to, o.v = (0.9, o.grants()["speed"]) if flying else (None, 0.0)
        _, box = found(o, NOON + age, t, w, h)
        said = f"{do} at {age}s{' in the air' if flying else ''} in {w}x{h}"
        self.assertIsNotNone(box, f"{said}: it is not drawn")
        self.assertGreaterEqual(box[1], 2 * unit(o, w, h), f"{said}: its top is cut off, or has no air over it")
        self.assertLessEqual(box[3], h)

    def test_their_organism_is_whole_in_every_act_and_in_the_air(self):
        o = theirs()
        before = json.dumps([o.body, o.parts], sort_keys=True)
        play = {"name": "toy", "use": "play", "on": "floor", "x": 0.5, "y": 0.0, "front": 0, "shapes": []}
        for w, h in ((2400, 560), (600, 260)):
            z = room.aim(o, w, h)
            self.assertGreater(z, 1.2, "the test is of a view that is closed in")
            t = 0.0
            for do in (d for d in Do if d != Do.DO):
                for flying in ((False, True) if do in (Do.WANDER, Do.GO) else (False,)):
                    for age in (0.0, 0.22, 0.35, 0.5, 0.75, 1.0, 1.4, 3.0):
                        t += 0.37
                        self.whole(o, do, age, t, w, h, flying, **({"thing": play} if do == Do.USE else {}))
            self.assertEqual(z, room.zoom(o, w, h))                        # and none of that moved the view
        self.assertEqual(before, json.dumps([o.body, o.parts], sort_keys=True))    # looking at it changes nothing

    def test_an_ability_that_lifts_it_draws_the_view_back_and_it_is_whole_through_it(self):
        o, w, h = theirs(), 2400, 560
        free = room.aim(o, w, h)
        leap = lang.check_ability({"name": "leap", "seconds": 2.0, "keys": [
            {"at": 0}, {"at": 0.5, "lift": 16, "squash": -0.3, "spread": 1, "reach": 1}, {"at": 1}]})
        o.abilities.append(dict(leap, id="a1"))
        self.assertLess(room.aim(o, w, h), free - 0.1)
        self.assertGreater(room.aim(o, w, h), 1.0)
        o._view = None
        for i in range(21):
            self.whole(o, Do.DO, i / 10, 0.37 * i, w, h, ability=o.abilities[0])

    def test_the_largest_organism_is_shown_in_the_whole_room_as_ever(self):
        o = largest()
        self.assertGreater(body.draw(o.spec(), {}, 2.0)[1]["height"], 60)
        for w, h in ((2400, 560), (1500, 560), (600, 260)):
            self.assertEqual(1.0, room.aim(o, w, h))
            n = scene.pixel(h)                                             # the picture as it was before any zoom:
            self.assertEqual((n, -(-w // n), -(-h // n), -(-h // n)), room._lens(w, h, 1.0))     # all of it is seen
            im, box = found(o, NOON, 0.0, w, h)
            self.assertAlmostEqual(1.0, shown_zoom(im), delta=0.03)
            self.assertGreater(box[1], 0)

    def test_a_thing_high_on_the_wall_keeps_the_view_back_and_is_whole(self):
        w, h = 2400, 560                                                   # of the first shapes, plain: as ever
        o = life.Organism(now=NOON, seed=1)
        free = room.aim(o, w, h)
        self.assertEqual(room.MOST, free)
        for y, tall in ((50, 8), (22, 12), (14, 12)):
            o.things = [hung(y, tall)]
            z = room.aim(o, w, h)
            self.assertLess(z, free, f"a thing {y} units down the wall")
            self.assertAlmostEqual(100 / (100 - y + tall + 2), z, delta=0.001)
            o._view = None
            with_it = room.frame(o, NOON, 0.0, w, h)
            thing, o.things = o.things, []
            with mock.patch.object(room, "aim", lambda *a, **k: z):
                without = room.frame(o, NOON, 0.0, w, h)
            o.things = thing
            box = ImageChops.difference(with_it, without).getbbox()
            k = h * z / 100
            self.assertGreaterEqual(box[1], k, "its top is at the edge of the picture, or out of it")
            self.assertAlmostEqual(tall * k, box[3] - box[1], delta=1.5 * k)
            free = z

    def test_a_thing_hung_on_the_wall_is_slid_down_into_view_and_is_whole(self):
        w, h = 2400, 560
        o = life.Organism(now=NOON, seed=1)
        self.assertEqual(room.MOST, room.aim(o, w, h))
        for y, tall in ((50, 8), (22, 12), (14, 20), (12, 24)):
            o.things = [hung(y, tall, tone=1)]
            z = room.aim(o, w, h)                                          # it needs only to fit over the skirting
            self.assertAlmostEqual(min(room.MOST, 100 / (46 + tall), 100 * w / (room.WIDE * h)), z, delta=0.001)
            o._view = None
            with_it = room.frame(o, NOON, 0.0, w, h)
            thing, o.things = o.things, []
            with mock.patch.object(room, "aim", lambda *a, **k: z):
                without = room.frame(o, NOON, 0.0, w, h)
            o.things = thing
            box = ImageChops.difference(with_it, without).getbbox()
            k = h * z / 100
            self.assertGreaterEqual(box[1], k, "its top is at the edge of the picture, or out of it")
            self.assertAlmostEqual(tall * k, box[3] - box[1], delta=1.5 * k)
            self.assertLess(box[3], h - (100 - 56) * k + k, "it is drawn over the skirting")
        o.things = [hung(30, 12, tone=1)]                                  # the whole room: where it always was
        self.assertEqual(30 * 2.0, room.thing_foot(o.things[0], 400, 2.0, 0.0)[1])
        tower = {"name": "tower", "on": "floor", "x": 0.8, "shapes": [
            {"p": "rect", "x": 0, "y": 0, "w": 8, "h": 40, "colour": "sky"}]}
        o.things = [dict(lang.check_thing(tower, "plain", HELD, "large"), id="f1")]
        z = room.aim(o, w, h)                                              # a tall thing on the floor draws it back
        self.assertAlmostEqual(100 / (100 - room.GROUND + room.STAND + 40 + 2), z, delta=0.001)

    def test_a_narrow_window_keeps_the_room_wide(self):
        o = life.Organism(now=NOON, seed=1)
        for w, h in ((600, 400), (640, 336), (800, 400), (489, 260), (1500, 560), (120, 60), (300, 400)):
            z = room.aim(o, w, h)
            self.assertGreaterEqual(z, 1.0)
            across = w / (h * z / 100)                                     # units of the room across the picture
            self.assertGreaterEqual(across, min(room.WIDE, w / (h / 100)) - 1e-6, f"{w}x{h}")
            if w / (h / 100) > room.WIDE:                                  # it closes in as far as that lets it
                self.assertAlmostEqual(min(room.MOST, w / (h / 100) / room.WIDE), z, delta=0.001)
                im = room.frame(o, NOON, 0.0, w, h)
                self.assertGreaterEqual(w / (shown_zoom(im) * h / 100), room.WIDE - 3, f"{w}x{h}")
            else:
                self.assertEqual(1.0, z)

    def test_the_view_draws_back_at_once_and_eases_in_without_a_jump(self):
        w, h = 2400, 560
        o = life.Organism(now=NOON, seed=1)
        first = room.frame(o, NOON, 100.0, w, h)
        self.assertEqual(room.aim(o, w, h), room.zoom(o, w, h))            # a first look is where it aims: no ease
        self.assertAlmostEqual(room.MOST, shown_zoom(first), delta=0.03)
        for i in range(8):
            room.frame(o, NOON, 100.0 + i / 15, w, h)
        self.assertEqual(room.MOST, room.zoom(o, w, h))                    # and with nothing new it stays there
        o.things = [tower()]                                               # it makes a thing as tall as may be:
        want = room.aim(o, w, h)                                           # the very next picture shows all of it
        self.assertLess(want, room.MOST - 1.0)
        im = room.frame(o, NOON, 100.6, w, h)
        self.assertEqual(want, room.zoom(o, w, h))
        self.assertAlmostEqual(want, shown_zoom(im), delta=0.03)
        o.things = []                                                      # the thing is unmade: it eases back in
        said, seen = [want], [shown_zoom(im)]
        for i in range(1, int((room.EASE + 0.5) * 15)):
            im = room.frame(o, NOON, 101.0 + i / 15, w, h)
            said.append(room.zoom(o, w, h))
            seen.append(shown_zoom(im))
        self.assertAlmostEqual(want, said[1], delta=0.03)                  # it sets off slowly
        self.assertEqual(room.MOST, said[-1])                              # and gets there
        self.assertGreater(len([z for z in said if want < z < room.MOST]), 15)
        for a, b, c, d in zip(said, said[1:], seen, seen[1:]):
            self.assertGreaterEqual(b, a)
            self.assertLess(b - a, 0.12, "the view jumped")
            self.assertLess(abs(c - d), 0.15, "the picture jumped")
            self.assertAlmostEqual(b, d, delta=0.03)                       # each picture is closed in by what it says
        o.things = [tower()]
        room.frame(o, NOON, 110.0, w, h)
        o.things = []                                                      # the clock steps back part way through:
        room.frame(o, NOON, 112.0, w, h)                                   # the view goes on from where it is
        room.frame(o, NOON, 112.0 + room.EASE / 2, w, h)
        mid = room.zoom(o, w, h)
        self.assertTrue(want + 0.3 < mid < room.MOST - 0.3)
        for t in (111.0, 111.0 + 1 / 15, 111.0 + 2 / 15):
            room.frame(o, NOON, t, w, h)
            self.assertAlmostEqual(mid, room.zoom(o, w, h), delta=0.05, msg="the view jumped")
        room.frame(o, NOON, 111.0 + room.EASE, w, h)
        self.assertEqual(room.MOST, room.zoom(o, w, h))
        o.things = [tower()]                                          # a picture of another size starts where
        room.frame(o, NOON, 120.0, w, h)                                   # it aims, part way through an ease or not
        room.frame(o, NOON, 120.2, 1200, 560)
        self.assertEqual(room.aim(o, 1200, 560), room.zoom(o, 1200, 560))

    def test_where_it_is_said_to_be_is_where_it_is_drawn_closed_in(self):
        for w, h in ((1500, 560), (900, 260)):
            o = life.Organism(now=NOON, seed=1)
            o.x = 0.08
            o.act = life.Act(Do.STILL, NOON, 30.0)
            room.frame(o, NOON, 0.0, w, h)                                 # head() is of the frame before
            _, box = found(o, NOON, 0.0, w, h)
            z, k = room.zoom(o, w, h), unit(o, w, h)
            self.assertGreater(z, 1.5)
            px, share = room.where(o, w, h)
            self.assertAlmostEqual((box[0] + box[2]) / 2, px, delta=1.2 * k)
            self.assertAlmostEqual(px / w, share)
            hx, hy = room.head(o, w, h)
            self.assertAlmostEqual(box[1] - 1.5 * k, hy, delta=k)          # a unit and a half over its top
            self.assertAlmostEqual(px, hx, delta=3 * k)
            a, b = room.across(o, w, h)
            self.assertAlmostEqual(box[0] / w, a, delta=k / w)
            self.assertAlmostEqual(box[2] / w, b, delta=k / w)
            # In the whole room it would be further left and lower in the picture: more than these allow.
            self.assertGreater(px - scene._x(o.x, w, h / 100), 2 * k)

    def test_the_picture_is_the_size_asked_for_at_every_zoom(self):
        blob, full, big = life.Organism(now=NOON, seed=1), theirs(), largest()
        full.things = [hung(40, 8)]
        zooms = set()
        for o in (blob, full, big):
            for w, h in ((1500, 560), (2400, 1200), (489, 260), (701, 131), (356, 184), (120, 60), (40, 20), (97, 333)):
                for now in (NOON, NIGHT):
                    for clear in (0.0, 0.2):
                        im = room.frame(o, now, 0.0, w, h, clear=clear)
                        self.assertEqual(((w, h), "RGB"), (im.size, im.mode))
                        zooms.add(round(room.zoom(o, w, h, clear), 2))
        self.assertGreater(len(zooms), 4)
        self.assertEqual(1.0, min(zooms))
        self.assertGreater(max(zooms), 2.0)

    def test_a_pixel_of_the_art_is_the_size_it_is_in_the_whole_room_however_far_it_is_closed_in(self):
        for w, h in ((1500, 560), (2400, 1200), (330, 260), (489, 260), (800, 216), (120, 60), (41, 23)):
            whole = room._lens(w, h, 1.0)
            for z in (1.0, 1.1, 1.2, 1.35, 1.5, 1.786, 2.0, 2.4):          # every zoom an ease goes through
                n, sw, sh, tall = room._lens(w, h, z)
                self.assertEqual(scene.pixel(h), n, f"{w}x{h} at {z}")     # one size of pixel all through an ease
                self.assertGreaterEqual(tall, whole[3])                    # so it is never coarser than the whole room
                self.assertLessEqual(tall / 100, body.PIXEL)               # the body is drawn as fine, not scaled up
                self.assertGreaterEqual(tall, sh)
                self.assertAlmostEqual(z, n * tall / h, delta=0.03 * z)
                self.assertLessEqual(n * tall, max(h * z, n * sh))         # and never closed in further than asked
                self.assertTrue(w <= sw * n < w + n and h <= sh * n < h + n)
        o = theirs()
        for w, h, now in ((1500, 560, NOON), (2400, 1200, NIGHT)):
            im = room.frame(o, now, 0.0, w, h)
            n = room._lens(w, h, room.zoom(o, w, h))[0]
            self.assertGreater(n, 1)
            whole = (0, 0, im.width // n * n, im.height // n * n)
            small = im.crop(whole).resize((im.width // n, im.height // n), Image.Resampling.NEAREST)
            again = small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST)
            self.assertIsNone(ImageChops.difference(im.crop(whole), again).getbbox())    # all of it is n by n blocks

    def test_what_it_was_measured_by_is_kept_and_a_making_measures_it_again(self):
        o = theirs()
        room.reach.cache_clear()
        a = room.aim(o, 2400, 560)
        for _ in range(5):
            room.frame(o, NOON, 0.0, 2400, 560)
        self.assertEqual(1, room.reach.cache_info().misses)                # posing it is not done every frame
        o.parts = [dict(p, style="stilt", long=22.0) if p["kind"] == "leg" else p for p in o.parts]
        self.assertLess(room.aim(o, 2400, 560), a)                         # it grew taller: the view draws back
        self.assertEqual(2, room.reach.cache_info().misses)

    def test_how_high_it_comes_is_measured_in_the_air_on_its_wings_as_well(self):
        o = theirs()
        spec = o.spec()
        room.reach.cache_clear()
        self.addCleanup(room.reach.cache_clear)
        with mock.patch.object(room, "PEAKS", ()):                         # leave out its bloom and its hop
            up = room.reach(json.dumps(spec, sort_keys=True), "[]")[0]
        flying = max(body.draw(spec, body.pose_for(spec, Do.WANDER, 1.0, c / 10, True, 1.0), 2.0)[1]["top"][1]
                     for c in range(26))
        standing = body.draw(spec, {}, 2.0)[1]["top"][1]
        self.assertGreater(flying, standing + 4)
        self.assertGreater(up, flying - room.AIR / 2)                      # AIR covers the rest of a wing beat

    def test_reaching_further_than_was_measured_at_the_end_of_the_room_it_is_moved_in_for_the_moment(self):
        spec = instinct.creature(12, parts=1)                              # a drop with a tentacle, at play
        w, h, clear = 330, 260, 0.135
        for x, face in ((lang.EDGE[0], 1), (lang.EDGE[1], -1)):
            o = life.Organism(now=NOON, seed=1)
            o.body, o.parts, o._grants = spec["body"], [dict(p, id=f"m{i}") for i, p in enumerate(spec["parts"])], None
            o.x, o.face = x, face
            o.act = life.Act(Do.USE, NOON - 3.0, 30.0, thing={"use": "play"})
            room.frame(o, NOON, NOON, w, h, clear=clear)
            self.assertNotEqual(0.0, o._moved, "the test is of a moment it reaches further than measured")
            a, b = room.across(o, w, h, clear)                                 # as its body was drawn
            self.assertTrue(0 <= a < b <= 1, f"at {x}: {a:.3f} to {b:.3f} of the picture")
            self.assertTrue(a * w < room.head(o, w, h, clear)[0] < b * w)
            quiet = room.frame(o, NOON, NOON, w, h, clear=clear)
            o.flash = ("touch", NOON - 0.3)                                    # its effects are moved with it, and
            ring = ImageChops.difference(room.frame(o, NOON, NOON, w, h, clear=clear), quiet).getbbox()
            k = unit(o, w, h, clear)                                           # where it is said to be is moved too
            self.assertAlmostEqual((ring[0] + ring[2]) / 2, room.where(o, w, h, clear)[0], delta=1.5 * k)

    def test_cut_short_in_the_air_it_is_set_down_over_a_quarter_of_a_second(self):
        w, h = 600, 260
        for cut in ("touched", "sent elsewhere"):
            o = theirs()
            o.x, o.to, o.v = 0.3, 0.9, o.grants()["speed"]
            o.act = life.Act(Do.WANDER, NOON, 30.0)
            lifts = []
            for i in range(20):
                now = NOON + 1.0 + i / 15
                if i == 5:
                    if cut == "touched":
                        o.to, o.v, o.act = None, 0.0, life.Act(Do.TOUCHED, now, 1.2)
                    else:                                                  # off the other way: it slows to a stop
                        o.v = 0.0
                room.frame(o, now, now, w, h)
                lifts.append(o._anchors["lift"])
            said = f"{cut}: {[round(v, 1) for v in lifts]}"
            self.assertGreater(min(lifts[:5]), 5.0, said)                  # it was in the air
            self.assertGreater(lifts[5], 3.0, said)                        # not on the floor in the next frame
            for a, b in zip(lifts[4:], lifts[5:]):
                self.assertLess(a - b, room.SET_DOWN / 15 + 1.5, said)        # (and a wing beat)
            self.assertTrue(lifts[5] > lifts[6] > lifts[7], said)          # it comes down
            if cut == "touched":
                self.assertLess(lifts[9], 0.15, said)                      # and is down in under a third of a second
                                                                           # (to a pixel of the drawing)

    def test_the_floor_its_stride_is_fitted_to_is_the_floor_it_is_drawn_crossing(self):
        """The pose is told how many units of floor a share of its way across the room is, as the room draws it
        (with its line drawn in from each end for its breadth): its centre goes that far, so its feet stay put."""
        told, real = [], body.pose_for

        def pose_for(*args, **kwargs):
            told.extend(args[7:])                                          # (reach() tells it nothing)
            return real(*args, **kwargs)
        for w, h, clear in ((330, 260, 0.135), (650, 260, 0.125), (1500, 560, 0.0)):
            o = theirs()
            o.parts, o._grants = [p for p in o.parts if p["kind"] != "wing"], None     # it walks
            o.x, o.to, o.v, o.act = 0.3, 0.9, o.grants()["speed"], life.Act(Do.WANDER, NOON, 30.0)
            at = []
            for x in (0.3, 0.3 + o.v / 15):                                # a frame apart at full speed
                o.x = x
                with mock.patch.object(body, "pose_for", pose_for):
                    room.frame(o, NOON + 1.0, NOON + 1.0, w, h, clear=clear)
                n, _, _, tall = room._lens(w, h, room.zoom(o, w, h, clear))
                at.append(room.where(o, w, h, clear)[0] / (n * tall / 100))
            self.assertEqual(0.0, o._moved)
            self.assertAlmostEqual(1.0, (at[1] - at[0]) / (told[-1] * o.v / 15), delta=0.02, msg=f"{w}x{h}")

    def test_a_short_thought_is_on_paper_however_far_it_is_closed_in(self):
        w, h = 2400, 560
        bubble = {"box": (0.46, 0.2, 0.54, 0.27), "to": (0.5, 0.6), "thought": True}
        x0, y0, x1, y1 = round(0.47 * w), round(0.21 * h), round(0.53 * w), round(0.26 * h)
        shares = []
        for z in (1.0, room.MOST):
            o = life.Organism(now=NOON, seed=1)
            with mock.patch.object(room, "aim", lambda *a, **k: z):
                im = room.frame(o, NOON, 0.0, w, h, bubble=bubble)
            inside = im.crop((x0, y0, x1, y1))
            off = ImageChops.difference(inside, Image.new("RGB", inside.size, scene.PAPER)).convert("L")
            shares.append(off.histogram()[0] / (inside.width * inside.height))
        self.assertGreater(shares[0], 0.8)
        self.assertAlmostEqual(shares[0], shares[1], delta=0.05)           # its edge is no thicker closed in

    def test_the_ring_of_a_sound_is_over_its_head(self):
        w, h = 600, 260
        for o in (theirs(), life.Organism(now=NOON, seed=1)):
            o.flash = None
            _, box = found(o, NOON, 0.0, w, h)
            quiet = room.frame(o, NOON, 0.0, w, h)
            o.flash = ("sound", NOON - 0.1)
            ring = ImageChops.difference(room.frame(o, NOON, 0.0, w, h), quiet).getbbox()
            self.assertLessEqual(ring[3], box[1], "the ring crosses its head")


class Screen(Home):
    def game(self, o, cols, rows, mode="kitty", log=False):
        patch = mock.patch.object(screen.term, "term_size", lambda fd: (cols, rows, cols * 14, rows * 28))
        patch.start()
        self.addCleanup(patch.stop)
        prefs = screen.Prefs(self.home)
        prefs.d["panel"] = log                                             # without it the room has the whole window
        g = screen.Game(o, mind.Mind(why_not="turned off"), io.BytesIO(), None, mode, prefs=prefs, where=self.home)
        g.now = lambda: NOON + 1.0
        return g

    def clicked(self, g, col):
        """Whether a click in that column, on the row of the middle of where it is drawn, touches it."""
        g.o.last_touch = float("-inf")
        _, y0, _, y1 = room.box(g.o, g.px_w, g.px_h, g.clear)
        g.click(col, g.band_top + int((y0 + y1) / 2 * g.band))
        return g.o.last_touch > float("-inf")

    def test_a_click_on_it_touches_it_closed_in_and_a_click_beside_it_does_not(self):
        for mode in ("kitty", "blocks"):
            o = life.Organism(now=NOON, seed=1)
            o.x = 0.3
            g = self.game(o, 200, 30, mode)
            g.draw(), g.draw()
            self.assertGreater(room.zoom(o, g.px_w, g.px_h, g.clear), 2.0, mode)
            _, box = found(o, g.now(), g.now(), g.px_w, g.px_h, g.clear)
            left, right = box[0] / g.px_w * g.room, box[2] / g.px_w * g.room      # its edges, in columns
            self.assertLess(right - left, 0.1 * g.room)
            for col in (int(left), round((left + right) / 2), int(right)):
                self.assertTrue(self.clicked(g, col), f"{mode}: a click on it, column {col} of {left:.1f}-{right:.1f}")
            for col in (int(left) - 3, int(right) + 3, 2, g.room - 3):
                self.assertFalse(self.clicked(g, col), f"{mode}: a click beside it at column {col}")
            self.assertFalse(self.clicked(g, g.room + 2))

    def test_with_the_log_beside_it_it_is_closed_in_and_none_of_it_is_past_the_side_at_either_end(self):
        for cols, rows in ((120, 30), (150, 40)):
            g = self.game(theirs(), cols, rows, log=True)
            g.draw()
            self.assertGreater(g.panel_w, 0)
            w, h, clear = g.px_w, g.px_h, g.clear
            self.assertGreaterEqual(room.zoom(g.o, w, h, clear), 1.2, f"{cols}x{rows}")   # it fits the whole floor
            for x in lang.EDGE:
                for face in (1, -1):
                    for flying in (False, True):
                        o = theirs()
                        o.x, o.face = x, face
                        o.act = life.Act(Do.WANDER if flying else Do.PULSE, NOON - 1.0, 30.0)
                        speed = face * o.grants()["speed"]
                        o.to, o.v = (lang.EDGE[1] if face > 0 else lang.EDGE[0], speed) if flying else (None, 0.0)
                        o.motes = [{"x": x, "colour": "sky", "at": NOON - 5, "worth": 1.0}]
                        said = f"{cols}x{rows} at {x} facing {face}{' flying' if flying else ''}"
                        im, box = found(o, NOON, NOON, w, h, clear)
                        self.assertTrue(0 < box[0] and box[2] < w, f"{said}: {box} of {w}")
                        a, b = room.across(o, w, h, clear)                 # what a click is on agrees with it
                        k = unit(o, w, h, clear)
                        self.assertAlmostEqual(box[0] / w, a, delta=k / w, msg=said)
                        self.assertAlmostEqual(box[2] / w, b, delta=k / w, msg=said)
                        self.assertTrue(box[0] < room.head(o, w, h, clear)[0] < box[2], said)
                        fed = o.motes.pop()                                # what it was fed lies under it
                        mote = ImageChops.difference(im, room.frame(o, NOON, NOON, w, h, clear=clear)).getbbox()
                        o.motes.append(fed)
                        under = room.where(o, w, h, clear)[0]
                        self.assertAlmostEqual((mote[0] + mote[2]) / 2, under, delta=k, msg=said)

    def test_a_click_on_the_tip_of_its_wing_touches_it(self):
        o = theirs()
        g = self.game(o, 150, 40)
        g.draw(), g.draw()
        _, box = found(o, g.now(), g.now(), g.px_w, g.px_h, g.clear)
        left, right = box[0] / g.px_w * g.room, box[2] / g.px_w * g.room
        k = unit(o, g.px_w, g.px_h, g.clear)
        made = (o.body["w"] + 2) * k / g.px_w * g.room                     # the width it was made, in columns
        self.assertGreater(right - left, made + 6)                         # its wings and tail reach well past it
        for col in (int(left), int(right)):
            self.assertTrue(self.clicked(g, col), f"a click at column {col} of {left:.1f}-{right:.1f}")
        self.assertFalse(self.clicked(g, int(left) - 3))
        self.assertFalse(self.clicked(g, int(right) + 3))

    def test_a_click_on_the_edge_of_a_wide_one_touches_it(self):
        o = life.Organism(now=NOON, seed=1)
        o.body = lang.check_body({"form": "block", "w": 32, "h": 12}, HELD, "medium")
        g = self.game(o, 100, 30)
        g.draw(), g.draw()
        z = room.zoom(o, g.px_w, g.px_h, g.clear)
        self.assertGreater(z, 1.2)
        self.assertAlmostEqual(room.WIDE, g.px_w / (g.px_h * z / 100), delta=0.5)      # as near as the room lets it
        _, box = found(o, g.now(), g.now(), g.px_w, g.px_h, g.clear)
        left, right = box[0] / g.px_w * g.room, box[2] / g.px_w * g.room
        self.assertGreater(right - left, 0.18 * g.room)                    # wider than a click used to reach
        for col in (int(left), int(right)):
            self.assertTrue(self.clicked(g, col), f"a click on it at column {col} of {left:.1f}-{right:.1f}")
        self.assertFalse(self.clicked(g, int(left) - 5))                   # a cell or two beside it still counts
        self.assertFalse(self.clicked(g, int(right) + 5))

    def test_a_thought_has_room_over_its_head_however_high_it_comes(self):
        words = "warm and near and something else is here " * 4            # three rows of it
        play = {"name": "toy", "use": "play", "on": "floor", "x": 0.5, "y": 0.0, "front": 0, "shapes": []}
        for cols, rows in ((200, 14), (200, 30), (86, 30), (60, 20)):
            o = theirs()
            g = self.game(o, cols, rows)
            g.draw()
            if (cols, rows) == (200, 14):                                  # a short window: the words are what holds
                self.assertLess(room.aim(o, g.px_w, g.px_h, g.clear), room.aim(o, g.px_w, g.px_h) - 0.3)     # it back
            for do, age, data in ((Do.PULSE, 1.0, {}), (Do.BLOOM, 0.33, {}), (Do.USE, 0.37, {"thing": play})):
                o.act = life.Act(do, g.now() - age, 30.0, **data)
                o.say(words, g.now(), 60.0, thought=True)
                real, drawn = room.frame, []
                with mock.patch.object(room, "frame", lambda *a, **k: drawn.append(real(*a, **k)) or drawn[-1]):
                    g.draw(), g.draw()                                     # the second knows where its head is
                self.assertAlmostEqual(room.zoom(o, g.px_w, g.px_h, g.clear), shown_zoom(drawn[-1]), delta=0.03)
                lines, _, (col, top, wide, n), (hc, hr) = g.bubble()
                self.assertEqual(3, n)
                self.assertGreaterEqual(top, g.bubble_top())
                self.assertLessEqual(top + n - 1, int(hr) - 2, f"{do} in {cols}x{rows}: the thought is over its face")
                im, box = found(o, g.now(), g.now(), g.px_w, g.px_h, g.clear)
                self.assertGreater(box[1] / g.px_h * g.band, top + n, f"{do} in {cols}x{rows}")


if __name__ == "__main__":
    unittest.main()
