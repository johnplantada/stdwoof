"""Tests for my-pet. Run: .venv/bin/python -m unittest discover tests

No test calls Claude: the mind is given a stand-in that answers at once.
"""

import os
import tempfile
import time
import unittest

import json
import stat

from PIL import ImageChops

from mypet import brain, canine, journal, learned, main, mind, scene, settings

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
        asked.append({id(mind.WANT_SCHEMA): "want", id(mind.CHAT_SCHEMA): "chat",
                      id(mind.REFLECT_SCHEMA): "reflect"}.get(id(schema), "learn"))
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

    def test_rest_between_sessions(self):
        self.assertTrue(self.p.train(0))
        t = run_act(self.p, 0)
        self.assertFalse(self.p.train(t))
        self.assertIn("resting", self.p.news[-1])
        self.assertTrue(self.p.train(PLAN.rest_s + 1))

    def test_sessions_raise_the_level_and_open_tricks(self):
        t = 0.0
        for _ in range(sum(PLAN.get("Sit")["sessions"][:2])):
            self.p.hunger, self.p.energy = 30, 90
            self.assertTrue(self.p.train(t))
            t = run_act(self.p, t) + PLAN.rest_s + 1
        self.assertEqual(self.p.level("Sit"), 2)
        self.assertIn("Down", self.p.open_tricks())
        self.assertIn("New trick to train: Down.", self.p.news)

    def test_first_session_is_a_fumble(self):
        self.p.train(0)
        self.assertEqual(self.p.act.data["how"], "fumble")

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
            p.training = {"Sit": {"level": 1, "progress": 2}}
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

    def test_chat_asking_for_a_known_trick_does_it(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=6)
        p.training["Sit"] = {"level": 2, "progress": 0}
        m = self.mind({"intent": "train", "trick": "Sit", "want": "sit", "sound": "*plops down*",
                       "thought": "bottom down", "remember": ""})
        m.hear(p, "sit!", 0)
        self.assertEqual(p.act.name, "listen")
        self.settle(m, p, 1)
        self.assertEqual(p.act.name, "trick")
        self.assertEqual(p.act.data["move"], "sit")
        self.assertEqual(p.bubble[0], "*plops down*")

    def test_chat_offering_a_walk_starts_it(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=7)
        m = self.mind({"intent": "walk", "trick": "", "want": "none", "sound": "yip!", "thought": "walk!",
                       "remember": "loves the word walk"})
        m.hear(p, "walkies?", 0)
        self.settle(m, p, 1)
        self.assertEqual(p.act.name, "walk")
        self.assertIn("loves the word walk", m.memory.recent())

    def test_unknown_want_and_trick_are_made_safe(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=8)
        p.intend("fly to the moon", "Backflip", "wheee", 0)
        self.assertEqual(p.act.name, "wander")

    def test_a_starving_dog_begs_whatever_the_mind_says(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=9)
        p.hunger = 95
        p.intend("zoomies", "", "zoom", 0)
        self.assertEqual(p.act.name, "go-beg")

    def test_a_failing_mind_gives_up_and_says_why(self):
        def broken(*a):
            raise RuntimeError("not logged in")
        p = brain.Pet("Biscuit", PLAN, now=0, seed=10)
        m = mind.Mind(mind.Memory(tempfile.mkdtemp()), asker=broken)
        for i in range(3):
            m.hear(p, "hello", i)
            self.settle(m, p, i)
        self.assertEqual(m.state, "absent")
        self.assertIn("not logged in", m.reason)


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
        m = self.mind(p, {"want": "wander", "trick": "", "own": "", "dream": "dig in the rug",
                          "thought": "smells like a bone", "remember": ""}, DIG)
        m._start = lambda *a: m._run(*a)                    # answers at once, on this thread
        p.canine.next_idle = 0
        t = live(p, m, 0, 3)
        self.assertEqual(self.calls, [False])               # wished it, but nothing learned awake
        self.assertEqual(m.wish, "dig in the rug")
        m.own = False                                       # no more wishes while we watch it nap
        t = live(p, m, t, 400, until=lambda: p.asleep())
        self.assertTrue(p.asleep())
        t = live(p, m, t, 400, until=lambda: p.act.name in ("go-do", "do"))
        self.assertEqual(self.calls, [False, True])         # worked out once, in the nap
        self.assertIsNotNone(p.learned.find("dig"))
        self.assertIn(p.act.name, ("go-do", "do"))
        self.assertTrue(any("taught themself" in n for n in p.news))
        self.assertEqual(p.learned.left_today(t), learned.PER_DAY - 1)

    def test_offering_a_new_place_goes_there_after_a_nap(self):
        p = self.pet(21)
        m = self.mind(p, {"intent": "walk", "trick": "", "want": "none", "own": "", "dream": "go to the beach",
                          "sound": "woof!", "thought": "sand!", "remember": ""}, BEACH)     # as Haiku answered
        m._start = lambda *a: m._run(*a)
        m.own = False
        m.hear(p, "want to go to the beach?", 0)
        t = live(p, m, 0, 2)
        self.assertNotEqual(p.act.name, "walk")             # it waits for the beach, not the park
        t = live(p, m, t, 600, until=lambda: p.act.name == "visit")
        self.assertEqual(p.act.name, "visit")
        im = scene.frame(p, 3, 3, 400, 200, False)
        self.assertEqual(im.size, (400, 200))
        run_act(p, t, limit=40)
        self.assertNotEqual(p.act.name, "visit")
        self.assertTrue(any("Back from the beach" in n for n in p.news))

    def test_asking_for_something_learned_does_it_without_learning_again(self):
        p = self.pet(22)
        p.learned.add(learned.check(DIG), 0)
        m = self.mind(p, {"intent": "none", "trick": "", "want": "none", "own": "dig", "dream": "",
                          "sound": "!", "thought": "dig time", "remember": ""}, DIG)
        m.hear(p, "dig!", 0)
        TestMind.settle(self, m, p, 1)
        self.assertEqual(self.calls, [False])
        self.assertIn(p.act.name, ("go-do", "do"))

    def test_no_more_dreams_once_the_day_is_spent(self):
        p = self.pet(23)
        p.learned.days = {learned.day(0): learned.PER_DAY}
        m = self.mind(p, {"want": "sit", "trick": "", "own": "", "dream": "fly a kite", "thought": "kite",
                          "remember": ""}, DIG)
        m._start = lambda *a: m._run(*a)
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
            c.passed(self.DAY, stage)
            t += self.DAY
        return c

    def test_the_breed_as_it_comes_changes_nothing(self):
        c = canine.Canine(canine.BERNESE, 0)
        self.assertEqual(set(c.traits.values()), {0.5})
        self.assertEqual([c.lean(k, 1.5) for k in c.traits], [1.0] * 4)
        self.assertEqual(c.words(), canine.BERNESE.words)
        self.assertAlmostEqual(c.stir("play", 0), canine.STIR["play"] * canine.BERNESE.reactivity)

    def test_a_puppy_played_with_grows_playful_and_one_left_alone_grows_clingy(self):
        played = self.days(canine.Canine(canine.BERNESE, 0), 14, 0, play=3, food=2, touch=3)
        alone = self.days(canine.Canine(canine.BERNESE, 0), 21, 0)
        self.assertGreater(played.traits["playful"], canine.HIGH)
        self.assertLess(alone.traits["playful"], canine.LOW)
        self.assertGreater(alone.traits["clingy"], canine.HIGH)
        self.assertLess(played.traits["clingy"], alone.traits["clingy"] - 0.2)
        self.assertIn("playful", [k for k, _, _ in played.became()])
        self.assertEqual(played.became(), [])                     # said once, not again
        self.assertIn("more playful than most", played.words())
        self.assertEqual({k for k, _, _ in alone.became()}, {"playful", "curious", "steady", "clingy"})
        self.assertIn("clingy", alone.words())

    def test_a_grown_dog_changes_more_slowly_than_a_puppy(self):
        pup = self.days(canine.Canine(canine.BERNESE, 0), 5, 0, walk=2)
        old = self.days(canine.Canine(canine.BERNESE, 0), 5, 2, walk=2)
        self.assertGreater(pup.traits["curious"], old.traits["curious"])
        self.assertGreater(old.traits["curious"], 0.5)

    def test_petting_it_over_and_over_counts_for_little(self):
        spaced, spammed = canine.Canine(canine.BERNESE, 0), canine.Canine(canine.BERNESE, 0)
        for i in range(40):
            spaced.stir("touch", i * 600.0, 0)
            spammed.stir("touch", i * 1.0, 0)
        self.assertGreater(spaced.traits["steady"], 0.6)
        self.assertLess(spammed.traits["steady"], 0.53)

    def test_traits_scale_feelings_and_stirring_within_bounds(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=7)
        base = p.canine.feelings(p, 0)
        p.canine.traits.update(playful=1.0, steady=1.0)
        self.assertAlmostEqual(p.canine.feelings(p, 0)["play"], base["play"] * canine.FEEL)
        self.assertAlmostEqual(p.canine.stir("walk", 0, 2, person=False),
                               canine.STIR["walk"] * canine.BERNESE.reactivity / canine.STIRS)
        for extreme in (0.0, 1.0):                                # however far it drifts, they stay in [0, 1]
            c = canine.Canine(canine.BERNESE, 0, kept={"traits": dict.fromkeys(canine.DRIFT, extreme)})
            self.days(c, 30, 0, play=20, walk=20, train=20, touch=20)
            self.assertTrue(all(0.0 <= v <= 1.0 for v in c.traits.values()))

    def test_the_dog_says_so_once_and_it_is_kept_with_the_dog(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=8)
        t = 0.0
        for _ in range(14):
            for _ in range(3):
                t += 3600
                p.energy, p.hunger = 90, 30
                p.play(t)
                p.act = brain.Act("idle", t, 1.0)
            p.away(18 * brain.HOUR)
        self.assertEqual(p.canine.nature().split(" · ")[0], f"playful {round(p.canine.traits['playful'] * 100)}")
        said = [n for n in p.news if "has become" in n]
        self.assertEqual(said.count("Biscuit has become more playful than most."), 1)
        d = json.loads(json.dumps(p.to_dict(t)))
        q = brain.Pet.from_dict(d, PLAN, t)
        self.assertAlmostEqual(q.canine.traits["playful"], p.canine.traits["playful"], places=5)
        self.assertEqual(q.canine.marked, p.canine.marked)
        self.assertNotIn("has become", " ".join(q.news))          # loading it does not say it again
        day, month = (brain.Pet.from_dict(dict(d, last_seen=t - gone), PLAN, t).canine.traits
                      for gone in (86400, 30 * 86400))
        self.assertLess(month["playful"], day["playful"] - 0.1)   # a month away changes it more than a day
        self.assertGreater(month["clingy"], day["clingy"] + 0.1)
        del d["nature"]                                           # a dog saved before drift is the breed as it comes
        self.assertEqual(brain.Pet.from_dict(d, PLAN, t).canine.traits["playful"], 0.5)
        d["nature"] = {"traits": {"playful": "nan", "clingy": 7}, "marked": {"playful": 9}}
        r = brain.Pet.from_dict(d, PLAN, t).canine
        self.assertEqual((r.traits["playful"], r.traits["clingy"], r.marked["playful"]), (0.5, 1.0, 0))


