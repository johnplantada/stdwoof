"""Tests for the organism's body: any body the language can say is drawn, in every act, standing on its floor.

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest tests.test_organism_body
"""

import copy
import json
import math
import time
import unittest

from organism import body, instinct, language as lang
from organism.acts import Do

BLOB = {"body": dict(lang.BODY0), "parts": []}
HELD = ["ash", "ember", "bone", "soot"]
PPUS = (1.0, 2.0, 2.6)


def made(form, *parts, held=HELD):
    """A body written by hand, checked as the organism's own makings are."""
    out = []
    for i, (kind, raw) in enumerate(parts):
        part = lang.check_part(dict(raw, name=kind), kind, held, "large", lang.hosts_of(out))
        out.append(dict(part, id=f"p{i + 1}"))
    return {"body": lang.check_body(form, held), "parts": out}


# Bodies that, measured at rest alone, were cut off at a side of the layer in what they do.
WIDE = (209, 223, 346, 17, 83)


def any_body(seed):
    """A body of many parts, written at random inside what the language allows."""
    import random
    rng, parts = random.Random(seed), []
    for i in range(rng.randint(4, lang.MOST_PARTS)):
        kind = rng.choice(sorted(lang.KINDS))
        if kind == "lobe" and sum(p["kind"] == "lobe" for p in parts) >= lang.MOST_LOBES:
            kind = "spike"
        if kind == "mouth" and any(p["kind"] == "mouth" for p in parts):
            kind = "eye"
        hosts = lang.hosts_of(parts)
        raw = {"name": "nn", "style": rng.choice(lang.KINDS[kind].styles), "on": rng.choice(hosts),
               "at": rng.uniform(0, 360), "count": rng.randint(1, 6), "fan": rng.uniform(0, 120),
               "pair": rng.random() < 0.5, "colour": rng.choice(HELD), "wide": rng.uniform(0, 60),
               "long": rng.uniform(0, 60), "sway": rng.choice(lang.SWAYS), "neck": rng.uniform(0, 30)}
        parts.append(dict(lang.check_part(raw, kind, HELD, "large", hosts), id=f"p{i}"))
    form = {"form": rng.choice(lang.FORMS), "w": rng.uniform(30, 50), "h": rng.uniform(20, 40), "skin": "ash"}
    return {"body": lang.check_body(form, HELD), "parts": parts}


# A body the organism made for itself in play, as it was saved: small, with nine kinds of part on it. Its wings
# were made after its legs, so it goes about by its wings. Made, it is 12 by 9; its eyes, mouth and glow alone
# are wider than that put side by side.
MINE = {"body": {"form": "ball", "w": 12.0, "h": 9.0, "skin": "ash", "belly": "ash", "accent": "ash",
                 "coat": "smooth", "pattern": "none", "lumps": 0.0},
        "parts": [dict({"on": "body", "count": 1, "fan": 0, "pair": False, "long": 0.0, "sway": "twitches"}, **part)
                  for part in (
            {"kind": "eye", "name": "wake two", "style": "dot", "at": 0, "colour": "bone", "wide": 3.0, "id": "m1"},
            {"kind": "feeler", "name": "fret", "style": "thread", "at": 90, "count": 2, "fan": 60, "pair": True,
             "colour": "sky", "wide": 1.0, "long": 5.5, "id": "m2"},
            {"kind": "leg", "name": "stride", "style": "jointed", "at": 270, "count": 2, "fan": 40, "pair": True,
             "colour": "ice", "wide": 1.5, "long": 6.0, "id": "m3"},
            {"kind": "wing", "name": "drift", "style": "feather", "at": 90, "count": 2, "fan": 60, "pair": True,
             "colour": "sky", "wide": 4.0, "long": 10.0, "id": "m4"},
            {"kind": "glow", "name": "glim", "style": "orb", "at": 90, "colour": "bone", "wide": 3.0,
             "sway": "pulses", "id": "m5"},
            {"kind": "eye", "name": "wake three", "style": "slit", "at": 180, "count": 2, "fan": 40, "pair": True,
             "colour": "sky", "wide": 4.0, "sway": "trails", "id": "m6"},
            {"kind": "tail", "name": "keel", "style": "whip", "at": 180, "colour": "ash", "wide": 2.0, "long": 8.0,
             "sway": "trails", "id": "m7"},
            {"kind": "mouth", "name": "gulp", "style": "maw", "at": 0, "fan": 40, "colour": "plum", "wide": 3.0,
             "voice": {"shape": "chirp", "pitch": 420, "slide": 0.4}, "id": "m10"},
            {"kind": "spike", "name": "barb", "style": "spine", "at": 45, "count": 2, "fan": 60, "pair": True,
             "colour": "straw", "wide": 1.2, "long": 3.0, "id": "m12"})]}


def chance(seed):
    """A creature made by chance, of one to twelve parts."""
    return instinct.creature(seed, parts=1 + seed % 12)


def look_of(spec):
    """A body made ready to be drawn in the bare room: where its parts were put, how far it has swollen."""
    return body._look(json.dumps(spec, sort_keys=True), body.BARE)


def inside(x, y, edge):
    """How far inside an outline a point is (less than 0: outside it)."""
    within, least = False, 1e9
    for (ax, ay), (bx, by) in zip(edge[-1:] + edge[:-1], edge):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            within = not within
        ex, ey = bx - ax, by - ay
        k = max(0.0, min(1.0, ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey or 1.0)))
        least = min(least, math.hypot(x - ax - k * ex, y - ay - k * ey))
    return least if within else -least


def rounds(spec):
    """The eyes, glows and mouths of a body as it is drawn, mass by mass: [(the outline of a mass, [(x, y,
    radius, its part's number), ...]), ...], in units from the middle of the mass. A mouth is as wide as it is
    and well under half as tall: three discs in a row. A beak is left out: it sits on the rim."""
    look, out = look_of(spec), []
    masses = {"body": (look.w, look.h, look.shape)}
    masses.update({name: (q["wide"], q["long"], body._outline(q["style"])) for name, q in look.lobes.items()})
    for name, (w, h, shape) in masses.items():
        discs = []
        for q in look.parts:
            if q["on"] != name or q["kind"] not in body.ROUND or q["style"] == "beak":
                continue
            for (j, far), (u, v) in q["seats"].items():
                x, y, r = u * w / 2, v * h / 2, q["wide"] / 2
                if q["kind"] == "mouth":
                    discs += [(x + d * q["wide"], y, 0.3 * q["wide"], q["i"]) for d in (-0.2, 0.0, 0.2)]
                else:
                    discs.append((x, y, r * (0.8 if far else 1.0), q["i"]))
        out.append(([(u * w / 2, v * h / 2) for u, v in shape], discs))
    return out


def data_for(act, spec):
    """What an act carries: a thing to use, an ability to do."""
    if act == Do.USE:
        return {"thing": {"use": "play"}}
    if act == Do.DO:
        plain = {n: v[2] for n, v in lang.KEY.items()}
        return {"ability": {"seconds": 3.0, "keys": [dict(plain, at=0.0), dict(plain, at=0.5, lift=10.0, roll=120.0),
                                                     dict(plain, at=1.0)]}}
    return None


def floor_gap(im, ppu):
    """How many pixels under the floor line the lowest pixel of a picture is (its outline is one)."""
    return im.getbbox()[3] - round(body.ORIGIN_Y * ppu)


