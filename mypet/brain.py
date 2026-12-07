"""The pet's mind: its needs, what it is doing, where it is, and how far its training has got.

Nothing here draws or reads keys. The screen asks the Pet what it is doing (pet.act) and where it is
(pet.x), and tells it what its person did (feed, play, walk, train ...). Time is always passed in, so
the tests can run a week of a dog's life in a moment.
"""

import json
import os
import random
import time
import tomllib

from . import canine, journal

# ------------------------------------------------------------------ growing ----

STAGES = (("puppy", 0), ("young dog", 40), ("grown dog", 120))
GROW_PER_DAY = 18.0        # the most it grows in one day, however much it is played with: a puppy takes
                           # about a week to grow up, and a young dog comes after two or three days
STAGE_NAMES = [s for s, _ in STAGES]


def stage_of(growth):
    return max(i for i, (_, need) in enumerate(STAGES) if growth >= need)


# ----------------------------------------------------------- the training plan ----

# Every animation a trick may name, and how long it plays when done well.
MOVES = {"sit": 2.6, "down": 3.0, "paw": 2.8, "spin": 2.2, "speak": 2.4, "jump": 1.8, "bow": 2.6, "beg": 3.0,
         "roll-over": 3.4, "high-five": 2.8, "play-dead": 4.2}
LEVEL_NAMES = ("new", "trying", "getting it", "knows it", "mastered")
OPENS_AT = 2                   # the level a trick must reach before the tricks after it open


def level_name(level, top):
    return "mastered" if level >= top else LEVEL_NAMES[min(level, len(LEVEL_NAMES) - 2)]


class Plan:
    def __init__(self, tricks, rest_s=240.0, min_energy=20.0, max_hunger=80.0):
        self.tricks, self.rest_s, self.min_energy, self.max_hunger = tricks, rest_s, min_energy, max_hunger

    def get(self, name):
        return next((t for t in self.tricks if t["name"] == name), None)


def load_plan(path):
    """Read a plan file. A mistake in it is a ValueError saying what is wrong, in words."""
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    rest = raw.get("rest", {})
    tricks, names = [], set()
    for i, t in enumerate(raw.get("trick", []), 1):
        name = t.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"trick {i} in {path} has no name")
        if name in names:
            raise ValueError(f"two tricks in {path} are called {name!r}")
        if t.get("move") not in MOVES:
            raise ValueError(f"{name!r}: move must be one of {', '.join(MOVES)}")
        if t.get("stage", "puppy") not in STAGE_NAMES:
            raise ValueError(f"{name!r}: stage must be one of {', '.join(STAGE_NAMES)}")
        s = t.get("sessions")
        if not isinstance(s, list) or not s or not all(isinstance(n, int) and n > 0 for n in s):
            raise ValueError(f"{name!r}: sessions must be a list of whole numbers above 0, such as [2, 3, 4]")
        if t.get("after") is not None and t["after"] not in names:
            raise ValueError(f"{name!r} comes after {t['after']!r}, which is not a trick above it in the plan")
        names.add(name)
        tricks.append({"name": name, "move": t["move"], "stage": STAGE_NAMES.index(t.get("stage", "puppy")),
                       "after": t.get("after"), "sessions": list(s)})
    if not tricks:
        raise ValueError(f"{path} has no tricks in it")
    return Plan(tricks, float(rest.get("minutes", 4)) * 60, float(rest.get("min_energy", 20)),
                float(rest.get("max_hunger", 80)))


PLAN_FILE = os.path.join(os.path.dirname(__file__), "plan.toml")

# ----------------------------------------------------------------- the needs ----

HOUR = 3600.0
HUNGER_PER_S = 100 / (7 * HOUR)        # full to starving in about seven hours
TIRE_PER_S = 100 / (12 * HOUR)
REST_PER_S = 100 / (1.5 * HOUR)
GLOOM_PER_S = 100 / (10 * HOUR)
AWAY_CAP = 18 * HOUR                   # time away counts for no more than this