class LowerBrain(unittest.TestCase):
    """When the dog thinks: its lower brain (canine.py) decides, with a Bernese temperament."""

    BUSY_MIND = {"want": "zoomies", "trick": "", "own": "", "dream": "", "thought": "zoom", "remember": "zoomed!"}

    def grown(self, seed):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=seed)
        p.growth = 120
        return p

    def test_its_own_doings_never_set_off_a_chain_of_thoughts(self):
        # Every thought starts zoomies and leaves a memory: before, that made the next thought come
        # 2 seconds later, forever. Now, with no one there, thoughts come every few minutes at most.
        p = self.grown(40)
        m, asked = counting_mind(tempfile.mkdtemp(), self.BUSY_MIND)
        p.canine.next_idle = 1e9          # stop idle thoughts: only a stir may start one
        p.canine.awake_since = p.canine.last_you = 0
        live(p, m, 0, 600)
        self.assertEqual(asked, [])
        p.canine.next_idle = 0
        live(p, m, 600, 1200)
        self.assertLessEqual(asked.count("want"), 1200 / canine.BERNESE.idle[0] + 1)

    def test_a_stir_from_you_brings_a_thought_soon_but_not_twice_in_a_row(self):
        p = self.grown(41)
        m, asked = counting_mind(tempfile.mkdtemp(), self.BUSY_MIND)
        p.canine.next_idle = 1e9
        p.walk(0)
        live(p, m, 0, 30)
        self.assertEqual(asked, ["want"])         # one thought, a couple of seconds after the walk began
        p.play(30)                        # within its gap: it waits
        live(p, m, 30, 9)
        self.assertEqual(asked, ["want"])
        live(p, m, 39, 10)
        self.assertEqual(asked, ["want", "want"])

    def test_the_same_touch_again_and_again_stirs_it_less(self):
        c = canine.Canine(canine.BERNESE, 0)
        first = c.stir("touch", 0)
        again = [c.stir("touch", t) for t in (5, 10, 15)]
        self.assertLess(again[-1], first / 4)
        fresh = first / c.lean("steady", canine.STIRS)       # the petting has made it a touch steadier
        self.assertAlmostEqual(c.stir("touch", 200), fresh)
        self.assertLess(fresh, first)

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
        self.assertLessEqual(asked.count("want"), mind.PER_HOUR)

    def test_left_alone_it_naps_and_has_no_thoughts_asleep(self):
        p = self.grown(43)
        p.hunger, p.energy = 20, 90
        m, asked = counting_mind(tempfile.mkdtemp(), {"want": "lie-down", "trick": "", "own": "", "dream": "",
                                                      "thought": "", "remember": ""})
        t = live(p, m, 0, 3600, until=lambda: p.asleep())
        self.assertTrue(p.asleep())
        self.assertGreaterEqual(t, canine.BERNESE.awake[0] * 60)
        before = len(asked)
        t = live(p, m, t, 600)
        self.assertTrue(p.asleep())
        self.assertEqual(asked[before:].count("want"), 0)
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