class Draws(unittest.TestCase):
    def check(self, spec, act, ppu, age=0.7, t=12.3):
        pose = body.pose_for(spec, act, age, t, moving=act in (Do.WANDER, Do.GO), pace=0.8, data=data_for(act, spec))
        self.assertEqual(set(pose), set(body.REST))
        for key, (lo, hi) in body.LIMITS.items():
            self.assertTrue(lo <= pose[key] <= hi, f"{act}: {key} is {pose[key]}")
        im, anchors = body.draw(spec, pose, ppu)
        self.assertEqual(im.mode, "RGBA")
        self.assertEqual(im.size, (round(body.LAYER_W * ppu), round(body.LAYER_H * ppu)))
        self.assertIsNotNone(im.getchannel("A").getbbox(), f"{act} drew nothing")
        return im, anchors

    def test_every_act_draws_the_bare_blob(self):
        for ppu in PPUS:
            for act in Do:
                for age in (0.0, 0.7, 30.0):
                    self.check(BLOB, act, ppu, age)

    def test_every_act_draws_forty_bodies_made_by_chance(self):
        for seed in range(40):
            spec = instinct.creature(seed, parts=4 + seed % 7)
            for ppu in PPUS:
                for act in Do:
                    self.check(spec, act, ppu, age=0.2 + 0.1 * seed, t=3.0 + seed)

    def test_an_act_it_does_not_know_is_posed_as_pulse(self):
        for t in (0.0, 1.3, 7.7):
            self.assertEqual(body.pose_for(BLOB, "juggle", 1.0, t), body.pose_for(BLOB, Do.PULSE, 1.0, t))
            self.assertEqual(body.pose_for(BLOB, "pulse", 1.0, t), body.pose_for(BLOB, Do.PULSE, 1.0, t))

    def test_above_three_pixels_a_unit_it_is_scaled_up(self):
        im, _ = body.draw(BLOB, body.REST, 4.0)
        self.assertEqual(im.size, (round(body.LAYER_W * 4.0), round(body.LAYER_H * 4.0)))
        self.assertIsNotNone(im.getbbox())

    def test_the_same_body_and_pose_draw_the_same_bytes(self):
        for spec in (BLOB, instinct.creature(5, parts=8), instinct.creature(11, parts=10)):
            pose = body.pose_for(spec, Do.WANDER, 1.2, 9.9, moving=True, pace=1.0)
            a, anchors_a = body.draw(spec, pose, 2.0)
            b, anchors_b = body.draw(copy.deepcopy(spec), dict(pose), 2.0)
            self.assertEqual(a.tobytes(), b.tobytes())
            self.assertEqual(anchors_a, anchors_b)

    def test_drawing_changes_neither_the_body_nor_the_pose(self):
        spec = instinct.creature(3, parts=8)
        before, pose = json.dumps(spec, sort_keys=True), dict(body.REST, squash=0.2)
        body.draw(spec, pose, 2.0)
        self.assertEqual(json.dumps(spec, sort_keys=True), before)
        self.assertEqual(pose, dict(body.REST, squash=0.2))

    def test_a_pose_may_leave_keys_out_or_go_too_far(self):
        im, _ = body.draw(BLOB, {"squash": 9.0, "turn": 0.0, "lift": -5, "lean": float("nan")}, 2.0)
        self.assertIsNotNone(im.getbbox())
        self.assertEqual(floor_gap(im, 2.0), 1)


class Alive(unittest.TestCase):
    def test_the_blob_at_pulse_changes_over_time(self):
        frames = {body.draw(BLOB, body.pose_for(BLOB, Do.PULSE, i * 0.25, i * 0.25),
                2.0)[0].tobytes() for i in range(12)}
        self.assertGreater(len(frames), 8)

    def test_its_pulse_can_be_seen(self):
        """Over one swell the blob grows and shrinks by more than a pixel or two, even drawn small."""
        for ppu, least in ((2.0, 3), (1.0, 2)):
            tall = [body.draw(BLOB, body.pose_for(BLOB, Do.PULSE, t / 10, t / 10),
                    ppu)[1]["height"] * ppu for t in range(30)]
            self.assertGreaterEqual(max(tall) - min(tall), least)

    def test_still_moves_less_than_pulse(self):
        def spread(act):
            tall = [body.draw(BLOB, body.pose_for(BLOB, act, t / 10, t / 10), 2.0)[1]["height"] for t in range(30)]
            return max(tall) - min(tall)
        self.assertLess(spread(Do.STILL), spread(Do.PULSE))

    def test_at_rest_it_is_sunk_with_its_eyes_shut(self):
        spec = made({"w": 16, "h": 12}, ("leg", {"style": "jointed", "at": 270, "count": 2, "fan": 60, "long": 12,
                "wide": 3}),
                    ("eye", {"style": "round", "at": 20, "wide": 5}))
        up = body.draw(spec, body.pose_for(spec, Do.STILL, 5.0, 1.0), 2.0)[1]
        pose = body.pose_for(spec, Do.REST, 5.0, 1.0)
        down = body.draw(spec, pose, 2.0)[1]
        self.assertEqual((pose["sink"], pose["blink"]), (1.0, 1.0))
        self.assertLess(down["height"], up["height"] - 4)
        used = body.pose_for(spec, Do.USE, 5.0, 1.0, data={"thing": {"use": "rest"}})
        self.assertEqual(used, pose)

    def test_it_blinks_now_and_then_if_it_has_eyes(self):
        spec = made({"w": 16, "h": 12}, ("eye", {"style": "dot", "at": 20, "wide": 4}))
        shut = [body.pose_for(spec, Do.PULSE, t / 20, t / 20)["blink"] for t in range(400)]
        self.assertTrue(0 < sum(shut) < 40)
        self.assertEqual(sum(body.pose_for(BLOB, Do.PULSE, t / 20, t / 20)["blink"] for t in range(400)), 0)

    def test_parts_sway_on_the_clock(self):
        spec = made({"w": 16, "h": 12}, ("feeler", {"style": "club", "at": 60, "long": 12, "wide": 2, "sway": "sways"}))
        a = body.draw(spec, dict(body.REST, t=0.0), 2.0)[0]
        b = body.draw(spec, dict(body.REST, t=1.2), 2.0)[0]
        self.assertNotEqual(a.tobytes(), b.tobytes())
        still = made({"w": 16, "h": 12}, ("feeler", {"style": "club", "at": 60, "long": 12, "wide": 2,
                "sway": "still"}))
        self.assertEqual(body.draw(still, dict(body.REST, t=0.0), 2.0)[0].tobytes(),
                         body.draw(still, dict(body.REST, t=1.2), 2.0)[0].tobytes())

    def test_an_ability_eases_between_its_keys(self):
        plain = {n: v[2] for n, v in lang.KEY.items()}
        ability = {"seconds": 4.0, "keys": [dict(plain, at=0.0), dict(plain, at=0.5, lift=12.0, glow=1.0), dict(plain,
                at=1.0)]}
        lifts = [body.pose_for(BLOB, Do.DO, age, 0.0, data={"ability": ability})["lift"] for age in (0.0, 1.0, 2.0,
                3.0, 4.0, 9.0)]
        self.assertEqual(lifts[0], 0.0)
        self.assertAlmostEqual(lifts[1], 6.0)
        self.assertAlmostEqual(lifts[2], 12.0)
        self.assertEqual(lifts[4:], [0.0, 0.0])
        self.assertGreater(body.draw(BLOB, dict(body.REST, lift=12.0), 2.0)[1]["lift"], 11.0)

    def test_making_goes_on_for_two_minutes_without_breaking(self):
        spec = instinct.creature(7, parts=8)
        for age in range(0, 121, 3):
            pose = body.pose_for(spec, Do.MAKE, age + 0.37, age + 0.37)
            self.assertTrue(-0.2 < pose["squash"] < 0.2 and 0 <= pose["glow"] <= 1 and abs(pose["dx"]) < 0.61)
            self.assertIsNotNone(body.draw(spec, pose, 2.0)[0].getbbox())

    def test_making_trembles_by_a_whole_pixel_and_is_drawn_up(self):
        """Not PULSE again: it is drawn up tall and jolts from side to side by enough to move a pixel."""
        poses = [body.pose_for(BLOB, Do.MAKE, 30 + i / 12, 30 + i / 12) for i in range(24)]
        self.assertTrue(all(p["squash"] < -0.1 for p in poses))
        self.assertGreaterEqual(max(p["dx"] for p in poses) - min(p["dx"] for p in poses), 1.0)
        lefts = {body.draw(BLOB, p, 1.0)[0].getbbox()[0] for p in poses}
        self.assertGreater(len(lefts), 1)

    def test_a_bare_skin_lights_up_when_it_has_no_glow_to_show(self):
        def light(spec, glow):
            return sum(n * sum(c[:3]) for n, c in body.draw(spec, dict(body.REST, glow=glow), 2.0)[0].getcolors(4096)
                       if c[3])
        self.assertGreater(light(BLOB, 1.0), light(BLOB, 0.0))

    def test_wings_fold_and_beat(self):
        """Folded, a wing lies along the body; open, its beat goes above the body and comes down past it."""
        spec = made({"w": 16, "h": 10}, ("wing", {"style": "leaf", "at": 110, "long": 14, "wide": 8, "pair": True}))
        def tall(**pose):
            return body.draw(spec, dict(body.REST, **pose), 2.0)[1]["height"]
        self.assertLess(tall(spread=-1.0), tall(spread=1.0, phase=0.6) - 4)
        beat = [tall(spread=1.0, swing=1.0, phase=i / 12) for i in range(12)]
        self.assertGreater(max(beat) - min(beat), 4)

    def test_it_travels_only_by_a_gait_it_has(self):
        self.assertEqual(body.pose_for(BLOB, Do.WANDER, 1.0, 2.0, moving=True, pace=1.0)["swing"], 0.0)
        walker = made({"w": 16, "h": 12}, ("leg", {"style": "stub", "at": 270, "count": 2, "fan": 60, "long": 8,
                "wide": 3}))
        self.assertGreater(body.pose_for(walker, Do.WANDER, 1.0, 2.0, moving=True, pace=1.0)["swing"], 0.5)
        frames = {body.draw(walker, body.pose_for(walker, Do.GO, t / 8, t / 8, moving=True, pace=1.0), 2.0)[0].tobytes()
                  for t in range(8)}
        self.assertGreater(len(frames), 5)


