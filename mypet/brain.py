"""The pet's mind: its needs, what it is doing, where it is, and how well it knows its tricks.

Nothing here draws or reads keys. The screen asks the Pet what it is doing (pet.act) and where it is
(pet.x), and tells it what its person did (feed, play, walk, train, treat, praise ...). Time is always
passed in, so the tests can run a week of a dog's life in a moment.

Training is trials, not sessions (operant conditioning). Each press of t gives the trick's cue and the
dog tries; it works about as often as the trick is strong. A reward (a treat or praise) just after
strengthens it; a try that works and gets nothing weakens it a little (extinction). Tries come in short
sessions with a rest between, since spaced training beats massed (Meyer & Ladewig 2008).

It notices whether you are attending (you pressed or typed something lately, and the window has focus),
never what you think. It remembers what happened as records that fade and are firmed up in sleep
(episodes.py). It has a bond with you that grows from good things you bring, and when you come back
after a while it greets you, more the longer you were gone and the closer you are.
"""

import math
import os
import random
import time
import tomllib

from . import canine, episodes, files, journal, learn, nose, things
from .physics import Ball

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

# Trials. Each number is a design choice, after the research named.
MASTERED = 0.9                 # the strength at which a trick is mastered; the levels below it are equal steps
CHANCE = 0.1                   # a try works by luck this often at strength 0, so the first reward is for a
                               # lucky try (shaping, as trainers and Blumberg's dog Terence learn tricks)
TRIALS = 5                     # tries in a session before it must rest
SESSION_GAP = 90.0             # seconds with no try that end a session
REWARD_S = 6.0                 # seconds after a try while a reward still counts for it: rewards work best
                               # straight after the act (contiguity)
SPACED_S = 6 * 3600.0          # a session this long after the trick's last one learns at the full rate; one
                               # straight after, at half (spaced beats massed: Meyer & Ladewig 2008)
EXTINCTION = 0.3               # a try that works and gets nothing weakens at this share of the learning rate
SAVINGS = 2.0                  # a trick that has slipped is learned back up to 1 + this times as fast, since
                               # extinction does not erase what was learned (Pavlov; Bouton 2004)
SHAPING = 0.2                  # a reward for a try that did not quite work still helps this much
PER_SESSION = 3                # rewarded tries one of the plan's old "sessions" stands for
CHOICE_NOISE = 0.6             # how much one choice between two rewards wanders (the temperature of Luce's
                               # rule): enough that a dog whose rewards differ by a tenth splits its choices
                               # nearly evenly, as most of Cook et al. 2016's dogs did. A design choice.


def level_name(level, top):
    return "mastered" if level >= top else LEVEL_NAMES[min(level, len(LEVEL_NAMES) - 2)]


def trick_rate(sessions):
    """How fast a trick is learned from its sessions in the plan: the rate at which PER_SESSION rewarded
    tries for each session, at full spacing, bring it to MASTERED. More sessions, a harder trick."""
    return 1 - (1 - MASTERED) ** (1 / (PER_SESSION * sum(sessions)))


def trick_words(name):
    """The words of a trick's name that are its cue: 'Shake a paw' is shake, paw."""
    return [w for w in learn.tokens(name) if w not in learn.STOP]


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
                       "after": t.get("after"), "sessions": list(s), "rate": trick_rate(s)})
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
DOOR_X = 0.85                          # by your chair, where a walk starts and ends
# How fast it goes, doing each thing that takes it somewhere, in shares of the room's width a second.
SPEED = {"fetch": 0.40, "go-eat": 0.2, "sniff-bowl": 0.2, "go-bed": 0.15, "wander": 0.07, "go-watch": 0.1,
         "go-beg": 0.18, "cuddle": 0.2, "zoomies": 0.6, "go-do": 0.2, "go-door": 0.25, "go-sniff": 0.15,
         "go-sneak": 0.12, "go-greet": 0.5, "go-thing": 0.2, "go-put": 0.16}
MOUTH = 0.035                          # how far in front of the dog its mouth is, in shares of the width
GET_GOING = 0.25                       # seconds to get up to speed, or to stop from it
# What the dog is doing when it is busy with something its person started: anything else waits.
BUSY = {"trick", "eat", "go-eat", "fetch", "walk", "go-bed", "stretch", "sniff-bowl", "sleep", "do", "go-do", "visit"}
# Each behaviour in words, for its mind and the log: (as it is done, as it was done).
WANT_WORDS = {"nap": ("goes for a nap", "went for a nap"), "wander": ("wanders about", "wandered about"),
              "sniff": ("sniffs about", "sniffed about"), "sit": ("sits", "sat"),
              "lie-down": ("lies down", "lay down"), "watch-window": ("watches the window", "watched the window"),
              "invite-play": ("bows to play", "bowed to play"), "beg-food": ("begs by its bowl", "begged by its bowl"),
              "cuddle": ("goes to its person", "went to its person"),
              "show-off": ("shows off a trick", "showed off a trick"), "sulk": ("sulks", "sulked"),
              "zoomies": ("gets the zoomies", "got the zoomies"), "wait-door": ("waits at the door", "waited at the door"),
              "sneak-food": ("sneaks to its bowl", "sneaked to its bowl")}
# What just happened, for its mind: the last of it, your words and its own doings in one line of time.
RECENT = 14                            # happenings kept
RECENT_S = 1800.0                      # seconds one stays recent
RECENT_OWN = 6                         # of its own doings in a row, the last few are enough
# What it does with the things in the room, at its mind's direction (things.py): it keeps hold of what is in its
# mouth through these. Not busy: you come first.
THING_ACTS = ("go-thing", "pick", "use", "go-put")
LISTEN_S = 12.0                        # seconds it listens while its mind works out what you said
ERRAND_S = 60.0                        # seconds a direction waits for the dog to be free, before it is let go
REACH = 0.055                          # how far from a toy or bowl it stands to get its mouth to it
OUT = ("walk", "visit")                # away from the room: out for a walk, or at a place it taught itself
# Where a learned ability can start: a share of the room's width.
SPOTS = {"bowl": BOWL_X + 0.06, "bed": BED_X, "window": WINDOW_X, "you": YOU_X - 0.1, "middle": 0.5,
         "far-left": 0.12, "far-right": 0.85}
# Where each part of the room the dog learns about is, for what can be smelt there.
PLACE_X = {"bowl": BOWL_X + 0.06, "bed": BED_X, "middle": 0.5, "window": WINDOW_X, "door": DOOR_X}
# The smells a room always has, familiar from the start: its bed of itself, your chair of you, the door of
# outside. (kind, x, strength): design choices, faint, so only what is laid on top is new.
BACKGROUND = (("its bed", BED_X, 0.3), ("person", YOU_X, 0.3), ("outside", DOOR_X, 0.15))
# How much smell each happening leaves, 0-1. Design choices: a filled bowl is the strongest thing in the
# room; the park on its fur as strong; a pat leaves a little of you, a treat a few crumbs, the ball less.
LAYS = {"fill": 1.0, "treat": 0.3, "pet": 0.4, "outing": 1.0, "ball": 0.4}
LICKED = 0.4                   # share of the food smell left once the bowl is licked clean: a design choice
WANTS = ("nap", "wander", "sniff", "sit", "lie-down", "watch-window", "invite-play", "beg-food", "cuddle",
         "show-off", "sulk", "zoomies", "wait-door", "sneak-food")

# Your attention (design change 5). Design choices after Call et al. 2003: dogs go by whether you can
# see them now, so attention is short-lived.
ATTEND_S = 60.0                # seconds after your last key or word while you still count as attending

# The bond and the greeting (design change 7). Design choices, after Topal et al. 1998 (the person as a
# secure base) and Rehn & Keeling 2011 (a stronger greeting after 2 hours apart than after 30 minutes,
# and no stronger after 4 than after 2).
BOND_START = 0.3               # a new puppy's bond with you, 0-1
BOND_RATE = 0.01               # how far one good thing from you moves the bond toward 1 (a scolding, toward 0)
GREET_AFTER = 600.0            # seconds apart before your coming back is greeted
GREET_HALF = 1800.0            # seconds apart for the greeting to reach half its full strength
GREET_WAKE = 0.3               # a greeting at least this strong wakes it
MEMORY_FEEL = 0.3              # how much more a reward or a scolding is felt, on top of being stirred up

