"""Tests for my-pet. Run: .venv/bin/python -m unittest discover tests

No test calls Claude: the mind is given a stand-in that answers at once.
"""

import os
import random
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import json
import stat

from PIL import ImageChops

from mypet import acts, brain, canine, chippy, dog, episodes, files, journal, learn, learned, main, mind, motion, nose, physics, scene, settings, sound, things

PLAN = brain.load_plan(brain.PLAN_FILE)


def run_act(p, t, limit=60.0, dt=0.1):
    """Tick until the current act is over (or limit seconds pass); returns the time."""
    end = t + limit
    first = p.act
    while p.act is first and t < end:
        t += dt
        p.tick(t, dt)
    return t


def live(p, m, t, seconds, dt=0.5, until=None):
    """Let the dog and its mind live on for some seconds (or until something is so); returns the time."""
    end = t + seconds
    while t < end:
        t += dt
        p.tick(t, dt)
        m.step(p, t)
        if until and until():
            break
    return t


def counting_mind(home, answer):
    """A mind that answers at once and counts what it was asked, by kind."""
    asked = []

    def asker(system_text, prompt, schema):
        asked.append("narrate" if "dream" in schema["properties"] else "chat" if "tone" in schema["properties"] else
                     "reflect" if schema is mind.REFLECT_SCHEMA else "learn")
        return answer
    m = mind.Mind(mind.Memory(home), asker=asker)
    m._start = lambda *a: m._run(*a)
    return m, asked


class Training(unittest.TestCase):
    def setUp(self):
        self.p = brain.Pet("Biscuit", PLAN, now=0, seed=1)

    def test_plan_starts_with_puppy_tricks_open(self):
        self.assertEqual(self.p.open_tricks(), ["Sit", "Spin"])
        self.assertEqual(self.p.focus, "Sit")

    # Replaced in the "it learns" phase: a press of t is now one try, not a whole session. A session is
    # brain.TRIALS tries, then it rests; levels come from rewarded tries, not from counting sessions.
    def test_a_session_is_a_few_tries_then_a_rest(self):
        t = 0.0
        for _ in range(brain.TRIALS):
            self.assertTrue(self.p.train(t))
            t = run_act(self.p, t) + 1
        self.assertFalse(self.p.train(t))
        self.assertIn("resting", self.p.news[-1])
        self.assertTrue(self.p.train(t + PLAN.rest_s + 1))

    def test_rewarded_tries_raise_the_level_and_open_tricks(self):
        t = 0.0
        for _ in range(40):
            for _ in range(brain.TRIALS):
                self.p.hunger, self.p.energy = 30, 90
                self.p.act = brain.Act("idle", t, 1.0)
                self.assertTrue(self.p.train(t))
                self.p.treat(t + 1)
                t = run_act(self.p, t + 1) + 1
            if self.p.level("Sit") >= 2:
                break
            t += PLAN.rest_s + 1
        self.assertEqual(self.p.level("Sit"), 2)
        self.assertIn("Down", self.p.open_tricks())
        self.assertIn("New trick to train: Down.", self.p.news)

    def test_a_new_trick_is_mostly_fumbled(self):
        fumbles = 0
        for seed in range(40):
            p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
            p.train(0)
            fumbles += p.act.data["how"] == "fumble"
        self.assertGreater(fumbles, 30)              # it works by luck about 1 time in 10 (brain.CHANCE)

    def test_too_hungry_or_tired_to_train(self):
        self.p.hunger = 95
        self.assertFalse(self.p.train(0))
        self.p.hunger, self.p.energy = 30, 5
        self.assertFalse(self.p.train(0))

    def test_grown_tricks_wait_for_growth(self):
        self.p.training = {"Sit": {"level": 3, "progress": 0}, "Down": {"level": 3, "progress": 0},
                           "Roll over": {"level": 3, "progress": 0}, "Spin": {"level": 3, "progress": 0}}
        self.assertNotIn("Play dead", self.p.open_tricks())
        self.p.growth = 120
        self.assertIn("Play dead", self.p.open_tricks())

    def test_growing_up_takes_days_however_much_it_plays(self):
        day = time.mktime((2026, 12, 7, 9, 0, 0, 0, 0, -1))
        for i in range(100):                       # a hundred games of fetch in one morning
            self.p.grow(1.0, day + i * 60)
        self.assertEqual(self.p.growth, brain.GROW_PER_DAY)
        self.p.grow(2.0, day + 86400)              # the next day it grows again
        self.assertEqual(self.p.growth, brain.GROW_PER_DAY + 2.0)
        kept = brain.Pet.from_dict(self.p.to_dict(day + 86400), PLAN, day + 86400)
        kept.grow(brain.GROW_PER_DAY, day + 86400)  # and what it grew today is remembered when it is saved
        self.assertEqual(kept.growth, 2 * brain.GROW_PER_DAY)

    def test_show_off_needs_level_two(self):
        self.assertFalse(self.p.show_off("Sit", 0))
        self.p.training["Sit"] = {"level": 2, "progress": 0}
        self.assertTrue(self.p.show_off("Sit", 0))


class Plan(unittest.TestCase):
    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".toml", delete=False)
        f.write(text)
        f.close()
        self.addCleanup(os.unlink, f.name)
        return f.name

    def test_bad_move_is_explained(self):
        path = self.write('[[trick]]\nname = "Fly"\nmove = "fly"\nsessions = [1]\n')
        with self.assertRaisesRegex(ValueError, "move must be one of"):
            brain.load_plan(path)

    def test_after_must_come_earlier(self):
        path = self.write('[[trick]]\nname = "A"\nmove = "sit"\nafter = "B"\nsessions = [1]\n'
                          '[[trick]]\nname = "B"\nmove = "spin"\nsessions = [1]\n')
        with self.assertRaisesRegex(ValueError, "not a trick above it"):
            brain.load_plan(path)


class Life(unittest.TestCase):
    def test_feeding_walks_to_the_bowl_and_eats(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=2)
        p.hunger = 70
        p.feed(0)
        t = 0.0
        while p.act.name != "eat" and t < 30:
            t += 0.1
            p.tick(t, 0.1)
        self.assertEqual(p.act.name, "eat")
        run_act(p, t)
        self.assertLess(p.hunger, 20)

    def test_fetch_brings_the_ball_back(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
        p.play(0)
        t = 0.0
        while p.act.name == "fetch" and t < 30:
            t += 0.1
            p.tick(t, 0.1)
        self.assertEqual(p.act.name, "happy")
        self.assertGreater(p.x, 0.7)

    def test_save_and_come_back(self):
        with tempfile.TemporaryDirectory() as d:
            p = brain.Pet("Biscuit", PLAN, now=0, seed=4)
            p.training = {"Sit": {"strength": 0.42, "best": 0.5, "tries": 7}}    # strengths since the "it learns" phase
            brain.save(p, 100, d)
            q = brain.load(PLAN, 100 + 3 * 3600, d)
            self.assertEqual(q.training, p.training)
            self.assertGreater(q.hunger, p.hunger)
            self.assertIn("missed you", q.news[-1])

    def test_away_is_capped_and_never_despairing(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=5)
        p.away(30 * 86400)
        self.assertGreaterEqual(p.happy, 25)


class TestMind(unittest.TestCase):
    def mind(self, answer):
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: answer)
        return m

    def settle(self, m, p, now):
        for _ in range(50):
            m.step(p, now)
            if not (m.thinking or m.listening or m.learning):
                m.step(p, now)
                return
            time.sleep(0.01)

    # Replaced in the "it learns" phase: Haiku no longer says what you meant (no intent or trick). The
    # dog does a trick when it hears a cue word it has learned in training, and a walk word it has
    # learned sends it to the door to wait; you still take it out with w.
    def test_a_trick_word_learned_in_training_cues_the_trick(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=6)
        p.training["Sit"] = {"level": 2, "progress": 0}
        t = 0.0
        for _ in range(3):                                   # "sit", the try, a treat
            p.act = brain.Act("idle", t, 1.0)
            p.cue_trick("Sit", t)
            p.treat(t + 1)
            t = run_act(p, t + 1) + 30
        self.assertIn("sit", p.assoc.known())
        m = self.mind({"tone": "friendly", "thought": "bottom down"})
        p.act = brain.Act("idle", t, 1.0)
        m.hear(p, "sit!", t)
        self.assertEqual(p.act.name, "listen")
        self.settle(m, p, t + 1)
        self.assertEqual(p.act.name, "trick")
        self.assertEqual(p.act.data["move"], "sit")

    def test_a_walk_word_it_knows_sends_it_to_the_door(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=7)
        m = self.mind({"tone": "excited", "thought": "walk!"})
        m.hear(p, "walkies?", 0)
        self.settle(m, p, 1)
        self.assertNotEqual(p.act.name, "go-door")         # a word it never learned means nothing yet
        p.assoc.notice("word:walkies", 0)
        p.assoc.v["word:walkies"] = {"walk": 0.8}
        p.act = brain.Act("idle", 30, 1.0)
        m.hear(p, "walkies?", 30)
        self.settle(m, p, 31)
        self.assertEqual(p.act.name, "go-door")
        self.assertEqual(p.to, brain.DOOR_X)
        self.assertTrue(any("walkies" in x for x in m.memory.recent()))

    # Replaced in the "brain decides" phase: the mind no longer names a want (Pet.intend is gone), so
    # these two now pin the body and the lower brain instead.
    def test_unknown_want_is_made_safe(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=8)
        p.want("fly to the moon", "Backflip", 0)
        self.assertEqual(p.act.name, "wander")

    def test_a_starving_dog_begs_even_when_bored_of_begging(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=9)
        p.hunger = 95
        p.canine.bored["beg-food"] = (1.0, 0)              # as bored of it as it can be
        p.choose(0)
        self.assertEqual(p.act.name, "go-beg")

    def test_a_failing_mind_gives_up_and_says_why(self):
        def broken(*a):
            raise RuntimeError("overloaded")
        p = brain.Pet("Biscuit", PLAN, now=0, seed=10)
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=broken)
        for i in range(3):
            m.hear(p, "hello", i)
            self.settle(m, p, i)
        self.assertEqual(m.state, "absent")
        self.assertIn("overloaded", m.reason)

    def test_signed_out_is_said_at_once_and_not_tried_again(self):
        def broken(*a):
            raise RuntimeError("Not logged in · Please run /login")
        p = brain.Pet("Biscuit", PLAN, now=0, seed=10)
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=broken)
        m.hear(p, "hello", 0)
        self.settle(m, p, 0)
        self.assertEqual((m.state, m.reason), ("absent", mind.SIGNED_OUT))
        self.assertEqual(sum("signed out" in n for n in p.news), 1)

    def test_whether_claude_can_be_asked_is_found_out_without_a_call(self):
        def says(out):
            return lambda argv, **k: (self.assertEqual(argv[1:], ["auth", "status"]), mock.Mock(stdout=out))[1]
        here = lambda name: "/bin/claude"
        self.assertEqual(mind.trouble(lambda name: None, says("")), mind.NOT_FOUND)
        self.assertEqual(mind.trouble(here, says('{"loggedIn": true, "apiProvider": "firstParty"}')), "")
        self.assertEqual(mind.trouble(here, says('{"loggedIn": false, "apiProvider": "firstParty"}')), mind.SIGNED_OUT)
        for unsure in ('{"loggedIn": false, "apiProvider": "bedrock"}', "error: unknown command", "[]", "{}"):
            self.assertEqual(mind.trouble(here, says(unsure)), "")
        self.assertEqual(mind.trouble(here, mock.Mock(side_effect=mind.subprocess.TimeoutExpired("claude", 5))), "")

    def test_turning_the_mind_on_looks_again(self):
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), why_not=mind.SIGNED_OUT)
        self.assertEqual((m.state, m.reason), ("absent", mind.SIGNED_OUT))
        with mock.patch.object(mind, "trouble", return_value=mind.SIGNED_OUT):
            m.turn(True)
        self.assertEqual((m.state, m.reason), ("absent", mind.SIGNED_OUT))
        with mock.patch.object(mind, "trouble", return_value=""):
            m.turn(True)
        self.assertEqual((m.state, m.reason), ("ready", ""))


DIG = {"kind": "ability", "name": "dig", "words": "digs at the rug", "seconds": 3, "needs": {"happy": 5},
       "keys": [{"at": 0, "pose": "stand"}, {"at": 0.5, "pose": "bow", "head": -30, "front": 40},
                {"at": 1, "pose": "stand"}], "wag": 1, "go": "middle", "effect": "dirt", "sound": "*scrape*"}
BEACH = {"kind": "place", "name": "beach", "words": "sand and waves", "seconds": 12,
         "sky": {"top": "#7cc4f4", "bottom": "#e8f4fa"}, "ground": "#ecd8a4", "path": "",
         "far": {"kind": "waves", "colour": "#3a8ad0"}, "near": {"kind": "shells", "colour": "#f4b8b0"},
         "extras": ["sun", "birds"]}