class Walks(unittest.TestCase):
    """Legs step only while it travels on them, and as far as the ground it covers; wings beat on the spot only
    where they hold the body up."""

    WALKER = made({"w": 16, "h": 12}, ("leg", {"style": "jointed", "at": 270, "count": 2, "fan": 60, "long": 10,
                   "wide": 2, "pair": True}))

    def feet(self, spec, pose):
        """The picture of the two rows of pixels on the floor line: where its feet are."""
        im, row = body.draw(spec, pose, 2.0)[0], round(body.ORIGIN_Y * 2)
        return im.crop((0, row - 1, im.width, row + 1)).tobytes()

    def test_standing_with_wings_and_legs_its_feet_are_planted(self):
        """It has legs to stand on: in no act does it step or beat its wings on the spot, and nothing lifts it
        but a hop of its own."""
        self.assertEqual("flap", look_of(MINE).gait)
        legged = dict(MINE, parts=[p for p in MINE["parts"] if p["kind"] != "wing"])    # (it hops as high as this)
        for act in Do:
            for i in range(12):
                pose = body.pose_for(MINE, act, 0.2 + 0.3 * i, 5 + 0.13 * i, data=data_for(act, MINE))
                self.assertEqual((0.0, 0.0), (pose["swing"], pose["step"]), act)
                hop = body.pose_for(legged, act, 0.2 + 0.3 * i, 5 + 0.13 * i, data=data_for(act, MINE))["lift"]
                self.assertEqual(hop, pose["lift"], act)
        for act in (Do.WATCH, Do.LISTEN, Do.GO):        # (GO, not moving: it has arrived, or cannot get there)
            seen = {self.feet(MINE, body.pose_for(MINE, act, 3.0, 5 + 0.13 * i)) for i in range(12)}
            self.assertEqual(1, len(seen), act)

    def test_wings_alone_still_beat_on_the_spot(self):
        spec = dict(MINE, parts=[p for p in MINE["parts"] if p["kind"] != "leg"])
        pose = body.pose_for(spec, Do.STILL, 1.0, 1.0)
        self.assertGreater(pose["swing"], 0.3)
        self.assertGreater(body.draw(spec, pose, 2.0)[1]["lift"], 3)

    def test_legs_step_when_it_walks_and_stop_when_it_stops(self):
        for spec in (self.WALKER, dict(MINE, parts=[p for p in MINE["parts"] if p["kind"] != "wing"])):
            self.assertEqual("walk", look_of(spec).gait)
            walking = [body.pose_for(spec, Do.WANDER, 2.0, t / 10, moving=True, pace=1.0) for t in range(10)]
            self.assertTrue(all(p["step"] > 0.5 and p["lift"] == 0 for p in walking), [p["step"] for p in walking])
            self.assertGreater(len({self.feet(spec, p) for p in walking}), 6)
            stopped = [body.pose_for(spec, Do.WANDER, 2.0, t / 10, moving=False, pace=0.0) for t in range(10)]
            self.assertTrue(all(p["step"] == 0 and p["swing"] == 0 for p in stopped))
            self.assertEqual(1, len({self.feet(spec, p) for p in stopped}))

    def feet_and_floor(self, spec, pace, across):
        """How fast a planted foot goes back under the body, and how fast the floor does, in units a second."""
        look, speed = look_of(spec), lang.grants(spec["parts"])["speed"]
        pose = body.pose_for(spec, Do.GO, 2.0, 0.25, moving=True, pace=pace, across=across)
        beat = pose["phase"] / 0.25                                # strides a second: under four, so no wrap yet
        self.assertTrue(body.STRIDES[0] <= beat <= body.STRIDES[1], beat)
        return 4 * pose["step"] * look.stride * beat, speed * across * pace

    def test_a_stride_covers_the_ground_it_crosses(self):
        """A planted foot goes back under the body as fast as the floor does: twice its reach in half a stride.
        The floor is as wide as the pose is told (room.py tells it how many units of floor the picture shows)."""
        for spec in (self.WALKER, dict(MINE, parts=[p for p in MINE["parts"] if p["kind"] != "wing"])):
            for across in (90.0, 130.0, 230.0):
                for pace in (0.3, 0.6, 1.0):
                    foot, ground = self.feet_and_floor(spec, pace, across)
                    self.assertAlmostEqual(foot / ground, 1.0, delta=0.02, msg=(across, pace, foot, ground))
            slow = body.pose_for(spec, Do.GO, 2.0, 7.7, moving=True, pace=0.3)["step"]
            self.assertLess(slow, 0.5 * body.pose_for(spec, Do.GO, 2.0, 7.7, moving=True, pace=1.0)["step"])

    def test_twice_the_floor_is_twice_the_ground_its_feet_cover(self):
        """The same share of a room twice as wide is twice as far: it takes more strides a second, or longer
        ones, and its feet stay planted. Told nothing, the pose takes the room to be body.ROOM across."""
        for spec in (self.WALKER, dict(MINE, parts=[p for p in MINE["parts"] if p["kind"] != "wing"])):
            near, far = (self.feet_and_floor(spec, 1.0, across)[0] for across in (100.0, 200.0))
            self.assertAlmostEqual(far / near, 2.0, delta=0.02)
            self.assertEqual(body.pose_for(spec, Do.GO, 2.0, 7.7, moving=True, pace=1.0),
                             body.pose_for(spec, Do.GO, 2.0, 7.7, moving=True, pace=1.0, across=body.ROOM))

    def test_its_feet_go_one_after_the_other(self):
        """Half of a stride a foot is planted and goes back evenly; the other half it is lifted and brought
        forward. Never is every foot in the air."""
        spec, row = self.WALKER, round(body.ORIGIN_Y * 2) - 1
        for t in range(20):
            im = body.draw(spec, body.pose_for(spec, Do.GO, 2.0, t / 20, moving=True, pace=1.0), 2.0)[0]
            self.assertIsNotNone(im.crop((0, row, im.width, row + 2)).getchannel("A").getbbox(), t)

    def test_carried_by_its_wings_it_lifts_and_its_legs_do_not_step(self):
        """With wings and legs it flies when it travels: up off the floor once it is under way, its legs
        hanging still, and down again as it slows to arrive."""
        flying = [body.pose_for(MINE, Do.WANDER, 2.0, t / 10, moving=True, pace=1.0) for t in range(10)]
        for pose in flying:
            self.assertEqual(0.0, pose["step"])
            self.assertGreater(body.draw(MINE, pose, 2.0)[1]["lift"], 3.0)
        off = body.pose_for(MINE, Do.WANDER, 0.0, 0.0, moving=True, pace=1.0)          # setting off: not yet up
        self.assertLess(body.draw(MINE, off, 2.0)[1]["lift"], 1.0)
        slow = body.pose_for(MINE, Do.WANDER, 2.0, 0.3, moving=True, pace=0.3)         # arriving: down, on foot
        self.assertLess(body.draw(MINE, slow, 2.0)[1]["lift"], 1.0)
        self.assertGreater(slow["step"], 0.0)
        lifts = [body.pose_for(MINE, Do.WANDER, 2.0, 0.3, moving=True, pace=k / 10)["lift"] for k in range(3, 11)]
        self.assertEqual(lifts, sorted(lifts))
        landed = body.pose_for(MINE, Do.WANDER, 2.0, 0.3, moving=False, pace=0.0)
        self.assertEqual((0.0, 0.0, 0.0), (landed["lift"], landed["step"], landed["swing"]))

    def test_an_ability_looks_as_it_did_and_a_pose_without_a_step_still_draws(self):
        """An ability sets no step: its feet stay planted."""
        pose = body.pose_for(MINE, Do.DO, 1.5, 3.0, data=data_for(Do.DO, MINE))
        self.assertEqual(0.0, pose["step"])
        self.assertIn("step", body.LIMITS)
        self.assertEqual(0.0, body.REST["step"])
        bare = {k: v for k, v in body.REST.items() if k != "step"}
        self.assertEqual(body.draw(MINE, bare, 2.0)[0].tobytes(), body.draw(MINE, body.REST, 2.0)[0].tobytes())
        self.assertEqual(body.draw(MINE, dict(body.REST, step=9.0), 2.0)[0].tobytes(),
                         body.draw(MINE, dict(body.REST, step=1.0), 2.0)[0].tobytes())