# What it hears in a voice, and what it does about what it heard (see Pet.respond).
TONES = ("friendly", "stern", "excited", "soothing", "neutral")
WARM = ("friendly", "excited", "soothing")
TONE_PRAISE = 0.5              # a warm voice is praise, but half a pat: a design choice
MOST_WORDS = 12                # words of one sentence it picks over: a design choice, a dog does not parse a speech
HEARD_ACTS = {"food": "feed", "walk": "walk", "play": "play", "praise": "comfort", "scold": "scolded"}


def does_words(does, past=False):
    """One of its behaviours in a few words: 'sniffs about', or 'sniffed about'."""
    if does in WANT_WORDS:
        return WANT_WORDS[does][past]
    return f"{'did' if past else 'does'} its own thing ({does.split(':', 1)[-1]})"


def step_words(step, past=False):
    """A step its mind sent it on, in a few words: 'sniffs about', or 'squeaks the duck'."""
    return things.words(step, past) if step["thing"] else does_words(step["do"], past)


def ago(seconds):
    """How long ago, as its mind is told: 'just now', '40 seconds ago', '3 minutes ago'."""
    if seconds < 8:
        return "just now"
    if seconds < 90:
        return f"{round(seconds / 5) * 5} seconds ago"
    return f"{round(seconds / 60)} minutes ago"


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
        self.training = {}             # trick name -> {"strength": 0-1, "best": the most it has been, "tries": n}
        self.rest_until = 0.0
        self.session = None            # the session of tries going on: trick, tries, last try, spacing
        self.awaiting = None           # the try that a reward would count for, while it still would
        self.stats = {"meals": 0, "plays": 0, "walks": 0, "sessions": 0, "tries": 0}
        self.rng = random.Random(self.seed ^ int(now))
        self.x, self.face, self.to = 0.5, 1, None
        self.act = Act("idle", now, 2.0)
        self.bubble = None             # (words, from, until, a thought rather than a sound)
        self.news = []                 # lines for the screen, oldest first
        self.log = []                  # (wall time, kind, words): thoughts and what the mind did, for the side panel
        self.intent = None             # what it will do once it is free: something you asked for, or just learned
        self.learned = None            # learned.Store: what it has taught itself, set by whoever opens it
        self.later = None              # a thought to show once the sound before it has been heard
        self.last_pet = 0.0
        self.ball = None               # the physics.Ball while it is out on the floor or in the air
        self.v = 0.0                   # how fast it is going across, in shares of the width a second
        self.focus = None              # the trick the Train key trains
        self.traits = canine.Traits.seeded(self.seed)        # its own make-up, on top of its breed
        self.canine = canine.Canine(canine.BERNESE, now, random.Random(self.seed), self.traits)   # below words
        self.assoc = learn.Associations(self.traits.vocab_capacity)   # what predicts what; the words it knows
        self.why = None                # the last thing it set out to do, and why: for its mind (mind.reasons)
        self.nap_until = None          # when a daytime nap ends; None for a night's sleep
        self.nose = nose.ScentMap(BACKGROUND)   # what the room smells of, and where
        self._smelling = set()         # the scents reaching its nose now, so each is noticed as it comes
        self.episodes = episodes.Episodes()     # what it remembers; the mind's Memory shares it (attach)
        self.slept_away = None         # when it woke from a sleep while the window was closed, until that
                                       # sleep has firmed up its memories (settle_away)
        self.seen_at = now             # when its person last pressed or typed anything
        self.focused = None            # whether the window has focus: None when the terminal does not say
        self.bond = BOND_START         # its bond with you, 0-1
        self.house = things.House()    # the things in the room, and where they are
        self.holding = None            # the toy in its mouth
        self.recent = []               # what just happened, oldest first, for its mind (happened)
        self.changed = None            # when its person last did something its mind has not been asked about
        self.did_at = now              # when its person last did something, asked about or not
        self.errand, self.errand_at = [], now   # steps its mind has sent it on, still to do, and since when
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

    def _rec(self, name, keep=False):
        """A trick's training record. One from an old save (a level and sessions toward the next) is
        turned into a strength the first time it is read."""
        rec = self.training.get(name)
        if rec is None:
            rec = {"strength": 0.0, "best": 0.0, "tries": 0}
            if keep:
                self.training[name] = rec
            return rec
        if "strength" not in rec:
            rec = self.training[name] = migrate(rec, self.plan.get(name))
        return rec

    def strength(self, name):
        """How well it knows a trick, 0 to 1: about how often it gets it right when cued."""
        return self._rec(name)["strength"]

    def _top_of(self, name):
        t = self.plan.get(name)
        return self.top(t) if t else 3

    def level(self, name):
        """The strength in whole steps: MASTERED is the top level, and the levels below it are equal."""
        top = self._top_of(name)
        return min(top, int(self.strength(name) / MASTERED * top + 1e-6))

    def progress(self, name):
        """How far toward the next level, 0 to 1."""
        top = self._top_of(name)
        if self.level(name) >= top:
            return 1.0
        return (self.strength(name) / MASTERED * top) % 1.0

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

    def in_session(self, now, name=None):
        """True while a session of tries at this trick (the focus if none is named) is going on."""
        s = self.session
        return bool(s and s["trick"] == (name or self.focus) and s["tries"] < TRIALS
                    and now - s["last"] < SESSION_GAP)

    def why_not_train(self, now):
        """Why a try cannot be made now, in words, or None if it can."""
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
        if left > 0 and not self.in_session(now):
            return f"{self.name} is resting. Next session in {clock(left)}."
        return None

    def train(self, now):
        """One try at the trick in focus: t gives its cue and the dog tries. A reward just after (treat
        or praise) is what teaches it. After TRIALS tries, or a pause, the session is over and it rests."""
        why = self.why_not_train(now)
        if why:
            self.tell(why)
            return False
        t = self.plan.get(self.focus)
        self.assoc.notice("key:t", now)
        self.stir("train", now, f"asked it to do a trick: {t['name']}")
        self._try(t, now, lesson=True)
        self.rest_until = now + self.plan.rest_s
        self.energy = clamp(self.energy - 1.5)      # per try, a quarter of what a whole session used to cost
        self.hunger = clamp(self.hunger + 0.75)
        self.happy = clamp(self.happy + 1)
        self.grow(0.4, now)
        return True

    def spacing(self, rec, now):
        """How well a session starting now will take: 1 if the trick's last session was SPACED_S ago or
        more (or there was none), down to 0.5 straight after one."""
        last = rec.get("session_at")
        if last is None:
            return 1.0
        return 0.5 + 0.5 * min(1.0, max(0.0, now - last) / SPACED_S)

    def _try(self, t, now, lesson=False, own=False):
        """The dog tries a trick, cued by its person or (own) of its own accord. It works about as often
        as the trick is strong, and a reward in the next few seconds counts for it. Only tries its person
        cued make up a session."""
        self._settle(now, force=True)         # a try before that is still waiting gets nothing now
        name = t["name"]
        rec = self._rec(name, keep=True)
        if own:
            spacing = self.session["spacing"] if self.in_session(now, name) else self.spacing(rec, now)
        else:
            if not self.in_session(now, name):
                self.session = {"trick": name, "tries": 0, "last": now, "spacing": self.spacing(rec, now)}
                rec["session_at"] = now
                self.stats["sessions"] += 1
            self.session["tries"] += 1
            self.session["last"] = now
            spacing = self.session["spacing"]
        for w in trick_words(name):           # its cue: the trick's name, said
            self.assoc.notice("word:" + w, now)
        s = rec["strength"]
        ok = self.rng.random() < CHANCE + (1 - CHANCE) * s
        how = "fumble" if not ok else "great" if s >= MASTERED else "good" if self.rng.random() < s else "slow"
        rec["tries"] = rec.get("tries", 0) + 1
        self.stats["tries"] = self.stats.get("tries", 0) + 1
        journal.write("try", trick=name, ok=ok, how=how, strength=round(s, 3), lesson=lesson, own=own,
                      spacing=round(spacing, 3))
        self._perform(t, how, now, lesson=lesson)
        self.happened(f"{'did' if ok else 'tried'} the trick {name}{'' if ok else ' and got it wrong'}", now, own=True)
        self.awaiting = {"trick": name, "ok": ok, "until": now + self.act.seconds + REWARD_S, "spacing": spacing,
                         "own": own}
        return ok

    def worth(self, kind):
        """What a treat ("food") or praise is worth to this dog: about the same, tipped by its own
        food against praise trait (Cook et al. 2016 found dogs of both kinds)."""
        lean = self.traits.food_vs_praise if kind == "food" else 1 - self.traits.food_vs_praise
        return learn.REWARD[kind] * (0.8 + 0.4 * lean)

    def prefer(self, kinds, rng=None):
        """Offered rewards at once, one each way (its person's praise one way and the bowl the other, as
        in the maze test of Cook et al. 2016): which it goes to. Each is worth what worth() says, but one
        choice is noisy, so the better one wins more often, not always (Luce's choice rule, 1959). The game
        has no such maze; this is how the reward weights are checked against the study."""
        r = rng or self.rng
        return r.choices(list(kinds), [math.exp(self.worth(k) / CHOICE_NOISE) for k in kinds])[0]

    def _reinforce(self, kind):
        """A reward came while a try was waiting for one: the trick grows stronger."""
        a, self.awaiting = self.awaiting, None
        t = self.plan.get(a["trick"])
        if t is None:
            return
        rec = self._rec(t["name"], keep=True)
        before = self.level(t["name"])
        best = rec.get("best", 0.0)
        savings = 1 + SAVINGS * max(0.0, best - rec["strength"]) / best if best > 0 else 1.0
        rate = min(1.0, t["rate"] * a["spacing"] * self.worth(kind) * savings * (1 if a["ok"] else SHAPING))
        rec["strength"] = round(rec["strength"] + rate * (1 - rec["strength"]), 4)
        rec["best"] = max(best, rec["strength"])
        journal.write("reinforced", trick=t["name"], by=kind, ok=a["ok"], strength=rec["strength"], rate=round(rate, 4))
        after, top = self.level(t["name"]), self.top(t)
        if after > before:
            self.tell(f"{self.name} mastered {t['name']}!" if after >= top
                      else f"{t['name']} is now level {after} ({level_name(after, top)}).")
        else:
            self.tell(f"{t['name']}: {'a treat' if kind == 'food' else 'praise'}. Strength {rec['strength']:.2f}.")
        self._check_opened()
        self.refocus()

    def _settle(self, now, force=False):
        """A try whose reward time has run out got nothing. If its person cued it and it worked, the
        trick weakens a little: extinction is a cue that stops paying (operant conditioning). A trick it
        showed off of its own accord, often with no one watching, was never asked for, so going
        unrewarded takes nothing from it."""
        a = self.awaiting
        if not a or (not force and now <= a["until"]):
            return
        self.awaiting = None
        t = self.plan.get(a["trick"])
        if not a["ok"] or t is None or a.get("own"):
            return
        rec = self._rec(t["name"], keep=True)
        before = self.level(t["name"])
        rec["strength"] = round(rec["strength"] * (1 - t["rate"] * EXTINCTION), 4)
        journal.write("unrewarded", trick=t["name"], strength=rec["strength"])
        if self.level(t["name"]) < before:
            self.tell(f"{t['name']} is slipping: reward it when it gets it right.")

    def show_off(self, name, now, own=False):
        """Do a trick it knows, when you ask with its number, or (own) because it feels like it. A
        reward counts."""
        t = self.plan.get(name)
        if not t or self.level(name) < OPENS_AT:
            return False
        return self.cue_trick(name, now, own)

    def cue_trick(self, name, now, own=False):
        """Its person gave a trick's cue (a number, a click, or the word), or it shows off (own): it
        tries, if it is free."""
        t = self.plan.get(name)
        if not t:
            return False
        if self.act.name in ("sleep", "go-bed", "trick", "fetch", "eat", "go-eat", "do", "go-do") + OUT:
            self.tell(f"{self.name} is busy." if self.act.name not in ("sleep", "go-bed") else f"{self.name} is asleep.")
            return False
        self._try(t, now, own=own)
        return True

    def treat(self, now):
        """A treat from its person's hand: a reward for the try just made, or for whatever it is doing."""
        if self._snoring(now):
            return False
        self.nose.lay("food", self.x, LAYS["treat"], now)
        self._reward("food", "r", "gave it a treat", now)
        self.hunger = clamp(self.hunger - 2)
        self.happy = clamp(self.happy + 2)
        self.say("*crunch*", now, 1.2)
        return True

    def praise(self, now):
        """'Good dog!': a reward as good as a treat to most dogs (Cook et al. 2016)."""
        if self._snoring(now):
            return False
        self._reward("praise", "g", "told it: good dog!", now)
        self.happy = clamp(self.happy + 3)
        self.say("♥", now, 1.2)
        return True

    def _reward(self, kind, key, did, now):
        """A treat or praise (kind) by key r or g: it teaches a trick whose try waits for a reward, the cues just
        before it learn from it, and it stirs the dog."""
        self.assoc.notice("key:" + key, now)
        if self.awaiting:
            self._reinforce(kind)
        self._outcome(kind, now, by=key)
        self.stir(kind, now, did)
        self._glad(now)

    def _snoring(self, now):
        """Whether it is asleep, and so only snores at what its person does."""
        if self.asleep():
            self.say("*snore*", now, 1.5)
            return True
        return False

    def _too_tired(self, what, now):
        """Whether it is too tired for what its person offers, and so lies down panting instead."""
        if self.energy >= 12:
            return False
        self.start("lie", now, 4.0)
        self.say("*pant*", now)
        self.tell(f"{self.name} is too tired {what}.")
        return True

    def _glad(self, now):
        if self.act.name in ("idle", "wander", "sit", "lie", "sniff", "happy", "sad", "listen"):
            self.to = None
            self.start("happy", now, 1.4)

    def _perform(self, t, how, now, news=None, lesson=False):
        secs = MOVES[t["move"]] * {"fumble": 1.0, "slow": 1.4, "good": 1.0, "great": 1.0}[how]
        secs += {"fumble": 1.6, "great": 1.0}.get(how, 0.4)
        self.to = None
        self.face = 1
        self.start("trick", now, secs, move=t["move"], how=how, news=news, lesson=lesson, trick=t["name"])
        if how == "fumble":
            self.say("?", now + MOVES[t["move"]] * 0.45, 1.6)
        elif t["move"] == "speak":
            self.say("Woof!", now, 1.8)

    def _trick(self, now):
        if self.act.done(now):
            news = self.act.data.get("news")
            a = self.awaiting
            if self.act.data.get("lesson") and a and a["trick"] == self.act.data.get("trick"):
                news = (f"{a['trick']}: got it! Reward it now: r treat, g praise." if a["ok"]
                        else f"{a['trick']}: not yet.")
            if news:
                self.tell(news)
            self._check_opened()
            self.refocus()
            self.start("happy", now, 1.4)

    # -------------------------------------------------------------- doing ----

    def start(self, name, now, seconds, **data):
        if name not in THING_ACTS:
            self.holding = None               # whatever was in its mouth is left where it is
        self.act = Act(name, now, seconds, **data)
        if journal.on():
            shown = {k: (v.get("name") if k == "thing" and isinstance(v, dict) else v) for k, v in data.items()}
            journal.write("act", name=name, seconds=seconds, x=round(self.x, 3), **({"with": shown} if shown else {}))
        return self.act

    def say(self, words, now, seconds=2.5, thought=False):
        self.bubble = (words, now, now + seconds, thought)
        if thought:
            self.jot("thinks", words)

    def happened(self, words, now, own=False):
        """Something happened to the dog: its mind is told of the last few (timeline). Only what a dog would
        notice, not the game's news (a trick's level, a trait that drifted). own is the dog's own doing; a run
        of those is one entry. The same thing again straight after is counted, not repeated. Returns the entry."""
        last = self.recent[-1] if self.recent else None
        if last and own and last["own"]:
            last["at"], last["words"] = now, (last["words"] + [words])[-RECENT_OWN:]
        elif last and not own and last["words"] == [words]:
            last["at"], last["times"] = now, last["times"] + 1
        else:
            self.recent.append({"at": now, "words": [words], "own": own, "times": 1})
            del self.recent[:-RECENT]
        return self.recent[-1]

    def timeline(self, now):
        """What just happened, oldest first, each as (seconds ago, words, the dog's own doing)."""
        out = []
        for r in self.recent:
            if now - r["at"] <= RECENT_S:
                words = ", then ".join(r["words"]) + (f" ({r['times']} times)" if r["times"] > 1 else "")
                out.append((max(0.0, now - r["at"]), f"it {words}" if r["own"] else words, r["own"]))
        return out

    def tell(self, line):
        """A line of news for the screen. Its mind is told only what happened to the dog (happened)."""
        line = journal.plain(line)
        self.news.append(line)
        del self.news[:-20]
        self.jot("news", line)

    def jot(self, kind, words):
        """A line for the side panel: thinks, says, news, you, mind or error. Kept only while it runs."""
        self.log.append((time.time(), kind, journal.line(words)))
        journal.write("screen." + kind, words=self.log[-1][2])
        del self.log[:-200]

    def stir(self, kind, now, did=None):
        """Its person did something with it. Only this, never its own doings, stirs it to think.
        What it had chosen to do is over, and its mind is asked what to do about it. did is what its person
        did, in words, for its mind."""
        self.changed = self.did_at = now
        if did:
            self.happened(f"its person {did}", now)
        self.canine.stir(kind, now, self.stage)
        self.canine.begin(None, now)
        self.errand = []
        self.why = {"does": kind, "by": "its person", "drive_words": "", "trigger_words": f"its person ({kind})",
                    "boredom": 0.0}
        self.drifted()
        self.seen_at = max(self.seen_at, now)     # doing something with it is attending to it

    # ---------------------------------------------- you: attention, bond, greeting ----

    def attending(self, now):
        """Whether its person is attending: a key or a word in the last ATTEND_S seconds, and the window
        not known to be out of focus. This is all it knows of you: nothing here stands for what you
        think or believe (Huber & Lonardo 2023)."""
        return self.focused is not False and now - self.seen_at < ATTEND_S

    def seen(self, now):
        """Its person pressed or typed something. After long enough apart, that is coming back: it greets
        you. Returns the greeting's strength, or 0."""
        apart = 0.0 if self.attending(now) else now - self.seen_at
        self.seen_at = max(self.seen_at, now)
        if self.focused is False:         # a key only comes from a window that has focus
            self.focused = True
        return self.greet(apart, now) if apart >= GREET_AFTER else 0.0

    def window_focus(self, on, now):
        """The terminal says its window gained (on) or lost focus. Gaining it counts as you looking."""
        self.focused = bool(on)
        return self.seen(now) if on else 0.0

    def greeting(self, apart):
        """How strong a greeting after apart seconds is, 0-1: more the longer apart, levelling off after
        two hours or so, more the closer the bond, and more for a dog that minds being left."""
        long = 1 - learn.fade(apart, GREET_HALF)
        return round(min(1.0, long * (0.3 + 0.7 * self.bond) * (0.75 + 0.5 * self.traits.separation)), 3)

    GREET_WORDS = ((0.25, "a wag"), (0.5, "wags hard and comes to you"),
                   (0.75, "runs to you, tail going, and jumps up"),
                   (1.01, "runs to you whining, jumps up, tail going, and leans on you"))

    def greet(self, apart, now):
        """You are back after apart seconds: it greets you, with tail, jump, whine and lean as strong as
        greeting() says. Returns the strength."""
        g = self.greeting(apart)
        if g <= 0 or (self.asleep() and g < GREET_WAKE):
            return 0.0
        if self.act.name in ("trick",) + OUT:
            return 0.0
        self.changed = self.did_at = now
        self.happened(f"its person came back after {max(1, round(apart / 60))} minutes away", now)
        self.wake(now)
        self.canine.stir("greet", now, self.stage, scale=g)
        self.canine.begin(None, now)
        self.why = {"does": "greet", "by": "its person", "drive_words": "", "trigger_words": "its person is back",
                    "boredom": 0.0}
        words = next(w for edge, w in self.GREET_WORDS if g < edge)
        self.to, self.ball = YOU_X - 0.1, None
        self.start("go-greet", now, None, strength=g)
        hours = apart / HOUR
        self.tell(f"{self.name} missed you ({hours:.0f} hours away): {words}." if hours >= 2
                  else f"{self.name} greets you: {words}.")
        self.episodes.record("greeted its person", now, "door", "you", feel=g)
        journal.write("greet", apart=round(apart), strength=g, bond=round(self.bond, 3),
                      separation=round(self.traits.separation, 3))
        return g

    def _go_greet(self, now):
        if not self.moving():
            g = self.act.data.get("strength", 0.5)
            self.face = 1
            self.start("greet", now, 2.0 + 6.0 * g, strength=g)    # seconds of greeting: a design choice
            self.say("*whine*" if g >= 0.5 else "*wag*", now, 1.6)

    def _bonded(self, reward):
        """Something good (or bad) came from its person: the bond moves a little."""
        if reward > 0:
            self.bond += BOND_RATE * reward * (1 - self.bond)
        else:
            self.bond += BOND_RATE * reward * self.bond
        self.bond = round(max(0.0, min(1.0, self.bond)), 4)

    def drifted(self):
        """Say so when how it has been lived with has made it a different dog. Its traits move in
        canine.Traits: with what its person does (canine.Canine.stir) and with time (step, away)."""
        for trait, value, words in self.traits.became():
            journal.write("drift", trait=trait, value=round(value, 3), became=words, traits=self.traits.to_dict())
            self.tell(f"{self.name} has become {words}.")

    # ------------------------------------------------------------ its mind ----

    def choices(self):
        """What it may choose to do of its own accord, and the abilities it taught itself."""
        own = self.learned.names("ability") if self.learned else []
        return WANTS, own

    def offers(self, now):
        """The behaviours its mind may pick from now, with their reasons, the strongest pull first."""
        return self.canine.offers(self, now, *self.choices())

    def known_tricks(self):
        return [t["name"] for t in self.plan.tricks if self.level(t["name"]) >= OPENS_AT]

    def experiences(self):
        """What it has known for itself: things it has done, places it has been. A new wish must grow
        from one of these, since a dog cannot long for a beach it has never smelt."""
        out = [b for b in WANTS if self.canine.done.get(b)]
        out += [k for k, stat in (("eat", "meals"), ("fetch", "plays"), ("park", "walks"))
                if self.stats.get(stat)]
        out += [f"the smell of {k}" for k in self.nose.met if k not in {b[0] for b in BACKGROUND}]
        out += [f"the {t}" for t in self.house.used]
        if self.learned:
            out += list(self.learned.things)
        return out

    def listen(self, now):
        """You are talking to it: it stops, sits and tilts its head while it works out what you mean."""
        self.wake(now)
        self.stir("talk", now)
        if self.act.name not in BUSY:
            self.to = None
            self.start("listen", now, LISTEN_S)
        self.say("…", now, LISTEN_S)

    def react_puzzled(self, now):
        if self.act.name not in BUSY:
            self.start("listen", now, 2.0)
        self.say("?", now, 2.0)

    # -- what it makes of what you say

    def hear(self, words, now):
        """Its person said something. It picks out its name and the words it knows; the rest is just
        sound. Every word it still has room for is noticed, so a word said just before something good
        or bad comes to mean it. Returns what it heard: the known words in order, the same as a line
        with the rest left out ("… walk … Biscuit"), and the word cues noticed."""
        name = learn.tokens(self.name)
        known = self.assoc.known()
        heard, line, cues = [], [], []
        for w in learn.tokens(words)[:MOST_WORDS]:
            if w in name:
                got = self.name
            else:
                if w not in learn.STOP and self.assoc.notice("word:" + w, now):
                    cues.append("word:" + w)
                got = w if w in known else None
            if got is None:
                if not line or line[-1] != "…":
                    line.append("…")
            elif got not in heard:
                heard.append(got)
                line.append(got)
            elif line[-1] != got:
                line.append(got)
        out = {"known": heard, "line": " ".join(line) or "…", "cues": cues}
        journal.write("heard", known=heard, line=out["line"])
        return out

    def make_of(self, known, tone):
        """What it makes of what it heard, from the words it knows and the tone alone: whether a trick or an ability
        was named, and, when its mind has nothing for it, what it does.
        Returns (act, what it is about): scolded, trick, own, feed, walk, play, comfort or puzzled."""
        words = [w for w in known if w != self.name]
        if tone == "stern":
            return "scolded", None
        best, most = None, 0
        for t in self.plan.tricks:                 # a trick's cue: every word of its name, said
            cue = trick_words(t["name"])
            if cue and all(w in words for w in cue) and self.strength(t["name"]) > 0 and len(cue) > most:
                best, most = t["name"], len(cue)
        if best:
            return "trick", best
        for thing in (self.learned.things.values() if self.learned else ()):
            cue = [w for w in learn.tokens(thing["name"]) if w not in learn.STOP]
            if cue and all(w in words for w in cue):
                return "own", thing["name"]
        if words:
            e = self.assoc.expect(["word:" + w for w in words])
            score = {o: e[o] / abs(learn.REWARD[o]) * (1 if learn.REWARD[o] > 0 else -1) for o in learn.OUTCOMES}
            top = max(score, key=score.get)
            if score[top] >= learn.ANTICIPATE:
                return HEARD_ACTS[top], round(score[top], 3)
        if tone == "excited":
            return "play", None
        if tone in WARM or self.name in known:
            return "comfort", None
        return "puzzled", None

    SOUNDS = {"scolded": "*ears back*", "walk": "!!!", "feed": "*whine*", "play": "*bounces*", "comfort": "*wags*",
              "puzzled": "?"}
    ACT_WORDS = {"scolded": "shrank away, ears back", "walk": "ran to the door for a walk",
                 "feed": "went to its bowl", "play": "bowed to play", "comfort": "came to its person, wagging",
                 "puzzled": "tilted its head", "trick": "tried a trick", "own": "did its own thing"}

    def respond(self, heard, tone, now, steps=()):
        """It heard what it heard, in that tone: it acts on it, and the tone teaches the words a little
        (a stern voice is a scolding, a warm one a small praise). steps is what its mind decided to do about
        it. A trick or ability whose name it knows comes first, and with nothing from its mind that it can
        do, what it does is worked out here from the known words and the tone (make_of). Returns what it
        did, in a few words."""
        tone = tone if tone in TONES else "neutral"
        act, about = self.make_of(heard["known"], tone)
        journal.write("decide", to="what you said", heard=heard["line"], tone=tone, does=act, about=about)
        if tone == "stern":
            self._outcome("scold", now, cues=heard["cues"], remember=False)
        elif tone in WARM:
            self._outcome("praise", now, cues=heard["cues"], amount=TONE_PRAISE, remember=False)
        if self.act.name == "listen":
            self.start("idle", now, 1.0)
        self.why = {"does": act if act not in ("trick", "own") else f"{act}: {about}", "by": "what it heard",
                    "heard": heard["line"], "tone": tone, "drive_words": "", "trigger_words": "", "boredom": 0.0}
        planned = self.direct(steps, now) if steps and act not in ("trick", "own") else []
        if planned and act == "scolded":
            self.happy = clamp(self.happy - 4)
        sound = None if planned else self.SOUNDS.get(act)
        if sound:
            self.say(sound, now, 2.0)
        elif act not in ("trick", "own"):
            self.bubble = None
        if planned:
            pass                              # its mind decided
        elif act == "trick":
            self.cue_trick(about, now)
        elif act == "own":
            thing = self.learned.find(about)
            if self.act.name in BUSY:
                self.intent = ("learned", thing["name"])
            else:
                self.do_learned(thing, now)
        elif act in ("walk", "feed", "play"):
            self.anticipate(act, about or 0.5, now)
        elif act == "comfort":
            if self.act.name not in BUSY:
                self.want("cuddle", "", now)
        elif act == "scolded":
            self.happy = clamp(self.happy - 4)
            if self.act.name not in BUSY:
                self.to, self.face = None, -1
                self.start("sulk", now, 4.0)
        else:
            self.react_puzzled(now)
        if act in ("trick", "own") and steps:
            self.direct(steps, now)           # and then what its mind decided
        line = step_words(planned[0], past=True) if planned else \
            self.ACT_WORDS.get(act, act) + (f" ({about})" if act in ("trick", "own") else "")
        self.tell(f"{self.name} heard: {heard['line']}  ({tone}) and {line}.")
        if not planned:
            self.happened(line, now, own=True)
        outcome = "scold" if tone == "stern" else "praise" if tone in WARM else ""
        self.episodes.record(f"heard {heard['line']} ({tone}) and {line}", now, learn.place(self.x), "you",
                             outcome, feel=self.canine.level(now), cues=heard["cues"],
                             amount=TONE_PRAISE if outcome == "praise" else 1.0)
        return line

    def anticipate(self, act, expect, now):
        """Words it knows say something good is coming: it is stirred, and goes where that happens and
        waits (the door for a walk, the bowl for food) or bows to play. The person still has to do it."""
        self.canine.stir("cue", now, self.stage, scale=min(1.0, max(0.3, expect)))
        if self.act.name in BUSY:
            return
        if act == "walk":
            self.want("wait-door", "", now)
            self.say("!!!", now, 1.5)
        elif act == "feed":
            self.want("beg-food", "", now)
        else:
            self.want("invite-play", "", now)

    # -- what it learns from what happens

    def context(self, now, where=None):
        """What is around it, as cues: the time of day, where in the room it is (or would go), and any
        fresh smell there."""
        x = PLACE_X.get(where, self.x) if where else self.x
        return (["daypart:" + learn.daypart(now), "place:" + (where or learn.place(self.x))]
                + ["scent:" + k for k in sorted(self.nose.smelt(x, now))])

    def smell_at(self, kind, where, now):
        """How strongly a fresh smell of this kind reaches a part of the room (bowl, bed, door ...)."""
        return self.nose.at(kind, PLACE_X.get(where, self.x), now)

    def _smell(self, now):
        """Each fresh scent that comes to its nose is noticed as a cue, once, as it comes (learn.py)."""
        if self.asleep() or self.act.name in OUT:
            self._smelling = set()
            return
        here = set(self.nose.smelt(self.x, now))
        for k in sorted(here - self._smelling):
            self.assoc.notice("scent:" + k, now)
        self._smelling = here

    # What each key's outcome is remembered as.
    MEMORY_WORDS = {"f": "dinner", "r": "a treat", "g": "praise", "space": "petted", "p": "played fetch",
                    "w": "a walk"}

    def _outcome(self, what, now, by=None, where=None, amount=1.0, cues=None, who="you", remember=True, words=None):
        """Something good or bad happened to it: whatever came just before learns that it predicts it.
        by is the key that brought it, which is the thing itself and not a cue for it. It is remembered
        (unless remember is False), and if it came from its person the bond moves."""
        got = self.assoc.outcome(what, now, self.context(now, where), amount, cues,
                                 exclude=("key:" + by,) if by else ())
        journal.write("outcome", what=what, amount=amount, cues=got)
        reward = learn.REWARD[what] * amount
        if who == "you":
            self._bonded(reward)
        if remember:
            words = words or self.MEMORY_WORDS.get(by) or {"scold": "scolded", "praise": "a warm voice"}.get(what, what)
            self.episodes.record(words, now, where or learn.place(self.x), who, what,
                                 feel=self.canine.level(now) + MEMORY_FEEL * abs(reward),
                                 cues=[c for c in got if not c.startswith(("daypart:",))], amount=amount)

    def want(self, want, trick, now):
        """Start a behaviour. Anything it cannot do becomes a wander."""
        self.intent = None
        r = self.rng
        if want not in WANTS and want != "learned":
            want = "wander"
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
                self.start("lie", now, r.uniform(10, 20))
        elif want == "wander":                # nose first: toward a new smell as often as it pulls
            s = self.nose.best(now)
            self.to = min(0.88, max(0.1, s["x"])) if s and r.random() < self.nose.pull(now) else r.uniform(0.12, 0.8)
            self.start("wander", now, 14.0)
        elif want == "sniff":                 # to the newest smell in the room, or here if there is none
            s = self.nose.best(now)
            if s and abs(s["x"] - self.x) > nose.AT:
                self.to = s["x"]
                self.start("go-sniff", now, None, kind=s["kind"])
            else:
                self.start("sniff", now, r.uniform(3, 6))
        elif want == "sit":
            self.start("sit", now, r.uniform(4, 8))
        elif want == "lie-down":              # seconds lying about: a design choice, long, as a calm dog lies
            self.start("lie", now, r.uniform(15, 40))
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
            if name is None or not self.show_off(name, now, own=True):
                self.start("sit", now, 4.0)
        elif want == "sulk":
            self.to = None
            self.face = -1
            self.start("sulk", now, 6.0)
        elif want == "zoomies":
            self.to = 0.15 if self.x > 0.5 else 0.8
            self.start("zoomies", now, 5.0)
        elif want == "wait-door":
            self.to = DOOR_X
            self.start("go-door", now, None)
        elif want == "sneak-food":            # quietly, to see what is in the bowl
            self.to = BOWL_X + 0.06
            self.start("go-sneak", now, None)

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
            self.nose.lay(thing["name"].lower(), DOOR_X, LAYS["outing"], now)   # it brings the place home
            self.episodes.record(f"went to the {thing['name']}", now, thing["name"], "you",
                                 feel=0.3 + 0.4 * self.canine.level(now))
            self.happy = clamp(self.happy + 10)
            self.tell(f"Back from the {thing['name']}. {self.name} is happy and a bit tired.")
            self.happened(f"it came home from the {thing['name']}", now)
            self.grow(1.5, now)
            self.x = DOOR_X
            self.start("happy", now, 1.4)

    # -- what its mind decided: its own behaviours, and the things in the room (things.py)

    def why_not_direct(self):
        """Why its mind cannot send it to do anything now, in words, or None if it can."""
        if self.act.name in ("sleep", "go-bed"):
            return "asleep"
        if self.hunger > 80:
            return "too hungry"
        if self.energy < 15:
            return "too tired"
        return None

    def direct(self, steps, now):
        """Its mind decides what it does next, in steps. If it is still doing what its mind sent it to do,
        these come after; otherwise it goes at once if it is free, or within ERRAND_S once it is. Steps it cannot
        do, and things in the room it is bored of, are dropped. Returns the steps it took on."""
        steps, why = things.check(steps, self.offers(now)), self.why_not_direct()
        steps = [s for s in steps if s["thing"] not in self.house.bored_of()]
        if not steps or why:
            journal.write("direct.refused", reason=why or "nothing it can do, or only things it is bored of")
            return []
        journal.write("direct", steps=[step_words(s) for s in steps])
        if self.directed():
            self.errand, self.errand_at = (self.errand + steps)[:things.MOST_STEPS], now
            return steps
        self.errand, self.errand_at = steps, now
        if self.act.name not in BUSY | {"listen", "greet", "go-greet"} | set(OUT):
            self._next_step(now)
        return steps

    def directed(self):
        """Whether what it is doing now is what its mind sent it to do."""
        return (self.why or {}).get("by") == "its mind"

    def _next_step(self, now):
        """Off to do the next step, if there is one it can still do. Returns whether there was."""
        if now - self.errand_at > ERRAND_S or self.why_not_direct():
            self.errand = []
        if not self.errand:
            return False
        step, self.errand, self.errand_at = self.errand[0], self.errand[1:], now
        does = step["do"] if not step["thing"] else things.words(step)
        self.why = {"does": does, "by": "its mind", "drive_words": "", "trigger_words": "", "boredom": 0.0}
        journal.write("decide", does=does, by="its mind")
        if step["thing"]:
            self.canine.begin(None, now)
            self._go_to(step, now)
        else:
            self._behave(does, now)
        return True

    def _behave(self, does, now):
        """Start one of its behaviours, whoever decided on it: it grows bored of it, and a reward for it is
        a lesson."""
        self.canine.begin(does, now)
        self.happened(does_words(does, past=True), now, own=True)
        self.assoc.notice("did:" + does, now)
        if does.startswith("learned:"):
            thing = self.learned.find(does.split(":", 1)[1]) if self.learned else None
            if thing and self.do_learned(thing, now):
                return
            does = "wander"
        self.want(does, "", now)

    def _go_to(self, step, now):
        thing, x = step["thing"], self.house.x(step["thing"])
        if step["do"] in ("hide", "snuggle"):
            spot = x                          # in it, or on it
        elif thing in ("water", "plant", "lamp"):
            spot = x - REACH                  # always from the left, so it faces them
        else:
            spot = self._beside(x)
        self.to = spot
        self.start("go-thing", now, None, step=step)

    def _beside(self, x):
        """Where to stand to reach x with its mouth: the nearer side that is inside the room."""
        left, right = x - REACH, x + REACH
        if left < 0.05:
            return right
        if right > 0.92:
            return left
        return left if abs(left - self.x) <= abs(right - self.x) else right

    def _mouth_x(self):
        return self.x + MOUTH * self.face

    def _go_thing(self, now):
        if self.moving():
            return
        step = self.act.data["step"]
        thing, do = step["thing"], step["do"]
        x = self.house.x(thing)
        if thing in things.HOME and abs(x - self.x) > 2 * REACH:
            self._go_to(step, now)            # it was still rolling: after it
            return
        self.to = None
        if do not in ("hide", "snuggle"):
            self.face = 1 if x > self.x else -1
        self.holding = None
        self.assoc.notice("did:" + things.words(step, past=True), now)    # so a reward for it is a lesson
        if do == "carry":
            self.start("pick", now, 0.9, step=step)
            return
        if thing in things.HOME and do != "snuggle":
            self.house.move(thing, self._mouth_x())
            self.holding = thing if do in ("shake", "toss") else None
        self.start("use", now, things.THINGS[thing][do], step=step)
        self.tell(f"{self.name} {things.words(step)}.")
        self.happened(things.words(step, past=True), now, own=True)
        if do in things.SOUNDS:
            self.say(things.SOUNDS[do], now, 2.0)

    def _pick(self, now):
        if self.act.done(now):
            step = self.act.data["step"]
            self.holding = step["thing"]
            self.house.move(self.holding, self._mouth_x())
            to = step["to"]
            self.to = {"bed": BED_X, "box": self._beside(things.BOX_X), "bowl": SPOTS["bowl"], "window": WINDOW_X,
                       "person": SPOTS["you"]}[to]
            self.start("go-put", now, None, step=step)

    def _go_put(self, now):
        if self.moving():
            return
        step = self.act.data["step"]
        if step["to"] == "box":
            self.face = 1 if things.BOX_X > self.x else -1
            self.house.boxed.add(step["thing"])
        elif step["to"] == "bed":
            self.house.move(step["thing"], BED_X)
        else:
            self.house.move(step["thing"], self._mouth_x())
        self.holding = None
        self.tell(f"{self.name} {things.words(step)}.")
        self.happened(things.words(step, past=True), now, own=True)
        self._did(step, now)
        self.start("happy", now, 1.2)

    def _use(self, now):
        if not self.act.done(now):
            return
        step = self.act.data["step"]
        if step["do"] == "toss":
            self.house.toss(step["thing"], self._mouth_x(), self.face)
        elif step["do"] == "tug":
            self.house.switch(now)
        self._did(step, now)
        self.start("idle", now, 0.6)

    def _did(self, step, now):
        """A step is done: a little happier, and it remembers it. Its own doing, so it stirs nothing and is
        no outcome to learn from; only its person's reward for it is."""
        self.happy = clamp(self.happy + things.HAPPY[step["do"]])
        self.house.did(step)
        self.episodes.record(things.words(step, past=True), now, learn.place(self.x), "itself", feel=0.25)

    def rewarded_things(self):
        """What it did with the things in the room that its person rewarded, in words, for its mind."""
        every = [{"thing": t, "do": do, "to": to} for t, dos in things.THINGS.items() for do in dos
                 for to in (things.TO if do == "carry" else ("",))]
        worth = {w: sum(self.assoc.v.get("did:" + w, {}).values()) for w in (things.words(s, past=True) for s in every)}
        return sorted((w for w in worth if worth[w] >= 0.1), key=lambda w: -worth[w])[:3]

    def asleep(self):
        return self.act.name == "sleep"

    def wake(self, now):
        if self.asleep():
            self._slept(now, self.act.age(now))
            self.start("stretch", now, 1.8)
            self.say("*yawn*", now)
            self.canine.woke(now)
            return True
        return False

    def _slept(self, now, seconds):
        """A sleep is over. If it was long enough, what it remembers from before it is firmed up, and the
        strongest of it teaches what predicts what a little more (episodes.py)."""
        if seconds >= episodes.SLEEP_MIN:
            self.episodes.consolidate(now, self.assoc)

    def feed(self, now):
        if self.act.name in ("trick", "eat", "go-eat"):
            return
        self.wake(now)
        self.assoc.notice("key:f", now)
        self.stir("food", now, "filled its bowl with food")
        if self.hunger < 15:
            self.to = BOWL_X + 0.06
            self.start("sniff-bowl", now, None)
            self.tell(f"{self.name} sniffs the bowl. Not hungry.")
            return
        self.stats["meals"] += 1
        self.nose.lay("food", PLACE_X["bowl"], LAYS["fill"], now)
        self.to = BOWL_X + 0.06
        self.start("go-eat", now, None, grow=3.0 if self.hunger > 40 else 1.5, fill=now)
        self.tell("You fill the bowl.")

    def play(self, now):
        if self.act.name in ("trick", "fetch") + OUT:
            return
        self.wake(now)
        if self._too_tired("to play", now):
            return
        self.assoc.notice("key:p", now)
        self.stir("play", now, "threw the ball for it")
        self._outcome("play", now, by="p")
        self.stats["plays"] += 1
        land = self.rng.uniform(0.15, 0.55)
        self.ball = Ball.thrown(YOU_X - 0.02, land)
        self.start("fetch", now, None, land=land, stage="air", thrown=now)

    def walk(self, now):
        if self.act.name in ("trick",) + OUT:
            return
        self.wake(now)
        if self._too_tired("for a walk", now):
            return
        self.assoc.notice("key:w", now)
        self.stir("walk", now, "took it out for a walk")
        self._outcome("walk", now, by="w", where="door")      # a walk starts at the door, wherever it was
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
        if self._snoring(now):
            return
        fresh = min(1.0, (now - self.last_pet) / 20)
        self.last_pet = now
        self.assoc.notice("key:space", now)
        self.nose.lay("person", self.x, LAYS["pet"] * (0.25 + 0.75 * fresh), now)   # here smells of you now
        self.stir("touch", now, "petted it")
        # touch counts as praise (Cook et al. 2016); petting it again at once counts for less, never nothing
        self._outcome("praise", now, by="space", amount=0.5 + 0.5 * fresh)
        self.happy = clamp(self.happy + 6 * fresh)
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
        self.assoc.expire(now)
        self._smell(now)
        self._settle(now)
        self.traits.passed(dt, self.stage)
        self.drifted()
        if self.bubble and now >= self.bubble[2]:
            self.bubble = None
        if self.later and now >= self.later[1]:
            self.say(self.later[0], now, 4.5, thought=True)
            self.later = None
        if isinstance(self.ball, Ball) and not self.ball.resting():
            self.ball.step(dt)
        self.house.step(dt)
        self._steer(dt, SPEED.get(self.act.name, 0))
        if self.holding:
            self.house.move(self.holding, self._mouth_x())
        getattr(self, "_" + self.act.name.replace("-", "_"), self._plain)(now)

    def _steer(self, dt, speed):
        """Go toward self.to: speeding up from a standstill, and slowing so as to stop right there."""
        if self.to is None or not speed:
            self.v = 0.0
            return
        gap = self.to - self.x
        if abs(gap) < 0.005:
            self.x, self.v = self.to, 0.0
            return
        push = speed / GET_GOING
        want = math.copysign(min(speed, math.sqrt(1.6 * push * abs(gap))), gap)   # as fast as it can still stop
        self.v += max(-push * dt, min(push * dt, want - self.v))
        step = self.v * dt
        if step * gap > 0 and abs(step) >= abs(gap):
            self.x, self.v = self.to, 0.0
        else:
            self.x += step
        if abs(self.v) > 0.1 * speed:
            self.face = 1 if self.v > 0 else -1
        elif gap:
            self.face = 1 if gap > 0 else -1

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
            self._outcome("food", now, by="f")      # the meal is the outcome; the bowl is where it came
            self.start("eat", now, 6.0, grow=self.act.data.get("grow", 1.5), fill=self.act.data.get("fill"))

    def _sniff_bowl(self, now):
        if not self.moving():
            self.face = -1
            self.start("sniff", now, 2.0)

    def _go_sniff(self, now):
        if not self.moving():
            self.start("sniff", now, self.rng.uniform(3, 6), kind=self.act.data.get("kind"))

    def _sniff(self, now):
        """When the sniffing is done, what is here is familiar, and each fresh smell it found is a cue."""
        if self.act.done(now):
            found = self.nose.investigate(self.x, now)
            for k in found:
                self.assoc.notice("scent:" + k, now)
            if found:
                journal.write("sniffed", found=found, x=round(self.x, 3))
                for k in found:
                    self.episodes.record(f"sniffed {k}", now, learn.place(self.x), "itself", feel=0.15)
            self.choose(now)

    def _eat(self, now):
        if self.act.done(now):
            self.hunger = clamp(self.hunger - 65)
            self.happy = clamp(self.happy + 8)
            self.nose.weaken("food", PLACE_X["bowl"], LICKED, now)
            self.tell(f"{self.name} licks the bowl clean.")
            self.happened("ate it all up", now, own=True)
            self.grow(self.act.data.get("grow", 1.5), now)
            self.start("happy", now, 1.4)

    def _go_watch(self, now):
        if not self.moving():
            self.start("watch", now, 9.0)

    def _invite(self, now):
        if self.act.done(now):                # no one played: it sits and waits to see if you will
            self.start("sit", now, self.rng.uniform(4, 8))     # seconds: a design choice

    def _go_door(self, now):
        if not self.moving():
            self.face = 1
            self.start("sit", now, self.rng.uniform(6, 12))
            self.say("*whine*", now, 1.5)

    def _go_sneak(self, now):
        if not self.moving():
            self.face = -1
            self.start("sneak", now, 4.0)

    def _sneak(self, now):
        """It licks the bowl. If there was food smell, there were scraps: a small meal, which teaches it
        that the bowl pays (and that going to it unwatched does)."""
        if self.act.done(now):
            bowl = min(1.0, self.smell_at("food", "bowl", now))
            if bowl >= 0.2:
                self.hunger = clamp(self.hunger - 4 * bowl)     # scraps: a design choice, a few mouthfuls
                self.nose.weaken("food", PLACE_X["bowl"], LICKED, now)
                self._outcome("food", now, where="bowl", amount=0.5 * bowl, who="itself",
                              words="scraps from the bowl, unwatched")
                self.happened("licked the bowl while no one was looking", now, own=True)
            self.choose(now)

    def _go_beg(self, now):
        if not self.moving():
            self.face = -1
            self.start("sad", now, 4.0)
            self.say("*whine*", now, 2.0)

    def _cuddle(self, now):
        if not self.moving():
            self.face = 1
            if self.canine.with_you(now) == 1:
                self.start("happy", now, 2.5)
            else:                             # you are not about: it lies down by your chair and waits
                self.start("lie", now, self.rng.uniform(15, 40))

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
            self._slept(now, self.act.age(now))
            self.canine.woke(now)
            self.start("stretch", now, 1.8)

    def _walk(self, now):
        if self.act.done(now):
            self.happy = clamp(self.happy + 18)
            self.tell(f"Back from the walk. {self.name} is happy and a bit tired.")
            self.happened("it came home from the walk", now)
            self.grow(2.0, now)
            self.x = DOOR_X
            self.nose.lay("park", DOOR_X, LAYS["outing"], now)       # the park comes home on its fur
            self.start("lie", now, 3.0)

    def _fetch(self, now):
        """After the ball: it watches it go, then runs to wherever it is now, grabs it once it is low and
        slow enough to catch, and brings it back to you."""
        d = self.act.data
        t = now - d["thrown"]
        b = self.ball
        if d["stage"] in ("air", "chase"):
            if not isinstance(b, Ball):
                b = self.ball = Ball(d["land"])
            if d["stage"] == "air" and b.bounces:
                d["stage"] = "chase"
                self.nose.lay("ball", b.x, LAYS["ball"], now)
            if t < 0.3:                         # watching it go
                self.face = 1 if b.x > self.x else -1
                return
            goal = b.landing() if b.y > 4.0 else b.x     # where it will come down, while it is up
            side = 1 if self.x > goal else -1   # the side it comes at the ball from
            self.to = max(0.0, min(1.0, goal + MOUTH * side))
            near = abs(self.x - self.to) < 0.015
            if near and b.y < 4.0 and (abs(b.vx) < 0.3 or t > 12):
                d["stage"] = "bring"
                self.ball = None                # it is in the dog's mouth
                self.to = YOU_X - 0.1
        elif d["stage"] == "bring":
            if not self.moving():
                self.face = 1
                self.ball = Ball(self.x + MOUTH, 8.0, 0.05, 6.0)     # dropped at your feet: a bounce, a roll
                self.happy = clamp(self.happy + 12)
                self.grow(1.0, now)
                self.start("happy", now, 1.8)

    def choose(self, now):
        """Nothing to do: it does what was waiting, sleeps if it is time, or does the next thing its mind
        decided on. With nothing from its mind, its lower brain picks the behaviour worth most now
        (canine.Canine.choose)."""
        if self.intent:
            self.want(*self.intent, now)
            return
        hour = time.localtime(now).tm_hour
        night = hour >= 22 or hour < 6
        if night and self.energy < 70:     # the one rule kept: night is for sleeping, the dog's day set by yours
            self.errand = []
            self.canine.begin(None, now)
            self.sleep(now)
            return
        if not self.canine.drowsy(now):
            if self._next_step(now):       # what its mind decided on
                return
        else:                              # sleep is the body's: a plan does not keep it up
            self.errand = []
            self.canine.begin(None, now)
            self.sleep(now, self.canine.nap_seconds())
            return
        wants, own = self.choices()
        does, why = self.canine.choose(self, now, wants, own)
        self.why = dict(why, does=does, by="itself")
        journal.write("decide", does=does, by="itself", **why)
        self._behave(does, now)

    # ------------------------------------------------------------ keeping ----

    def to_dict(self, now):
        return {"name": self.name, "born": self.born, "seed": self.seed, "growth": round(self.growth, 2), "grew": self.grew,
                "hunger": round(self.hunger, 2), "energy": round(self.energy, 2), "happy": round(self.happy, 2),
                "training": self.training, "rest_until": self.rest_until, "focus": self.focus,
                "stats": self.stats, "last_seen": now, "asleep": self.asleep(), "traits": self.traits.to_dict(),
                "done": self.canine.done, "learn": self.assoc.to_dict(),
                "nose": self.nose.to_dict(now), "bond": round(self.bond, 4),
                "house": self.house.to_dict(), "recent": self.recent}

    @classmethod
    def from_dict(cls, d, plan, now):
        p = cls(journal.plain(d["name"]), plan, now=d["born"], seed=d["seed"])
        p.rng = random.Random(p.seed ^ int(now))
        # an old file: the traits its seed gives, moved as far as the old four-trait drift ("nature") had them
        p.traits = canine.Traits.from_dict(d.get("traits"), p.seed, nature=d.get("nature"))
        p.canine = canine.Canine(canine.BERNESE, now, random.Random(p.seed ^ int(now) ^ 1), p.traits)
        done = d.get("done")
        p.canine.done = {str(k): int(v) for k, v in done.items() if isinstance(v, (int, float))} \
            if isinstance(done, dict) else {}
        for k in ("growth", "hunger", "energy", "happy"):
            setattr(p, k, float(d.get(k, getattr(p, k))))
        grew = d.get("grew")
        if isinstance(grew, list) and len(grew) == 2:
            p.grew = [str(grew[0]), float(grew[1])]
        p.stats.update(d.get("stats", {}))
        p.training = {k: dict(v) for k, v in d.get("training", {}).items() if isinstance(v, dict)}
        for name in list(p.training):
            p._rec(name)                  # an old file's levels become strengths
        p.assoc = learn.Associations.from_dict(d.get("learn"), p.traits.vocab_capacity)
        if "learn" not in d:              # an old file: it knows the words of the tricks it knew, as praise words
            for name in p.known_tricks():
                for w in trick_words(name):
                    if p.assoc.notice("word:" + w, now):
                        p.assoc.v["word:" + w]["praise"] = 0.5
            p.assoc.fresh.clear()
        p.nose = nose.ScentMap.from_dict(d.get("nose"), BACKGROUND)   # an old file: only the room's own smells
        p.bond = bond_of(d)
        p.house = things.House.from_dict(d.get("house"))              # an old file: everything where it began
        p.recent = recent_of(d.get("recent"))
        p.rest_until = float(d.get("rest_until", 0))
        p.focus = d.get("focus")
        p._opened = set(p.open_tricks())
        p.refocus()
        apart = now - d.get("last_seen", now)
        p.away(apart, d.get("asleep", False), now)
        p.act = Act("sleep", now, None) if d.get("asleep") and p.energy < 99 else Act("idle", now, 1.0)
        p.x = BED_X if p.act.name == "sleep" else 0.5
        p.seen_at = now                   # the window has just opened: you are here
        if apart >= GREET_AFTER:
            p.greet(apart, now)
        return p

    def away(self, seconds, was_asleep=False, now=None):
        """Time passed with the window closed: it napped a good part of it, and minded being left as much
        as its separation trait says."""
        s = max(0.0, min(seconds, AWAY_CAP))
        if s <= 0:
            return
        self.traits.passed(seconds, self.stage)      # all of it: a month away changes it more than a day
        self.drifted()
        self.hunger = clamp(self.hunger + HUNGER_PER_S * s)
        self.energy = clamp(self.energy + REST_PER_S * s * (0.6 if was_asleep else 0.35) - TIRE_PER_S * s)
        # it missed you, but it does not despair: 0.6 of the usual gloom for a middling dog, as before
        self.happy = clamp(self.happy - GLOOM_PER_S * s * (0.3 + 0.6 * self.traits.separation), lo=25)
        if now is not None and s >= HOUR:
            # it slept some of that time, so what came before is firmed up. The saved memories are not
            # loaded yet (memory.json comes with the mind), so this waits until they are (settle_away).
            self.slept_away = now

    def settle_away(self):
        """The sleep it had while the window was closed firms up what it remembered from before, once
        its memories are all in one store (mind.Memory.attach). What happened after it woke, such as
        the greeting, was not slept on."""
        when, self.slept_away = self.slept_away, None
        if when is not None:
            self.episodes.consolidate(when, self.assoc, before=when)