class Learning(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.calls = []

    def pet(self, seed):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.learned = learned.Store(self.home)
        return p

    def mind(self, p, answer, writes):
        def asker(system_text, prompt, schema):
            self.calls.append(schema is learned.SCHEMA)
            return writes if schema is learned.SCHEMA else answer
        return mind.Mind(mind.Memory(self.home), asker=asker, store=p.learned)

    def test_the_checker_cleans_what_it_keeps_and_refuses_the_rest(self):
        a = learned.check(dict(DIG, name="Dig\x1b[2J!", words="x\x1b]0;owned\x07y", seconds=99,
                               keys=[{"at": 0.9, "pose": "flying", "head": -999}, {"at": 0.1, "front": 1e9}]))
        self.assertNotIn("\x1b", a["name"] + a["words"])
        self.assertEqual(a["seconds"], 10.0)
        self.assertEqual([k["at"] for k in a["keys"]], [0.0, 1.0])
        self.assertEqual(a["keys"][1]["pose"], "stand")
        self.assertEqual(a["keys"][1]["head"], -50.0)
        self.assertEqual(a["keys"][0]["front"], 140.0)
        self.assertEqual(learned.check(a), a)
        b = learned.check(dict(BEACH, sky={"top": "red"}, extras=["sun", "lava", "sun"]))
        self.assertEqual(b["sky"]["top"], "#80bef0")
        self.assertEqual(b["extras"], ["sun"])
        self.assertEqual(learned.check(b), b)
        for bad in (None, [], {"kind": "spell"}, dict(DIG, name="!"), dict(DIG, keys=[{}])):
            with self.assertRaises(ValueError):
                learned.check(bad)

    def test_the_store_keeps_things_and_counts_each_day(self):
        st = learned.Store(self.home)
        st.add(learned.check(DIG), 0)
        st.spend(0)
        again = learned.Store(self.home)
        self.assertEqual(again.find("Dig!")["words"], "digs at the rug")
        self.assertEqual(again.find("go dig a hole")["name"], "dig")
        self.assertEqual(again.left_today(0), learned.PER_DAY - 1)
        self.assertEqual(again.left_today(2 * 86400), learned.PER_DAY)

    def test_a_dream_is_slept_on_then_written_down_and_done(self):
        p = self.pet(20)
        # Changed in the review-fixes phase: a wish must have a word of its root in it ("sniff").
        m = self.mind(p, {"thought": "smells like a bone", "dream": "sniff and dig in the rug", "grows_from": "sniff"},
                      DIG)
        m._start = lambda *a: m._run(*a)                    # answers at once, on this thread
        m.dream_chance = 1.0                                # this thought may carry a wish
        p.canine.done["sniff"] = 3                          # it has sniffed about, so digging can grow from it
        p.canine.next_idle = 0
        t = live(p, m, 0, 3)
        self.assertEqual(self.calls, [False])               # wished it, but nothing learned awake
        self.assertEqual(m.wish, "sniff and dig in the rug")
        m.own = False                                       # no more wishes while we watch it nap
        t = live(p, m, t, 400, until=lambda: p.asleep())
        self.assertTrue(p.asleep())
        t = live(p, m, t, 400, until=lambda: p.act.name in ("go-do", "do"))
        self.assertEqual(self.calls, [False, True])         # worked out once, in the nap
        self.assertIsNotNone(p.learned.find("dig"))
        self.assertIn(p.act.name, ("go-do", "do"))
        self.assertTrue(any("taught themself" in n for n in p.news))
        self.assertEqual(p.learned.left_today(t), learned.PER_DAY - 1)

    # Replaced in the "brain decides" phase: a wish no longer comes from chat ("want to go to the
    # beach?"), only from a thought, and only grown from something it has known: here, the park.
    # Changed in the review-fixes phase: the wish must have a word of the park in it.
    def test_a_place_grown_from_the_park_is_visited_after_a_nap(self):
        p = self.pet(21)
        p.stats["walks"] = 2
        m = self.mind(p, {"thought": "sand smell?", "dream": "go to the park by the sea", "grows_from": "park"}, BEACH)
        m._start = lambda *a: m._run(*a)
        m.dream_chance = 1.0
        p.canine.next_idle = 0
        t = live(p, m, 0, 2)
        self.assertEqual(m.wish, "go to the park by the sea")
        m.own = False
        t = live(p, m, t, 600, until=lambda: p.act.name == "visit")
        self.assertEqual(p.act.name, "visit")
        im = scene.frame(p, 3, 3, 400, 200, False)
        self.assertEqual(im.size, (400, 200))
        run_act(p, t, limit=40)
        self.assertNotEqual(p.act.name, "visit")
        self.assertTrue(any("Back from the beach" in n for n in p.news))

    # Changed in the "it learns" phase: the dog must know the word "dig" for it to mean anything.
    def test_asking_for_something_learned_does_it_without_learning_again(self):
        p = self.pet(22)
        p.learned.add(learned.check(DIG), 0)
        p.assoc.notice("word:dig", 0)
        p.assoc.v["word:dig"] = {"praise": 0.5}
        m = self.mind(p, {"tone": "excited", "thought": "dig time"}, DIG)
        m.hear(p, "dig!", 0)
        TestMind.settle(self, m, p, 1)
        self.assertNotIn(True, self.calls)                 # the tone and a thought; nothing learned again
        self.assertIn(p.act.name, ("go-do", "do"))

    def test_no_more_dreams_once_the_day_is_spent(self):
        p = self.pet(23)
        p.learned.days = {learned.day(0): learned.PER_DAY}
        p.canine.done["sniff"] = 1
        m = self.mind(p, {"thought": "kite", "dream": "sniff out a kite", "grows_from": "sniff"}, DIG)
        m._start = lambda *a: m._run(*a)
        m.dream_chance = 1.0
        p.canine.next_idle = 0
        live(p, m, 0, 3)
        self.assertEqual(self.calls, [False])
        self.assertIsNone(m.wish)
        self.assertIsNone(p.learned.find("kite"))

    def test_every_learned_kind_draws_quickly(self):
        p = self.pet(24)
        p.growth = 120
        worst = 0.0
        for effect in learned.EFFECTS:
            thing = learned.check(dict(DIG, effect=effect, keys=[dict(k, turn=-0.5, roll=90) for k in DIG["keys"]]))
            for age in (0.2, 1.5, 2.9):
                p.act = brain.Act("do", 0, thing["seconds"], thing=thing)
                t0 = time.perf_counter()
                scene.frame(p, age, age, 712, 190, False)
                worst = max(worst, time.perf_counter() - t0)
        for far in learned.FAR:
            for near in learned.NEAR:
                thing = learned.check(dict(BEACH, far={"kind": far, "colour": "#445566"},
                                           near={"kind": near, "colour": "#665544"}, path="#999999",
                                           extras=list(learned.EXTRAS)))
                p.act = brain.Act("visit", 0, thing["seconds"], thing=thing)
                scene.frame(p, 2, 2, 712, 190, False)
        t0 = time.perf_counter()
        scene.frame(p, 3, 3, 712, 190, False)
        worst = max(worst, time.perf_counter() - t0)
        self.assertLess(worst, 0.05)


class Drift(unittest.TestCase):
    """Who the dog becomes: how it is lived with slowly moves its traits (canine.py)."""

    DAY = 86400.0

    def days(self, c, n, stage, **each_day):
        """Live n days, with each kind of thing done so many times a day, well apart."""
        t = 0.0
        for _ in range(n):
            for kind, times in each_day.items():
                for _ in range(times):
                    t += 600
                    c.stir(kind, t, stage)
            c.traits.passed(self.DAY, stage)
            t += self.DAY
        return c

    # Rewritten in the merge with the branch's traits: main's four drift traits (playful, curious, steady,
    # clingy) are now canine.Traits' playful, boldness, reactivity (the other way) and separation. A plain
    # canine.Canine has middle-of-the-road Traits (all 0.5), which stands in for main's "breed as it comes".

    def test_the_breed_as_it_comes_changes_nothing(self):
        c = canine.Canine(canine.BERNESE, 0)
        self.assertEqual({getattr(c.traits, n) for n in canine.Traits.NAMES}, {0.5})
        self.assertEqual([c.traits.lean(n) for n in ("playful", "boldness", "separation")], [1.0] * 3)
        self.assertEqual(c.traits.marks(), [])
        self.assertNotIn("turned out", c.traits.words())
        self.assertAlmostEqual(c.stir("play", 0), canine.STIR["play"] * canine.BERNESE.reactivity)

    def test_a_puppy_played_with_grows_playful_and_one_left_alone_grows_clingy(self):
        played = self.days(canine.Canine(canine.BERNESE, 0), 14, 0, play=3, food=2, touch=3).traits
        alone = self.days(canine.Canine(canine.BERNESE, 0), 21, 0).traits
        self.assertGreater(played.playful, canine.HIGH)
        self.assertLess(alone.playful, canine.LOW)
        self.assertGreater(alone.separation, canine.HIGH)
        self.assertLess(played.separation, alone.separation - 0.2)
        self.assertIn("playful", [k for k, _, _ in played.became()])
        self.assertEqual(played.became(), [])                     # said once, not again
        self.assertIn("more playful than most", played.words())
        self.assertEqual({k for k, _, _ in alone.became()}, {"playful", "boldness", "reactivity", "separation"})
        self.assertIn("clingy", alone.words())

    def test_a_grown_dog_changes_more_slowly_than_a_puppy(self):
        pup = self.days(canine.Canine(canine.BERNESE, 0), 5, 0, walk=2)
        old = self.days(canine.Canine(canine.BERNESE, 0), 5, 2, walk=2)
        self.assertGreater(pup.traits.boldness, old.traits.boldness)
        self.assertGreater(old.traits.boldness, 0.5)

    def test_petting_it_over_and_over_counts_for_little(self):
        spaced, spammed = canine.Canine(canine.BERNESE, 0), canine.Canine(canine.BERNESE, 0)
        for i in range(40):
            spaced.stir("touch", i * 600.0, 0)
            spammed.stir("touch", i * 1.0, 0)
        self.assertLess(spaced.traits.reactivity, 0.4)            # steadier
        self.assertGreater(spammed.traits.reactivity, 0.47)

    def test_time_pulls_back_toward_where_this_dog_was_born(self):
        a, b = canine.Traits(playful=0.8), canine.Traits(playful=0.4)
        for t in (a, b):
            t.passed(200 * self.DAY, 2)
        self.assertAlmostEqual(a.playful, 0.6, places=2)          # its own set point: born less 0.2
        self.assertAlmostEqual(b.playful, 0.2, places=2)

    def test_traits_scale_feelings_and_stirring_within_bounds(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=7)
        base, lean = p.canine.feelings(p, 0), p.traits.lean("playful")
        p.traits.playful, p.traits.reactivity = 0.95, 0.05
        self.assertAlmostEqual(p.canine.feelings(p, 0)["play"], base["play"] / lean * canine.FEEL ** 0.9)
        self.assertAlmostEqual(p.canine.stir("walk", 0, 2, person=False),
                               canine.STIR["walk"] * canine.BERNESE.reactivity * (0.75 + 0.5 * 0.05))
        for extreme in canine.TRAIT_RANGE:                        # however far it drifts, they stay in range
            c = canine.Canine(canine.BERNESE, 0, traits=canine.Traits(*[extreme] * 4, 20, extreme, extreme))
            self.days(c, 30, 0, play=20, walk=20, train=20, touch=20)
            self.assertTrue(all(canine.TRAIT_RANGE[0] <= getattr(c.traits, n) <= canine.TRAIT_RANGE[1]
                                for n in canine.Traits.NAMES))

    def test_the_dog_says_so_once_and_it_is_kept_with_the_dog(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=8)
        p.traits.playful = 0.5
        p.traits.mark_quietly()
        t = 0.0
        for _ in range(14):
            for _ in range(3):
                t += 3600
                p.energy, p.hunger = 90, 30
                p.play(t)
                p.act = brain.Act("idle", t, 1.0)
            p.away(18 * brain.HOUR)
        self.assertEqual(p.traits.nature().split(" · ")[0], f"playful {round(p.traits.playful * 100)}")
        said = [n for n in p.news if "has become" in n]
        self.assertEqual(said.count("Biscuit has become more playful than most."), 1)
        d = json.loads(json.dumps(p.to_dict(t)))
        q = brain.Pet.from_dict(d, PLAN, t)
        self.assertAlmostEqual(q.traits.playful, p.traits.playful, places=3)
        self.assertEqual(q.traits.marked, p.traits.marked)
        self.assertNotIn("has become", " ".join(q.news))          # loading it does not say it again
        day, month = (brain.Pet.from_dict(dict(d, last_seen=t - gone), PLAN, t).traits
                      for gone in (86400, 30 * 86400))
        self.assertLess(month.playful, day.playful - 0.1)         # a month away changes it more than a day
        self.assertGreater(month.separation, day.separation + 0.1)

    def test_a_dog_has_not_become_what_it_was_born(self):
        t = canine.Traits(boldness=0.2, playful=0.5)
        self.assertEqual((t.marks(born=True), t.marks(born=False)), (["a homebody"], []))
        t.playful = 0.8
        t.became()
        self.assertEqual((t.marks(born=True), t.marks(born=False)), (["a homebody"], ["more playful than most"]))
        self.assertEqual(len(t.marks()), 2)
        for seed in range(50):                                    # a new puppy has had no time to become anything
            self.assertEqual(canine.Traits.seeded(seed).marks(born=False), [])

    def test_a_file_from_the_four_trait_drift_loads_and_keeps_how_far_it_moved(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=9)
        d = json.loads(json.dumps(p.to_dict(0)))
        del d["traits"]
        born = canine.Traits.seeded(9)
        d["nature"] = {"traits": {"playful": 0.8, "curious": 0.6, "steady": 0.7, "clingy": 0.4},
                       "marked": {"playful": 1, "curious": 0, "steady": 1, "clingy": 0}}
        r = brain.Pet.from_dict(d, PLAN, 0).traits
        self.assertAlmostEqual(r.playful, min(0.95, born.playful + 0.3))
        self.assertAlmostEqual(r.boldness, born.boldness + 0.1)
        self.assertAlmostEqual(r.reactivity, born.reactivity - 0.2)    # steadier is less reactive
        self.assertAlmostEqual(r.separation, born.separation - 0.1)
        self.assertEqual((r.marked["playful"], r.marked["reactivity"]), (1, -1))
        d["nature"] = {"traits": {"playful": "nan", "clingy": 7}, "marked": {"playful": 9}}   # nonsense
        r = brain.Pet.from_dict(d, PLAN, 0).traits
        self.assertEqual(r.playful, born.playful)
        self.assertEqual(r.separation, min(0.95, born.separation + 0.5))
        self.assertIn(r.marked["playful"], (-1, 0, 1))
        del d["nature"]                                           # a file with neither: the traits its seed gives
        self.assertEqual(brain.Pet.from_dict(d, PLAN, 0).traits.to_dict(), born.to_dict())


class LowerBrain(unittest.TestCase):
    """When the dog thinks: its lower brain (canine.py) decides, with a Bernese temperament."""

    BUSY_MIND = {"thought": "zoom", "dream": "", "grows_from": ""}

    def grown(self, seed):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.growth = 120
        return p

    def test_its_own_doings_never_set_off_a_chain_of_thoughts(self):
        # Every thought starts zoomies and leaves a memory: before, that made the next thought come
        # 2 seconds later, forever. Now, with someone there, the mind is asked for a plan at an even pace, and
        # with no one there, thoughts come every few minutes at most.
        p = self.grown(40)
        m, asked = counting_mind(tempfile.mkdtemp(), self.BUSY_MIND)
        p.canine.next_idle = 1e9          # stop idle thoughts: only a stir may start one
        p.canine.awake_since = p.canine.last_you = 0
        live(p, m, 0, 600)
        self.assertLessEqual(len(asked), 600 / (3600 / mind.PER_HOUR))
        asked.clear()
        p.canine.next_idle = 0
        live(p, m, 600, 1200)
        self.assertLessEqual(asked.count("narrate"), 1200 / canine.BERNESE.idle[0] + 1)

    def test_a_stir_from_you_brings_a_thought_soon_but_not_twice_in_a_row(self):
        p = self.grown(41)
        m, asked = counting_mind(tempfile.mkdtemp(), self.BUSY_MIND)
        p.canine.next_idle = 1e9
        p.walk(0)
        live(p, m, 0, 30)
        self.assertEqual(asked, ["narrate"])         # one thought, a couple of seconds after the walk began
        p.play(30)                        # something else: its mind is asked at once what to do about it
        live(p, m, 30, 4)
        self.assertEqual(asked, ["narrate"] * 2)
        live(p, m, 34, 11)                # it brings the ball back
        p.play(45)                        # the same again: it waits out its gap
        live(p, m, 45, 20)
        self.assertEqual(asked, ["narrate"] * 2)
        live(p, m, 65, 12)
        self.assertEqual(asked, ["narrate"] * 3)

    def test_the_same_touch_again_and_again_stirs_it_less(self):
        c = canine.Canine(canine.BERNESE, 0)
        first = c.stir("touch", 0)
        again = [c.stir("touch", t) for t in (5, 10, 15)]
        self.assertLess(again[-1], first / 4)
        steadier = c.reactive()              # the petting has made it a touch steadier (less reactive)
        self.assertAlmostEqual(c.stir("touch", 200), first * steadier)
        self.assertLess(steadier, 1.0)

    def test_a_puppy_is_stirred_more_and_thinks_sooner(self):
        pup, old = canine.Canine(canine.BERNESE, 0), canine.Canine(canine.BERNESE, 0)
        self.assertGreater(pup.stir("play", 0, stage=0), old.stir("play", 0, stage=2))
        pup.thought(1, stage=0)
        old.thought(1, stage=2)
        pup.stir("play", 2, stage=0)
        old.stir("play", 2, stage=2)
        self.assertIsNone(old.time_to_think(30, stage=2))
        self.assertEqual(pup.time_to_think(30, stage=0), "stirred")

    def test_never_more_than_the_hourly_budget(self):
        p = self.grown(42)
        m, asked = counting_mind(tempfile.mkdtemp(), self.BUSY_MIND)
        t = 0.0
        for i in range(120):              # you play with it every 30 seconds for an hour
            p.act = brain.Act("idle", t, 1.0)
            p.play(t)
            t = live(p, m, t, 30)
        self.assertLessEqual(asked.count("narrate"), mind.PER_HOUR)

    def test_left_alone_it_naps_and_has_no_thoughts_asleep(self):
        p = self.grown(43)
        p.hunger, p.energy = 20, 90
        m, asked = counting_mind(tempfile.mkdtemp(), {"thought": "", "dream": "", "grows_from": ""})
        t = live(p, m, 0, 3600, until=lambda: p.asleep())
        self.assertTrue(p.asleep())
        self.assertGreaterEqual(t, canine.BERNESE.awake[0] * 60)
        before = len(asked)
        t = live(p, m, t, 600)
        self.assertTrue(p.asleep())
        self.assertEqual(asked[before:].count("narrate"), 0)
        live(p, m, t, canine.BERNESE.nap[1] * 60, until=lambda: not p.asleep())
        self.assertFalse(p.asleep())

    def test_it_goes_over_its_memories_once_a_sleep(self):
        p = self.grown(44)
        m, asked = counting_mind(tempfile.mkdtemp(), {"personality": "Calm and kind.", "likes": [], "dislikes": []})
        for i in range(10):
            m.memory.add(f"memory {i}", 0)
        m.own = False
        p.sleep(0, 600)
        live(p, m, 0, 400)
        self.assertEqual(asked, ["reflect"])
        self.assertEqual(m.memory.personality, "Calm and kind.")


class BrainDecides(unittest.TestCase):
    """The lower brain, which picks what the dog does when its mind has not (design changes 1 and 8)."""

    def pet(self, seed, **needs):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.growth = 120
        for k, v in needs.items():
            setattr(p, k, v)
        return p

    def test_value_is_drive_times_trigger_times_interest_plus_learned(self):
        p = self.pet(50, hunger=60, energy=70, happy=70)
        c = p.canine
        c.bored["sniff"] = (0.4, 0)
        v = c.values(p, 0, acts.WANTS)["sniff"]
        self.assertAlmostEqual(v["value"], (v["drive"] * v["trigger"] + v["learned"]) * (1 - v["boredom"]), places=2)
        self.assertAlmostEqual(v["boredom"], 0.4)
        for learned, counts in ((0.5, 0.3), (-0.5, -0.5)):     # boredom dulls what paid off, never a scolding
            c.learned_value = lambda b, pet, now: learned
            v = c.values(p, 0, acts.WANTS)["sniff"]
            self.assertAlmostEqual(v["value"], v["drive"] * v["trigger"] * 0.6 + counts, places=2)
        self.assertEqual(set(c.values(p, 0, acts.WANTS)), set(acts.WANTS))    # every behaviour has a drive

    def test_the_learned_value_hook_can_tip_the_choice(self):
        p = self.pet(51)
        p.canine.learned_value = lambda b, pet, now: 5.0 if b == "sit" else 0.0
        self.assertEqual(p.canine.choose(p, 0, acts.WANTS)[0], "sit")

    def test_a_dog_whose_play_has_paid_off_does_not_bow_for_ever(self):
        for seed in range(5):
            p = self.pet(70 + seed, hunger=5, energy=76, happy=100)
            p.traits.playful = 0.8
            p.assoc.v["did:invite-play"] = {"play": 0.28, "food": 0.14, "walk": 0.13}
            p.assoc.v["scent:ball"] = {"play": 0.7}
            p.smell_at = lambda *a: 0.0
            p.canine.awake_since, p.canine.bout = 0, 1e9
            acts, last, t = [], None, 0.0
            while t < 600:
                t += 0.1
                p.assoc.fresh["scent:ball"] = t           # the ball's smell is always there
                p.canine.last_you = t                     # and so is its person, not playing
                p.tick(t, 0.1)
                if p.act is not last:
                    last = p.act
                    acts.append((last.name, t))
            names = [n for n, _ in acts]
            self.assertIn("invite", names)
            for i, n in enumerate(names[:-1]):
                if n == "invite":
                    self.assertEqual(names[i + 1], "sit")      # it waits to see if you will play
            self.assertLess(3.0 * names.count("invite"), 600 / 3)      # it was nearly all of it
            self.assertLess(p.assoc.v["did:invite-play"]["play"], 0.28)    # and learns it is not working

    def test_boredom_rises_while_it_runs_and_fades_after(self):
        c = canine.Canine(canine.BERNESE, 0)
        c.begin("sniff", 0)
        start = c.boredom("sniff", 0)
        self.assertGreater(c.boredom("sniff", 5), start)
        c.begin("sit", 5)
        stopped = c.boredom("sniff", 5)
        self.assertAlmostEqual(c.boredom("sniff", 5 + canine.BORED_HALF), stopped / 2, places=3)
        self.assertLessEqual(c.boredom("sit", 1e4), canine.BORED_MAX)

    def test_needs_win_without_any_special_rule(self):
        for seed in range(20):
            p = self.pet(60 + seed, hunger=90, energy=80)
            for b in acts.WANTS:
                p.canine.bored[b] = (1.0, 0)          # bored of everything, begging included
            self.assertEqual(p.canine.choose(p, 0, acts.WANTS)[0], "beg-food")
            p = self.pet(60 + seed, hunger=20, energy=10)
            self.assertEqual(p.canine.choose(p, 0, acts.WANTS)[0], "nap")
        p = self.pet(59, hunger=40, energy=80)
        picks = {p.canine.choose(p, 0, acts.WANTS)[0] for _ in range(20)}
        self.assertNotIn("beg-food", picks)            # not hungry: it does not beg

    def test_left_alone_it_moves_between_behaviours(self):
        p = self.pet(52, hunger=30, energy=90)
        p.canine.awake_since, p.canine.bout = 0, 1e9    # keep it awake to watch its choices
        seen = []
        t = 0.0
        while t < 1800:
            t += 0.5
            p.tick(t, 0.5)
            if p.canine.running and (not seen or seen[-1] != (p.canine.running, p.why.get("value"))):
                seen.append((p.canine.running, p.why.get("value")))
        kinds = [b for b, _ in seen]
        self.assertGreaterEqual(len(set(kinds)), 4)
        self.assertLess(max(kinds.count(b) for b in set(kinds)) / len(kinds), 0.6)

    def test_each_choice_is_written_down_with_its_reasons(self):
        home = tempfile.mkdtemp()
        journal.open(home)
        self.addCleanup(journal.close)
        p = self.pet(53)
        p.choose(0)
        d = journal.folder(home)
        lines = [json.loads(x) for name in os.listdir(d) for x in open(os.path.join(d, name))]
        decide = next(g for g in lines if g["kind"] == "decide")
        for key in ("does", "value", "drive", "trigger", "boredom", "learned"):
            self.assertIn(key, decide)

    def test_the_mind_never_names_a_want(self):
        self.assertFalse(hasattr(mind, "WANT_SCHEMA"))
        self.assertFalse(hasattr(mind, "want_prompt"))
        self.assertNotIn("want", mind.NARRATE_SCHEMA["properties"])
        self.assertNotIn("want", mind.CHAT_SCHEMA["properties"])
        self.assertNotIn("dream", mind.CHAT_SCHEMA["properties"])

    def test_the_narrator_is_told_the_act_and_its_reasons(self):
        p = self.pet(54, hunger=70)
        seen = []
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()),
                      asker=lambda sys_, prompt, schema: seen.append((sys_, prompt, schema)) or
                      {"thought": "dinner smell. Dinner!", "dream": "", "grows_from": ""})
        m._start = lambda *a: m._run(*a)
        m.memory.personality = "A shy dog who hates baths."
        p.choose(0)
        p.canine.next_idle = 0
        live(p, m, 0, 1)
        sys_, prompt, schema = seen[0]
        self.assertEqual(set(schema["properties"]), set(mind.NARRATE_SCHEMA["properties"]))
        self.assertIn(f"it chose {p.why['does']}", prompt)
        self.assertIn(p.why["drive_words"], prompt)
        self.assertNotIn("want to do next", prompt)
        self.assertNotIn("shy dog", sys_ + prompt)          # who it has become never steers a prompt
        self.assertEqual(p.bubble[0], "dinner smell. dinner!")     # kept lowercase, as the schema asks
        self.assertTrue(p.bubble[3])

    def test_without_a_mind_the_dog_still_chooses_and_thinks_plainly(self):
        p = self.pet(55, hunger=30, energy=90)
        calls = []
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: calls.append(a))
        m.turn(False)
        p.canine.next_idle = 0
        thoughts = []
        t = 0.0
        while t < 900:
            t += 0.5
            p.tick(t, 0.5)
            m.step(p, t)
            if p.bubble and p.bubble[3] and (not thoughts or thoughts[-1] != p.bubble[0]):
                thoughts.append(p.bubble[0])
        self.assertEqual(calls, [])
        self.assertTrue(thoughts)
        self.assertGreater(sum(p.canine.done.values()), 5)

    def test_an_idle_thought_with_nobody_there_is_a_plain_one(self):
        def call_times(there, focused):
            p = self.pet(55, hunger=30, energy=90)
            p.canine.next_idle = 0
            m, asked = counting_mind(tempfile.mkdtemp(), {"thought": "hm", "dream": "", "grows_from": ""})
            p.focused = focused
            times, t = [], 0.0
            while t < 7200:
                t += 0.5
                if there and t % 30 == 0:
                    p.seen(t)                     # its person presses something now and then
                p.tick(t, 0.5)
                n = asked.count("narrate")
                m.step(p, t)
                if asked.count("narrate") > n:
                    times.append(t)
            return times
        with_you = call_times(True, True)
        for focused in (False, None):             # out of focus, or a terminal that never says
            alone = call_times(False, focused)
            late = [t for t in alone if t >= mind.AWAY_S]
            self.assertIn(len(late), (1, 2))      # one an hour still goes to the mind, so it may still wish
            self.assertGreaterEqual(len(alone) - len(late), 2)   # not cut off the moment the window loses focus
            self.assertGreater(len(with_you), len(alone))

    def test_a_call_carries_only_the_dogs_own_instructions(self):
        d = tempfile.mkdtemp()
        seen = os.path.join(d, "argv.json")
        stub = os.path.join(d, "claude")
        with open(stub, "w") as f:
            f.write("#!/usr/bin/env python3\nimport json, sys\nsys.stdin.read()\n"
                    f"json.dump(sys.argv[1:], open({seen!r}, 'w'))\n"
                    "print(json.dumps({'structured_output': {'thought': 'hm'}, 'total_cost_usd': 0.004}))\n")
        os.chmod(stub, 0o755)
        before = (mind.SPENT.usd, mind.SPENT.calls)
        self.assertEqual(mind.ask("You are a dog.", "what now?", mind.CHAT_SCHEMA, model="haiku", binary=stub),
                         {"thought": "hm"})
        with open(seen) as f:
            argv = json.load(f)
        self.assertEqual(argv[argv.index("--system-prompt") + 1], "You are a dog.")
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        for flag in ("--safe-mode", "--strict-mcp-config", "--disable-slash-commands", "--max-budget-usd"):
            self.assertIn(flag, argv)
        self.assertNotIn("--append-system-prompt", argv)
        self.assertAlmostEqual(mind.SPENT.usd - before[0], 0.004)
        self.assertEqual(mind.SPENT.calls - before[1], 1)

    def test_a_wish_must_grow_from_what_it_has_known(self):
        home = tempfile.mkdtemp()
        p = self.pet(56)
        p.learned = learned.Store(home)
        p.stats["walks"] = 1
        # Changed in the review-fixes phase: naming a real experience is not enough; the wish must have
        # a word of it in it, so a dog walked only in the park cannot wish for the beach.
        for dream, grows, chance, kept in (("go to the moon", "the moon", 1.0, False),
                                           ("go to a bigger park", "park", 0.0, False),
                                           ("go to the beach", "park", 1.0, False),
                                           ("go to a bigger park", "park", 1.0, True)):
            m = mind.Mind(mind.Memory(home), asker=lambda *a: {"thought": "hm", "dream": dream,
                                                                 "grows_from": grows}, store=p.learned)
            m._start = lambda *a: m._run(*a)
            m.dream_chance = chance
            p.canine.last_thought, p.canine.next_idle = -1e9, 0
            live(p, m, 0, 1)
            self.assertEqual(m.wish == dream, kept, (dream, grows, chance))

    def test_chat_can_no_longer_start_a_wish_or_pick_a_want(self):
        home = tempfile.mkdtemp()
        p = self.pet(57)
        p.learned = learned.Store(home)
        m = mind.Mind(mind.Memory(home), asker=lambda *a: {"intent": "none", "trick": "", "own": "", "want": "zoomies",
                                                             "dream": "go to the beach", "sound": "woof",
                                                             "thought": "beach?", "remember": ""}, store=p.learned)
        m._start = lambda *a: m._run(*a)
        m.hear(p, "want to go to the beach?", 0)
        m.step(p, 1)
        self.assertIsNone(m.wish)
        self.assertNotEqual(p.act.name, "zoomies")


