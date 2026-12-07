"""Tests for my-pet. Run: .venv/bin/python -m unittest discover tests

No test calls Claude: the mind is given a stand-in that answers at once.
"""

import os
import tempfile
import time
import unittest

from mypet import brain, learned, main, mind, scene

PLAN = brain.load_plan(brain.PLAN_FILE)


def run_act(p, t, limit=60.0, dt=0.1):
    """Tick until the current act is over (or limit seconds pass); returns the time."""
    end = t + limit
    first = p.act
    while p.act is first and t < end:
        t += dt
        p.tick(t, dt)
    return t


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

    def test_a_dream_is_written_down_and_done(self):
        p = self.pet(20)
        m = self.mind(p, {"want": "wander", "trick": "", "own": "", "dream": "dig in the rug",
                          "thought": "smells like a bone", "remember": ""}, DIG)
        m.next_think = 0
        m.step(p, 1)
        TestMind.settle(self, m, p, 1)
        self.assertEqual(self.calls, [False, True])
        self.assertIsNotNone(p.learned.find("dig"))
        self.assertIn(p.act.name, ("go-do", "do"))
        self.assertTrue(any("taught themself" in n for n in p.news))
        self.assertEqual(p.learned.left_today(1), learned.PER_DAY - 1)
        happy = p.happy
        run_act(p, 1, limit=40)
        self.assertGreater(p.happy, happy)

    def test_offering_a_new_place_goes_there(self):
        p = self.pet(21)
        m = self.mind(p, {"intent": "walk", "trick": "", "want": "none", "own": "", "dream": "go to the beach",
                          "sound": "woof!", "thought": "sand!", "remember": ""}, BEACH)     # as Haiku answered
        m.hear(p, "want to go to the beach?", 0)
        TestMind.settle(self, m, p, 1)
        self.assertEqual(p.act.name, "visit")
        im = scene.frame(p, 3, 3, 400, 200, False)
        self.assertEqual(im.size, (400, 200))
        run_act(p, 1, limit=40)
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
        m.next_think = 0
        m.step(p, 0)
        TestMind.settle(self, m, p, 0)
        self.assertEqual(self.calls, [False])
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


class Keys(unittest.TestCase):
    def test_keys_and_clicks(self):
        self.assertEqual(main.keys(b"f\x1b[C\r\x7f\x1b"), ["f", "right", "enter", "backspace", "esc"])
        self.assertEqual(main.keys(b"\x1b[<0;10;5M\x1b[<0;10;5m"), [("click", 9, 4)])


if __name__ == "__main__":
    unittest.main()