BOWL_X, BED_X, WINDOW_X, YOU_X = 0.08, 0.27, 0.62, 0.93  # where things are, as a share of the room's width
# What the dog is doing when it is busy with something its person started: a want from its mind waits.
BUSY = {"trick", "eat", "go-eat", "fetch", "walk", "go-bed", "stretch", "sniff-bowl", "sleep", "do", "go-do", "visit"}
OUT = ("walk", "visit")                # away from the room: out for a walk, or at a place it taught itself
# Where a learned ability can start: a share of the room's width.
SPOTS = {"bowl": BOWL_X + 0.06, "bed": BED_X, "window": WINDOW_X, "you": YOU_X - 0.1, "middle": 0.5,
         "far-left": 0.12, "far-right": 0.85}
WANTS = ("nap", "wander", "sniff", "sit", "lie-down", "watch-window", "invite-play", "beg-food", "cuddle",
         "show-off", "sulk", "zoomies")


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


class Act:
    """What the pet is doing now: a name, when it began, how long it lasts, and anything it needs."""

    def __init__(self, name, now, seconds, **data):
        self.name, self.t0, self.seconds, self.data = name, now, seconds, data

    def age(self, now):
        return now - self.t0

    def done(self, now):
        return self.seconds is not None and now - self.t0 >= self.seconds

    def __repr__(self):
        return f"Act({self.name!r}, {self.seconds}, {self.data})"