class Traits(unittest.TestCase):
    """Each dog's own traits, on top of the Bernese temperament (design change 8)."""

    def test_seeded_and_different_between_dogs(self):
        a, b = canine.Traits.seeded(1), canine.Traits.seeded(2)
        self.assertEqual(a.to_dict(), canine.Traits.seeded(1).to_dict())
        self.assertNotEqual(a.to_dict(), b.to_dict())
        for t in (a, b):
            for n in canine.Traits.NAMES:
                self.assertTrue(canine.TRAIT_RANGE[0] <= getattr(t, n) <= canine.TRAIT_RANGE[1])

    def test_vocabulary_capacity_is_long_tailed(self):
        caps = sorted(canine.Traits.seeded(s).vocab_capacity for s in range(1000))
        self.assertLess(caps[500], 30)                    # most dogs: a few dozen words at most
        self.assertGreater(sum(c > 100 for c in caps), 0)  # a rare gifted learner
        self.assertLess(sum(c > 100 for c in caps), 50)

    def test_a_bernese_leans_sociable(self):
        mean = sum(canine.Traits.seeded(s).sociability for s in range(500)) / 500
        self.assertGreater(mean, 0.55)

    def test_traits_drift_slowly_toward_what_happens(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=70)
        p.growth = 120
        before = p.traits.sociability
        for i in range(10):
            p.pet(i * 30)
        moved = p.traits.sociability - before
        self.assertGreater(moved, 0)
        self.assertLess(moved, 0.01)
        pup = brain.Pet("Biscuit", PLAN, now=0, seed=70)
        for i in range(10):
            pup.pet(i * 30)
        self.assertGreater(pup.traits.sociability - before, moved)     # a puppy is shaped more

    def test_reactivity_scales_how_much_it_is_stirred(self):
        calm = canine.Canine(canine.BERNESE, 0, traits=canine.Traits(reactivity=0.1))
        jumpy = canine.Canine(canine.BERNESE, 0, traits=canine.Traits(reactivity=0.9))
        self.assertGreater(jumpy.stir("play", 0), calm.stir("play", 0))

    def test_traits_are_saved_and_an_old_file_gets_its_seeds(self):
        with tempfile.TemporaryDirectory() as d:
            p = brain.Pet("Biscuit", PLAN, now=0, seed=71)
            p.traits.sociability = 0.9
            p.canine.done["sniff"] = 4
            brain.save(p, 10, d)
            q = brain.load(PLAN, 20, d)
            self.assertEqual(q.traits.sociability, 0.9)
            self.assertIs(q.canine.traits, q.traits)
            self.assertEqual(q.canine.done["sniff"], 4)
            path = os.path.join(d, "pet.json")
            with open(path) as f:
                old = json.load(f)
            del old["traits"], old["done"]                  # a pet.json from before traits
            with open(path, "w") as f:
                json.dump(old, f)
            r = brain.load(PLAN, 30, d)
            self.assertEqual(r.traits.to_dict(), canine.Traits.seeded(71).to_dict())
            self.assertEqual(r.canine.done, {})

    # Changed in the "social and memory" phase: memories are records now, so the old line is read from an
    # old memory.json (as it was kept before) instead of being set on Memory.lines, which is gone.
    def test_the_description_is_drawn_from_traits_and_strongest_memories(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=72)
        home = tempfile.mkdtemp()
        with open(os.path.join(home, "memory.json"), "w") as f:
            json.dump({"lines": [{"t": 0, "text": "an old line"}]}, f)      # as memory.json kept them before
        mem = mind.Memory(home, now=0)
        for i in range(20):
            mem.add(f"plain day {i}", i, feel=0.1)
        mem.add("the vet!", 30, feel=0.95)
        mem.personality = "A shy dog."
        prompt = mind.reflect_prompt(p, mem)
        self.assertIn("sociability", prompt)
        self.assertIn("the vet!", prompt)
        self.assertIn("an old line", prompt)
        self.assertNotIn("plain day 0", prompt)
        self.assertNotIn("A shy dog", prompt)


class ItLearns(unittest.TestCase):
    """Learning by association and reward, trials, and the words it knows (design changes 2 and 3)."""

    def pet(self, seed, **kw):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.growth = 120
        for k, v in kw.items():
            setattr(p, k, v)
        return p

    def no_mind(self):
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: self.fail("no call without a mind"))
        m.turn(False)
        return m

    def test_cues_share_what_an_outcome_teaches_and_unpaired_cues_fade(self):
        a = learn.Associations(20)
        a.notice("word:walk", 0)
        a.outcome("walk", 1)
        first = a.v["word:walk"]["walk"]
        self.assertAlmostEqual(first, learn.SALIENCE["word"] * learn.REWARD["walk"])
        for t in range(2, 40):
            a.notice("word:walk", t * 100)
            a.outcome("walk", t * 100 + 1)
        self.assertGreater(a.v["word:walk"]["walk"], 0.95)       # it predicts the walk, and stops learning
        b = learn.Associations(20)                                 # two cues at once share the outcome
        for t in range(40):
            b.notice("word:walk", t * 100)
            b.notice("key:w", t * 100)
            b.outcome("walk", t * 100 + 1)
        self.assertLess(b.v["word:walk"]["walk"], 0.6)
        before = a.v["word:walk"]["walk"]
        a.notice("word:walk", 5000)
        a.expire(5000 + learn.WINDOW + 1)                          # said, and nothing came of it
        self.assertLess(a.v["word:walk"]["walk"], before)

    def test_after_pairings_walk_alone_stirs_it_and_sends_it_to_the_door(self):
        p, m = self.pet(80), self.no_mind()
        t = 0.0
        for _ in range(10):                                        # "walk", then you take it out
            p.hunger, p.energy = 30, 90
            m.hear(p, "walk", t)
            p.walk(t + 2)
            t = run_act(p, t + 2, 40) + 120
        stirred = {}
        for word in ("banana", "walk"):                            # the same talking, one word known
            p.act, p.x, p.to = brain.Act("idle", t, 1.0), 0.3, None
            p.canine.arousal, p.canine.habit = 0.0, {}
            m.hear(p, word, t)
            stirred[word] = p.canine.level(t)
            t += 300
        self.assertGreater(stirred["walk"], stirred["banana"] + 0.1)
        self.assertEqual(p.act.name, "go-door")
        self.assertEqual(p.to, brain.DOOR_X)
        t = run_act(p, t, 20)
        self.assertGreater(p.x, 0.8)

    def test_a_new_puppy_knows_only_its_name(self):
        p = brain.Pet("Bruno", PLAN, now=0, seed=81)
        self.assertEqual(p.assoc.known(), {})
        heard = p.hear("Want to go to the mountains, Bruno? A walk?", 0)
        self.assertEqual(heard["known"], ["Bruno"])
        self.assertEqual(heard["line"], "… Bruno …")
        self.assertIn("word:mountains", heard["cues"])            # noticed, so it could come to mean something

    def test_one_call_hears_you_and_decides_what_to_do(self):
        p = self.pet(82)
        p.assoc.notice("word:walk", 0)
        p.assoc.v["word:walk"] = {"walk": 0.9}
        seen, answer = [], {"tone": "friendly", "thought": "duck! my duck!", "does": [step_("duck", "carry", "person")]}

        def asker(system_text, prompt, schema):
            seen.append((system_text, prompt, schema))
            return answer
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=asker)
        m._start = lambda *a: m._run(*a)
        m.hear(p, "where is your duck, Biscuit?", 0)
        m.step(p, 1)
        (sys_, prompt, schema), = seen
        self.assertIn('its person said: "where is your duck, Biscuit?"', prompt)
        self.assertIn("The only words it knows are its name, walk", prompt)
        self.assertEqual(p.act.data["step"], step_("duck", "carry", "person"))     # what its mind decided
        self.assertEqual(p.bubble[0], "duck! my duck!")
        self.assertIn("word:duck", p.assoc.v)                      # and the warm voice still teaches the words
        answer["does"] = []                                        # nothing from its mind: worked out in code
        m.hear(p, "walk?", 100)
        m.step(p, 101)
        self.assertIn('its person said: "where is your duck, Biscuit?" (friendly voice)', seen[1][1])   # the talk so far
        self.assertIn('thought: "duck! my duck!"', seen[1][1])
        self.assertEqual(p.act.name, "go-door")

    def test_a_trick_it_has_learned_comes_before_what_its_mind_decides(self):
        p = self.pet(87)
        p.training["Sit"] = {"strength": 0.9, "best": 0.9, "tries": 30}
        p.assoc.notice("word:sit", 0)
        p.assoc.v["word:sit"] = {"praise": 0.8}
        p.respond(p.hear("sit", 0), "neutral", 0, [step_("", "wander")])
        self.assertEqual(p.act.name, "trick")
        self.assertEqual([s["do"] for s in p.errand], ["wander"])  # and that comes after

    def test_a_stern_no_is_learned_and_then_scolds_on_its_own(self):
        p, m = self.pet(83), self.no_mind()
        p.assoc.notice("word:no", 0)
        before = p.happy
        for i in range(6):
            p.respond(p.hear("no", i * 60), "stern", i * 60)
        self.assertLess(p.happy, before)
        self.assertLess(p.assoc.v["word:no"]["scold"], -0.25)
        self.assertIn("no", p.assoc.known())
        p.act = brain.Act("idle", 999, 1.0)
        m.hear(p, "no", 1000)                                      # no tone with no mind: the word alone
        self.assertEqual(p.act.name, "sulk")

    def test_vocabulary_is_capped_and_known_words_are_kept(self):
        p = self.pet(84)
        p.assoc.capacity = 5
        for word in ("sit", "walk", "ball"):
            p.assoc.notice("word:" + word, 0)
            p.assoc.v["word:" + word] = {"praise": 0.4}
        for k, word in enumerate("apple banana cherry damson elder fig grape hazel".split()):
            p.respond(p.hear(word, 1000 + k), "neutral", 1000 + k)
        self.assertLessEqual(len(p.assoc.words()), 5)
        for word in ("sit", "walk", "ball"):
            self.assertIn(word, p.assoc.known())

    def test_doing_something_again_and_again_for_nothing_unlearns_it(self):
        a = learn.Associations(20)
        a.v["did:invite-play"], a.v["word:sit"] = {"play": 0.5}, {"food": 0.5}
        for t in range(0, 30, 3):                                  # always sooner than WINDOW
            a.notice("did:invite-play", t)
            a.notice("word:sit", t)
            a.expire(t)
        rate = learn.SALIENCE["did"] * learn.EXTINCTION
        self.assertAlmostEqual(a.v["did:invite-play"]["play"], 0.5 * (1 - rate) ** 9, places=2)
        self.assertEqual(a.v["word:sit"]["food"], 0.5)             # saying a word twice is not a lesson
        a.outcome("play", 28)
        paid = a.v["did:invite-play"]["play"]
        a.notice("did:invite-play", 30)
        self.assertEqual(a.v["did:invite-play"]["play"], paid)     # it was played with: nothing unlearned

    def test_words_a_dog_can_ever_learn_follow_its_trait(self):
        caps = [brain.Pet("Biscuit", PLAN, now=0, seed=s).assoc.capacity for s in range(200)]
        self.assertEqual(caps, [canine.Traits.seeded(s).vocab_capacity for s in range(200)])

    def test_with_no_mind_chat_still_works_and_thinks_plainly(self):
        p, m = self.pet(85), self.no_mind()
        p.assoc.notice("word:ball", 0)
        p.assoc.v["word:ball"] = {"play": 0.8}
        m.hear(p, "ball!", 0)
        self.assertEqual(p.act.name, "invite")
        run_act(p, 0, 3)
        p.tick(2.1, 0.1)
        self.assertTrue(p.bubble and p.bubble[3])                 # a plain thought after the sound

    def test_unrewarded_tries_weaken_a_trick_and_rewards_bring_it_back_faster(self):
        p = self.pet(86)
        p.training["Sit"] = {"strength": 0.8, "best": 0.8, "tries": 0}
        t, worked = 0.0, 0
        for _ in range(15):                                        # asked for it 15 times, never rewarded
            p.act = brain.Act("idle", t, 1.0)
            p.cue_trick("Sit", t)
            worked += p.awaiting["ok"]
            t = run_act(p, t) + brain.REWARD_S + 1
            p.tick(t, 0.1)
        slipped = p.strength("Sit")
        self.assertLess(slipped, 0.7)
        self.assertGreater(worked, 0)
        fresh = self.pet(86)                                       # a dog at the same strength, never higher
        fresh.training["Sit"] = {"strength": slipped, "best": slipped, "tries": 0}
        for dog in (p, fresh):
            dog.awaiting = {"trick": "Sit", "ok": True, "until": t + 5, "spacing": 1.0}
            dog.treat(t)
        # Changed in the review-fixes phase: its own unrewarded show-offs no longer weaken a trick, so
        # it slips a little less in 15 cued tries and the savings are a little smaller (1.48 times here).
        self.assertGreater(p.strength("Sit") - slipped, 1.4 * (fresh.strength("Sit") - slipped))

    def test_spaced_tries_beat_massed_ones(self):
        def trained(seed, gap):
            p = self.pet(seed)
            t = 0.0
            for _ in range(4):
                for _ in range(brain.TRIALS):
                    p.hunger, p.energy = 30, 90
                    p.act = brain.Act("idle", t, 1.0)
                    self.assertTrue(p.train(t))
                    p.praise(t + 1)
                    t = run_act(p, t + 1) + 1
                t += gap
            return p.strength("Sit")
        massed = sum(trained(s, PLAN.rest_s + 1) for s in range(8)) / 8     # all within the hour
        spaced = sum(trained(s, 86400) for s in range(8)) / 8               # one session a day
        self.assertGreater(spaced, massed * 1.3)

    def test_praise_is_close_to_food(self):
        worth = [(p.traits.food_vs_praise, p.worth("praise") / p.worth("food"))
                 for p in (brain.Pet("B", PLAN, now=0, seed=s) for s in range(300))]
        typical = [r for f, r in worth if 0.4 <= f <= 0.6]
        foodie = [r for f, r in worth if f > 0.65]
        fan = [r for f, r in worth if f < 0.3]
        self.assertTrue(all(0.75 <= r <= 1.05 for r in typical))
        self.assertLess(max(foodie), min(typical))
        self.assertGreater(min(fan), 1.0)                          # some dogs care more for praise
        self.assertGreater(canine.STIR["touch"], 0.8 * canine.STIR["food"])

    def test_a_reward_for_what_it_did_of_its_own_accord_makes_it_worth_more(self):
        p = self.pet(87, hunger=30, energy=90)
        p.choose(0)
        did = p.canine.running
        before = p.canine.learned_value(did, p, 1)
        p.praise(1)
        self.assertGreater(p.canine.learned_value(did, p, 2), before)
        self.assertGreater(p.canine.values(p, 2, acts.WANTS)[did]["learned"], 0)

    def test_an_old_save_gets_strengths_and_the_words_of_its_tricks(self):
        with tempfile.TemporaryDirectory() as d:
            p = brain.Pet("Biscuit", PLAN, now=0, seed=88)
            brain.save(p, 10, d)
            path = os.path.join(d, "pet.json")
            with open(path) as f:
                old = json.load(f)
            del old["learn"]
            old["training"] = {"Sit": {"level": 3, "progress": 0}, "Spin": {"level": 1, "progress": 2},
                               "Down": {"level": 2, "progress": 1}}
            with open(path, "w") as f:
                json.dump(old, f)
            q = brain.load(PLAN, 20, d)
            self.assertEqual([q.level(n) for n in ("Sit", "Spin", "Down")], [3, 1, 2])
            self.assertGreater(q.strength("Spin"), q.strength("Spin") - q.progress("Spin"))
            self.assertIn("strength", q.training["Down"])
            self.assertIn("Down", q.open_tricks())
            self.assertIn("sit", q.assoc.known())
            self.assertNotIn("spin", q.assoc.known())             # not known well enough to have a word
            brain.save(q, 30, d)
            self.assertEqual(brain.load(PLAN, 40, d).assoc.known(), q.assoc.known())