def recent_of(saved):
    """What just happened, from a save file. An old file has none, and what cannot be read is left out."""
    out = []
    for r in saved if isinstance(saved, list) else []:
        words = r.get("words") if isinstance(r, dict) else None
        at, times = (r.get("at"), r.get("times", 1)) if words else (None, 1)
        if (isinstance(words, list) and all(isinstance(w, str) for w in words) and isinstance(at, (int, float))
                and isinstance(times, int)):
            out.append({"at": at, "words": [journal.plain(w)[:400] for w in words], "own": bool(r.get("own")),
                        "times": times})
    return out[-RECENT:]


def bond_of(d):
    """The bond from a save file. An old file has none: it is grown from the meals, games and walks the
    dog has had, as if each was one good thing from you."""
    try:
        return max(0.0, min(1.0, float(d["bond"])))
    except (KeyError, TypeError, ValueError):
        pass
    stats = d.get("stats") if isinstance(d.get("stats"), dict) else {}
    good = sum(int(stats.get(k, 0) or 0) for k in ("meals", "plays", "walks") if isinstance(stats.get(k, 0), (int, float)))
    return round(1 - (1 - BOND_START) * (1 - BOND_RATE) ** good, 4)


def migrate(old, trick):
    """A training record from before trials (a level, and sessions toward the next) as a strength: the
    same share of the way to MASTERED. A mastered trick starts halfway from MASTERED to perfect, so one
    unrewarded cue does not undo it: a design choice, as a trick long mastered is not on the edge."""
    sessions = trick["sessions"] if trick else [3, 3, 3]
    top = len(sessions)
    try:
        level, progress = int(old.get("level", 0)), float(old.get("progress", 0))
    except (TypeError, ValueError):
        level, progress = 0, 0.0
    if level >= top:
        s = (1 + MASTERED) / 2
    else:
        s = MASTERED * (max(0, level) + min(1.0, max(0.0, progress) / sessions[max(0, level)])) / top
    s = round(s, 4)
    return {"strength": s, "best": s, "tries": 0}


def clock(seconds):
    s = int(seconds + 0.999)
    return f"{s // 60}:{s % 60:02d}"


# ------------------------------------------------------------------ the file ----

def home():
    return os.environ.get("MY_PET_HOME") or os.path.join(os.path.expanduser("~"), ".my-pet")


def save(pet, now, where=None):
    path = os.path.join(where or home(), "pet.json")
    files.write(path, pet.to_dict(now))


def load(plan, now, where=None):
    """The saved pet, or None if there is none yet. Raises files.Damaged if it cannot be read."""
    path = os.path.join(where or home(), "pet.json")
    try:
        d = files.read(path)
    except FileNotFoundError:
        return None
    return Pet.from_dict(d, plan, now)