class Drawing(unittest.TestCase):
    def test_every_act_and_trick_draws_quickly(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=11)
        names = ["idle", "wander", "sit", "lie", "sleep", "stretch", "eat", "sniff", "happy", "sad", "walk",
                 "listen", "watch", "invite", "sulk", "zoomies"]
        worst = 0.0
        for grown in (0.0, 1.0):
            p.growth = grown * 120
            for n in names:
                p.act = brain.Act(n, 0, 5.0)
                t0 = time.perf_counter()
                im = scene.frame(p, 1.0, 1.0, 712, 190, n in ("wander", "zoomies"))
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
        m.answers.put(("chat", {"intent": "walk", "sound": "woof", "thought": "walk!", "remember": "",
                                "trick": "", "want": "none", "own": "", "dream": ""}, None))
        m.step(p, 100.0)
        m.asked["want"] = time.time()
        m.answers.put(("want", None, "Claude took too long"))
        m.step(p, 101.0)
        kinds = [k for _, k, _ in p.log]
        self.assertEqual(kinds[:3], ["you", "mind", "mind"])
        self.assertIn("intent walk", p.log[2][2])
        self.assertIn("error", kinds)
        lines = g.panel_lines(8, 40)
        self.assertLessEqual(len(lines), 8)
        self.assertTrue(all(main.visible(x) <= 40 for x in lines))

    def test_clicking_the_name_shows_who_it_is(self):
        g, _ = self.game()
        g.click(2, 0)
        self.assertTrue(g.show_who)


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
        for _ in range(3):                                # back to the name, then round past the panel to the mind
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