class Nose(unittest.TestCase):
    """A scent map that leads seeking and is a cue to learn from (design change 4)."""

    def pet(self, seed, **kw):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.growth = 120
        for k, v in kw.items():
            setattr(p, k, v)
        return p

    def test_scents_fade_and_the_background_stays(self):
        m = nose.ScentMap(brain.BACKGROUND)
        m.lay("park", 0.85, 1.0, 0)
        park = next(s for s in m.sources if s["kind"] == "park")
        self.assertAlmostEqual(m.extra(park, nose.HALF["park"]), 0.5, places=3)
        self.assertEqual(m.at("park", 0.85, 0), 1.0)
        self.assertLess(m.at("park", 0.6, 0), m.at("park", 0.8, 0))       # fainter further off
        self.assertEqual(m.at("park", 0.5, 0), 0.0)
        bed = next(s for s in m.sources if s["kind"] == "its bed")
        self.assertEqual(m.novelty(bed, 0), 0.0)                             # the room's own smell is nothing new
        self.assertAlmostEqual(m.strength(bed, 1e6), 0.3)
        m.lay("ball", 0.4, 0.4, 0)
        m.lay("food", 0.14, 0.5, 1e6)                                       # anything laid much later tidies up
        self.assertNotIn("ball", [s["kind"] for s in m.sources])            # faded to nothing, it is gone

    def test_a_sniffed_scent_is_less_new_until_it_wears_off_or_is_laid_again(self):
        m = nose.ScentMap()
        m.lay("park", 0.85, 1.0, 0)
        s = m.sources[0]
        fresh = m.novelty(s, 0)
        self.assertEqual(m.investigate(0.85, 0), ["park"])
        once = m.novelty(s, 0)
        self.assertLess(once, fresh)
        m.investigate(0.85, 0)
        self.assertLess(m.novelty(s, 0), once)                              # a few bouts and it is old news
        later = m.novelty(s, 3 * nose.FAMILIAR_HALF) / m.extra(s, 3 * nose.FAMILIAR_HALF)
        self.assertGreater(later, 1 - m.familiar(s, 0))                     # its newness comes back
        m.investigate(0.85, 10)
        before = m.novelty(s, 10)
        m.lay("park", 0.86, 0.5, 10)                                        # another walk: partly new again
        self.assertEqual(len(m.sources), 1)
        self.assertGreater(m.novelty(s, 10), before)
        self.assertEqual(m.met, {"park": 3})

    def test_the_bowl_smells_of_food_and_where_you_petted_it_smells_of_you(self):
        p = self.pet(90, hunger=60, energy=90)
        p.x = 0.6
        p.pet(30)
        self.assertGreater(p.nose.at("person", 0.6, 31), 0.3)
        p.feed(31)
        self.assertEqual(p.smell_at("food", "bowl", 31), 1.0)
        t = run_act(p, 31, 30)                                                # to the bowl
        self.assertEqual(p.act.name, "eat")
        self.assertIn("scent:food", p.assoc.v)                               # it smelt the food as it came
        t = run_act(p, t, 10)                                                # licked clean
        left = p.smell_at("food", "bowl", t)
        self.assertTrue(0.2 < left < 0.6, left)
        self.assertGreater(p.assoc.v["scent:food"]["food"], 0)

    def test_sniffing_goes_to_the_newest_strongest_smell_then_the_next(self):
        p = self.pet(91, hunger=30, energy=90)
        p.x = 0.3
        p.nose.lay("park", brain.DOOR_X, 1.0, 0)
        p.nose.lay("ball", 0.5, 0.4, 0)
        p.want("sniff", "", 0)
        self.assertEqual((p.act.name, p.to, p.act.data["kind"]), ("go-sniff", brain.DOOR_X, "park"))
        t = run_act(p, 0, 30)                                                # trots over
        self.assertEqual(p.act.name, "sniff")
        t = run_act(p, t, 10)
        for _ in range(2):                                                   # sniffs it out
            p.nose.investigate(p.x, t)
        p.act, p.to = brain.Act("idle", t, 1.0), None
        p.want("sniff", "", t)
        self.assertEqual((p.act.name, p.act.data["kind"]), ("go-sniff", "ball"))   # the park is old news now
        self.assertIn("the smell of park", p.experiences())                  # a wish may grow from it

    def test_a_new_smell_draws_the_nose_and_the_reasons_say_so(self):
        p = self.pet(92, hunger=40, energy=90)
        plain = p.canine.values(p, 0, acts.WANTS)["sniff"]
        p.nose.lay("park", brain.DOOR_X, 1.0, 0)
        smelly = p.canine.values(p, 0, acts.WANTS)["sniff"]
        self.assertGreater(smelly["trigger"], plain["trigger"])
        self.assertGreater(smelly["value"], plain["value"])
        self.assertIn("smell of park", smelly["trigger_words"])
        p.why = dict(smelly, does="sniff", by="itself")
        self.assertIn("smell of park", mind.reasons(p, 0))
        hungry = self.pet(93, hunger=75, energy=90)
        before = hungry.canine.values(hungry, 0, acts.WANTS)["beg-food"]["trigger"]
        hungry.nose.lay("food", brain.PLACE_X["bowl"], 1.0, 0)
        self.assertGreater(hungry.canine.values(hungry, 0, acts.WANTS)["beg-food"]["trigger"], before)

    def test_smell_leads_seeking_after_a_walk(self):
        """After a walk, more than half of seeking time goes to new scent sources (Horowitz & Franks
        2020). Seeking time is time spent going to a smell or sniffing; it counts as going to a new one
        when there was something new where it sniffed. The 0.5 is the design document's threshold."""
        new = old = 0.0
        for seed in range(10):
            p = self.pet(100 + seed, hunger=30, energy=90)
            p.walk(1000)
            t = run_act(p, 1000, 30)
            p.canine.awake_since, p.canine.bout = 0, 1e9                    # keep it awake to watch it
            sniff, fresh = None, False
            end = t + 1800
            while t < end:
                t += 0.5
                p.tick(t, 0.5)
                if p.act.name == "go-sniff":
                    new += 0.5
                elif p.act.name == "sniff":
                    if sniff is not p.act:
                        sniff = p.act
                        fresh = any(p.nose.novelty(s, t) >= nose.NOTICE for s in p.nose.sources
                                    if abs(s["x"] - p.x) <= nose.AT + 1e-9)
                    new, old = (new + 0.5, old) if fresh else (new, old + 0.5)
        self.assertGreater(new / (new + old), 0.5)

    def test_a_smell_becomes_a_cue_for_what_follows_it(self):
        p = self.pet(94, hunger=60, energy=90)
        t = 0.0
        for _ in range(6):                                                   # the bowl smells, then dinner
            p.hunger = 60
            p.act, p.to, p.x = brain.Act("idle", t, 1.0), None, 0.5
            p.feed(t)
            t = run_act(p, t, 30)
            t = run_act(p, t, 10) + 4 * 3600                                 # long enough for the smell to go
        self.assertGreater(p.assoc.expect(["scent:food"])["food"], 0.3)
        p.hunger = 50
        cold = p.canine.learned_value("beg-food", p, t)
        p.nose.lay("food", brain.PLACE_X["bowl"], 1.0, t)
        self.assertGreater(p.canine.learned_value("beg-food", p, t), cold)  # a smelly bowl promises food

    def test_the_scent_map_is_saved_and_an_old_file_has_just_the_rooms_smells(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.pet(95)
            p.nose.lay("park", brain.DOOR_X, 1.0, 0)
            p.nose.investigate(brain.DOOR_X, 0)
            brain.save(p, 10, d)
            q = brain.load(PLAN, 20, d)
            self.assertEqual(sorted(s["kind"] for s in q.nose.sources), sorted(s["kind"] for s in p.nose.sources))
            self.assertAlmostEqual(q.nose.at("park", brain.DOOR_X, 20), p.nose.at("park", brain.DOOR_X, 20), places=3)
            self.assertEqual(q.nose.met, {"park": 1})
            path = os.path.join(d, "pet.json")
            with open(path) as f:
                old = json.load(f)
            del old["nose"]
            with open(path, "w") as f:
                json.dump(old, f)
            r = brain.load(PLAN, 30, d)
            self.assertEqual(sorted(s["kind"] for s in r.nose.sources), sorted(k for k, _, _ in brain.BACKGROUND))
            self.assertIsNone(r.nose.best(30))
            old["nose"] = {"sources": [{"kind": "park"}, "junk", {"kind": "ball", "x": "0.4", "fresh": 0.5, "at": 25}],
                           "met": "nope"}
            with open(path, "w") as f:
                json.dump(old, f)
            s = brain.load(PLAN, 30, d)
            self.assertEqual([x["kind"] for x in s.nose.sources if x["floor"] == 0], ["ball"])

    def test_with_no_mind_the_nose_still_leads_it(self):
        p = self.pet(96, hunger=40, energy=90)
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: self.fail("no call without a mind"))
        m.turn(False)
        p.x = 0.3
        p.nose.lay("ball", 0.55, 0.6, 0)
        p.canine.awake_since, p.canine.bout = 0, 1e9
        live(p, m, 0, 600, until=lambda: p.act.name == "go-sniff")
        self.assertEqual(p.act.name, "go-sniff")


def grown_pet(seed, **kw):
    p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
    p.growth = 120
    for k, v in kw.items():
        setattr(p, k, v)
    return p


class Attention(unittest.TestCase):
    """Whether you are attending, never what you think (design change 5)."""

    def test_attending_follows_your_last_key_and_the_windows_focus(self):
        p = grown_pet(200)
        self.assertTrue(p.attending(30))                      # just adopted: you are there
        self.assertFalse(p.attending(brain.ATTEND_S + 1))
        p.seen(100)
        self.assertTrue(p.attending(120))
        p.window_focus(False, 121)                                   # you looked at another window
        self.assertFalse(p.attending(122))
        p.window_focus(True, 130)
        self.assertTrue(p.attending(131))
        p.feed(500)                                           # doing something with it counts too
        self.assertTrue(p.attending(510))

    def test_a_sneak_to_a_smelly_bowl_finds_scraps_and_is_learned(self):
        p = grown_pet(201, hunger=60, energy=90)
        p.nose.lay("food", brain.PLACE_X["bowl"], 0.6, 1000)
        p.canine.begin("sneak-food", 1000)
        p.assoc.notice("did:sneak-food", 1000)
        p.want("sneak-food", "", 1000)
        self.assertEqual((p.act.name, p.to), ("go-sneak", brain.BOWL_X + 0.06))
        bond = p.bond
        t = run_act(p, 1000, 30)
        self.assertEqual(p.act.name, "sneak")
        run_act(p, t, 10)
        self.assertLess(p.hunger, 60)
        self.assertGreater(p.assoc.v["did:sneak-food"]["food"], 0)     # sneaking paid: it is worth more
        self.assertEqual(p.bond, bond)                                   # scraps are not from you
        self.assertIn("scraps", p.episodes.records[-1]["what"])

    def test_the_terminal_says_when_the_window_loses_focus(self):
        import io
        self.assertEqual(main.keys(b"\x1b[I\x1b[Of"), ["focus-in", "focus-out", "f"])
        p = grown_pet(202)
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        m = mind.Mind(mind.Memory(d.name), asker=lambda *a: None)
        g = main.Game(p, m.memory, m, io.BytesIO(), None, "blocks", prefs=settings.Settings(d.name, env={}))
        g.now = lambda: 20.0
        g.press("focus-out")
        self.assertFalse(p.attending(21))
        g.now = lambda: 30.0
        g.press("i")                                                    # any key: you are back
        self.assertTrue(p.attending(31))
        g.now = lambda: 2000.0
        g.press("i")                                                    # after a while away: a greeting
        self.assertEqual(p.act.name, "go-greet")


class EventMemory(unittest.TestCase):
    """Memories are records that fade and are firmed up in sleep (design change 6)."""

    def test_a_memory_is_a_record_and_the_same_thing_soon_after_strengthens_it(self):
        p = grown_pet(210)
        p.walk(0)
        rec = p.episodes.records[-1]
        for key in ("what", "where", "who", "outcome", "feel", "s"):
            self.assertIn(key, rec)
        self.assertEqual((rec["what"], rec["where"], rec["who"], rec["outcome"]), ("a walk", "door", "you", "walk"))
        n = len(p.episodes.records)
        p.pet(30)
        first = p.episodes.strength(p.episodes.records[-1], 30)
        p.pet(60)
        self.assertEqual(len(p.episodes.records), n + 1)                # petted again: the same memory
        self.assertGreater(p.episodes.strength(p.episodes.records[-1], 60), first)

    def test_sleep_firms_up_memories_and_goes_over_the_strong_ones_again(self):
        e = episodes.Episodes()
        strong = e.record("the walk", 0, "door", "you", "walk", feel=0.8, cues=["word:walkies"])
        weak = e.record("a pat", 0, "middle", "you", "praise", feel=0.2, cues=["word:there"])
        before = {id(r): dict(r) for r in (strong, weak)}
        a = learn.Associations(20)
        a.v["word:walkies"], a.v["word:there"] = {}, {}
        self.assertEqual(e.consolidate(1800, a), (2, 1))
        for r in (strong, weak):                                        # stronger than had it not slept, and
            plain = dict(before[id(r)])                                 # fading more slowly
            self.assertGreater(e.strength(r, 86400), e.strength(plain, 86400))
        self.assertGreater(a.v["word:walkies"]["walk"], 0)              # gone over again, it taught the word
        self.assertEqual(a.v["word:there"], {})                         # the weak one did not
        self.assertEqual(e.consolidate(3600, a), (0, 0))                # once a memory, once

    def test_a_nap_firms_up_what_came_before_it(self):
        p = grown_pet(211, energy=50)
        p.walk(0)
        rec = p.episodes.records[-1]
        unslept = dict(rec)
        p.act, p.x = brain.Act("idle", 30, 1.0), brain.BED_X
        p.sleep(30, 1200)
        t = 30.0
        while not p.asleep():
            t += 0.5
            p.tick(t, 0.5)
        while p.asleep():
            t += 1.0
            p.tick(t, 1.0)
        self.assertTrue(rec["slept"])
        self.assertGreater(p.episodes.strength(rec, t + 3600), p.episodes.strength(unslept, t + 3600))

    def test_an_old_memory_file_becomes_records(self):
        home = tempfile.mkdtemp()
        path = os.path.join(home, "memory.json")
        with open(path, "w") as f:
            json.dump({"lines": [{"t": 5, "text": "chased a leaf", "feel": 0.7}, {"t": 6, "text": "napped"}, "junk"],
                       "personality": "Calm.", "since": 3}, f)
        m = mind.Memory(home, now=100)
        self.assertEqual(m.recent(), ["chased a leaf", "napped"])
        self.assertEqual((m.personality, m.since), ("Calm.", 3))
        self.assertGreater(m.events.strength(m.events.records[0], 100), m.events.strength(m.events.records[1], 100))
        m.save()
        with open(path) as f:
            saved = json.load(f)
        self.assertNotIn("lines", saved)
        self.assertEqual(mind.Memory(home).recent(), ["chased a leaf", "napped"])
        with open(path, "w") as f:
            json.dump({"events": [1, {"what": ""}, {"what": "ok", "feel": "x"}], "lines": "nope", "talk": [1]}, f)
        self.assertEqual(mind.Memory(home, now=0).recent(), ["ok"])

    def test_haiku_may_word_a_memory_but_the_record_is_the_truth(self):
        p = grown_pet(212)
        m, asked = counting_mind(tempfile.mkdtemp(), {"thought": "park smells, best day", "dream": "",
                                                       "grows_from": ""})
        p.canine.next_idle = 1e9
        p.walk(0)
        live(p, m, 0, 10)
        self.assertEqual(asked, ["narrate"])
        self.assertIs(p.episodes, m.memory.events)                      # one store, shared
        rec = next(r for r in p.episodes.records if r["what"] == "a walk")
        self.assertEqual(rec["words"], "park smells, best day")
        self.assertEqual((rec["outcome"], rec["who"]), ("walk", "you"))  # the words change nothing else
        self.assertIn("park smells, best day", m.memory.recent())

    def test_with_no_mind_it_still_remembers(self):
        p = grown_pet(213)
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: self.fail("no call without a mind"))
        m.turn(False)
        p.feed(0)
        p.play(5)
        live(p, m, 5, 120)                                  # time enough to find the smell of its dinner
        self.assertGreaterEqual(len(m.memory.events.records), 2)


class Attachment(unittest.TestCase):
    """The bond, the greeting and separation distress (design change 7)."""

    def test_the_greeting_grows_with_time_apart_and_the_bond(self):
        p = grown_pet(220)
        p.bond = 0.3
        half, two, four = p.greeting(1800), p.greeting(7200), p.greeting(14400)
        self.assertGreater(two, 1.5 * half)                          # more after 2 hours than half an hour,
        self.assertLess(four, 1.1 * two)                             # hardly more after 4 than 2 (Rehn & Keeling)
        p.bond = 0.9
        self.assertGreater(p.greeting(7200), two)
        self.assertEqual(p.greeting(0), 0)

    def test_coming_back_is_greeted_with_tail_jump_whine_and_lean(self):
        p = grown_pet(221)
        p.bond = 0.8
        p.seen_at = 0
        g = p.seen(3 * 3600)
        self.assertGreater(g, 0.5)
        self.assertEqual(p.act.name, "go-greet")
        self.assertIn("missed you", p.news[-1])
        self.assertIn("leans on you", p.news[-1])
        t = run_act(p, 3 * 3600, 20)
        self.assertEqual(p.act.name, "greet")
        self.assertEqual(p.bubble[0], "*whine*")
        self.assertGreater(p.act.seconds, 2 + 6 * 0.5)
        self.assertEqual(p.seen(t + 5), 0)                           # you never left: no second greeting
        self.assertIn("greeted its person", [r["what"] for r in p.episodes.records])

    def test_coming_back_to_the_window_is_greeted_too(self):
        with tempfile.TemporaryDirectory() as d:
            p = grown_pet(222)
            brain.save(p, 0, d)
            q = brain.load(PLAN, 5 * 3600, d)
            self.assertEqual(q.act.name, "go-greet")
            r = brain.load(PLAN, 60, d)                              # a minute: nothing to greet
            self.assertNotEqual(r.act.name, "go-greet")

    def test_the_bond_grows_from_good_things_from_you(self):
        p = grown_pet(223)
        start = p.bond
        for i in range(30):
            p.praise(i * 120)
        self.assertGreater(p.bond, start + 0.1)
        grown = p.bond
        p.respond(p.hear("bad", 5000), "stern", 5000)
        self.assertLess(p.bond, grown)

    def test_the_bond_and_separation_are_saved_and_old_files_get_them(self):
        with tempfile.TemporaryDirectory() as d:
            p = grown_pet(224)
            p.bond = 0.66
            brain.save(p, 0, d)
            self.assertEqual(brain.load(PLAN, 10, d).bond, 0.66)
            path = os.path.join(d, "pet.json")
            with open(path) as f:
                old = json.load(f)
            del old["bond"]
            del old["traits"]["separation"]
            old["stats"]["meals"], old["stats"]["walks"] = 60, 20
            with open(path, "w") as f:
                json.dump(old, f)
            q = brain.load(PLAN, 10, d)
            self.assertGreater(q.bond, brain.BOND_START + 0.2)       # grown from what it has had
            # Changed in the merge with main's drift: ten seconds away now fade it a hair toward its set point
            self.assertAlmostEqual(q.traits.separation, canine.Traits.seeded(224).separation, places=4)

    def test_a_dog_that_minds_being_left_misses_you_more(self):
        easy, pining = grown_pet(225, happy=70), grown_pet(225, happy=70)
        easy.traits.separation, pining.traits.separation = 0.1, 0.9
        far = 3 * 3600
        self.assertGreater(pining.canine.feelings(pining, far)["panic"], easy.canine.feelings(easy, far)["panic"])
        self.assertGreater(pining.greeting(far), easy.greeting(far))
        easy.away(far)
        pining.away(far)
        self.assertLess(pining.happy, easy.happy)
        self.assertEqual(canine.BERNESE.separation, 0.5)            # a Bernese: moderately


class DesignTable(unittest.TestCase):
    """The design document's behaviour checks, with simulated time and fixed seeds. The pass marks are
    the document's own, chosen to match the direction of each finding, not effect sizes from the papers.

    Four rows are checked by earlier tests: cue learning by
    ItLearns.test_after_pairings_walk_alone_stirs_it_and_sends_it_to_the_door, extinction by
    ItLearns.test_unrewarded_tries_weaken_a_trick_and_rewards_bring_it_back_faster, spaced beats massed by
    ItLearns.test_spaced_tries_beat_massed_ones, and smell leads seeking by
    Nose.test_smell_leads_seeking_after_a_walk. The other five are here."""

    def test_praise_about_equal_to_food(self):
        """Offered its person's praise one way and the bowl the other, a typical dog goes to its person
        40-60% of the time, and a food-minded dog less (Cook et al. 2016)."""
        dogs = [brain.Pet("B", PLAN, now=0, seed=s) for s in range(300)]
        typical = [p for p in dogs if 0.4 <= p.traits.food_vs_praise <= 0.6][:20]
        foodie = [p for p in dogs if p.traits.food_vs_praise > 0.7][:10]

        def you(p):
            r = __import__("random").Random(p.seed)
            return sum(p.prefer(("praise", "food"), r) == "praise" for _ in range(2000)) / 2000
        shares = [you(p) for p in typical]
        self.assertTrue(all(0.38 <= s <= 0.62 for s in shares), shares)
        self.assertTrue(0.4 <= sum(shares) / len(shares) <= 0.6)
        self.assertLess(sum(you(p) for p in foodie) / len(foodie), min(shares))

    def test_attention(self):
        """Begging is at least twice as likely while you attend; sneaking to the bowl at least twice as
        likely while you don't (Huber & Lonardo 2023 review). Over 30 dogs, a range of hunger, with the
        bowl clean and with food smell left in it."""
        def shares(attend):
            beg = sneak = n = 0
            for seed in range(30):
                for hunger in (55, 65, 72, 78):
                    for bowl in (0.0, 0.4):
                        p = grown_pet(300 + seed, hunger=hunger, energy=80)
                        if bowl:
                            p.nose.lay("food", brain.PLACE_X["bowl"], bowl, 1000)
                        p.seen_at = p.canine.last_you = 1000 if attend else 0
                        for _ in range(10):
                            b = p.canine.choose(p, 1000, acts.WANTS)[0]
                            beg, sneak, n = beg + (b == "beg-food"), sneak + (b == "sneak-food"), n + 1
            return beg / n, sneak / n
        (beg_on, sneak_on), (beg_off, sneak_off) = shares(True), shares(False)
        self.assertGreater(beg_on, 0.1)
        self.assertGreaterEqual(beg_on, 2 * beg_off)
        self.assertGreater(sneak_off, 0.05)
        self.assertGreaterEqual(sneak_off, 2 * sneak_on)

    def test_forgetting(self):
        """A once-seen event is recalled less after a day than after a minute; a strongly felt one lasts
        longer (Fugazza et al. 2016)."""
        p = grown_pet(230)
        p.walk(0)                                       # a walk: stirred up, and a reward
        p.episodes.record("saw a leaf blow past", 1, "window", "itself", feel=0.1)
        walk, leaf = p.episodes.records[-2:]
        self.assertGreater(walk["feel"], 0.6)
        self.assertGreater(p.episodes.recall("leaf", 61), p.episodes.recall("leaf", 86400))
        self.assertEqual(p.episodes.recall("leaf", 86400), 0)                # gone after a day
        self.assertGreater(p.episodes.recall("a walk", 86400), 0)            # the walk is not
        self.assertGreater(p.episodes.strength(walk, 86400), p.episodes.strength(leaf, 86400))

    def test_vocabulary(self):
        """Across 1,000 seeded dogs, most know fewer than 30 words after a simulated year, and a few know
        over 100 (Fugazza et al. 2021). Each dog's table of what predicts what (learn.py) and its own
        vocabulary capacity are the game's own. The person is a stand-in of mine: every day they say 4
        words from 500, common ones far more often (Zipf), and 6 times in 10 praise follows. So the result
        mostly shows the capacity trait at work; a different person would give different numbers."""
        import itertools
        import random
        pool = [f"word{k}" for k in range(500)]
        cum = list(itertools.accumulate(1 / (k + 1) for k in range(500)))
        known = []
        for seed in range(1000):
            a = learn.Associations(canine.Traits.seeded(seed).vocab_capacity)
            r = random.Random(f"person-{seed}")
            for day in range(365):
                t = day * 86400.0
                for i in range(4):
                    w = "word:" + r.choices(pool, cum_weights=cum)[0]
                    a.notice(w, t + i * 600)
                    if r.random() < 0.6:
                        a.outcome("praise", t + i * 600 + 2, cues=[w])
                a.expire(t + 3600)
            known.append(len(a.known()))
        self.assertGreater(sum(k < 30 for k in known), 500)
        self.assertTrue(1 <= sum(k > 100 for k in known) <= 50, sum(k > 100 for k in known))

    def test_sleep_share(self):
        """A dog left alone sleeps 35-60% of a simulated day, in bouts (Lucas et al. 1977 found about
        35%, other studies up to 60%)."""
        for seed in (240, 241, 242):
            p = grown_pet(seed)
            t, asleep, bouts, was = 0.0, 0.0, 0, False
            while t < 86400:
                t += 1.0
                p.tick(t, 1.0)
                if p.asleep():
                    asleep += 1
                    bouts += not was
                was = p.asleep()
            self.assertTrue(0.35 <= asleep / 86400 <= 0.6, (seed, asleep / 86400))
            self.assertGreaterEqual(bouts, 6)


