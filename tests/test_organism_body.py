"""Tests for the organism's body: any body the language can say is drawn, in every act, standing on its floor.

    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest tests.test_organism_body
"""

import copy
import json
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


WIDE = (209, 223, 346, 17, 83)      # bodies that, measured at rest alone, were cut off at a side of the layer in what they do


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

    def test_a_wide_body_fits_in_what_it_does_as_well_as_at_rest(self):
        for seed in WIDE:
            spec = any_body(seed)
            for act in (Do.PULSE, Do.GATHER, Do.TOUCHED, Do.BLOOM):
                for age in (0.0, 0.4, 0.8, 1.3, 2.0):
                    pose = body.pose_for(spec, act, age, 3.0 + seed + age)
                    im, _ = body.draw(spec, pose, 1.0)
                    box = im.getchannel("A").getbbox()
                    self.assertTrue(box[0] > 0 and box[2] < im.size[0], (seed, act, age, box))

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