class Shows(unittest.TestCase):
    """Every part of a body can be seen: its round parts lie apart inside its outline, a mass too small for
    them is drawn bigger, and its limbs are spread round it."""

    def test_its_eyes_mouth_and_glow_are_apart(self):
        """Where the game is told they are (the anchors), on the body the organism made."""
        _, a = body.draw(MINE, body.REST, 2.0)
        (gx, gy, gr), = a["glows"]
        self.assertGreater(math.dist(a["eye"], a["mouth"]), 2.0)
        self.assertGreater(math.dist(a["eye"], (gx, gy)), 1.5 + gr)
        self.assertGreater(math.dist(a["mouth"], (gx, gy)), 1.0 + gr)
        self.assertGreater(a["mouth"][0], 0)                       # put at the front, they are at the front
        self.assertGreater(a["eye"][0], 0)

    def check_rounds(self, spec, name, slack=0.25):
        """slack: a quarter of a unit, which is less than a pixel, for a mouth is not quite three discs."""
        for edge, discs in rounds(spec):
            for n, (x, y, r, i) in enumerate(discs):
                self.assertGreaterEqual(inside(x, y, edge), r - slack, f"{name}: part {i} is over the outline")
                for x2, y2, r2, i2 in discs[n + 1:]:
                    if i2 != i or r != r2 or y != y2:              # (the discs of one mouth are one mouth)
                        self.assertGreaterEqual(math.hypot(x - x2, y - y2), r + r2 - slack,
                                                f"{name}: parts {i} and {i2}")

    def test_round_parts_do_not_overlap_and_lie_inside_the_outline(self):
        self.check_rounds(MINE, "mine")
        self.assertEqual(9, len(rounds(MINE)[0][1]))               # five eyes, a glow, and a mouth of three discs
        for seed in range(60):
            self.check_rounds(chance(seed), f"chance {seed}")

    def test_round_parts_stay_near_where_they_were_put(self):
        """An eye and a mouth put at the front stay on the front half; eyes put at the back stay at the back;
        the glow put on top stays in the upper half."""
        look = look_of(MINE)
        seats = {q["i"]: list(q["seats"].values()) for q in look.parts if q["kind"] in body.ROUND}
        self.assertTrue(all(u > 0 for u, _ in seats[0] + seats[7]), (seats[0], seats[7]))
        self.assertTrue(all(u < 0 for u, _ in seats[5]), seats[5])
        self.assertTrue(all(v > 0 for _, v in seats[4]), seats[4])

    def test_one_more_limb_turns_no_part_of_its_face_about(self):
        """Its next making is a limb nowhere near its face: its mouth stays under its eye, its eyes and mouth
        stay on the side they were put, and its glow, put on top, is not put low."""
        for kind, style, at in (("spike", "spine", 200), ("tentacle", "curl", 250), ("leg", "stub", 270),
                                ("tail", "fan", 200), ("ear", "flop", 120), ("ear", "round", 150),
                                ("wing", "bat", 120)):
            raw = {"name": "x", "style": style, "at": at, "count": 2, "pair": True}
            more = lang.check_part(raw, kind, HELD, "medium")
            look = look_of(dict(MINE, parts=MINE["parts"] + [dict(more, id="x")]))
            seats = {q["i"]: [uv for (_, far), uv in q["seats"].items() if not far]     # (a far twin is nearer
                     for q in look.parts if q["kind"] in body.ROUND}                     # the front)
            (eye_u, eye_v), (mouth_u, mouth_v) = seats[0][0], seats[7][0]
            self.assertLess(mouth_v, eye_v, kind)
            self.assertTrue(eye_u > 0 and mouth_u > 0 and all(u < 0 for u, _ in seats[5]), (kind, seats))
            self.assertGreater(seats[4][0][1], -0.25, (kind, seats[4]))

    def test_a_crowded_front_keeps_its_eyes_at_the_front_and_over_its_mouth(self):
        """Three eyes and a mouth all put at the front of a small body: none goes onto the back half, and the
        mouth is no higher than any eye."""
        face = made({"w": 16, "h": 12}, ("eye", {"at": 0, "wide": 4}), ("eye", {"at": 0, "wide": 4}),
                    ("eye", {"at": 0, "wide": 4}), ("mouth", {"at": 0, "wide": 5}))
        seats = [(q["kind"], u, v) for q in look_of(face).parts for u, v in q["seats"].values()]
        mouth = [v for kind, _, v in seats if kind == "mouth"]
        self.assertTrue(all(u >= 0 for _, u, _ in seats), seats)
        self.assertTrue(all(v >= max(mouth) for kind, _, v in seats if kind == "eye"), seats)

    def test_on_a_body_too_small_for_them_a_big_eye_stays_bigger_than_its_glows(self):
        """Made by chance: two eyes 10 wide and four pairs of rings 5.3 wide, on a body that even swollen
        cannot carry them. The rings give up the most; the eyes keep half of what they were made."""
        spec = instinct.creature(27, parts=3)
        wide = {q["kind"]: (spec["parts"][q["i"]]["wide"], q["wide"]) for q in look_of(spec).parts}
        (eye_made, eye), (glow_made, glow) = wide["eye"], wide["glow"]
        self.assertGreaterEqual(eye, 0.5 * eye_made)
        self.assertGreater(eye, glow)
        self.assertLess(glow / glow_made, eye / eye_made)

    def test_a_body_as_wide_as_may_be_and_too_flat_for_its_eyes_is_drawn_taller(self):
        """Made by chance: a block 43.9 by 13.4 with three pairs of round eyes 10.1 wide and four slit eyes 6.1
        wide. It cannot be drawn any wider, so it is drawn taller, and its eyes keep most of what they were made."""
        spec = instinct.creature(24, parts=12)
        look = look_of(spec)
        self.assertEqual((43.9, 13.4), (spec["body"]["w"], spec["body"]["h"]))
        self.assertGreater(look.h, 1.5 * spec["body"]["h"])
        eyes = [(spec["parts"][q["i"]]["wide"], q["wide"]) for q in look.parts if q["kind"] == "eye"]
        self.assertEqual(2, len(eyes))
        self.assertTrue(all(wide >= 0.6 * was for was, wide in eyes), eyes)

    def test_a_body_is_seated_the_same_whatever_was_seated_before_it(self):
        """How deep each place of a grid is inside a mass is kept from one try to the next, and from one body to
        the next. Bodies 22, 30 and 38 wide lie between two sizes of grid: they are seated alike either way."""
        specs = [made({"form": form, "w": w, "h": 18}, ("eye", {"at": 20, "wide": 5, "count": 2, "pair": True}),
                      ("mouth", {"at": 340, "wide": 5}), ("glow", {"at": 90, "wide": 4, "count": 3}))
                 for w in (22, 30, 38) for form in ("ball", "bean")]

        def seats(spec):
            return [q["seats"] for q in body.Look(spec, body.BARE).parts if q["kind"] in body.ROUND]
        kept = [seats(spec) for spec in specs]
        for spec, was in zip(specs, kept):
            body._DEPTHS.clear()
            self.assertEqual(was, seats(spec))

    def test_a_mass_that_cannot_swell_carries_its_round_parts_small_and_they_may_touch_its_rim(self):
        """A lobe as long as a lobe may be, with three glows and a mouth on it (chance 202): it cannot swell,
        so they are drawn as small as may be, 2 units, and lie on its rim at most half a unit over it."""
        spec = chance(202)
        look = look_of(spec)
        self.assertEqual(lang.KINDS["lobe"].long[1], look.lobes["lobe"]["long"])
        on = [q for q in look.parts if q["on"] == "lobe" and q["kind"] in body.ROUND]
        self.assertEqual([2.0] * 4, [q["wide"] for q in on])
        edge, discs = rounds(spec)[1]
        self.assertTrue(all(inside(x, y, edge) >= r - 0.5 - 1e-6 for x, y, r, _ in discs), discs)
        self.assertTrue(any(inside(x, y, edge) < r for x, y, r, _ in discs))

    def test_a_mass_too_small_swells_no_more_than_it_may(self):
        look = look_of(MINE)
        self.assertGreater(look.w, 12.0)                           # it was too small for what is on it
        self.assertLessEqual(look.w, 12.0 * body.SWELL + 1e-6)
        self.assertAlmostEqual(look.w / 12.0, look.h / 9.0)        # and keeps its shape
        self.assertEqual([3.0, 3.0, 4.0, 3.0], [q["wide"] for q in look.parts if q["kind"] in body.ROUND])
        plain = made({"w": 30, "h": 24}, ("eye", {"at": 20, "wide": 5}), ("mouth", {"at": 340, "wide": 5}))
        self.assertEqual((30.0, 24.0, 1.0), (look_of(plain).w, look_of(plain).h, look_of(plain).swell))
        for seed in range(80):
            for spec in (chance(seed), any_body(seed)):
                look, made_ = look_of(spec), spec["body"]
                self.assertLessEqual(look.swell, body.SWELL + 1e-6, seed)
                self.assertLessEqual(look.w, min(made_["w"] * body.SWELL, max(made_["w"], body.MOST[0])) + 1e-6, seed)
                self.assertLessEqual(look.h, min(made_["h"] * body.SWELL, max(made_["h"], body.MOST[1])) + 1e-6, seed)

    def test_a_swollen_body_is_inside_the_layer_standing_walking_and_flying(self):
        swollen = [spec for spec in map(chance, range(120)) if look_of(spec).swell > 1.3]
        self.assertGreater(len(swollen), 8)
        for spec in [MINE] + swollen:
            poses = [body.REST] + [body.pose_for(spec, act, age, 3.0 + age, moving=moving, pace=pace)
                                   for act in (Do.WANDER, Do.BLOOM, Do.TOUCHED)
                                   for age, moving, pace in ((0.2, True, 0.5), (2.0, True, 1.0), (0.6, False, 0.0))]
            for pose in poses:
                im, _ = body.draw(spec, pose, 1.0)
                box = im.getchannel("A").getbbox()
                self.assertTrue(box[0] > 0 and box[1] > 0 and box[2] < im.size[0] and box[3] < im.size[1], box)

    def test_limbs_put_at_one_place_are_spread_apart_in_the_order_they_were_put(self):
        """The organism put its feelers and its wings on top, both fanned alike, and its tail where its eyes
        are: drawn, the feelers are ahead of the wings, and all of them are apart."""
        at = {q["kind"]: q["at"] % 360 for q in look_of(MINE).parts if q["kind"] in body.LIMBS}
        self.assertLess(at["spike"] if at["spike"] < 180 else at["spike"] - 360, at["feeler"])
        self.assertLess(at["feeler"] + 40, at["wing"])
        self.assertLess(at["wing"] + 30, at["tail"])
        self.assertLess(at["tail"], at["leg"])
        self.assertEqual(270, round(at["leg"]))                    # its legs stay under it
        for kind, (lo, hi) in (("feeler", (0, 180)), ("wing", (20, 160)), ("tail", (100, 260))):
            self.assertTrue(lo <= at[kind] <= hi, (kind, at[kind]))   # each within where its kind may grow

    def test_shown_is_the_share_of_a_part_that_can_be_seen(self):
        lone = made({"w": 20, "h": 16}, ("tail", {"style": "whip", "at": 180, "long": 12, "wide": 3}))
        self.assertEqual({0: 1.0}, body.shown(lone))
        self.assertEqual(body.shown(MINE), body.shown(MINE, body.REST, 4))
        self.assertEqual(body.shown(MINE), body.shown(copy.deepcopy(MINE)))

    def test_shown_tells_of_a_part_that_is_hidden(self):
        """A spike on the body, and a lobe beside it whose brush of a tail hangs down over the spike. Counted
        another way, from three pictures: the pixels the spike adds to the body and lobe in its own colour
        (its outline is the colour of any outline), and how many of those the tail leaves as they were."""
        parts = [("spike", {"style": "sprig", "at": 315, "long": 7, "wide": 4, "colour": "ember", "sway": "still"}),
                 ("lobe", {"style": "ball", "at": 10, "wide": 10, "long": 10, "neck": 2, "colour": "soot",
                           "sway": "still"}),
                 ("tail", {"style": "brush", "on": "lobe", "at": 250, "wide": 6, "long": 20, "count": 2, "fan": 30,
                           "colour": "bone", "sway": "still"})]
        without, alone, full = (list(zip(*[iter(body.draw(made({"w": 20, "h": 14}, *some), body.REST, 3.0)[0]
                                               .tobytes())] * 4)) for some in (parts[1:2], parts[:2], parts))
        spike = [k for k, (a, b) in enumerate(zip(without, alone)) if a != b and b[0] > 150 and b[2] < 90]
        self.assertGreater(len(spike), 30)
        seen = sum(alone[k] == full[k] for k in spike) / len(spike)
        share = body.shown(made({"w": 20, "h": 14}, *parts), body.REST, 3.0)
        self.assertLess(seen, 0.3)
        self.assertAlmostEqual(share[0], seen, delta=0.1)
        self.assertEqual((1.0, 1.0), (share[1], share[2]))
        self.assertEqual({0: 1.0, 1: 1.0}, body.shown(made({"w": 20, "h": 14}, *parts[:2])))

    def test_every_part_of_its_own_body_can_be_seen(self):
        share = body.shown(MINE)
        self.assertEqual(set(range(len(MINE["parts"]))), set(share))
        for i, part in enumerate(MINE["parts"]):
            self.assertGreaterEqual(share[i], 0.5, part["kind"])
        for pose in (body.pose_for(MINE, Do.WANDER, 2.0, 0.3, moving=True, pace=1.0),
                     body.pose_for(MINE, Do.PULSE, 1.0, 0.3)):
            self.assertGreaterEqual(min(body.shown(MINE, pose).values()), 0.5)

    def test_nearly_every_part_of_a_body_made_by_chance_can_be_seen_and_none_is_hidden(self):
        """A part that would not show at all where it is drawn (a short spike under a body on the floor, an ear
        behind a lobe) is drawn over the rest."""
        shares = [v for seed in range(300) for v in body.shown(chance(seed)).values()]
        self.assertGreater(min(shares), 0.0)
        self.assertLess(sum(v < 0.35 for v in shares) / len(shares), 0.015)
        self.assertGreater(sum(shares) / len(shares), 0.9)

    def test_fine_limbs_are_drawn_over_a_broader_wing_or_ear(self):
        """Two made by chance whose tail or feeler lies where a wing or an ear is: drawn behind it, either would
        all but go (a share of 0.08 and 0.11)."""
        self.assertGreater(body.shown(chance(23))[7], 0.8)
        self.assertGreater(body.shown(chance(66))[2], 0.8)