def step_(thing, do, to=""):
    return {"thing": thing, "do": do, "to": to}


class Things(unittest.TestCase):
    """The things in the room, and its mind directing what the dog does with them (things.py)."""

    NOON = time.mktime((2026, 12, 10, 12, 0, 0, 0, 0, -1))

    def pet(self, seed=400):
        p = brain.Pet("Biscuit", PLAN, now=self.NOON, seed=seed)
        p.hunger, p.energy = 20, 95
        return p

    def finish(self, p, t, limit=90.0):
        """Tick until nothing its mind sent it to do is left; returns the time."""
        end = t + limit
        while (p.errand or p.act.name in acts.HOLDING) and t < end:
            t += 0.1
            p.tick(t, 0.1)
        self.assertLess(t, end)
        return t

    def test_only_steps_on_the_list_are_kept(self):
        self.assertEqual(things.check([step_("duck", "squeak", "bed"), step_("duck", "hide"), step_("cat", "carry", "bed"),
                                       step_("rope", "carry"), step_("blanket", "carry", "box"), "dig", None,
                                       step_("Bone", "CARRY", "box"), step_("box", "hide"), step_("water", "drink")]),
                         [step_("duck", "squeak"), step_("bone", "carry", "box"), step_("box", "hide"), step_("water", "drink")])
        every = [step_(t, do, to) for t, dos in things.THINGS.items() for do in dos
                 for to in (things.TO if do == "carry" else ("",))]
        self.assertEqual(len(things.check(every)), things.MOST_STEPS)
        self.assertEqual(things.check([step_("duck", "squeak")] * 3), [step_("duck", "squeak")])
        for junk in (None, "squeak the duck", {}, [1, [], {"thing": ["duck"], "do": "squeak"}]):
            self.assertEqual(things.check(junk), [])

    def test_every_act_is_done_from_anywhere_in_the_room(self):
        for thing, dos in things.THINGS.items():
            for do in dos:
                for to in (things.TO if do == "carry" else ("",)):
                    if not things.check([step_(thing, do, to)]):
                        continue
                    for x in (0.05, 0.5, 0.95):
                        p = self.pet()
                        p.x = x
                        self.assertTrue(p.direct([step_(thing, do, to)], self.NOON))
                        self.finish(p, self.NOON)
                        self.assertEqual(p.house.used, {thing: 1})
                        self.assertIsNone(p.holding)
                        self.assertIn(things.words(step_(thing, do, to), past=True), p.episodes.recent()[-1])

    def test_steps_are_done_in_order_and_toys_stay_where_they_are_put(self):
        p = self.pet()
        p.direct([step_("duck", "carry", "box"), step_("bone", "carry", "bed"), step_("box", "hide")], self.NOON)
        t = self.finish(p, self.NOON)
        self.assertEqual([things.words(s, past=True) for s in p.house.lately], ["carried the duck to the box", "carried the bone to the bed", "hid in the box"])
        self.assertEqual(p.house.boxed, {"duck"})
        self.assertEqual(p.house.x("bone"), brain.BED_X)
        self.assertNotIn("duck:", p.house.describe())       # bored of it for now, so it is not offered, nor done
        self.assertEqual(p.direct([step_("duck", "squeak")], t), [])
        offered = mind.deciding(mind.NARRATE_SCHEMA, p, t)["properties"]["does"]["items"]["properties"]
        self.assertEqual(offered["thing"]["enum"], ["rope", "blanket", "water", "lamp", "plant", ""])
        self.assertNotIn("squeak", offered["do"]["enum"])
        p.house.lately = []
        self.assertIn("duck (in the box)", p.house.describe())
        kept = brain.Pet.from_dict(json.loads(json.dumps(p.to_dict(t))), PLAN, t)
        self.assertEqual(kept.house.to_dict(), p.house.to_dict())
        kept.act = brain.Act("idle", t, 1.0)
        kept.direct([step_("duck", "squeak")], t)           # and it can take it out again
        self.finish(kept, t)
        self.assertEqual(kept.house.boxed, set())

    def test_old_and_odd_files_get_a_tidy_room(self):
        p = self.pet()
        d = p.to_dict(self.NOON)
        del d["house"]
        self.assertEqual(brain.Pet.from_dict(d, PLAN, self.NOON).house.at, things.HOME)
        odd = things.House.from_dict({"at": {"duck": "x", "cat": 1, "rope": 9, "bone": float("nan")}, "boxed": [["duck"], 3],
                                      "lamp": [1], "used": {"duck": "many"}, "lately": 4})
        self.assertEqual(odd.at, dict(things.HOME, rope=things.EDGE[1]))
        self.assertEqual((odd.boxed, odd.lamp, odd.used, odd.lately), (set(), None, {}, []))

    def test_you_come_first(self):
        p = self.pet()
        p.direct([step_("duck", "carry", "bed"), step_("box", "hide")], self.NOON)
        t = self.NOON
        while p.act.name != "go-put":
            t += 0.1
            p.tick(t, 0.1)
        self.assertEqual(p.holding, "duck")
        p.play(t)                                           # you throw the ball: it drops the duck and goes
        self.assertEqual((p.act.name, p.holding, p.errand), ("fetch", None, []))
        p.direct([step_("rope", "shake")], t)               # sent while it is busy: it waits
        self.assertEqual(p.act.name, "fetch")
        while p.act.name in ("fetch", "happy"):
            t += 0.1
            p.tick(t, 0.1)
        self.assertEqual((p.act.name, p.act.data["step"]["thing"]), ("go-thing", "rope"))

    def test_needs_and_sleep_come_first(self):
        for change in ({"hunger": 90}, {"energy": 10}, {"act": brain.Act("sleep", self.NOON, None)}):
            p = self.pet()
            for k, v in change.items():
                setattr(p, k, v)
            was = p.act
            self.assertEqual(p.direct([step_("duck", "squeak")], self.NOON), [])
            self.assertIs(p.act, was)
            self.assertIn("leave does empty", mind.narrate_prompt(p, self.NOON))

    def test_a_direction_is_let_go_if_it_waits_too_long(self):
        p = self.pet()
        p.act = brain.Act("walk", self.NOON, 200.0)
        p.direct([step_("duck", "squeak")], self.NOON)
        p.act = brain.Act("idle", self.NOON, 0.1)
        p.choose(self.NOON + brain.ERRAND_S + 1)
        self.assertNotIn(p.act.name, acts.HOLDING)
        self.assertEqual(p.errand, [])

    def test_a_tossed_toy_flies_and_lands_in_the_room(self):
        for x in (0.1, 0.9):
            p = self.pet()
            p.house.move("duck", x)
            p.direct([step_("duck", "toss")], self.NOON)
            t = self.finish(p, self.NOON)
            self.assertIsNotNone(p.house.flying)
            went = set()
            for _ in range(100):
                t += 0.1
                p.tick(t, 0.1)
                went.add(p.house.x("duck"))
            self.assertIsNone(p.house.flying)
            self.assertGreater(max(went) - min(went), 0.03)
            self.assertTrue(things.EDGE[0] <= p.house.x("duck") <= things.EDGE[1])

    def test_the_lamp_goes_out_and_comes_back_the_next_evening(self):
        night = self.NOON + 9 * 3600
        p = self.pet()
        self.assertFalse(p.house.lit(self.NOON))
        self.assertTrue(p.house.lit(night))
        before = scene.frame(p, night, 1.0, 720, 260, False)
        p.house.switch(night)
        self.assertFalse(p.house.lit(night))
        self.assertIsNotNone(ImageChops.difference(before, scene.frame(p, night, 1.0, 720, 260, False)).getbbox())
        self.assertFalse(p.house.lit(night + 12 * 3600 + 3600))         # day again: off by itself
        self.assertTrue(p.house.lit(night - 3 * 3600 + 24 * 3600))      # the next dusk: on by itself

    def test_the_mind_directs_the_dog_in_the_call_it_already_makes(self):
        p = self.pet()
        seen = []
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda s, prompt, schema: seen.append(prompt) or {
            "thought": "duck. my duck.", "does": [step_("duck", "squeak"), step_("duck", "fly")], "dream": "", "grows_from": ""})
        m._start = lambda *a: m._run(*a)
        p.canine.next_idle = self.NOON
        t = live(p, m, self.NOON, 60, dt=0.1, until=lambda: p.act.name == "use")
        self.assertEqual(p.act.data["step"], step_("duck", "squeak"))
        self.assertEqual(p.why["by"], "its mind")
        self.assertIn("it squeaks the duck", mind.reasons(p, t))
        self.assertEqual(len(seen), 1)
        self.assertIn("duck: squeak, toss, carry", seen[0])
        self.assertIn("Biscuit squeaks the duck.", p.news)

    def test_with_no_mind_nothing_in_the_room_is_touched(self):
        p = self.pet()
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: self.fail("no call without a mind"))
        m.turn(False)
        live(p, m, self.NOON, 600)
        self.assertEqual(p.house.used, {})

    def test_praise_for_it_is_told_to_its_mind(self):
        p = self.pet()
        p.direct([step_("rope", "carry", "person")], self.NOON)
        t = self.finish(p, self.NOON)
        self.assertEqual(p.rewarded_things(), [])
        p.praise(t)
        self.assertEqual(p.rewarded_things(), ["carried the rope to its person"])
        self.assertIn("rewarded before when it carried the rope to its person", mind.narrate_prompt(p, t))

    def test_everything_draws_at_any_size(self):
        for w, h in ((720, 260), (260, 260), (96, 40)):
            for growth in (0, 120):
                for thing, dos in things.THINGS.items():
                    for do in dos:
                        for to in (("bed", "box") if do == "carry" else ("",)):
                            p = self.pet()
                            p.growth = growth
                            p.direct([step_(thing, do, to)], self.NOON)
                            t = self.NOON
                            while p.act.name in acts.HOLDING:
                                t += 0.5
                                p.tick(t, 0.5)
                                self.assertEqual(scene.frame(p, t, t, w, h, p.moving()).size, (w, h))


def want_(do):
    return step_("", do)


class MindDecides(unittest.TestCase):
    """Claude decides what the dog does, a couple of minutes at a time; code offers, checks and fills in."""

    NOON = Things.NOON

    def pet(self, seed=500, **needs):
        p = brain.Pet("Biscuit", PLAN, now=self.NOON, seed=seed)
        p.growth, p.hunger, p.energy = 120, 30, 90
        for k, v in needs.items():
            setattr(p, k, v)
        return p

    def mind(self, answer):
        """A mind that answers at once, with a plan or with what answer(prompt, schema) says."""
        seen = []

        def asker(system_text, prompt, schema):
            seen.append((system_text, prompt, schema))
            does = answer(prompt, schema) if callable(answer) else answer
            return {"thought": "hm", "does": does, "dream": "", "grows_from": ""}
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=asker)
        m._start = lambda *a: m._run(*a)
        return m, seen

    def did(self, p, t, seconds, step=None):
        """What it set out to do over some seconds, as (who decided, what)."""
        out, last, end = [], p.why, t + seconds
        while t < end:
            t += 0.1
            p.tick(t, 0.1)
            if step:
                step(t)
            if p.why is not last:
                last = p.why
                out.append((last["by"], last["does"]))
        return out

    def test_it_does_the_plan_in_order_then_its_lower_brain_takes_over(self):
        p = self.pet()
        p.direct([want_("sniff"), want_("watch-window"), step_("duck", "squeak"), want_("sit")], self.NOON)
        got = [(p.why["by"], p.why["does"])] + self.did(p, self.NOON, 120)
        self.assertEqual(got[:4], [("its mind", "sniff"), ("its mind", "watch-window"), ("its mind", "squeaks the duck"),
                                   ("its mind", "sit")])
        self.assertEqual(got[4][0], "itself")

    def test_every_behaviour_can_be_decided_on(self):
        for want in acts.WANTS:
            p = self.pet(hunger=70, energy=40)
            p.training["Sit"] = {"strength": 0.9, "best": 0.9, "tries": 20}
            p.offers = lambda now: dict.fromkeys(acts.WANTS)
            self.assertTrue(p.direct([want_(want)], self.NOON), want)
            self.assertEqual((p.why["by"], p.why["does"]), ("its mind", want))
            self.assertNotEqual(p.act.name, "idle")
            self.assertIn(acts.BEHAVIOURS[want].doing, mind.reasons(p, self.NOON))

    def test_it_can_decide_on_an_ability_it_taught_itself(self):
        p = self.pet()
        p.learned = learned.Store(tempfile.mkdtemp())
        p.learned.add(learned.check(DIG), self.NOON)
        self.assertIn("learned:dig", mind.deciding(mind.NARRATE_SCHEMA, p, self.NOON)["properties"]["does"]["items"]["properties"]["do"]["enum"])
        self.assertTrue(p.direct([want_("learned:dig")], self.NOON))
        self.assertIn(p.act.name, ("go-do", "do"))

    def test_only_what_it_can_do_is_offered_or_done(self):
        p = self.pet(hunger=5)
        p.assoc.v["did:show-off"] = {"praise": 1.0}
        self.assertNotIn("show-off", p.offers(self.NOON))          # it knows no trick, however well that paid
        self.assertEqual(p.direct([want_("show-off"), want_("fly")], self.NOON), [])
        p.assoc.v["did:wander"] = {"scold": -2.0}
        self.assertNotIn("wander", p.offers(self.NOON))            # scolded for it
        p.canine.bored["sniff"] = (0.8, self.NOON)
        self.assertIn("sniff", p.offers(self.NOON))                # bored of it: it may come later, and its mind is told
        self.assertRegex(mind.pulls(p, self.NOON), "- sniff .*bored of it just now")
        self.assertRegex(mind.pulls(p, self.NOON), "- beg-food .* 0.0(\n|$)")     # fed, but dinner may be called

    def test_it_does_not_repeat_itself(self):
        steps = things.check([want_("sit"), want_("sit"), want_("sniff"), want_("sit"), want_("sniff"), want_("sit")],
                             acts.WANTS)
        self.assertEqual([s["do"] for s in steps], ["sit", "sniff", "sit", "sniff"])

    def test_a_new_plan_comes_after_what_is_left_of_the_last(self):
        p = self.pet()
        p.direct([want_("lie-down"), want_("sniff")], self.NOON)
        act = p.act
        p.direct([want_("watch-window")], self.NOON + 5)
        self.assertIs(p.act, act)                                  # not cut short
        self.assertEqual([s["do"] for s in p.errand], ["sniff", "watch-window"])
        self.assertIn("sniffs about, then watches the window", mind.narrate_prompt(p, self.NOON + 5))

    def test_a_reward_for_what_its_mind_decided_is_a_lesson(self):
        p = self.pet()
        p.direct([want_("watch-window")], self.NOON)
        p.praise(self.NOON + 5)
        self.assertGreater(p.canine.learned_value("watch-window", p, self.NOON + 5), 0)
        self.assertIn("rewarded before", mind.pulls(p, self.NOON + 5))

    def test_you_and_sleep_end_a_plan(self):
        p = self.pet()
        p.direct([want_("sit"), want_("sniff"), want_("wander")], self.NOON)
        p.pet(self.NOON + 1)
        self.assertEqual(p.errand, [])
        p = self.pet()
        p.direct([want_("sit"), want_("sniff"), want_("wander")], self.NOON)
        p.canine.drowsy = lambda now: True
        p.choose(self.NOON + 5)
        self.assertEqual((p.act.name, p.errand), ("go-bed", []))

    def test_with_you_there_its_mind_decides_most_of_what_it_does_within_the_budget(self):
        r = random.Random(1)

        def plan(prompt, schema):
            does = schema["properties"]["does"]["items"]["properties"]["do"]["enum"]
            some = [d for d in does if d in acts.WANTS and d != "nap"]
            r.shuffle(some)
            return [want_(d) for d in (some * 2)[:things.MOST_STEPS]]
        p = self.pet()
        p.canine.awake_since, p.canine.bout = self.NOON, 1e9
        m, seen = self.mind(plan)

        def step(t):
            p.seen_at = t
            m.step(p, t)
        got = self.did(p, self.NOON, 3600, step)
        self.assertLessEqual(len(seen), mind.PER_HOUR)
        self.assertGreater(sum(by == "its mind" for by, _ in got) / len(got), 0.75)

    def test_its_mind_is_told_what_just_happened_in_order(self):
        p = self.pet()
        t = self.NOON
        p.feed(t)
        p.pet(t + 60)
        p.pet(t + 62)
        p.happened("sniffed about", t + 70, own=True)
        p.happened('its person said: "good boy"', t + 100)
        text = mind.narrate_prompt(p, t + 100)
        order = [text.index(x) for x in ("2 minutes ago: its person filled its bowl with food",
                                         "40 seconds ago: its person petted it (2 times)",
                                         "30 seconds ago: it sniffed about", 'just now: its person said: "good boy"')]
        self.assertEqual(order, sorted(order))
        self.assertIn('The last thing that happened to it, just now: its person said: "good boy"', text)
        p.tell("Biscuit has become bolder.")                       # the game's news is not what happened to it
        self.assertNotIn("bolder", mind.narrate_prompt(p, t + 100))
        self.assertIn("Nothing new has happened", mind.narrate_prompt(p, t + 600))
        self.assertIn("Nothing has happened lately", mind.narrate_prompt(p, t + 100 + brain.RECENT_S + 1))
        back = brain.Pet.from_dict(json.loads(json.dumps(p.to_dict(t + 100))), PLAN, t + 110)
        self.assertEqual(back.recent, p.recent)                    # closing the window does not lose it
        for junk in (None, 3, [1, {}, {"words": "x"}, {"words": [1], "at": 1}, {"words": ["x"], "at": "y"}]):
            self.assertEqual(brain.recent_of(junk), [])

    def test_an_idle_plan_on_its_way_does_not_override_the_answer_to_your_words(self):
        p = self.pet()
        m, _ = self.mind([])
        calls = []
        m._start = lambda *a: calls.append(a)
        p.canine.next_idle = self.NOON
        m.step(p, self.NOON)                                       # an idle question goes out
        m.hear(p, "no! get off the bed!", self.NOON + 1)           # and then you say this
        self.assertEqual([c[0] for c in calls], ["narrate", "chat"])
        m.answers.put(("chat", {"tone": "stern", "thought": "ears back.", "does": [want_("sulk")]}, None))
        m.answers.put(("narrate", {"thought": "play?", "does": [want_("invite-play")]}, None))
        m.step(p, self.NOON + 6)
        self.assertEqual(p.act.name, "sulk")
        self.assertEqual(p.errand, [])
        self.assertEqual(p.bubble[0], "ears back")

    def test_a_plan_overtaken_by_what_you_did_is_dropped_and_asked_for_again(self):
        p = self.pet()
        m, seen = self.mind([want_("lie-down")])
        calls = []
        m._start = lambda *a: calls.append(a)                      # the answer is still on its way
        p.canine.next_idle = self.NOON
        m.step(p, self.NOON)
        self.assertEqual(len(calls), 1)
        p.pet(self.NOON + 2)
        m._run(*calls[0])
        m.step(p, self.NOON + 3)
        self.assertEqual(p.errand, [])
        self.assertNotEqual(p.act.name, "lie")
        live(p, m, self.NOON + 3, 12)
        self.assertEqual(len(calls), 2)
        self.assertIn("its person petted it", calls[1][2])

    def test_nobody_there_means_no_plan_is_asked_for(self):
        p = self.pet()
        m, seen = self.mind([])
        self.assertFalse(m._wants_plan(p, self.NOON + mind.AWAY_S + 1))
        p.seen_at = self.NOON + mind.AWAY_S
        self.assertTrue(m._wants_plan(p, self.NOON + mind.AWAY_S + 1))
        p.hunger = 95                                              # its body decides now
        self.assertFalse(m._wants_plan(p, self.NOON + mind.AWAY_S + 1))

    def test_a_mind_that_fails_leaves_the_dog_living(self):
        def broken(*a):
            raise RuntimeError("not logged in")
        p = self.pet()
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=broken)
        m._start = lambda *a: m._run(*a)

        def step(t):
            p.seen_at = t
            m.step(p, t)
        got = self.did(p, self.NOON, 900, step)
        self.assertEqual(m.state, "absent")
        self.assertEqual({by for by, _ in got}, {"itself"})
        self.assertGreater(len(got), 10)