class Pet:
    def __init__(self, name, plan, now=None, seed=None):
        now = time.time() if now is None else now
        self.name, self.plan = name, plan
        self.born = now
        self.seed = random.randrange(1 << 30) if seed is None else seed
        self.growth = 0.0
        self.grew = ["", 0.0]          # [the day, how much it has grown that day]
        self.hunger, self.energy, self.happy = 30.0, 90.0, 70.0
        self.training = {}             # trick name -> {"level": n, "progress": sessions toward the next}
        self.rest_until = 0.0
        self.stats = {"meals": 0, "plays": 0, "walks": 0, "sessions": 0}
        self.rng = random.Random(self.seed ^ int(now))
        self.x, self.face, self.to = 0.5, 1, None
        self.act = Act("idle", now, 2.0)
        self.bubble = None             # (words, from, until, a thought rather than a sound)
        self.news = []                 # lines for the screen, oldest first
        self.log = []                  # (wall time, kind, words): thoughts and what the mind did, for the side panel
        self.events = []               # what happened, for its mind to hear about
        self.intent = None             # what its mind wants to do, once it is free
        self.learned = None            # learned.Store: what it has taught itself, set by whoever opens it
        self.later = None              # a thought to show once the sound before it has been heard
        self.last_pet = 0.0
        self.ball = None               # (x, height) of the ball while it is on the floor or in the air
        self.focus = None              # the trick the Train key trains
        self.canine = canine.Canine(canine.BERNESE, now, random.Random(self.seed))   # below words
        self.nap_until = None          # when a daytime nap ends; None for a night's sleep
        self._opened = set(self.open_tricks())
        self.refocus()

    # ----------------------------------------------------------- what it is ----

    @property
    def stage(self):
        return stage_of(self.growth)

    @property
    def stage_name(self):
        return STAGES[self.stage][0]

    def grown(self):
        """0 for a new puppy, 1 when grown."""
        return min(1.0, self.growth / STAGES[-1][1])

    def days_old(self, now):
        return int((now - self.born) // 86400)

    def mood(self):
        if self.act.name == "sleep":
            return "asleep"
        if self.hunger > 80:
            return "starving"
        if self.energy < 15:
            return "worn out"
        if self.happy < 25:
            return "lonely"
        if self.hunger > 60:
            return "hungry"
        if self.happy > 80:
            return "delighted"
        return "content"

    # ---------------------------------------------------------- training ----

    def level(self, name):
        return self.training.get(name, {}).get("level", 0)

    def progress(self, name):
        return self.training.get(name, {}).get("progress", 0)

    def top(self, trick):
        return len(trick["sessions"])

    def is_open(self, trick):
        return trick["stage"] <= self.stage and (trick["after"] is None or self.level(trick["after"]) >= OPENS_AT)

    def open_tricks(self):
        return [t["name"] for t in self.plan.tricks if self.is_open(t)]

    def refocus(self):
        """Point the Train key at the first open trick not yet mastered, if the focus has nothing left."""
        t = self.plan.get(self.focus) if self.focus else None
        if t and self.is_open(t) and self.level(t["name"]) < self.top(t):
            return
        for t in self.plan.tricks:
            if self.is_open(t) and self.level(t["name"]) < self.top(t):
                self.focus = t["name"]
                return
        opened = self.open_tricks()
        self.focus = opened[0] if opened else None

    def choose_trick(self, step):
        opened = self.open_tricks()
        if not opened:
            return
        i = opened.index(self.focus) if self.focus in opened else 0
        self.focus = opened[(i + step) % len(opened)]

    def rest_left(self, now):
        return max(0.0, self.rest_until - now)

    def why_not_train(self, now):
        """Why a session cannot start now, in words, or None if it can."""
        if self.focus is None:
            return "There is nothing to train yet."
        t = self.plan.get(self.focus)
        if self.level(t["name"]) >= self.top(t):
            return f"{self.name} has mastered {t['name']}. Pick another trick with ← →."
        if self.act.name in ("sleep", "go-bed"):
            return f"{self.name} is asleep."
        if self.act.name in ("trick", "fetch", "eat", "go-eat", "do", "go-do") + OUT:
            return f"{self.name} is busy."
        if self.hunger > self.plan.max_hunger:
            return f"{self.name} is too hungry to train. Feed first."
        if self.energy < self.plan.min_energy:
            return f"{self.name} is too tired to train. Let them sleep."
        left = self.rest_left(now)
        if left > 0:
            return f"{self.name} is resting. Next session in {clock(left)}."
        return None

    def train(self, now):
        """One training session of the trick in focus. The session counts the moment it starts."""
        why = self.why_not_train(now)
        if why:
            self.tell(why)
            return False
        t = self.plan.get(self.focus)
        rec = self.training.setdefault(t["name"], {"level": 0, "progress": 0})
        level, top = rec["level"], self.top(t)
        how = ("fumble", "slow", "good", "good")[min(level, 3)]
        rec["progress"] += 1
        self.stats["sessions"] += 1
        news = f"{t['name']}: session {rec['progress']} of {t['sessions'][level]} toward level {level + 1}."
        if rec["progress"] >= t["sessions"][level]:
            rec["level"], rec["progress"] = level + 1, 0
            news = (f"{self.name} mastered {t['name']}!" if rec["level"] >= top
                    else f"{t['name']} is now level {rec['level']} ({level_name(rec['level'], top)}).")
        self.rest_until = now + self.plan.rest_s
        self.stir("train", now)
        self.energy = clamp(self.energy - 6)
        self.hunger = clamp(self.hunger + 3)
        self.happy = clamp(self.happy + 3)
        self.grow(1.5, now)
        self._perform(t, how, now, news=news, lesson=True)
        return True

    def show_off(self, name, now):
        """Do a trick it already knows, for fun. No rest needed, and it counts for nothing."""
        t = self.plan.get(name)
        if not t or self.level(name) < OPENS_AT:
            return False
        if self.act.name in ("sleep", "go-bed", "trick", "fetch", "eat", "go-eat", "do", "go-do") + OUT:
            self.tell(f"{self.name} is busy." if self.act.name not in ("sleep", "go-bed") else f"{self.name} is asleep.")
            return False
        self._perform(t, "great" if self.level(name) >= self.top(t) else "good", now)
        return True

    def _perform(self, t, how, now, news=None, lesson=False):
        secs = MOVES[t["move"]] * {"fumble": 1.0, "slow": 1.4, "good": 1.0, "great": 1.0}[how]
        secs += {"fumble": 1.6, "great": 1.0}.get(how, 0.4)
        self.to = None
        self.face = 1
        self.start("trick", now, secs, move=t["move"], how=how, news=news, lesson=lesson)
        if how == "fumble":
            self.say("?", now + MOVES[t["move"]] * 0.45, 1.6)
        elif t["move"] == "speak":
            self.say("Woof!", now, 1.8)

    def _trick(self, now):
        if self.act.done(now):
            news = self.act.data.get("news")
            if news:
                self.tell(news)
            self._check_opened()
            self.refocus()
            self.start("happy", now, 1.4)

    # -------------------------------------------------------------- doing ----

    def start(self, name, now, seconds, **data):
        self.act = Act(name, now, seconds, **data)
        if journal.on():
            shown = {k: (v.get("name") if k == "thing" and isinstance(v, dict) else v) for k, v in data.items()}
            journal.write("act", name=name, seconds=seconds, x=round(self.x, 3), **({"with": shown} if shown else {}))
        return self.act

    def say(self, words, now, seconds=2.5, thought=False):
        self.bubble = (words, now, now + seconds, thought)
        if thought:
            self.jot("thinks", words)

    def tell(self, line):
        self.news.append(line)
        del self.news[:-20]
        self.note(line)
        self.jot("news", line)

    def jot(self, kind, words):
        """A line for the side panel: thinks, says, news, you, mind or error. Kept only while it runs."""
        self.log.append((time.time(), kind, " ".join(str(words).split())))
        journal.write("screen." + kind, words=self.log[-1][2])
        del self.log[:-200]

    def note(self, line):
        self.events.append(line)
        del self.events[:-12]

    def stir(self, kind, now):
        """Its person did something with it. Only this, never its own doings, stirs it to think."""
        self.canine.stir(kind, now, self.stage)
        self.drifted()

    def drifted(self):
        """Say so when how it has been lived with has made it a different dog."""
        for trait, value, words in self.canine.became():
            journal.write("drift", trait=trait, value=round(value, 3), became=words, traits=self.canine.keep()["traits"])
            self.tell(f"{self.name} has become {words}.")

    # ------------------------------------------------------------ its mind ----

    def intend(self, want, trick, thought, now, learned=""):
        """Its mind has decided what it wants. The body does it now, or once it is free; a need that
        cannot wait wins over whatever the mind said. learned names something it taught itself."""
        if self.asleep():
            return
        asked = want
        thing = self.learned.find(learned) if self.learned and learned else None
        if thing:
            want, trick = "learned", thing["name"]
        if self.hunger > 85:
            want = "beg-food"
        elif self.energy < 15:
            want = "nap"
        if want not in WANTS and want != "learned":
            want = "wander"
        journal.write("decide", asked=asked, does=want, trick=trick, thought=thought,
                      why=("too hungry to do anything else" if self.hunger > 85 else "too tired to do anything else"
                           if self.energy < 15 else "") if want != asked and not thing else "",
                      when="once it is free" if self.act.name in BUSY else "now")
        if thought:
            self.say(thought.strip().rstrip("."), now, 4.5, thought=True)
        if self.act.name in BUSY:
            self.intent = (want, trick)
            return
        self.want(want, trick, now)

    def listen(self, now):
        """You are talking to it: it stops, sits and tilts its head while it works out what you mean."""
        self.wake(now)
        self.stir("talk", now)
        if self.act.name not in BUSY:
            self.to = None
            self.start("listen", now, 8.0)
        self.say("…", now, 8.0)

    def react_puzzled(self, now):
        if self.act.name not in BUSY:
            self.start("listen", now, 2.0)
        self.say("?", now, 2.0)

    def answer(self, intent, trick, want, sound, thought, now, learned=""):
        """What it made of what you said: a sound, a thought, and maybe something it does about it."""
        if sound:
            self.say(sound, now, 2.0)
            if thought:
                self.later = (thought.rstrip("."), now + 2.0)
        elif thought:
            self.say(thought.rstrip("."), now, 4.5, thought=True)
        else:
            self.bubble = None
        journal.write("decide", to="what you said", intent=intent, trick=trick, want=want, own=learned, sound=sound,
                      thought=thought)
        self.tell(f"{self.name}: {sound}  ({thought})" if sound else f"{self.name}: ({thought})")
        if self.act.name == "listen":
            self.start("idle", now, 1.0)
        name = next((t["name"] for t in self.plan.tricks
                     if t["name"].lower() == trick.strip().lower() and self.level(t["name"]) >= OPENS_AT), None)
        if name:
            self.show_off(name, now)
            return
        thing = self.learned.find(learned) if self.learned and learned else None
        if thing:
            self.intent = None
            if self.act.name in BUSY:
                self.intent = ("learned", thing["name"])
            else:
                self.do_learned(thing, now)
            return
        acts = {"feed": self.feed, "play": self.play, "walk": self.walk, "sleep": self.sleep, "pet": self.pet,
                "train": self.train}
        if intent in acts:
            acts[intent](now)
            return
        if want in WANTS:
            self.intent = None
            if self.act.name in BUSY:
                self.intent = (want, "")
            else:
                self.want(want, "", now)

    def want(self, want, trick, now):
        self.intent = None
        r = self.rng
        if want == "learned":
            thing = self.learned.find(trick) if self.learned else None
            if thing:
                self.do_learned(thing, now)
            else:
                self.want("wander", "", now)
        elif want == "nap":
            if self.energy < 80:
                self.sleep(now)
            else:
                self.start("lie", now, 8.0)
        elif want == "wander":
            self.to = r.uniform(0.12, 0.8)
            self.start("wander", now, 14.0)
        elif want == "sniff":
            self.start("sniff", now, 3.5)
        elif want == "sit":
            self.start("sit", now, 5.0)
        elif want == "lie-down":
            self.start("lie", now, 8.0)
        elif want == "watch-window":
            self.to = WINDOW_X
            self.start("go-watch", now, None)
        elif want == "invite-play":
            self.to = None
            self.start("invite", now, 3.0)
        elif want == "beg-food":
            self.to = BOWL_X + 0.06
            self.start("go-beg", now, None)
        elif want == "cuddle":
            self.to = YOU_X - 0.1
            self.start("cuddle", now, None)
        elif want == "show-off":
            name = next((t["name"] for t in self.plan.tricks
                         if t["name"].lower() == (trick or "").strip().lower() and self.level(t["name"]) >= OPENS_AT), None)
            if name is None:
                known = [t["name"] for t in self.plan.tricks if self.level(t["name"]) >= OPENS_AT]
                name = r.choice(known) if known else None
            if name is None or not self.show_off(name, now):
                self.start("sit", now, 4.0)
        elif want == "sulk":
            self.to = None
            self.face = -1
            self.start("sulk", now, 6.0)
        elif want == "zoomies":
            self.to = 0.15 if self.x > 0.5 else 0.8
            self.start("zoomies", now, 5.0)

    def do_learned(self, thing, now):
        """Do something it taught itself: an ability here in the room, or a visit to a place."""
        if self.act.name in ("trick", "fetch", "eat", "go-eat", "do", "go-do") + OUT:
            return False
        self.wake(now)
        if thing["kind"] == "place":
            if self.energy < 12:
                self.start("lie", now, 4.0)
                self.tell(f"{self.name} would love to go to the {thing['name']}, but is too tired.")
                return False
            self.ball = None
            self.start("visit", now, thing["seconds"], thing=thing)
            self.say("!!!", now, 1.5)
            self.tell(f"Off to the {thing['name']}.")
            return True
        spot = SPOTS.get(thing["go"])
        if spot is not None and abs(spot - self.x) > 0.02:
            self.to = spot
            self.start("go-do", now, None, thing=thing)
        else:
            self._begin_doing(thing, now)
        return True

    def _begin_doing(self, thing, now):
        self.to = None
        self.start("do", now, thing["seconds"], thing=thing)
        if thing["sound"]:
            self.say(thing["sound"], now, 1.8)
        self.note(f"{self.name} did their own thing: {thing['name']}.")

    def _finish(self, thing):
        n = thing["needs"]
        self.happy = clamp(self.happy + n["happy"])
        self.energy = clamp(self.energy + n["energy"])
        self.hunger = clamp(self.hunger + n["hunger"])
        self.stats["own"] = self.stats.get("own", 0) + 1

    def _go_do(self, now):
        if not self.moving():
            self._begin_doing(self.act.data["thing"], now)

    def _do(self, now):
        if self.act.done(now):
            self._finish(self.act.data["thing"])
            self.start("happy", now, 1.2)

    def _visit(self, now):
        if self.act.done(now):
            thing = self.act.data["thing"]
            self._finish(thing)
            self.happy = clamp(self.happy + 10)
            self.tell(f"Back from the {thing['name']}. {self.name} is happy and a bit tired.")
            self.grow(1.5, now)
            self.x = 0.85
            self.start("happy", now, 1.4)

    def asleep(self):
        return self.act.name == "sleep"

    def wake(self, now):
        if self.asleep():
            self.start("stretch", now, 1.8)
            self.say("*yawn*", now)
            self.canine.woke(now)
            return True
        return False

    def feed(self, now):
        if self.act.name in ("trick", "eat", "go-eat"):
            return
        self.wake(now)
        self.stir("food", now)
        if self.hunger < 15:
            self.to = BOWL_X + 0.06
            self.start("sniff-bowl", now, None)
            self.tell(f"{self.name} sniffs the bowl. Not hungry.")
            return
        self.stats["meals"] += 1
        self.to = BOWL_X + 0.06
        self.start("go-eat", now, None, grow=3.0 if self.hunger > 40 else 1.5, fill=now)
        self.tell(f"You fill the bowl.")

    def play(self, now):
        if self.act.name in ("trick", "fetch") + OUT:
            return
        self.wake(now)
        if self.energy < 12:
            self.start("lie", now, 4.0)
            self.say("*pant*", now)
            self.tell(f"{self.name} is too tired to play.")
            return
        self.stir("play", now)
        self.stats["plays"] += 1
        self.start("fetch", now, None, land=self.rng.uniform(0.1, 0.55), stage="air", thrown=now)

    def walk(self, now):
        if self.act.name in ("trick",) + OUT:
            return
        self.wake(now)
        if self.energy < 12:
            self.start("lie", now, 4.0)
            self.tell(f"{self.name} is too tired for a walk.")
            return
        self.stir("walk", now)
        self.stats["walks"] += 1
        self.ball = None
        self.start("walk", now, 18.0)
        self.say("!!!", now, 1.5)
        self.tell("Out for a walk.")

    def sleep(self, now, seconds=None):
        """Off to bed: for a nap of so many seconds, or (None) until it is rested."""
        if self.act.name in ("sleep", "go-bed", "trick") + OUT:
            return
        self.nap_until = None if seconds is None else now + seconds
        self.to = BED_X
        self.start("go-bed", now, None)

    def pet(self, now):
        if self.asleep():
            self.say("*snore*", now, 1.5)
            return
        fresh = min(1.0, (now - self.last_pet) / 20)
        self.last_pet = now
        self.stir("touch", now)
        self.happy = clamp(self.happy + 6 * fresh)
        if fresh > 0.5:
            self.note(f"{self.name} was petted.")
        if self.act.name in ("idle", "wander", "sit", "lie", "sniff", "happy", "sad"):
            self.to = None
            self.start("happy", now, 1.6)
        self.say("♥", now, 1.2)

    # ------------------------------------------------------------- time ----

    def _check_opened(self):
        now_open = set(self.open_tricks())
        for name in [t["name"] for t in self.plan.tricks if t["name"] in now_open - self._opened]:
            self.tell(f"New trick to train: {name}.")
        self._opened |= now_open

    def grow(self, amount, now):
        """Grow by amount, but by no more than GROW_PER_DAY in one day of the local calendar."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if self.grew[0] != day:
            self.grew = [day, 0.0]
        amount = max(0.0, min(amount, GROW_PER_DAY - self.grew[1]))
        if not amount:
            return
        self.grew[1] += amount
        before = self.stage
        self.growth += amount
        if self.stage > before:
            self.tell(f"{self.name} has grown into a {self.stage_name}!")
        self._check_opened()
        self.refocus()

    def needs(self, dt):
        """The needs move on by dt seconds of what it is doing now."""
        n = self.act.name
        self.hunger = clamp(self.hunger + HUNGER_PER_S * dt * (1.6 if n in ("fetch",) + OUT else 1.0))
        if n == "sleep":
            self.energy = clamp(self.energy + REST_PER_S * dt)
        else:
            cost = {"fetch": 25, "walk": 12, "visit": 12, "trick": 3, "do": 3}.get(n, 1.0)
            self.energy = clamp(self.energy - TIRE_PER_S * dt * cost)
        gloom = GLOOM_PER_S * dt * (1 + (self.hunger > 70) + (self.energy < 15))
        self.happy = clamp(self.happy - gloom * (0.3 if n == "sleep" else 1.0))

    def tick(self, now, dt):
        """Move on dt seconds: needs, what it is doing, where it is going."""
        dt = max(0.0, min(dt, 1.0))
        self.needs(dt)
        self.canine.passed(dt, self.stage)
        self.drifted()
        if self.bubble and now >= self.bubble[2]:
            self.bubble = None
        if self.later and now >= self.later[1]:
            self.say(self.later[0], now, 4.5, thought=True)
            self.later = None
        speed = {"fetch": 0.40, "go-eat": 0.2, "sniff-bowl": 0.2, "go-bed": 0.15, "wander": 0.07, "go-watch": 0.1,
                 "go-beg": 0.18, "cuddle": 0.2, "zoomies": 0.6,
                 "go-do": 0.2}.get(self.act.name, 0)
        self._steer(dt, speed)
        getattr(self, "_" + self.act.name.replace("-", "_"), self._plain)(now)

    def _steer(self, dt, speed):
        if self.to is None or not speed:
            return
        gap = self.to - self.x
        if abs(gap) < 0.005:
            self.x = self.to
            return
        self.face = 1 if gap > 0 else -1
        self.x += max(-speed * dt, min(speed * dt, gap))

    def moving(self):
        return self.to is not None and abs(self.to - self.x) >= 0.005

    def _plain(self, now):
        if self.act.done(now):
            self.choose(now)

    def _wander(self, now):
        if not self.moving() or self.act.done(now):
            self.to = None
            self.choose(now)

    def _go_eat(self, now):
        if not self.moving():
            self.face = -1
            self.start("eat", now, 6.0, grow=self.act.data.get("grow", 1.5), fill=self.act.data.get("fill"))

    def _sniff_bowl(self, now):
        if not self.moving():
            self.face = -1
            self.start("sniff", now, 2.0)

    def _eat(self, now):
        if self.act.done(now):
            self.hunger = clamp(self.hunger - 65)
            self.happy = clamp(self.happy + 8)
            self.tell(f"{self.name} licks the bowl clean.")
            self.grow(self.act.data.get("grow", 1.5), now)
            self.start("happy", now, 1.4)

    def _go_watch(self, now):
        if not self.moving():
            self.start("watch", now, 9.0)

    def _go_beg(self, now):
        if not self.moving():
            self.face = -1
            self.start("sad", now, 4.0)
            self.say("*whine*", now, 2.0)

    def _cuddle(self, now):
        if not self.moving():
            self.face = 1
            self.start("happy", now, 2.5)

    def _zoomies(self, now):
        if self.act.done(now):
            self.to = None
            self.start("lie", now, 3.0)
            self.say("*pant pant*", now, 2.0)
        elif not self.moving():
            self.to = self.rng.uniform(0.1, 0.3) if self.x > 0.5 else self.rng.uniform(0.65, 0.85)

    def _go_bed(self, now):
        if not self.moving():
            self.face = 1
            self.start("sleep", now, None)

    def _sleep(self, now):
        if self.nap_until is not None:
            over = now >= self.nap_until
        else:
            over = self.energy >= 99 and self.act.age(now) > 30
        if over:
            self.nap_until = None
            self.canine.woke(now)
            self.start("stretch", now, 1.8)

    def _walk(self, now):
        if self.act.done(now):
            self.happy = clamp(self.happy + 18)
            self.tell(f"Back from the walk. {self.name} is happy and a bit tired.")
            self.grow(2.0, now)
            self.x = 0.85
            self.start("lie", now, 3.0)

    def _fetch(self, now):
        d = self.act.data
        t = now - d["thrown"]
        if d["stage"] == "air":                 # the ball is flying from you to where it lands
            k = min(1.0, t / 0.9)
            start, land = YOU_X - 0.02, d["land"]
            self.ball = (start + (land - start) * k, 4 * k * (1 - k) + (1 - k) * 0.5)
            self.face = 1 if land > self.x else -1
            if t > 0.3:
                self.to = land
            if k >= 1.0:
                d["stage"] = "chase"
        elif d["stage"] == "chase":
            self.ball = (d["land"], 0.0)
            if t > 0.3 and not self.moving():
                d["stage"] = "bring"
                self.to = YOU_X - 0.1
        elif d["stage"] == "bring":
            self.ball = None                    # it is in the dog's mouth
            if not self.moving():
                self.ball = (self.x + 0.035, 0.0)
                self.face = 1
                self.happy = clamp(self.happy + 12)
                self.grow(1.0, now)
                self.start("happy", now, 1.8)

    def choose(self, now):
        """Nothing to do: it does what its mind wanted, or picks something the way a dog left alone would."""
        if self.intent:
            self.want(*self.intent, now)
            return
        hour = time.localtime(now).tm_hour
        night = hour >= 22 or hour < 6
        if self.energy < 20 or (night and self.energy < 70):
            self.sleep(now)
            return
        if self.canine.drowsy(now):
            self.sleep(now, self.canine.nap_seconds())
            return
        if self.hunger > 80 and self.rng.random() < 0.5:
            self.to = BOWL_X + 0.06
            self.start("sad", now, 3.0)
            self.say("*whine*", now, 2)
            return
        urge = self.canine.urge(self, now)
        r = self.rng.random()
        if urge == "care" and r < 0.3:            # a Bernese leans on its person
            self.want("cuddle", "", now)
        elif urge == "play" and r < 0.3:
            self.want("invite-play", "", now)
        elif urge == "rest" and r < 0.4:
            self.start("lie", now, self.rng.uniform(8, 15))
        elif urge == "seeking" and r < 0.3:
            self.start("sniff", now, self.rng.uniform(2, 4))
        elif r < 0.4:
            self.to = self.rng.uniform(0.12, 0.8)
            self.start("wander", now, 14.0)
        elif r < 0.55:
            self.start("sniff", now, self.rng.uniform(2, 4))
        elif r < 0.72:
            self.start("sit", now, self.rng.uniform(3, 6))
        elif r < 0.88:
            self.start("lie", now, self.rng.uniform(4, 9))
        else:
            self.start("idle", now, self.rng.uniform(1.5, 3))

    # ------------------------------------------------------------ keeping ----

    def to_dict(self, now):
        return {"name": self.name, "born": self.born, "seed": self.seed, "growth": round(self.growth, 2), "grew": self.grew,
                "hunger": round(self.hunger, 2), "energy": round(self.energy, 2), "happy": round(self.happy, 2),
                "training": self.training, "rest_until": self.rest_until, "focus": self.focus,
                "stats": self.stats, "last_seen": now, "asleep": self.asleep(), "nature": self.canine.keep()}

    @classmethod
    def from_dict(cls, d, plan, now):
        p = cls(d["name"], plan, now=d["born"], seed=d["seed"])
        p.rng = random.Random(p.seed ^ int(now))
        p.canine = canine.Canine(canine.BERNESE, now, random.Random(p.seed ^ int(now) ^ 1), kept=d.get("nature"))
        for k in ("growth", "hunger", "energy", "happy"):
            setattr(p, k, float(d.get(k, getattr(p, k))))
        grew = d.get("grew")
        if isinstance(grew, list) and len(grew) == 2:
            p.grew = [str(grew[0]), float(grew[1])]
        p.stats.update(d.get("stats", {}))
        p.training = {k: dict(v) for k, v in d.get("training", {}).items()}
        p.rest_until = float(d.get("rest_until", 0))
        p.focus = d.get("focus")
        p._opened = set(p.open_tricks())
        p.refocus()
        p.away(now - d.get("last_seen", now), d.get("asleep", False))
        p.act = Act("sleep", now, None) if d.get("asleep") and p.energy < 99 else Act("idle", now, 1.0)
        p.x = BED_X if p.act.name == "sleep" else 0.5
        return p

    def away(self, seconds, was_asleep=False):
        """Time passed with the window closed: it napped a good part of it."""
        s = max(0.0, min(seconds, AWAY_CAP))
        if s <= 0:
            return
        self.canine.passed(seconds, self.stage)      # all of it: a month away changes it more than a day
        self.drifted()
        self.hunger = clamp(self.hunger + HUNGER_PER_S * s)
        self.energy = clamp(self.energy + REST_PER_S * s * (0.6 if was_asleep else 0.35) - TIRE_PER_S * s)
        self.happy = clamp(self.happy - GLOOM_PER_S * s * 0.6, lo=25)   # it missed you, but it does not despair
        if seconds > 2 * HOUR:
            self.tell(f"{self.name} missed you. You were away {seconds / HOUR:.0f} hours.")


def clock(seconds):
    s = int(seconds + 0.999)
    return f"{s // 60}:{s % 60:02d}"


# ------------------------------------------------------------------ the file ----

def home():
    return os.environ.get("MY_PET_HOME") or os.path.join(os.path.expanduser("~"), ".my-pet")


def save(pet, now, where=None):
    path = os.path.join(where or home(), "pet.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(pet.to_dict(now), f, indent=1)
    os.replace(tmp, path)


def load(plan, now, where=None):
    path = os.path.join(where or home(), "pet.json")
    try:
        with open(path) as f:
            return Pet.from_dict(json.load(f), plan, now)
    except FileNotFoundError:
        return None