class Anchors(unittest.TestCase):
    def test_the_blob(self):
        _, a = body.draw(BLOB, body.REST, 2.0)
        self.assertEqual(set(a), {"half_w", "top", "mouth", "eye", "glows", "lift", "height"})
        self.assertAlmostEqual(a["half_w"], lang.BODY0["w"] / 2, delta=1.0)
        self.assertAlmostEqual(a["height"], lang.BODY0["h"], delta=1.5)
        self.assertAlmostEqual(a["top"][1], lang.BODY0["h"] + 1.5, delta=1.5)
        self.assertLess(abs(a["top"][0]), 4)
        self.assertEqual((a["mouth"], a["eye"], a["glows"]), (None, None, []))
        self.assertLess(a["lift"], 0.6)

    def test_an_eyeless_body_has_no_eye_and_a_sighted_one_does(self):
        for seed in range(40):
            spec = instinct.creature(seed, parts=7)
            _, a = body.draw(spec, body.REST, 2.0)
            kinds = [p["kind"] for p in spec["parts"]]
            self.assertEqual(a["eye"] is None, "eye" not in kinds, f"seed {seed}")
            self.assertEqual(a["mouth"] is None, "mouth" not in kinds, f"seed {seed}")
            lights = sum(p["count"] * (2 if p["pair"] else 1) for p in spec["parts"] if p["kind"] == "glow")
            self.assertEqual(len(a["glows"]), lights, f"seed {seed}")

    def test_they_are_sane_for_any_body(self):
        for seed in range(40):
            spec = instinct.creature(seed, parts=8)
            for act in (Do.PULSE, Do.REST, Do.WANDER, Do.BLOOM):
                pose = body.pose_for(spec, act, 0.6, 4.0 + seed, moving=True, pace=1.0)
                _, a = body.draw(spec, pose, 2.0)
                self.assertTrue(0.5 < a["half_w"] < body.LAYER_W / 2, f"seed {seed}: half_w {a['half_w']}")
                self.assertTrue(2 < a["height"] <= body.ORIGIN_Y, f"seed {seed}: height {a['height']}")
                self.assertTrue(0 <= a["lift"] < 30, f"seed {seed}: lift {a['lift']}")
                self.assertAlmostEqual(a["top"][1], a["lift"] + a["height"] + 1.5, delta=0.01)
                for name in ("top", "mouth", "eye"):
                    if a[name]:
                        dx, up = a[name]
                        self.assertTrue(abs(dx) < body.LAYER_W / 2 and -1 < up <= body.ORIGIN_Y + 2,
                                f"seed {seed}: {name}")
                for dx, up, r in a["glows"]:
                    self.assertTrue(abs(dx) < body.LAYER_W / 2 and 0 <= up < body.ORIGIN_Y and 0.5 < r < 16)

    def test_the_eye_and_mouth_are_where_they_are_drawn(self):
        spec = made({"w": 20, "h": 16, "skin": "soot"}, ("eye", {"style": "round", "at": 30, "wide": 6,
                "colour": "ember"}),
                    ("mouth", {"style": "line", "at": 340, "wide": 5}))
        im, a = body.draw(spec, dict(body.REST, look=0.0), 2.0)
        dx, up = a["eye"]
        x, y = round((body.ORIGIN_X + dx) * 2), round((body.ORIGIN_Y - up) * 2)
        self.assertLess(sum(im.getpixel((x, y))[:3]), 150)                  # the pupil, looking out
        self.assertTrue(any(sum(im.getpixel((x, y - i))[:3]) > 600 for i in (4, 5, 6)))      # the white above its iris
        self.assertGreater(a["eye"][1], a["mouth"][1])
        self.assertGreater(a["mouth"][0], 0)

    def test_a_turn_puts_the_anchors_on_the_other_side(self):
        spec = made({"w": 20, "h": 16}, ("eye", {"style": "round", "at": 30, "wide": 6}))
        ahead = body.draw(spec, body.REST, 2.0)[1]["eye"]
        behind = body.draw(spec, dict(body.REST, turn=-1.0), 2.0)[1]["eye"]
        self.assertAlmostEqual(ahead[0], -behind[0])
        self.assertAlmostEqual(body.draw(spec, dict(body.REST, dx=5.0), 2.0)[1]["eye"][0], ahead[0] + 5.0)