class Drawing(unittest.TestCase):
    def test_the_new_acts_draw(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=15)
        for n, moving in (("go-sneak", True), ("sneak", False), ("go-greet", True), ("greet", False)):
            for age in (0.5, 4.0):
                p.act = brain.Act(n, 0, 6.0, strength=0.7)
                self.assertEqual(scene.frame(p, age, age, 712, 190, moving).size, (712, 190))

    def test_every_act_and_trick_draws_quickly(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=11)
        names = ["idle", "wander", "sit", "lie", "sleep", "stretch", "eat", "sniff", "go-sniff", "happy", "sad",
                 "walk", "listen", "watch", "invite", "sulk", "zoomies"]
        worst = 0.0
        for grown in (0.0, 1.0):
            p.growth = grown * 120
            for n in names:
                p.act = brain.Act(n, 0, 5.0)
                t0 = time.perf_counter()
                im = scene.frame(p, 1.0, 1.0, 712, 190, n in ("wander", "zoomies", "go-sniff"))
                worst = max(worst, time.perf_counter() - t0)
                self.assertEqual(im.size, (712, 190))
            for move in brain.MOVES:
                for how in ("fumble", "slow", "good", "great"):
                    p.act = brain.Act("trick", 0, 5.0, move=move, how=how)
                    for age in (0.2, 1.0, 2.5, 4.5):
                        scene.frame(p, age, age, 712, 190, False)
        self.assertLess(worst, 0.05)

    def test_stars_and_sea_cycle_their_colours(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=12)
        night = time.mktime((2026, 12, 7, 23, 0, 0, 0, 0, -1))
        p.act = brain.Act("idle", 0, 5.0)
        a, b = (scene.frame(p, night, t, 712, 190, False) for t in (1.0, 1.4))
        window = scene._window_box(712, 1.9)
        self.assertIsNotNone(ImageChops.difference(a, b).crop(window).getbbox())
        self.assertIsNone(ImageChops.difference(a, b).crop((0, 0, window[0], 100)).getbbox())   # the wall holds still
        p.act = brain.Act("visit", 0, 12.0, thing=learned.check(BEACH))
        a, b = (scene.frame(p, 2.0, t, 712, 190, True) for t in (2.0, 2.15))
        sea = ImageChops.difference(a, b).crop((0, round(58 * 1.9), 712, round(64 * 1.9)))
        self.assertIsNotNone(sea.getbbox())

    def test_half_blocks_fill_the_band(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=12)
        im = scene.frame(p, 1.0, 1.0, 356, 96, False)
        rows = main.block_rows(im, 89, 12)
        self.assertEqual(len(rows), 12)
        self.assertEqual(main.visible(rows[0]), 89)

    def test_kitty_frames_take_turns(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=13)
        im = scene.frame(p, 1.0, 1.0, 200, 60, False)
        a, b = main.kitty_frame(im, 40, 6, 0), main.kitty_frame(im, 40, 6, 1)
        self.assertIn(b"i=81", a)
        self.assertIn(b"a=d,d=I,i=82", a)
        self.assertIn(b"i=82", b)
        self.assertIn(b"z=-1", a)              # under the text, so the dog's words can sit on it


class Screen(unittest.TestCase):
    """The game's screen in a pretend 89 by 23 terminal."""

    def game(self, mode="kitty", grown=0.0, cols=89):
        import io
        p = brain.Pet("Biscuit", PLAN, now=0, seed=14)
        p.growth = grown * 120
        p.x = 0.75
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        m = mind.Mind(mind.Memory(d.name), asker=lambda *a: None)
        m.state = "ready"
        main.term_size, saved = (lambda fd: (cols, 23, cols * 14, 23 * 28)), main.term_size
        self.addCleanup(setattr, main, "term_size", saved)
        g = main.Game(p, m.memory, m, io.BytesIO(), None, mode, prefs=settings.Settings(d.name, env={}))
        g.now = lambda: 100.0
        g.draw()
        return g, p

    def test_picture_fills_all_but_three_rows(self):
        g, _ = self.game()
        self.assertEqual((g.band_top, g.band), (1, 20))
        self.assertTrue(g.hud)
        self.assertEqual({r for r, *_ in g.buttons}, {22})

    def test_words_sit_over_the_head_and_clear_of_the_meters(self):
        for grown in (0.0, 1.0):
            g, p = self.game(grown=grown)
            p.say("smells like a squirrel was here, I need to find it right now", 100.0, thought=True)
            lines, _, (col, top, tw, n), (hc, hr) = g.bubble()
            self.assertGreaterEqual(top, 0)
            self.assertLess(top + n, hr)                       # above the head
            self.assertLessEqual(col + tw, 89)
            corner = scene.HUD_H / 100 * g.band
            if top < corner:
                self.assertLess(col + tw, 89 - scene.HUD_W * g.px_h / 100 / g.px_w * 89)
            g.draw()
            self.assertEqual(len(g.said), len(lines))

    def test_bubble_words_are_rubbed_out_when_it_goes(self):
        g, p = self.game()
        p.say("woof", 100.0)
        g.draw()
        self.assertTrue(g.said)
        p.bubble = None
        g.draw()
        self.assertEqual(g.said, [])

    def test_half_blocks_keep_the_meters_in_words(self):
        g, _ = self.game(mode="blocks")
        self.assertFalse(g.hud)
        self.assertIn("energy", g.rows_drawn[0])

    def test_a_wide_window_has_the_log_on_the_right(self):
        g, p = self.game(cols=140)
        self.assertGreater(g.panel_w, 0)
        self.assertEqual(g.room + g.panel_w, 140)
        self.assertLess(g.px_w, 140 * 14)                   # the picture keeps left of the panel
        p.say("smells like a squirrel was here", 100.0, thought=True)
        g.draw()
        _, _, (col, _, tw, _), _ = g.bubble()
        self.assertLessEqual(col + tw, g.room)
        self.assertIn("squirrel", g.panel_drawn[g.band_top + g.band - 1])
        g.press("l")                                        # l hides it, and it stays hidden
        g.draw()
        self.assertEqual((g.panel_w, g.room), (0, 140))
        self.assertFalse(g.prefs.get("panel"))

    def test_a_narrow_window_keeps_the_whole_room(self):
        g, _ = self.game(cols=89)
        self.assertEqual((g.panel_w, g.room), (0, 89))

    def test_the_log_shows_calls_answers_and_failures(self):
        g, p = self.game(cols=140)
        m = g.mind
        m._start = lambda *a: None                          # the answers are put in by hand below
        m.hear(p, "want a walk?", 100.0)
        m.answers.put(("chat", {"tone": "friendly"}, None))
        m.step(p, 100.0)
        m.thinking = False
        m.asked["narrate"] = time.time()
        m.answers.put(("narrate", None, "Claude took too long"))
        m.step(p, 101.0)
        kinds = [k for _, k, _ in p.log]
        self.assertEqual(kinds[:3], ["you", "mind", "mind"])
        self.assertIn("tone friendly", p.log[2][2])
        self.assertIn("error", kinds)
        lines = g.panel_lines(8, 40)
        self.assertLessEqual(len(lines), 8)
        self.assertTrue(all(main.visible(x) <= 40 for x in lines))

    def test_no_escape_code_from_claude_reaches_the_screen(self):
        bad = "\x1b]52;c;cHduZWQ=\x07"            # would write the clipboard
        for where in ("who", "news", "panel", "reason"):
            with self.subTest(where=where):
                g, p = self.game(cols=200)
                m = g.mind
                if where in ("who", "news"):
                    m._apply("reflect", {"personality": "kind" + bad, "likes": ["duck" + bad], "dislikes": []}, p, 100.0)
                    g.show_who = where == "who"
                    g.started = -1000.0           # past the hints, so the news shows
                else:
                    def fails(*a):
                        raise RuntimeError("boom" + bad)
                    m.asker = fails
                    m._run("narrate", "", "", {})
                    m.failures = 2 if where == "reason" else 0
                    m.thinking = True
                    m.step(p, 100.0)
                g.out.seek(0)
                g.out.truncate()
                g.resized = True
                g.draw()
                shown = g.out.getvalue()
                self.assertIn(b"kind" if where in ("who", "news") else b"boom", shown)
                self.assertNotIn(b"\x1b]52", shown)
                self.assertNotIn(b"\x07", shown)

    def test_who_it_is_tells_its_likes_and_dislikes(self):
        g, _ = self.game(cols=200)
        g.memory.personality, g.memory.likes, g.memory.dislikes = "Kind.", ["duck", "walks"], ["rain"]
        g.show_who = True
        g.draw()
        line = self.below(g)
        self.assertIn("Likes duck, walks", line)
        self.assertIn("Dislikes rain", line)

    def test_clicking_the_name_shows_who_it_is(self):
        g, _ = self.game()
        g.click(2, 0)
        self.assertTrue(g.show_who)
        g.draw()
        self.assertIn("Knows: Biscuit 1.00", self.below(g))

    def below(self, g):
        """The words under the room, the rows in order, without their colours."""
        import re
        rows = [g.rows_drawn[r] for r in sorted(g.rows_drawn) if r >= g.band_top + g.band]
        return " ".join(re.sub(r"\x1b\[[0-9;]*m", "", t).strip() for t in rows)

    def test_who_it_is_takes_the_lines_it_needs_and_gives_them_back(self):
        for mode in ("kitty", "blocks"):
            for cols in (60, 89, 140):
                with self.subTest(mode=mode, cols=cols):
                    g, p = self.game(mode, cols=cols)
                    g.memory.personality = "A gentle pup who greets every visitor at the door. " * 3
                    g.memory.likes, g.memory.dislikes = ["duck", "slow walks"], ["rain"]
                    g.press("i")
                    g.draw()
                    n = g.about_rows
                    self.assertGreater(n, 1)
                    self.assertEqual(g.band, 21 - n)
                    self.assertTrue(all(main.visible(t) <= cols for r, t in g.rows_drawn.items()
                                        if g.band_top + g.band <= r < 22))
                    text = self.below(g)
                    for words in ("Likes duck", "Dislikes rain", "Bond", "Knows:", p.traits.nature().split()[-1], "Feed"):
                        self.assertIn(words, text)
                    self.assertEqual({r for r, *_ in g.buttons}, {22})    # still the last row, and clicked there
                    g.press("enter")                # the talk line needs only the one
                    g.draw()
                    self.assertEqual(g.band, 20)
                    g.press("esc")
                    g.draw()
                    self.assertEqual(g.band, 21 - n)
                    g.press("i")
                    g.draw()
                    self.assertEqual(g.band, 20)

    def test_who_it_is_leaves_room_for_the_dog_in_a_low_window(self):
        g, _ = self.game(cols=60)
        g.memory.personality = "Kind and brave. " * 18
        g.show_who = True
        with mock.patch.object(main, "term_size", lambda fd: (60, 14, 60 * 14, 14 * 28)):
            g.resized = True
            g.draw()
        self.assertEqual((g.about_rows, g.band), (4, 8))
        self.assertIn("…", self.below(g))

    def test_a_try_offers_treat_and_praise_buttons(self):
        g, p = self.game()
        self.assertNotIn("r", [k for *_, k in g.buttons])
        p.focus = "Sit"
        p.train(100.0)
        g.draw()
        keys = [k for *_, k in g.buttons]
        self.assertEqual(keys[keys.index("t") + 1:keys.index("t") + 3], ["r", "g"])
        before = p.strength("Sit")
        row, a, _, _ = next(b for b in g.buttons if b[3] == "g")
        g.click(a + 1, row)                                 # a click on Praise rewards the try
        self.assertIsNone(p.awaiting)
        self.assertGreater(p.strength("Sit"), before)


class Settings(unittest.TestCase):
    """The settings file, and the settings screen in a pretend terminal."""

    def setUp(self):
        saved = mind.MODEL, mind.PER_HOUR, learned.PER_DAY
        self.addCleanup(lambda: (setattr(mind, "MODEL", saved[0]), setattr(mind, "PER_HOUR", saved[1]),
                                 setattr(learned, "PER_DAY", saved[2])))
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = d.name

    def test_saved_and_read_back_and_put_in_place(self):
        s = settings.Settings(self.home, env={})
        self.assertEqual((s.get("model"), s.get("thoughts_per_hour"), s.get("mind")), ("haiku", 30, True))
        s.nudge("model", 1)
        s.nudge("thoughts_per_hour", -1)
        s.nudge("mind", 1)
        self.assertEqual((mind.MODEL, mind.PER_HOUR), ("sonnet", 25))
        again = settings.Settings(self.home, env={})
        self.assertEqual((again.get("model"), again.get("thoughts_per_hour"), again.get("mind")), ("sonnet", 25, False))

    def test_environment_wins_and_is_not_changed(self):
        s = settings.Settings(self.home, env={"MY_PET_MODEL": "opus"})
        self.assertEqual(s.locked("model"), "MY_PET_MODEL")
        self.assertFalse(s.set("model", "haiku"))
        self.assertEqual(s.get("model"), "opus")

    def test_numbers_are_kept_in_range_and_odd_models_refused(self):
        s = settings.Settings(self.home, env={"MY_PET_LEARN_PER_DAY": "999"})
        self.assertEqual(s.get("learn_per_day"), 20)
        self.assertEqual(settings.clean_model("claude-sonnet-5-5[1m]"), "claude-sonnet-5-5[1m]")
        self.assertEqual(settings.clean_model("haiku; rm -rf"), "")

    def game(self):
        import io
        p = brain.Pet("Biscuit", PLAN, now=0, seed=14)
        m = mind.Mind(mind.Memory(self.home), asker=lambda *a: None)
        m.state = "ready"
        main.term_size, saved = (lambda fd: (89, 23, 89 * 14, 23 * 28)), main.term_size
        self.addCleanup(setattr, main, "term_size", saved)
        g = main.Game(p, m.memory, m, io.BytesIO(), None, "kitty", prefs=settings.Settings(self.home, env={}))
        g.now = lambda: 100.0
        g.save = lambda: None
        g.draw()
        return g, p, m

    def test_the_screen_changes_name_model_and_mind(self):
        g, p, m = self.game()
        g.click(g.mind_at[1] + 1, 0)                      # the mind's state on the top line opens it
        self.assertEqual(g.setting, 0)
        g.draw()
        self.assertIn("Settings", g.rows_drawn[1])
        for k in ["enter"] + ["backspace"] * 7 + list("Moose") + ["enter"]:
            g.press(k)
        self.assertEqual(p.name, "Moose")
        g.press("down")
        g.press("right")
        self.assertEqual(mind.MODEL, "sonnet")
        g.press("enter")
        for k in ["backspace"] * 6 + list("opus") + ["enter"]:
            g.press(k)
        self.assertEqual(mind.MODEL, "opus")
        for _ in range(4):                                # back to the name, then round past the sound and panel to the mind
            g.press("up")
        g.press("enter")
        self.assertEqual((m.state, m.reason), ("absent", "turned off"))
        g.press("enter")
        self.assertEqual(m.state, "ready")
        g.draw()
        g.press("esc")
        self.assertIsNone(g.setting)
        g.draw()
        self.assertTrue(g.buttons)


    def test_no_mind_locks_the_mind_off_for_the_run(self):
        g, p, m = self.game()
        g.prefs = settings.Settings(self.home, env={}, forced={"mind": (False, "--no-mind")})
        m.turn(False)
        g.open_settings(True)
        g.setting = [k for _, k, _ in g.SETTINGS].index("mind")
        for k in ("enter", "right", " "):
            g.press(k)
        self.assertEqual(m.state, "absent")
        self.assertNotIn("mind", g.prefs.saved)               # nothing is kept for later runs either
        g.draw()
        self.assertTrue(any("--no-mind" in r for r in g.rows_drawn.values()))

    def test_the_screen_shows_what_the_mind_has_cost(self):
        g, p, m = self.game()
        self.addCleanup(setattr, mind, "SPENT", mind.SPENT)
        mind.SPENT = mind.Spent()
        mind.SPENT.add(0.1234)
        mind.SPENT.add(None)                                  # a failed call reports no cost
        g.open_settings(True)
        g.draw()
        self.assertTrue(any("$0.12 this run" in r for r in g.rows_drawn.values()))


class Keys(unittest.TestCase):
    def test_keys_and_clicks(self):
        self.assertEqual(main.keys(b"f\x1b[C\r\x7f\x1b"), ["f", "right", "enter", "backspace", "esc"])
        self.assertEqual(main.keys(b"\x1b[A\x1b[B,"), ["up", "down", ","])
        self.assertEqual(main.keys(b"\x1b[<0;10;5M\x1b[<0;10;5m"), [("click", 9, 4)])



class Names(unittest.TestCase):
    """Every act and behaviour is named once, in acts.py, and everything that goes by name keeps to it."""

    def test_every_act_is_run_drawn_and_told(self):
        for d in acts.Do:
            handler = hasattr(brain.Pet, "_" + d.value.replace("-", "_"))
            self.assertTrue(handler or d in acts.STILL, f"{d} has no handler and is not a still act")
            self.assertIn(d, acts.ACTS, d)
        self.assertEqual(set(acts.ACTS), set(acts.Do))
        self.assertTrue(set(sound.WHILE) <= {d.value for d in acts.Do} | {k for k in sound.WHILE if k.startswith("use-")})

    def test_every_act_it_is_started_with_is_one_it_knows(self):
        src = "".join(open(os.path.join(os.path.dirname(brain.__file__), f), encoding="utf-8").read()
                      for f in os.listdir(os.path.dirname(brain.__file__)) if f.endswith(".py"))
        self.assertNotRegex(src, r'\.start\("')            # by name from acts.Do, never a bare string
        self.assertNotRegex(src, r'\.want\("')

    def test_every_behaviour_has_words_and_a_drive(self):
        self.assertEqual(set(acts.BEHAVIOURS), set(acts.Want))
        p = brain.Pet("Rex", brain.load_plan(brain.PLAN_FILE), now=0, seed=1)
        self.assertEqual(set(p.canine.values(p, 0, acts.WANTS)), set(acts.WANTS))
        self.assertEqual(acts.Do.GO_EAT, "go-eat")           # saved and logged as the plain name


if __name__ == "__main__":
    unittest.main()


class Journal(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        journal.open(self.home)
        self.addCleanup(journal.close)

    def lines(self):
        d = journal.folder(self.home)
        out = []
        for name in sorted(os.listdir(d)):
            with open(os.path.join(d, name)) as f:
                out += [json.loads(line) for line in f]
        return out

    def test_the_log_is_yours_only(self):
        journal.write("you.said", words="a secret")
        d = journal.folder(self.home)
        self.assertEqual(stat.S_IMODE(os.stat(d).st_mode), 0o700)
        for name in os.listdir(d):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(d, name)).st_mode), 0o600)

    def test_fourteen_days_are_kept_todays_among_them(self):
        d = journal.folder(self.home)
        journal.close()
        for name in os.listdir(d):                              # a first start on a new day, after twenty others
            os.remove(os.path.join(d, name))
        for day in range(1, 21):
            with open(os.path.join(d, f"2020-01-{day:02d}.jsonl"), "w") as f:
                f.write("{}\n")
        journal.open(self.home)
        journal.write("start")
        kept = sorted(os.listdir(d))
        self.assertEqual(journal.KEEP_DAYS, len(kept))
        self.assertEqual(("2020-01-08.jsonl", time.strftime("%Y-%m-%d") + ".jsonl"), (kept[0], kept[-1]))
        journal.close()
        journal.open(self.home)                                 # and a second start that day changes nothing
        self.assertEqual(kept, sorted(os.listdir(d)))

    def test_reading_the_log_prints_no_escape_code_from_it(self):
        bad = "\x1b]52;c;cHduZWQ=\x07"
        for rec in ({"kind": "claude.raw", "stderr": "one\ntwo" + bad, "command": [bad]},
                    {"kind": "claude.request", "prompt": bad}, {"kind": "said", "words": bad, "who": bad},
                    {"kind": "learned", "raw": {"a" + bad: [bad]}}, {"kind": bad}):
            with self.subTest(kind=rec["kind"]):
                text = "\n".join(journal.pretty(rec))
                self.assertNotIn("\x1b]52", text)
                self.assertNotIn("\x07", text)
        out = []
        journal._print("not json " + bad, out.append)
        self.assertNotIn("\x1b", out[0])

    def test_text_for_one_line_and_fading_by_half_life(self):
        self.assertEqual(journal.line("sit\n  down,\tBiscuit\x1b[2J", 12), "sit down, Bi")   # a break is a space
        self.assertEqual(journal.line(None), "")
        self.assertEqual(learn.fade(0, 60), 1.0)
        self.assertEqual(learn.fade(-5, 60), 1.0)                  # a clock that went back fades nothing
        self.assertAlmostEqual(learn.fade(120, 60), 0.25)

    def test_a_chat_is_written_down_whole(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=31)
        answer = {"tone": "friendly", "thought": "ball!"}
        m = mind.Mind(mind.Memory(self.home), asker=lambda *a: answer)
        m._start = lambda *a: m._run(*a)
        m.hear(p, "want to play ball, Biscuit?", 0)
        m.step(p, 1)
        got = self.lines()
        kinds = [g["kind"] for g in got]
        for kind in ("you.said", "heard", "stir", "claude.request", "claude.response", "decide", "memory", "act"):
            self.assertIn(kind, kinds)
        said = next(g for g in got if g["kind"] == "you.said")
        self.assertEqual(said["words"], "want to play ball, Biscuit?")
        ask, = [g for g in got if g["kind"] == "claude.request"]
        self.assertIn("want to play ball, Biscuit?", ask["prompt"])
        self.assertEqual(set(ask["schema"]["properties"]), {"tone", "thought", "does"})
        back = next(g for g in got if g["kind"] == "claude.response")
        self.assertEqual(back["call"], ask["call"])
        self.assertEqual(back["answer"], answer)
        self.assertLess(kinds.index("claude.request"), kinds.index("claude.response"))

    def test_a_dream_and_what_came_of_it_are_written_down(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=32)
        p.learned = learned.Store(self.home)
        m = mind.Mind(mind.Memory(self.home), asker=lambda *a: DIG, store=p.learned)
        m._start = lambda *a: m._run(*a)
        self.assertTrue(m.learn("dig in the rug", p, 0))
        m._work_out(p, 1)
        m.step(p, 2)
        got = {g["kind"]: g for g in self.lines()}
        self.assertEqual(got["dream"]["wish"], "dig in the rug")
        self.assertIn("dream.work-out", got)
        self.assertEqual(got["learned"]["raw"], DIG)
        self.assertEqual(got["learned"]["thing"]["kind"], "ability")
        m2 = mind.Mind(mind.Memory(self.home), asker=lambda *a: {"kind": "ability", "name": "x"}, store=p.learned)
        m2._learned({"kind": "ability", "name": "x"}, p, 3)
        self.assertIn("learned.rejected", [g["kind"] for g in self.lines()])

    def test_what_the_claude_command_gave_back_is_written_down(self):
        fake = os.path.join(self.home, "claude")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\ncat >/dev/null\n"
                    "echo '{\"structured_output\": {\"want\": \"nap\"}, \"total_cost_usd\": 0.0012, \"usage\": {\"input_tokens\": 9}}'\n")
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)
        self.assertEqual(mind.ask("who you are", "what next?", mind.NARRATE_SCHEMA, binary=fake), {"want": "nap"})
        raw = next(g for g in self.lines() if g["kind"] == "claude.raw")
        self.assertEqual(raw["cost_usd"], 0.0012)
        self.assertEqual(raw["output"]["usage"]["input_tokens"], 9)
        self.assertNotIn("who you are", raw["command"])
        self.assertTrue(any(line for g in [raw] for line in journal.pretty(g)))

    def test_nothing_is_written_until_it_is_opened(self):
        journal.close()
        other = tempfile.mkdtemp()
        p = brain.Pet("Biscuit", PLAN, now=0, seed=33)
        p.feed(0)
        self.assertFalse(os.path.exists(journal.folder(other)))
        self.assertEqual(self.lines(), [])

    def test_every_kind_reads_back_as_words(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=34)
        p.feed(0)
        p.pet(1)
        p.tell("something happened")
        shown = []
        journal.show(self.home, follow=False, out=shown.append)
        self.assertTrue(any("stir" in s for s in shown))
        self.assertTrue(any("something happened" in s for s in shown))


