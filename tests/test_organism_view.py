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
from organism import body, life, mind, room  # noqa: E402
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


def hung(y, tall, x=0.8):
    """A thing on the wall: one block, its foot y units down the wall and its top tall units over that."""
    raw = {"name": "mark", "on": "wall", "x": x, "y": y, "shapes": [{"p": "rect", "x": 0, "y": 0, "w": 10, "h": tall,
                                                                      "colour": "sky"}]}
    return dict(lang.check_thing(raw, "plain", HELD, "medium"), id="w1")


def found(o, now, t, w, h, clear=0.0):
    """The picture, and the box in it of the organism's own body: what is gone from it when its body is not drawn.
    Its shadow, the room and the little effects are in both pictures, so they are not in the box."""
    im = room.frame(o, now, t, w, h, clear=clear)
    real = body.draw

    def no_body(spec, pose, ppu, against=None):
        layer, anchors = real(spec, pose, ppu, against)
        return Image.new("RGBA", layer.size), anchors

    with mock.patch.object(body, "draw", no_body):
        bare = room.frame(o, now, t, w, h, clear=clear)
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
        w, h = 2400, 560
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
        tower = {"name": "tower", "on": "floor", "x": 0.8, "shapes": [
            {"p": "rect", "x": 0, "y": 0, "w": 8, "h": 40, "colour": "sky"}]}
        o.things = [dict(lang.check_thing(tower, "plain", HELD, "large"), id="f1")]
        z = room.aim(o, w, h)                                              # a tall thing on the floor does too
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

    def test_the_view_eases_to_a_new_zoom_and_does_not_jump(self):
        w, h = 2400, 560
        o = life.Organism(now=NOON, seed=1)
        first = room.frame(o, NOON, 100.0, w, h)
        self.assertEqual(room.aim(o, w, h), room.zoom(o, w, h))            # a first look is where it aims: no ease
        self.assertAlmostEqual(room.MOST, shown_zoom(first), delta=0.03)
        for i in range(8):
            room.frame(o, NOON, 100.0 + i / 15, w, h)
        self.assertEqual(room.MOST, room.zoom(o, w, h))                    # and with nothing new it stays there
        o.things = [hung(22, 12)]
        want = room.aim(o, w, h)
        self.assertLess(want, room.MOST - 1.0)
        said, seen = [room.MOST], [room.MOST]
        for i in range(1, int((room.EASE + 0.5) * 15)):
            im = room.frame(o, NOON, 100.5 + i / 15, w, h)
            said.append(room.zoom(o, w, h))
            seen.append(shown_zoom(im))
        self.assertAlmostEqual(room.MOST, said[1], delta=0.03)             # it sets off slowly
        self.assertEqual(want, said[-1])                                   # and gets there
        self.assertGreater(len([z for z in said if want < z < room.MOST]), 15)
        for a, b, c, d in zip(said, said[1:], seen, seen[1:]):
            self.assertLessEqual(b, a)
            self.assertLess(a - b, 0.12, "the view jumped")
            self.assertLess(abs(c - d), 0.15, "the picture jumped")
            self.assertAlmostEqual(b, d, delta=0.03)                       # each picture is closed in by what it says
        o.things = []                                                      # the thing is unmade: it eases back in
        room.frame(o, NOON, 110.0, w, h)
        self.assertAlmostEqual(want, room.zoom(o, w, h), delta=0.01)
        room.frame(o, NOON, 110.0 + room.EASE / 2, w, h)
        self.assertAlmostEqual((want + room.MOST) / 2, room.zoom(o, w, h), delta=0.01)
        room.frame(o, NOON, 110.0 + room.EASE, w, h)
        self.assertEqual(room.MOST, room.zoom(o, w, h))
        o.things = [hung(22, 12)]                                          # a picture of another size starts where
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

    def test_every_pixel_of_the_art_is_one_size_however_far_it_is_closed_in(self):
        for z in (1.0, 1.2, 1.5, 1.786, 2.0, 2.4):
            for w, h in ((1500, 560), (2400, 1200), (489, 260), (800, 216), (120, 60)):
                n, sw, sh, tall = room._lens(w, h, z)
                self.assertLessEqual(tall / 100, body.PIXEL)               # the body is never scaled up by itself
                self.assertGreaterEqual(tall, sh)
                self.assertAlmostEqual(z, n * tall / h, delta=0.03 * z)
                self.assertLessEqual(n * tall, max(h * z, n * sh))         # and never closed in further than asked
                self.assertTrue(w <= sw * n < w + n and h <= sh * n < h + n)
        o = theirs()
        for w, h, now in ((1500, 560, NOON), (2400, 1200, NIGHT)):
            im = room.frame(o, now, 0.0, w, h)
            n = room._lens(w, h, room.zoom(o, w, h))[0]
            self.assertGreater(n, scene.pixel(h))                          # closed in, its pixels are larger
            small = im.resize((im.width // n, im.height // n), Image.Resampling.NEAREST)
            again = small.resize((small.width * n, small.height * n), Image.Resampling.NEAREST)
            whole = (0, 0, again.width, again.height)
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


class Screen(Home):
    def game(self, o, cols, rows, mode="kitty"):
        patch = mock.patch.object(screen.term, "term_size", lambda fd: (cols, rows, cols * 14, rows * 28))
        patch.start()
        self.addCleanup(patch.stop)
        prefs = screen.Prefs(self.home)
        prefs.d["panel"] = False                                           # the room has the whole window
        g = screen.Game(o, mind.Mind(why_not="turned off"), io.BytesIO(), None, mode, prefs=prefs, where=self.home)
        g.now = lambda: NOON + 1.0
        return g

    def clicked(self, g, col):
        g.o.last_touch = float("-inf")
        g.click(col, g.band_top + g.band // 2)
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

    def test_a_click_on_the_edge_of_a_wide_one_touches_it(self):
        o = life.Organism(now=NOON, seed=1)
        o.body = lang.check_body({"form": "block", "w": 32, "h": 12}, HELD, "medium")
        g = self.game(o, 110, 30)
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