class Stands(unittest.TestCase):
    def test_everything_stands_on_the_floor_line(self):
        """Walking, at rest or plain, the lowest pixel of a body is its outline, one pixel under the floor line
        (two at most, where the line falls between pixels); only what has wings is off it."""
        for seed in range(40):
            spec = instinct.creature(seed, parts=8)
            if lang.grants(spec["parts"])["gait"] == "flap":
                continue
            for ppu in PPUS:
                for pose in (body.REST, body.pose_for(spec, Do.WANDER, 1.0, 3.3, moving=True, pace=1.0),
                             body.pose_for(spec, Do.REST, 5.0, 3.3)):
                    gap = floor_gap(body.draw(spec, pose, ppu)[0], ppu)
                    self.assertTrue(-3 <= gap <= 2, f"seed {seed} at {ppu}: {gap} pixels under the floor")

    def test_legs_hold_the_body_up_and_reach_the_floor(self):
        for style in lang.KINDS["leg"].styles:
            spec = made({"w": 16, "h": 10}, ("leg", {"style": style, "at": 270, "count": 2, "fan": 70, "long": 14,
                    "wide": 3,
                                                     "colour": "ember"}))
            im, a = body.draw(spec, body.REST, 2.0)
            self.assertEqual(floor_gap(im, 2.0), 1, style)
            self.assertGreater(a["height"], 10 + 9, style)
            ember = [im.getpixel((x, round(body.ORIGIN_Y * 2) - 2)) for x in range(im.width)]
            self.assertTrue(any(p[3] and p[0] > 150 and p[2] < 90 for p in ember), f"no {style} foot on the floor")

    def test_wings_hold_a_legless_body_in_the_air_until_it_rests(self):
        spec = made({"w": 16, "h": 10}, ("wing", {"style": "leaf", "at": 110, "long": 14, "wide": 8, "pair": True}))
        self.assertGreater(body.draw(spec, body.pose_for(spec, Do.STILL, 1.0, 1.0), 2.0)[1]["lift"], 3)
        self.assertLess(body.draw(spec, body.pose_for(spec, Do.REST, 9.0, 1.0), 2.0)[1]["lift"], 1)

    def test_a_plain_body_fits_the_layer_with_room_to_spare(self):
        huge = made({"form": "block", "w": 44, "h": 36},
                    ("leg", {"style": "stilt", "at": 270, "count": 2, "fan": 60, "long": 22, "wide": 3}),
                    ("lobe", {"style": "ball", "at": 90, "wide": 26, "long": 26, "neck": 16}),
                    ("tail", {"style": "whip", "at": 180, "long": 20, "wide": 4}),
                    ("spike", {"style": "horn", "on": "lobe", "at": 90, "long": 10, "wide": 4}))
        for spec in [huge] + [instinct.creature(seed, parts=10) for seed in range(40)]:
            for ppu in PPUS:
                im, a = body.draw(spec, dict(body.REST, t=2.0), ppu)
                x0, y0, x1, _ = im.getbbox()
                self.assertGreater(x0, 8 * ppu)
                self.assertLess(x1, im.width - 8 * ppu)
                self.assertGreater(y0, 12 * ppu)
                self.assertLessEqual(a["height"], body.FIT[1] + 3)

    def test_a_roll_lays_it_on_whatever_is_lowest(self):
        spec = instinct.creature(4, parts=8)
        for roll in (45, 90, 180, 270):
            self.assertTrue(0 <= floor_gap(body.draw(spec, dict(body.REST, roll=roll), 2.0)[0], 2.0) <= 2, roll)

    def test_a_pose_too_tall_for_the_layer_is_held_inside_it(self):
        """Nothing goes out of the top of the picture and comes back in at the bottom."""
        tall = made({"form": "block", "w": 30, "h": 36},
                    ("leg", {"style": "stilt", "at": 270, "count": 2, "fan": 60, "long": 22, "wide": 3}),
                    ("lobe", {"style": "ball", "at": 90, "wide": 20, "long": 20, "neck": 16}),
                    ("spike", {"style": "horn", "on": "lobe", "at": 90, "long": 10, "wide": 4}))
        for ppu in PPUS:
            for pose in (dict(body.REST, lift=24.0, squash=-0.4), body.pose_for(tall, Do.BLOOM, 0.5, 0.5),
                         body.pose_for(tall, Do.WAKE, 0.6, 0.6)):
                im, a = body.draw(tall, pose, ppu)
                self.assertGreaterEqual(im.getbbox()[1], 1)
                self.assertLessEqual(floor_gap(im, ppu), 2)
                self.assertLessEqual(a["height"] + a["lift"], body.HEAD + 1)

    def test_a_limb_lies_on_the_floor_and_never_goes_under_it(self):
        for style in lang.KINDS["tentacle"].styles:
            spec = made({"form": "dome", "w": 24, "h": 14}, ("tentacle", {"style": style, "at": 270, "count": 4,
                    "fan": 120, "long": 24, "wide": 3, "sway": "sways"}))
            for ppu in PPUS:
                for t in (0.0, 0.7, 1.9):
                    for pose in (dict(body.REST, t=t), dict(body.REST, sink=1.0, t=t), dict(body.REST, lift=6.0, t=t)):
                        im, a = body.draw(spec, pose, ppu)
                        self.assertTrue(0 <= floor_gap(im, ppu) + round(a["lift"] * ppu) <= 2 + (pose["lift"] > 0),
                                        f"{style} at {ppu}")

    def test_a_leg_too_short_to_reach_hangs(self):
        spec = made({"w": 16, "h": 12},
                    ("leg", {"style": "stub", "at": 270, "count": 2, "fan": 60, "long": 14, "wide": 3}),
                    ("leg", {"style": "jointed", "at": 200, "long": 3, "wide": 1.5, "colour": "bone"}))
        im, _ = body.draw(spec, body.REST, 2.0)
        bone = [y for y in range(im.height) for x in range(im.width)
                if im.getpixel((x, y))[3] and min(im.getpixel((x, y))[:3]) > 170]
        self.assertTrue(bone and max(bone) < round(body.ORIGIN_Y * 2.0) - 8)

    def test_its_shadow_is_under_what_stands_on_the_floor(self):
        """A head held out in front does not widen the shadow as much as it widens the creature."""
        spec = made({"w": 14, "h": 12}, ("lobe", {"style": "ball", "at": 20, "wide": 16, "long": 14, "neck": 14}))
        im, a = body.draw(spec, body.REST, 2.0)
        x0, _, x1, _ = im.getbbox()
        self.assertLess(a["half_w"], (x1 - x0) / 4 - 2)
        self.assertGreater(a["half_w"], 14 / 2 - 1)