class ReviewFixes(unittest.TestCase):
    """Problems found in review of the dog-mind changes, each pinned so it stays fixed."""

    def test_time_away_firms_up_the_saved_memories_not_an_empty_store(self):
        home = tempfile.mkdtemp()
        p = grown_pet(300)
        mem = mind.Memory(home, now=0)
        mem.attach(p)
        p.episodes.record("a treat", 0, "middle", "you", "food", feel=0.4)
        p.episodes.record("praise", 1, "middle", "you", "praise", feel=0.3)
        brain.save(p, 10, home)
        mem.save()
        later = 10 + 10 * 3600
        q = brain.load(PLAN, later, home)
        self.assertIsNotNone(q.slept_away)                       # the sleep waits for the memories
        mem2 = mind.Memory(home, now=later)
        mem2.attach(q)
        old = [r for r in q.episodes.records if r["what"] in ("a treat", "praise")]
        self.assertEqual(len(old), 2)
        self.assertTrue(all(r["slept"] for r in old))
        greeting = [r for r in q.episodes.records if r["what"] == "greeted its person"]
        self.assertTrue(greeting and not greeting[0]["slept"])  # after it woke: not slept on
        self.assertIsNone(q.slept_away)

    def test_a_second_sentence_while_listening_does_not_lose_the_first(self):
        p = grown_pet(301)
        p.assoc.notice("word:walk", 0)
        p.assoc.v["word:walk"] = {"walk": 0.8}
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=lambda *a: {"thought": "walk?"})
        asked = []
        m._start = lambda kind, *a: asked.append(kind)          # nothing answers until we say so
        m.hear(p, "Biscuit walk", 0)
        m.hear(p, "good boy", 1)
        self.assertEqual(asked, ["chat"])
        self.assertEqual(m.heard["known"][-1], "walk")           # the first still waits for its tone
        m.answers.put(("chat", {"tone": "excited"}, None))
        m.step(p, 2)
        heard = [r["what"] for r in p.episodes.records if r["what"].startswith("heard")]
        self.assertEqual(len(heard), 2)
        self.assertTrue(any("walk" in h and "(excited)" in h for h in heard))

    def test_a_thought_captions_only_a_memory_it_was_told_of(self):
        p = grown_pet(302)
        seen = []
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()),
                      asker=lambda s, prompt, schema: seen.append(prompt) or {"thought": "so sleepy", "dream": "",
                                                                             "grows_from": ""})
        m._start = lambda *a: m._run(*a)
        m.memory.attach(p)
        rec = p.episodes.record("a treat", 0, "middle", "you", "food", feel=0.4)
        p.episodes.consolidate(400)                              # a nap firms it up: its "at" is now 400
        p.canine.last_thought, p.canine.next_idle = -1e9, 0
        live(p, m, 400, 1)
        self.assertEqual(rec["words"], "")                       # made long ago: no caption
        self.assertNotIn("a treat", seen[0])
        fresh = p.episodes.record("a pat", 500, "middle", "you", "praise", feel=0.3)
        p.canine.last_thought, p.canine.next_idle = -1e9, 0
        live(p, m, 510, 1)
        self.assertIn("a pat", seen[-1])                         # told of it, so it may caption it
        self.assertEqual(fresh["words"], "so sleepy")

    def test_its_own_show_off_does_not_unmaster_a_trick(self):
        p = grown_pet(303)
        p.training["Sit"] = {"strength": 0.92, "best": 0.92, "tries": 0}
        p.awaiting = {"trick": "Sit", "ok": True, "until": 0, "spacing": 1.0, "own": True}
        p._settle(10)
        self.assertEqual(p.strength("Sit"), 0.92)
        p.awaiting = {"trick": "Sit", "ok": True, "until": 0, "spacing": 1.0, "own": False}
        p._settle(10)
        self.assertLess(p.strength("Sit"), 0.92)                 # a cue that went unrewarded still counts

    def test_an_old_mastered_trick_survives_one_unrewarded_cue(self):
        rec = brain.migrate({"level": 3, "progress": 0}, PLAN.get("Sit"))
        self.assertGreater(rec["strength"], brain.MASTERED)
        p = grown_pet(304)
        p.training["Sit"] = rec
        top = p.top(PLAN.get("Sit"))
        p.awaiting = {"trick": "Sit", "ok": True, "until": 0, "spacing": 1.0}
        p._settle(10)
        self.assertEqual(p.level("Sit"), top)

    def test_who_it_has_become_never_reaches_a_thought_prompt(self):
        p = grown_pet(305)
        seen = []
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()),
                      asker=lambda s, prompt, schema: seen.append(s + prompt) or {"thought": "hm", "dream": "",
                                                                                  "grows_from": ""})
        m._start = lambda *a: m._run(*a)
        m._apply("reflect", {"personality": "A SECRETPROSE dog.", "likes": [], "dislikes": []}, p, 0)
        self.assertTrue(any("SECRETPROSE" in n for n in p.news))  # still shown to you
        p.canine.next_idle = 1e9
        p.pet(1)                                                  # stirred: what happened goes in the prompt
        live(p, m, 1, 10)
        self.assertTrue(seen)
        self.assertFalse(any("SECRETPROSE" in s for s in seen))

    def test_an_exhausted_dog_naps_by_its_drives_in_the_game(self):
        noon = time.mktime((2026, 6, 1, 12, 0, 0, 0, 0, -1))
        p = brain.Pet("Biscuit", PLAN, now=noon, seed=306)
        p.growth, p.hunger, p.energy = 120, 20, 10
        p.choose(noon)
        self.assertIn(p.act.name, ("go-bed", "sleep"))
        self.assertEqual(p.why["does"], "nap")                    # chosen by value, not a rule