class Keys(unittest.TestCase):
    def test_keys_and_clicks(self):
        self.assertEqual(main.keys(b"f\x1b[C\r\x7f\x1b"), ["f", "right", "enter", "backspace", "esc"])
        self.assertEqual(main.keys(b"\x1b[A\x1b[B,"), ["up", "down", ","])
        self.assertEqual(main.keys(b"\x1b[<0;10;5M\x1b[<0;10;5m"), [("click", 9, 4)])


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

    def test_a_chat_is_written_down_whole(self):
        p = brain.Pet("Biscuit", PLAN, now=0, seed=31)
        answer = {"intent": "play", "trick": "", "want": "none", "own": "", "dream": "", "sound": "yip!",
                  "thought": "ball!", "remember": "my person likes the ball"}
        m = mind.Mind(mind.Memory(self.home), asker=lambda *a: answer)
        m._start = lambda *a: m._run(*a)
        m.hear(p, "want to play ball?", 0)
        m.step(p, 1)
        got = self.lines()
        kinds = [g["kind"] for g in got]
        for kind in ("you.said", "stir", "claude.request", "claude.response", "decide", "memory", "act"):
            self.assertIn(kind, kinds)
        ask = next(g for g in got if g["kind"] == "claude.request")
        self.assertIn("want to play ball?", ask["prompt"])
        self.assertIn("You are the mind of Biscuit", ask["system"])
        self.assertEqual(ask["schema"], mind.CHAT_SCHEMA)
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
        self.assertEqual(mind.ask("who you are", "what next?", mind.WANT_SCHEMA, binary=fake), {"want": "nap"})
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