class Reads(unittest.TestCase):
    def test_its_skin_is_kept_apart_from_its_room(self):
        def lum(c):
            return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255
        for name in lang.COLOURS:
            spec = made({"w": 20, "h": 16, "skin": name, "belly": name, "accent": name}, held=[name])
            for wall, floor in (body.BARE, (lang.rgb(name), lang.rgb(name)), ((20, 20, 24), (240, 240, 236))):
                im, _ = body.draw(spec, body.REST, 2.0, against=(wall, floor))
                skin = im.getpixel((round(body.ORIGIN_X * 2), round((body.ORIGIN_Y - 8) * 2)))[:3]
                self.assertGreaterEqual(abs(lum(skin) - lum(wall)), 0.17, f"{name} on wall {wall}")
                self.assertGreaterEqual(abs(lum(skin) - lum(floor)), 0.11, f"{name} on floor {floor}")
        self.assertEqual(spec["body"]["skin"], name)

    def test_an_eye_is_light_with_a_dark_pupil_whatever_its_colour(self):
        for style in lang.KINDS["eye"].styles:
            for colour in ("ash", "soot", "milk"):
                for ppu in (1.3, 2.0):
                    spec = made({"w": 20, "h": 16, "skin": colour}, ("eye", {"style": style, "at": 30, "wide": 6,
                            "colour": colour}),
                                held=[colour])
                    im, a = body.draw(spec, dict(body.REST, look=0.0), ppu)
                    x, y = (body.ORIGIN_X + a["eye"][0]) * ppu, (body.ORIGIN_Y - a["eye"][1]) * ppu
                    near = [im.getpixel((round(x + i), round(y + j)))[:3] for i in range(-5, 6) for j in range(-5, 6)]
                    self.assertTrue(any(sum(p) > 650 for p in near), f"{style} {colour}: no white")
                    self.assertTrue(any(sum(p) < 110 for p in near), f"{style} {colour}: no pupil")

    def test_a_small_eye_is_still_an_eye(self):
        """Drawn small there are still a white and a pupil of two pixels a side, and the eyes go on top."""
        spec = made({"w": 18, "h": 14, "skin": "soot"},
                    ("eye", {"style": "round", "at": 30, "wide": 4, "pair": True, "colour": "ember"}),
                    ("spike", {"style": "horn", "at": 30, "count": 3, "fan": 40, "long": 6, "wide": 3}))
        for ppu in (1.0, 1.3):
            im, a = body.draw(spec, dict(body.REST, look=0.0), ppu)
            x, y = round((body.ORIGIN_X + a["eye"][0]) * ppu), round((body.ORIGIN_Y - a["eye"][1]) * ppu)
            near = [im.getpixel((x + i, y + j))[:3] for i in range(-4, 5) for j in range(-4, 5)]
            self.assertGreaterEqual(sum(sum(c) > 650 for c in near), 2, ppu)
            self.assertGreaterEqual(sum(sum(c) < 110 for c in near), 4, ppu)

    def test_no_stray_pixel_sticks_out_of_a_mass(self):
        """The top row of the blob is never one or two pixels wide, however it swells."""
        for ppu in (1.0, 1.3, 2.0, 2.6):
            for i in range(60):
                im, _ = body.draw(BLOB, body.pose_for(BLOB, Do.PULSE, i / 20, i / 20), ppu)
                x0, y0, x1, _ = im.getbbox()
                self.assertGreater(sum(im.getpixel((x, y0))[3] > 0 for x in range(x0, x1)), 2, f"{ppu} at {i}")

    def test_a_mouth_shows_on_any_skin(self):
        for skin in ("soot", "milk", "ember"):
            for style in ("line", "smile"):
                plain = made({"w": 20, "h": 16, "skin": skin}, held=[skin])
                spec = made({"w": 20, "h": 16, "skin": skin}, ("mouth", {"style": style, "at": 340, "wide": 7,
                        "colour": skin}), held=[skin])
                a, b = (body.draw(s, body.REST, 2.0)[0].tobytes() for s in (plain, spec))
                changed = sum(a[i:i + 4] != b[i:i + 4] for i in range(0, len(a), 4))
                self.assertGreaterEqual(changed, 8, f"{style} on {skin}")

    def test_a_shut_eye_shows_no_white(self):
        spec = made({"w": 20, "h": 16, "skin": "soot"}, ("eye", {"style": "round", "at": 30, "wide": 6,
                "colour": "ember"}))
        im, _ = body.draw(spec, dict(body.REST, blink=1.0), 2.0)
        self.assertFalse(any(a and r > 220 and g > 220 and b > 200 for _, (r, g, b, a) in im.getcolors(4096)))

    def test_a_glow_brightens_with_the_pose(self):
        spec = made({"w": 20, "h": 16, "skin": "soot"}, ("glow", {"style": "orb", "at": 90, "wide": 6,
                "colour": "ember",
                                                                 "sway": "still"}))
        def light(glow):
            im, a = body.draw(spec, dict(body.REST, glow=glow), 2.0)
            return sum(n * sum(p[:3]) for n, p in im.getcolors(4096) if p[3]), a["glows"][0][2]
        self.assertGreater(light(1.0)[0], light(0.0)[0])
        self.assertGreater(light(1.0)[1], light(0.0)[1])

    def test_every_style_of_every_kind_looks_different(self):
        for kind, k in lang.KINDS.items():
            seen = set()
            for style in k.styles:
                raw = {"style": style, "at": sum(k.arc) / 2 if k.arc[0] < k.arc[1] else 0, "wide": k.wide[1] * 0.6,
                       "long": (k.long or (0, 0))[1] * 0.6, "colour": "ember", "sway": "still", "neck": 4}
                seen.add(body.draw(made({"w": 20, "h": 16}, (kind, raw)), body.REST, 2.0)[0].tobytes())
            self.assertEqual(len(seen), len(k.styles), kind)

    def test_forms_coats_and_patterns_look_different(self):
        def pictures(key, values):
            return {body.draw(made(dict({"w": 24, "h": 18, "skin": "ash", "accent": "soot", "belly": "bone"},
                    **{key: v})),
                              body.REST, 2.0)[0].tobytes() for v in values}
        self.assertEqual(len(pictures("form", lang.FORMS)), len(lang.FORMS))
        self.assertEqual(len(pictures("coat", lang.COATS)), len(lang.COATS))
        self.assertEqual(len(pictures("pattern", lang.PATTERNS)), len(lang.PATTERNS))
        self.assertEqual(len(pictures("lumps", (0.0, 0.2))), 2)

    def steady(self, spec, t=3.3, **key):
        """The body held in an ability whose keys are all the same: (the pose, the picture's box, its size)."""
        plain = {n: v[2] for n, v in lang.KEY.items()}
        keys = [dict(plain, at=0.0, **key), dict(plain, at=1.0, **key)]
        pose = body.pose_for(spec, Do.DO, 2.0, t, data={"ability": {"seconds": 4.0, "keys": keys}})
        im, _ = body.draw(spec, pose, 1.0)
        return pose, im.getchannel("A").getbbox(), im.size

    def test_a_winged_body_held_high_keeps_to_the_limits(self):
        spec = made({"w": 12, "h": 9}, ("wing", {"style": "bat", "at": 90, "pair": True, "long": 12}))
        self.assertEqual("flap", body._look(json.dumps(spec, sort_keys=True), body.BARE).gait)
        for i in range(60):
            pose, box, _ = self.steady(spec, t=i * 0.037, lift=24.0)
            for key, (lo, hi) in body.LIMITS.items():
                self.assertTrue(lo <= pose[key] <= hi, f"{key} is {pose[key]}")
            self.assertGreater(box[1], 0)

    def test_a_tall_body_turned_over_is_not_cut_off(self):
        tall = made({"w": 44, "h": 36}, ("wing", {"style": "bat", "at": 90, "long": 30}))
        hung = made({"w": 44, "h": 36}, ("wing", {"style": "bat", "at": 90, "long": 30}),
                    ("tentacle", {"at": 270, "count": 6, "long": 30}))
        for spec in (tall, hung):
            for roll in (0.0, 2.0, 90.0, 180.0, 270.0, 358.0, 360.0):
                for squash in (-0.4, 0.0, 0.4):
                    _, box, (w, h) = self.steady(spec, squash=squash, lift=24.0, roll=roll)
                    self.assertTrue(box[0] > 0 and box[1] > 0 and box[2] < w and box[3] < h, (roll, squash, box))

    def test_the_largest_body_rolled_on_its_side_is_not_cut_off_at_the_sides(self):
        """As large as a body and two lobes may be, drawn up tall and rolled most of the way over: it is as wide
        as it was tall, and is drawn smaller to stay inside the layer."""
        big = {"wide": 999, "long": 999, "neck": 999, "style": "ball", "at": 90}
        spec = made({"form": "bean", "w": 999, "h": 999}, ("lobe", big), ("lobe", big))
        for roll in (-132.0, -108.0, 108.0):
            for turn in (-1.0, 1.0):
                _, box, (w, h) = self.steady(spec, squash=-0.4, roll=roll, turn=turn)
                self.assertTrue(box[0] > 0 and box[2] < w, (roll, turn, box))

    def test_a_wide_body_fits_in_what_it_does_as_well_as_at_rest(self):
        for seed in WIDE:
            spec = any_body(seed)
            for act in (Do.PULSE, Do.GATHER, Do.TOUCHED, Do.BLOOM, Do.WANDER, Do.GO):
                for age in (0.0, 0.4, 0.8, 1.3, 2.0):
                    pose = body.pose_for(spec, act, age, 3.0 + seed + age, moving=True, pace=min(1.0, 0.3 + age))
                    im, _ = body.draw(spec, pose, 1.0)
                    box = im.getchannel("A").getbbox()
                    self.assertTrue(box[0] > 0 and box[2] < im.size[0], (seed, act, age, box))

    def test_a_tall_body_is_not_cut_off_at_the_top_by_what_it_does(self):
        """Body 117 has round lights on a lobe held high: measured by their middles alone, they went out of the
        top of the layer when it bloomed or woke."""
        for seed in (117, 10) + WIDE:
            spec = any_body(seed) if seed != 10 else chance(seed)
            for act in (Do.BLOOM, Do.WAKE, Do.WANDER, Do.TOUCHED):
                for age in (0.2, 0.6, 1.3, 2.0):
                    pose = body.pose_for(spec, act, age, 3.0 + age, moving=True, pace=1.0)
                    box = body.draw(spec, pose, 1.0)[0].getchannel("A").getbbox()
                    self.assertGreater(box[1], 0, (seed, act, age, box))

    def test_it_is_pixel_art(self):
        """No smoothing: every pixel is there or not, and a body is a few flat colours."""
        im, _ = body.draw(instinct.creature(9, parts=8), body.REST, 2.6)
        self.assertEqual(set(im.getchannel("A").tobytes()), {0, 255})
        self.assertLess(len(im.getcolors(4096)), 80)


class Speed(unittest.TestCase):
    def test_drawing_is_quick(self):
        spec = instinct.creature(2, parts=10)
        poses = [body.pose_for(spec, act, 0.3 + 0.1 * i, 5 + 0.1 * i, moving=True,
                pace=0.7) for i in range(4) for act in Do]
        for ppu in (2.0, 2.6):
            for pose in poses[:10]:
                body.draw(spec, pose, ppu)
            start = time.perf_counter()
            for pose in poses:
                body.draw(spec, pose, ppu)
            self.assertLess((time.perf_counter() - start) / len(poses), 0.025)


if __name__ == "__main__":
    unittest.main()