class Movement(unittest.TestCase):
    """How the dog and the ball move: the ball's physics, getting going and stopping, a change of pose
    carried through, breathing that keeps the belly down, and a mouth that reaches into the bowl."""

    def test_the_ball_bounces_lower_each_time_rolls_and_stops(self):
        b = physics.Ball.thrown(0.9, 0.5)
        peaks, top, up, t = [], 0.0, True, 0.0
        while not b.resting() and t < 20:
            b.step(1 / 60)
            t += 1 / 60
            if b.vy > 0:
                up, top = True, max(top, b.y)
            elif up and b.vy < 0:
                peaks.append(top)
                up, top = False, 0.0
        self.assertTrue(b.resting(), "it comes to rest")
        self.assertGreaterEqual(len(peaks), 3)
        self.assertEqual(peaks[1:], sorted(peaks[1:], reverse=True))    # each bounce lower than the one before
        self.assertGreaterEqual(b.x, 0.0)

    def test_the_ball_is_still_read_as_where_and_how_high(self):
        b = physics.Ball(0.3, 5.0)
        self.assertEqual((b[0], b[1]), (0.3, 5.0))

    def test_fetch_runs_to_where_the_ball_comes_down_not_under_it(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
        p.x = 0.5
        p.play(0)
        t, turned, way = 0.0, 0, 0
        while p.act.name == "fetch" and p.act.data["stage"] == "air" and t < 5:
            t += 1 / 15
            p.tick(t, 1 / 15)
            if abs(p.v) > 0.05:
                d = 1 if p.v > 0 else -1
                turned += bool(way and d != way)
                way = d
        self.assertEqual(turned, 0)

    def test_it_gets_going_and_stops_without_overshooting(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
        p.x, p.to = 0.2, 0.7
        p.start("go-watch", 0, None)
        p.tick(0.1, 0.1)
        self.assertLess(abs(p.v), acts.SPEED["go-watch"])            # not at full speed at once
        t, most = 0.1, 0.0
        while p.moving() and t < 20:
            t += 1 / 15
            p.tick(t, 1 / 15)
            most = max(most, p.x)
        self.assertLessEqual(most, 0.7 + 1e-9)
        self.assertAlmostEqual(p.x, 0.7, delta=0.005)

    def test_a_change_of_pose_flows_instead_of_jumping(self):
        m = motion.Motion()
        stand, sit = dict(dog.STAND), dict(dog.SIT)
        m.apply(stand, "stand", 0.0)
        first = m.apply(sit, "sit", 1 / 15)
        jump = sit["body"] - stand["body"]
        self.assertLess(abs(first["body"] - stand["body"]), 0.5 * abs(jump))   # still mostly where it was
        t = 1 / 15
        for _ in range(30):
            t += 1 / 15
            later = m.apply(sit, "sit", t)
        self.assertAlmostEqual(later["body"], sit["body"], delta=1.0)        # and there in the end

    def test_a_long_gap_starts_afresh(self):
        m = motion.Motion()
        m.apply(dict(dog.STAND), "stand", 0.0)
        self.assertEqual(m.apply(dict(dog.SIT), "sit", 5.0)["body"], dog.SIT["body"])

    def test_a_sleeping_dog_breathes_with_its_chest_not_its_whole_body(self):
        for grown in (0.0, 1.0):
            bottoms, tops = set(), set()
            for i in range(40):
                t = i * 0.1
                pose, face = dog.pose_for("sleep", t, t, False, grown=grown)
                im, _ = dog.draw(pose, face, 2.6, grown, 0)
                box = im.getchannel("A").getbbox()
                bottoms.add(box[3])
                tops.add(box[1])
            self.assertEqual(len(bottoms), 1, "the belly stays on the bed")
            self.assertLessEqual(max(tops) - min(tops), 2)

    def test_eating_puts_the_mouth_in_the_bowl(self):
        w, h = 960, 260
        k = h / 100
        for grown in (0.0, 0.5, 1.0):
            p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
            p.growth = grown * brain.STAGES[-1][1]
            p.x, p.face = brain.SPOTS["bowl"], -1
            p.start("eat", 0, 6.0)
            q = k * scene.dog_size(p)
            px, _ = scene.where(p, w, h)
            bx = scene._x(brain.BOWL_X, w, k)
            pose, _ = dog.pose_for("eat", 1.0, 1.0, False, grown=p.grown())
            pose = dict(pose, ax=(bx - px) * p.face / q, ay=-2.2 / scene.dog_size(p))
            mx, my = dog.mouth_at(pose, p.grown())
            x, y = px + p.face * mx * q, scene.GROUND * k + my * q
            self.assertLess(abs(x - bx), 6 * k, "over the bowl")
            self.assertTrue((scene.GROUND - 3.6) * k < y < scene.GROUND * k, "below the rim, above the floor")
        im = scene.frame(p, 1.0, 1.0, w, h, False)                            # and it draws
        self.assertEqual(im.size, (w, h))

    def test_eating_keeps_the_front_feet_under_it(self):
        for grown in (0.0, 0.5, 1.0):
            stood = dog.Layout(dog.STAND, grown)
            pose, _ = dog.pose_for("eat", 1.0, 1.0, False, grown=grown)
            bent = dog.Layout(dog.aimed(dict(pose, ax=stood.foot("nf")[0] + 4, ay=-2.2), grown), grown)
            for leg in ("nf", "ff"):
                self.assertAlmostEqual(bent.foot(leg)[0], stood.foot(leg)[0], delta=0.5, msg="no splay")
                self.assertAlmostEqual(bent.foot(leg)[1] + bent.cy, stood.foot(leg)[1] + stood.cy, delta=0.3,
                                       msg="on the floor")

    def test_a_leg_bends_back_and_its_bones_end_at_its_foot(self):
        lay = dog.Layout(dict(dog.STAND, nfl=0.85, nrl=0.85), 0.5)
        for leg in ("nf", "nr"):
            top, knee, shin, _ = lay.bones(leg)
            self.assertLess(knee[0], lay.legs[leg][0], "the joint is behind the hip")
            L, j = lay.lk.leg, dog.JOINT[leg == "nr"]
            ex, ey = dog.rot(0, (1 - j) * L, shin)
            fx, fy = lay.foot(leg)
            self.assertAlmostEqual(knee[0] + ex, fx, places=6)
            self.assertAlmostEqual(knee[1] + ey + 0.45, fy, places=6)

    def test_planted_feet_keep_still_on_the_ground(self):
        for grown, going in ((1.0, 24.4), (0.0, 30.0), (1.0, 69.8), (0.0, 87.0)):
            stride, leg = motion.Stride(), dog.Look(grown).leg
            duty = 0.42 if going > dog.RUN * leg else 0.6
            last = None
            for i in range(90):
                t = i / 15
                p = dog.gait(dog.STAND, t, 9, 24, 1.0, stride, going, leg)
                x = going * t + dog.Layout(p, grown).foot("nf")[0]
                down = stride.cycle < duty
                if last and last[1] and down and last[2] < stride.cycle:
                    self.assertAlmostEqual(x, last[0], delta=0.15, msg=f"slid at {going} units a second")
                last = (x, down, stride.cycle)


class Files(unittest.TestCase):
    """What a power cut can do to a save: the file is there, but empty, cut short or full of zeros."""

    BROKEN = (b"", b'{"name": "Bis', b"\0" * 64, b"\xff\xfe\xff", b"null")

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = d.name
        self.path = os.path.join(d.name, "pet.json")

    def put(self, data, path=None):
        with open(path or self.path, "wb") as f:
            f.write(data)

    def get(self, path):
        with open(path, "rb") as f:
            return f.read()

    def test_saves_are_yours_only_old_ones_too(self):
        def mode(path):
            return stat.S_IMODE(os.stat(path).st_mode)
        files.write(self.path, {"n": 1})
        self.assertEqual(mode(self.path), 0o600)
        other = os.path.join(self.home, "notes.txt")
        for path in (self.path, self.path + ".old", other):
            self.put(b"{}", path)
            os.chmod(path, 0o644)
        files.keep_private(self.home)
        self.assertEqual([mode(self.path), mode(self.path + ".old"), mode(other)], [0o600, 0o600, 0o644])

    def test_odd_values_in_learned_and_memory_do_not_stop_the_game(self):
        beach = learned.check({"kind": "place", "name": "beach"})
        for d in ({"things": [dict(beach, learned=None)], "days": None}, {"things": [dict(beach, learned="x")], "days": {"a": "b"}}):
            files.write(os.path.join(self.home, "learned.json"), d)
            self.assertEqual(learned.Store(self.home).names("place"), ["beach"])
        files.write(os.path.join(self.home, "learned.json"), {"things": None})
        self.assertEqual(learned.Store(self.home).things, {})
        files.write(os.path.join(self.home, "memory.json"), {"personality": None, "likes": None, "dislikes": 3})
        m = mind.Memory(self.home)
        self.assertEqual((m.personality, m.likes, m.dislikes), ("", [], []))

    def test_a_damaged_file_comes_back_from_the_last_good_one(self):
        for broken in self.BROKEN:
            with self.subTest(broken=broken):
                files.write(self.path, {"n": 1})
                files.write(self.path, {"n": 2})
                self.put(broken)
                self.assertEqual(files.read(self.path), {"n": 1})

    def test_saving_over_a_damaged_file_keeps_the_good_backup(self):
        files.write(self.path, {"n": 1})
        files.write(self.path, {"n": 2})
        self.put(b"half")
        files.write(self.path, {"n": 3})
        self.assertEqual(files.read(self.path), {"n": 3})
        self.assertEqual(files.read(self.path + ".bak"), {"n": 1})
        self.assertEqual(self.get(self.path + ".damaged"), b"half")

    def test_a_missing_file_is_missing_even_with_a_backup(self):
        files.write(self.path, {"n": 1})
        files.write(self.path, {"n": 2})
        os.remove(self.path)
        with self.assertRaises(FileNotFoundError):
            files.read(self.path)

    def test_the_text_is_on_the_disk_before_it_takes_the_old_place(self):
        files.write(self.path, {"n": 1})
        order = []
        to_disk, replace = files._to_disk, os.replace
        with mock.patch.object(files, "_to_disk", lambda fd: (order.append("disk"), to_disk(fd))), \
                mock.patch.object(files.os, "replace", lambda a, b: (order.append("replace"), replace(a, b))):
            files.write(self.path, {"n": 2})
            files.write(self.path, {"n": 2})               # the same again: nothing to write
        self.assertEqual(order, ["disk", "replace"])

    def test_a_cut_at_any_step_of_a_save_leaves_a_whole_file(self):
        for step in ("_to_disk", "_keep", "os.link", "os.replace"):
            with self.subTest(step=step):
                files.write(self.path, {"n": 1})
                files.write(self.path, {"n": 2})
                with mock.patch("mypet.files." + step, side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        files.write(self.path, {"n": 3})
                self.assertEqual(files.read(self.path), {"n": 2})
                files.write(self.path, {"n": 4})           # and the next save goes through
                self.assertEqual(files.read(self.path), {"n": 4})
                self.assertEqual(files.read(self.path + ".bak"), {"n": 2})

    def test_a_disk_with_no_links_and_no_full_flush_still_saves(self):
        with mock.patch.object(files.os, "link", side_effect=OSError), \
                mock.patch.object(files.fcntl, "fcntl", side_effect=OSError):
            files.write(self.path, {"n": 1})
            files.write(self.path, {"n": 2})
        self.assertEqual(files.read(self.path), {"n": 2})
        self.assertEqual(files.read(self.path + ".bak"), {"n": 1})

    def test_the_dog_and_all_it_knows_survive_damaged_files(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
        m = mind.Memory(self.home, now=0)
        m.add("a big walk", 0, feel=0.9)
        s = settings.Settings(self.home, env={})
        st = learned.Store(self.home)
        for n in (1, 2):                                   # twice, so that each has a backup
            brain.save(p, n, self.home)
            m.said("you", f"hello {n}")
            m.save()
            st.days = {"2026-12-10": n}
            st.save()
            s.saved["learn_per_day"] = n
            s.save()
        for name in ("pet.json", "memory.json", "learned.json", "settings.json"):
            self.put(b"", os.path.join(self.home, name))
        self.assertEqual(brain.load(PLAN, 3, self.home).name, "Biscuit")
        self.assertEqual([r["what"] for r in mind.Memory(self.home, now=3).events.records], ["a big walk"])
        self.assertEqual(learned.Store(self.home).days, {"2026-12-10": 1})
        self.assertEqual(settings.Settings(self.home, env={}).get("learn_per_day"), 1)

    def test_with_no_good_copy_it_says_so_and_never_makes_a_new_dog(self):
        self.put(b"")
        with self.assertRaises(files.Damaged):
            brain.load(PLAN, 0, self.home)
        with mock.patch.dict(os.environ, MY_PET_HOME=self.home, MY_PET_LOG="0"), \
                mock.patch.object(main.sys, "stdin"), mock.patch.object(main.sys, "stdout"), \
                mock.patch("builtins.input", side_effect=AssertionError("asked for a new name")):
            with self.assertRaises(SystemExit) as e:
                main.main([])
        self.assertIn("damaged", str(e.exception))
        self.assertEqual(self.get(self.path), b"")

    def test_a_new_puppy_never_gets_the_old_dogs_backup(self):
        brain.save(brain.Pet("Old", PLAN, now=0), 1, self.home)
        brain.save(brain.Pet("Old", PLAN, now=0), 2, self.home)
        with mock.patch.dict(os.environ, MY_PET_HOME=self.home, MY_PET_LOG="0"), \
                mock.patch.object(main.sys, "stdin"), mock.patch.object(main.sys, "stdout"), \
                mock.patch("builtins.input", return_value="New"), mock.patch.object(main, "run"), \
                mock.patch("builtins.print"):
            main.main(["--new", "--no-mind"])
        self.assertEqual(files.read(self.path)["name"], "New")
        self.assertFalse(os.path.exists(self.path + ".bak"))
        self.assertEqual(files.read(self.path + ".old")["name"], "Old")
        self.assertEqual(files.read(self.path + ".old.bak")["name"], "Old")


class FirstRun(unittest.TestCase):
    """What a new person is told before they name their dog."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = d.name

    def start(self, *argv, name="New", why_not="", **env):
        said = []
        answer = {"side_effect": name} if isinstance(name, type) else {"return_value": name}
        env = {"MY_PET_HOME": self.home, "MY_PET_LOG": "0", "TERM": "xterm-256color", "TERM_PROGRAM": "ghostty",
               "TMUX": "", "MY_PET_GRAPHICS": "", "KITTY_WINDOW_ID": "", **env}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(main.sys, "stdin"), mock.patch.object(main.sys, "stdout"), \
                mock.patch.object(mind, "trouble", return_value=why_not), \
                mock.patch("builtins.input", **answer), mock.patch.object(main, "run") as run, \
                mock.patch("builtins.print", side_effect=lambda *a, **k: said.append(" ".join(a))):
            main.main(list(argv))
        return "\n".join(said), run.called

    def test_it_says_what_claude_is_for_and_what_is_sent(self):
        self.assertIn("sent to Anthropic", self.start("--new")[0])
        self.assertIn("claude auth login", self.start("--new", why_not=mind.SIGNED_OUT)[0])
        self.assertIn("isn't installed", self.start("--new", why_not=mind.NOT_FOUND)[0])
        self.assertIn("Claude is off", self.start("--new", "--no-mind")[0])
        self.assertNotIn("Claude", self.start()[0])               # the dog is here already: nothing to introduce
        for words in main.ABOUT_CLAUDE.values():
            self.assertLessEqual(max(map(len, words.split("\n"))), 88)

    def test_ghostty_is_suggested_only_where_it_would_help(self):
        self.assertNotIn("Ghostty", self.start("--new")[0])
        self.assertIn("Ghostty", self.start("--new", TERM_PROGRAM="Apple_Terminal")[0])
        self.assertNotIn("Ghostty", self.start("--new", TERM_PROGRAM="", TERM="xterm-kitty")[0])
        self.assertNotIn("Ghostty", self.start("--new", "--blocks", TERM_PROGRAM="Apple_Terminal")[0])
        self.assertNotIn("Ghostty", self.start("--new", TERM_PROGRAM="tmux", TMUX="/tmp/x,1,0")[0])
        self.assertIn("ghostty.org", main.about_ghostty(lambda n: None, lambda f: False))
        self.assertIn("You have Ghostty", main.about_ghostty(lambda n: None, lambda f: f == "/Applications/Ghostty.app"))

    def test_leaving_at_the_name_is_quiet_and_keeps_the_old_dog(self):
        for leave in (KeyboardInterrupt, EOFError):
            said, ran = self.start(name=leave)
            self.assertIn("when you are ready", said)
            self.assertFalse(ran)
            self.assertFalse(os.path.exists(os.path.join(self.home, "pet.json")))
        brain.save(brain.Pet("Old", PLAN, now=0), 1, self.home)
        self.assertFalse(self.start("--new", name=KeyboardInterrupt)[1])
        self.assertEqual(files.read(os.path.join(self.home, "pet.json"))["name"], "Old")


class Setup(unittest.TestCase):
    """./setup, with pretend programs in place of everything it could install."""

    PYTHON = 'case "$2" in *platform*) echo 3.13.1;; esac\n[ "$1" != -m ]'      # new enough; making a venv fails

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home, self.bin = d.name, os.path.join(d.name, "bin")
        os.makedirs(self.bin)
        self.did = os.path.join(self.home, "did")                 # what the pretend programs were asked
        for tool in ("dirname", "sh", "cat", "chmod"):
            os.symlink(shutil.which(tool), os.path.join(self.bin, tool))
        self.program("uname", "echo Darwin")
        for name in ("pet", "setup"):
            shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name), self.home)

    def program(self, name, script=""):
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(f'#!/bin/sh\necho "{name} $*" >> "{self.did}"\n{script}\n')
        os.chmod(path, 0o755)

    def run_it(self, *argv, answers=None, name="setup", **env):
        """Run it, with someone at the terminal giving these answers, or with nobody there."""
        import pty
        me, its = pty.openpty() if answers is not None else (None, subprocess.DEVNULL)
        try:
            if answers is not None:
                os.write(me, "".join(a + "\n" for a in answers).encode())
            r = subprocess.run([os.path.join(self.home, name), *argv], stdin=its, capture_output=True, text=True,
                               timeout=20, env={"PATH": self.bin, "HOME": self.home, "TERM": "xterm-256color",
                                                "APPLICATIONS": self.home, **env})
        finally:
            for fd in (me, its):
                if answers is not None:
                    os.close(fd)
        did = open(self.did).read().splitlines() if os.path.exists(self.did) else []
        return r, [d for d in did if not d.startswith(("uname", "python"))]

    def brew(self):
        """A pretend brew, after which what it was asked for is there."""
        script = "".join(f"""case "$*" in *"{what}") printf '%s' '#!/bin/sh\n{body}' > "{self.bin}/{prog}"
            chmod +x "{self.bin}/{prog}";; esac\n""" for what, prog, body in (
            ("install python", "python3", self.PYTHON.replace("'", "'\\''")), ("ghostty", "ghostty", ""),
            ("claude-code", "claude", "")))
        self.program("brew", script)

    def test_it_installs_what_is_agreed_to(self):
        self.brew()
        r, did = self.run_it(answers=["y", "", "y"])              # return is yes for Ghostty
        self.assertEqual(did, ["brew install python", "brew install --cask ghostty", "brew install --cask claude-code"])
        self.assertIn("✓ Python (3.13.1)", r.stdout)
        self.assertIn("✓ Ghostty", r.stdout)
        self.assertIn("✓ Claude Code", r.stdout)

    def test_no_installs_nothing(self):
        self.brew()
        r, did = self.run_it(answers=["n", "n", ""])              # return is no for Claude, which is optional
        self.assertEqual(did, [])
        self.assertEqual(r.returncode, 1)
        self.assertIn("can't come without Python", r.stderr)

    def test_with_nobody_to_ask_or_only_looking_it_installs_nothing(self):
        self.brew()
        for argv, answers in ((), None), (("--check",), ["y", "y", "y"]):
            r, did = self.run_it(*argv, answers=answers)
            self.assertEqual((did, r.returncode), ([], 1))
            self.assertIn("brew install python", r.stdout)        # but says how
        self.assertFalse(os.path.exists(os.path.join(self.home, ".venv")))

    def test_without_homebrew(self):
        self.program("curl")                                      # fetches nothing: the install comes to nothing
        self.program("open")
        self.program("bash")
        r, did = self.run_it(answers=["y", "y", "y"])
        self.assertTrue(did[0].startswith("curl -LsSf https://astral.sh/uv/install.sh"))
        self.assertIn("open https://ghostty.org/download", did)
        self.assertTrue(any("claude.ai/install.sh" in d for d in did))
        self.assertIn("That did not work", r.stdout)
        self.assertEqual(r.returncode, 1)

    def test_signed_out_of_claude_offers_to_sign_in(self):
        self.program("python3", self.PYTHON)
        self.program("claude", """[ "$2" = status ] && echo '{ "loggedIn": false, "apiProvider": "firstParty" }'""")
        _, did = self.run_it(answers=["y"], TERM_PROGRAM="ghostty")
        self.assertIn("claude auth login", did)
        os.remove(self.did)
        r, did = self.run_it("--no-mind", answers=[], TERM_PROGRAM="ghostty")     # not asked about what is not wanted
        self.assertEqual(did, [])
        self.assertNotIn("Claude", r.stdout)

    def test_a_newer_python_further_down_the_path_will_do(self):
        self.program("python3", "exit 1")
        self.program("python3.12", self.PYTHON)
        r, did = self.run_it("--check", "--blocks", "--no-mind")
        self.assertEqual((did, r.returncode), ([], 0))
        self.assertIn("✓ Python", r.stdout)

    def test_pet_runs_it_when_there_is_no_place_for_the_dog_or_a_half_made_one(self):
        self.program("python3", self.PYTHON)
        for half in (False, True):
            if half:
                py = os.path.join(self.home, ".venv", "bin", "python")
                os.makedirs(os.path.dirname(py))
                with open(py, "w") as f:                          # new enough, but Pillow never arrived
                    f.write('#!/bin/sh\ncase "$2" in *PIL*) exit 1;; esac\n')
                os.chmod(py, 0o755)
            r, _ = self.run_it("--blocks", "--no-mind", name="pet")
            self.assertIn("What your puppy needs", r.stdout)
            self.assertIn("did not finish", r.stderr)
            self.assertEqual(r.returncode, 1)


class Chippy(unittest.TestCase):
    """The little man who rarely scurries through the back of the room (chippy.py)."""

    NOON = time.mktime((2026, 12, 10, 12, 0, 0, 0, 0, -1))

    def test_he_is_rare_and_comes_at_random_times_and_ways(self):
        c, came, t = chippy.Chippy(0.0, random.Random(5)), [], 0.0
        while t < 400 * 3600:
            t += 1.0
            name = c.step(t)
            if name:
                came.append((t, name))
        gaps = [b[0] - a[0] for a, b in zip([(0.0, "")] + came, came)]
        self.assertGreaterEqual(min(gaps), chippy.AT_LEAST)
        self.assertAlmostEqual(sum(gaps) / len(gaps), chippy.AT_LEAST + chippy.MORE, delta=180)
        self.assertGreater(max(gaps), 2 * min(gaps))
        self.assertEqual({n for _, n in came}, set(chippy.VISITS))

    def test_he_waits_until_the_room_is_seen_and_does_not_come_at_once(self):
        c = chippy.Chippy(0.0, random.Random(1), soon=True)
        for t in range(0, 1000):
            self.assertIsNone(c.step(float(t), seen=False))
        came = next(t for t in range(1000, 2000) if c.step(float(t)))
        self.assertLessEqual(came - 1000, chippy.LATER[1] + 1)

    def test_every_visit_is_one_path_that_begins_and_ends_out_of_sight(self):
        for name, legs in chippy.VISITS.items():
            self.assertIn(legs[0][1], (0.0, 1.0), name)
            self.assertIn(legs[-1][2], (0.0, 1.0), name)
            for a, b in zip(legs, legs[1:]):
                self.assertEqual(a[2], b[1], name)

    def test_he_is_drawn_behind_the_dog_and_gone_afterwards(self):
        p = brain.Pet("Biscuit", PLAN, now=self.NOON, seed=3)
        p.start("sit", self.NOON, 60.0)

        def frame(w, h, view=None):
            return scene.frame(p, self.NOON + 1, 1.0, w, h, False, guest=view)
        for w, h in ((760, 260), (200, 60), (1200, 40)):
            bare = frame(w, h)
            for name in chippy.VISITS:
                for flip in (False, name != "plant"):
                    c = chippy.Chippy(0.0)
                    c.visit, c.began, c.flip = name, 0.0, flip
                    seconds = sum(leg[0] for leg in chippy.VISITS[name])
                    box = [ImageChops.difference(bare, frame(w, h, c.view(seconds * i / 12))).getbbox() for i in range(12)]
                    self.assertTrue(any(box), (name, w))
                    self.assertIsNone(box[0], (name, w))              # still out of sight as it starts
                    for b in filter(None, box):                       # and never down where the dog lives
                        self.assertLess(b[3], 0.72 * h)
                    self.assertIsNone(c.view(seconds + 0.01))

    def test_the_game_shows_him_and_the_dog_never_knows(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            lives = []
            for guest in (None, chippy.Chippy(time.monotonic() - 60, random.Random(2), soon=True)):
                p = brain.Pet("Biscuit", PLAN, now=self.NOON, seed=3)
                m = mind.Mind(mind.Memory(d), asker=lambda *a: None)
                g = main.Game(p, m.memory, m, io.BytesIO(), None, "blocks", prefs=settings.Settings(d, env={}), guest=guest)
                clock = [self.NOON]
                g.now = lambda: clock[0]
                g.save = lambda: None
                g.press(",")
                g.step(0.1)
                if guest:
                    self.assertIsNone(guest.visit)                    # not while the settings hide the room
                    guest.due = 0.0
                g.press("esc")
                for _ in range(100):
                    clock[0] += 0.1
                    g.step(0.1)
                if guest:
                    self.assertIsNotNone(guest.visit)
                lives.append((p.act.name, p.x, p.hunger, p.happy, list(p.news)))
            self.assertEqual(*lives)


class Sound(unittest.TestCase):
    """What there is to hear, and playing it through a stand-in player."""

    def setUp(self):
        self.p = brain.Pet("Biscuit", PLAN, now=0, seed=3)
        self.ears = sound.Ears()

    def listen(self, t, seconds, dt=1 / 15):
        """Live on for some seconds: [(when, sound)], and the time."""
        out, end = [], t + seconds
        while t < end:
            t += dt
            self.p.tick(t, dt)
            out += [(t, s) for s in self.ears.hear(self.p, t)]
        return out, t

    def names(self, heard):
        return [s for _, s in heard]

    def test_every_sound_is_made_soft_and_ends_quietly(self):
        for name, (_, peak) in sound.SOUNDS.items():
            for stage in range(len(brain.STAGES)):
                s = sound.make(name, stage)
                self.assertAlmostEqual(max(map(abs, s)) / 32767, peak, places=2, msg=name)
                self.assertLess(max(map(abs, s[-5:])) / 32767, 0.05, name)     # no click at the end
                self.assertLess(len(s) / sound.RATE, 3.0, name)

    def test_every_sound_the_ears_name_can_be_made(self):
        named = [s for _, s in sound.SAID] + [w[0] for w in sound.WHILE.values()]
        self.assertLessEqual(set(named), set(sound.SOUNDS))

    def test_the_ball_is_heard_at_each_bounce_softer_each_time(self):
        self.p.play(0.0)
        heard = [s for s in self.names(self.listen(0.0, 3.0)[0]) if s.startswith("bounce")]
        self.assertGreaterEqual(len(heard), 2)
        order = ["bounce-hard", "bounce", "bounce-soft"]
        self.assertEqual(heard, sorted(heard, key=order.index))

    def test_a_meal_is_poured_then_eaten(self):
        self.p.hunger = 60
        self.p.feed(0.0)
        heard = self.names(self.listen(0.0, 12.0)[0])
        self.assertEqual(heard.count("pour"), 1)
        self.assertEqual(heard.count("crunch"), 4)
        self.assertLess(heard.index("pour"), heard.index("crunch"))

    def test_speak_barks_twice_when_its_mouth_is_open(self):
        for how, stretch in (("good", 1.0), ("slow", 1.4)):
            self.p._perform({"name": "Speak", "move": "speak"}, how, 0.0)
            barks = [t for t, s in self.listen(0.0, 4.0)[0] if s == "bark"]
            self.assertEqual(len(barks), 2)
            for t, u in zip(barks, sound.BARKS_AT):
                self.assertAlmostEqual(t, brain.MOVES["speak"] * stretch * u, delta=0.1)

    def test_a_fumbled_speak_is_puzzled_and_not_a_bark(self):
        self.p._perform({"name": "Speak", "move": "speak"}, "fumble", 0.0)
        heard = self.names(self.listen(0.0, 2.5)[0])
        self.assertIn("huh", heard)
        self.assertNotIn("bark", heard)

    def test_it_snores_as_it_drops_off_and_not_all_night(self):
        self.p.energy = 10
        self.p.start("sleep", 0.0, None)
        first, t = self.listen(0.0, 30.0)
        self.assertEqual(self.names(first).count("snore"), 6)
        self.assertNotIn("snore", self.names(self.listen(t, 60.0)[0]))

    def test_a_thought_is_not_heard_and_a_sound_is_heard_once(self):
        self.p.start("sit", 0.0, 60.0)
        self.p.say("i want to bark", 0.0, thought=True)
        self.assertEqual(self.ears.hear(self.p, 0.1), [])
        self.p.say("*whine*", 0.2)
        self.assertEqual(self.ears.hear(self.p, 0.3), ["whine"])
        self.assertEqual(self.ears.hear(self.p, 0.4), [])

    def use(self, thing, do):
        """Everything heard while it does one thing with a thing in the room, as (how far into it, sound)."""
        self.setUp()
        self.p.hunger, self.p.energy = 20, 95
        self.ears.hear(self.p, 0.0)
        self.p.x = self.p.house.x(thing) - brain.REACH
        self.p.direct([step_(thing, do)], 0.0)
        t, began, out = 0.0, None, []
        while t < 40 and (began is None or self.p.act.name == "use" or self.p.house.flying):
            t += 1 / 15
            self.p.tick(t, 1 / 15)
            if began is None and self.p.act.name == "use":
                began = t
            out += [(t - (began or t), s) for s in self.ears.hear(self.p, t)]
        self.assertIsNotNone(began)
        return out

    def test_each_thing_in_the_room_is_heard(self):
        for thing, do, name, times in (("duck", "squeak", "squeak", 5), ("bone", "chew", "gnaw", 10),
                                       ("water", "drink", "lap", 4), ("rope", "shake", "growl", 2),
                                       ("blanket", "snuggle", "rustle", 2), ("box", "hide", "box", 3),
                                       ("plant", "dig", "dig", 4), ("lamp", "tug", "click", 1)):
            self.assertEqual(self.names(self.use(thing, do)), [name] * times, (thing, do))

    def test_a_tossed_toy_is_heard_as_it_lands(self):
        duck, rope = (self.names(self.use(t, "toss")) for t in ("duck", "rope"))
        self.assertEqual((duck[0], set(duck[1:])), ("squeak", {"bounce-soft"}))
        self.assertEqual((rope[0], set(rope[1:])), ("thud", {"thud-soft"}))

    def test_the_duck_squeaks_as_it_is_bitten(self):
        for at, _ in self.use("duck", "squeak")[:4]:
            mouths = [dog.thing_pose("squeak", at + d, 0.0, True)[1].mouth for d in (0.0, 0.07, 0.14)]
            self.assertIn("shut", mouths, at)

    def test_a_lamp_left_lit_yesterday_does_not_click(self):
        self.p.house.lamp = (True, "day")
        self.assertEqual(self.ears.hear(self.p, 0.1), [])

    def game(self, prefs=None):
        import io
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        m = mind.Mind(mind.Memory(d.name), asker=lambda *a: None)
        player = mock.Mock(why="")
        g = main.Game(self.p, m.memory, m, io.BytesIO(), None, "blocks",
                      prefs=settings.Settings(d.name, env={}), player=player)
        g.now = lambda: 100.0
        return g, player

    def heard_whine(self, g, player):
        player.play.reset_mock()
        self.p.say("*whine*", 100.0)
        g.listen(100.0)
        return player.play.called

    def test_m_turns_it_off_and_on_and_is_kept(self):
        g, player = self.game()
        self.assertTrue(self.heard_whine(g, player))
        g.press("m")
        player.hush.assert_called()
        self.assertFalse(self.heard_whine(g, player))
        self.assertFalse(files.read(g.prefs.path)["sound"])
        g.press("m")
        self.assertTrue(self.heard_whine(g, player))

    def test_turning_it_on_barks_once_and_turning_it_off_is_silent(self):
        g, player = self.game()
        g.press("m")
        player.play.assert_not_called()
        g.press("m")
        player.play.assert_called_once_with("bark", self.p.stage)

    def test_it_is_quiet_while_you_are_in_another_window(self):
        g, player = self.game()
        g.press("focus-out")
        player.hush.assert_called()
        self.assertFalse(self.heard_whine(g, player))
        player.play.reset_mock()
        g.press("focus-in")
        g.listen(100.0)
        self.assertNotIn(mock.call("whine", 0), player.play.mock_calls)      # what you missed stays missed
        self.assertTrue(self.heard_whine(g, player))

    def test_the_player_plays_a_real_file_and_cleans_up(self):
        started = []

        def spawn(cmd, **_):
            with open(cmd[-1], "rb") as f:
                started.append((cmd, f.read(4)))
            return mock.Mock(poll=lambda: 0)
        pl = sound.Player(env={}, find=lambda c: "/bin/" + c if c == "aplay" else None, spawn=spawn)
        pl.play("bounce")
        pl.play("bounce")                                 # again at once: dropped
        end = time.time() + 5
        while not started and time.time() < end:
            time.sleep(0.01)
        pl.close()
        self.assertFalse(pl.thread.is_alive())
        (cmd, head), = started
        self.assertEqual((cmd[:2], head), (["/bin/aplay", "-q"], b"RIFF"))
        self.assertFalse(os.path.exists(cmd[-1]))

    def test_with_nothing_to_play_it_the_game_is_just_quiet(self):
        for pl in (sound.Player(env={}, find=lambda c: None), sound.Player(env={"SSH_CONNECTION": "x"})):
            self.assertTrue(pl.why)
            pl.play("bark")
            pl.ready(0)
            self.assertIsNone(pl.thread)
            pl.close()
