"""The organism's life: its needs, what it senses, what it does, and how it makes itself. Draws nothing.

It starts as a little grey matter in a bare room. What it becomes is its own doing: its mind (mind.py, Claude)
decides what it does next and what it makes, and writes each making down in the organism's language
(language.py). This file is the world those decisions happen in. It keeps what cannot be argued with:

- Matter. Every making costs matter, by what it is and how big. Matter seeps in slowly, comes when the presence
  feeds it, and comes from things it made to feed it. It can only make what it can pay for.
- The body. What it can do and sense comes from the parts it has made (language.grants): with no mover it stays
  where it is; with no eye it is not told what is in the room. What the presence says reaches it whatever it has
  made, and what has been said between them is kept (talk).
- Time. It tires and must rest; its ease wears down, faster at night with no light; a making is followed by a
  wait before the next.

Time is always passed in. tick() is called every frame; touch(), feed() and hear() are what the presence can do;
direct(), begin_making(), finish_making(), fail_making() and named() are how its mind acts on it. When its mind
has left it nothing to do it chooses for itself (choose()), and with no mind it makes by chance (by_chance(),
instinct.py). What it is, what it has made and what happened lately are kept in organism.json, and what was made is
checked again when it is read.
"""

import contextlib
import heapq
import math
import os
import random
import re
import shutil
import time

from mypet import files, journal
from mypet.things import phase

from . import instinct
from . import language as lang
from .acts import ACTS, CHOSEN, HELD, MOVING, Do

# -------------------------------------------------------------- the numbers ----
# Design choices, not findings: they set the pace of a life.

START = {"matter": 60.0, "energy": 90.0, "ease": 60.0}
MATTER_H = 12.0            # matter that seeps in an hour, at an ease of 50
FEEDER_H = 4.0             # more from each thing that feeds it, up to FEEDERS of them
FEEDERS = 3
GATHER = 2.5               # how much faster matter seeps in while it gathers
ENERGY_H = 10.0            # energy an hour awake; EFFORT times that while moving, gathering or doing an ability
EFFORT = 3.0
REST_H = 240.0             # energy an hour at rest (a full rest in 20 minutes); RESTED times that on a thing to rest on
RESTED = 1.5
EASE_H = 24.0              # ease an hour; DARK times that at night with no light, ASLEEP times that at rest
DARK, ASLEEP = 1.5, 0.3
TIRED, WOKEN = 15.0, 95.0  # energy it falls to rest at, and wakes at
DULL = 25.0                # ease under which it is dull
SPILLING = 90.0            # matter over which it is spilling
WELL = 50.0                # matter it waits for, with no mind, before it makes anything by chance
FEEDS = (12.0, 6.0, 3.0, 1.0)   # what each feeding in a row is worth
FED_S = 3600.0             # seconds unfed after which a feeding is worth the most again
MOUTHFUL = 1.5             # how much more a feeding is worth to a thing with a mouth
NEW_COLOUR = 0.35          # the chance that what it is fed is of a colour it does not hold yet
TOUCH, TOUCH_S = 4.0, 60.0 # ease from a touch, and the seconds until another is worth as much
VOICE = 5.0                # ease from being spoken to
TALK = 24                  # lines kept of what has been said between it and the presence
MADE = 4.0                 # ease from making something
DOZE = 25.0                # energy under which it may choose to rest of itself
FRESH = 60.0               # energy over which its mind is not offered rest, and a touch wakes it
AGED = 1200.0              # seconds in one place before being rooted presses on one that leans to restlessness
UNSEEN_S = 90.0            # seconds after something it could not see that being blind presses on it
PLAN_S = 300.0             # seconds within which it may go over what its mind last decided once more, before it drifts
COOL = 90.0                # seconds after a making before the next


def _per_day():
    """Makings a day at most, or None for no limit, which is how it is unless MY_ORGANISM_MAKES_PER_DAY is a
    whole number (held to 0 or more). Matter is what a making costs, and that is the limit that is always there."""
    try:
        return max(0, int(os.environ["MY_ORGANISM_MAKES_PER_DAY"]))
    except (KeyError, ValueError):
        return None


PER_DAY = _per_day()
UNMAKE_AFTER = 1800.0      # seconds before something it made can be unmade
MAKE_MOST = 150.0          # seconds it will wait, gathered, for its mind to write a making down
STEP_S = 12.0              # seconds a step of doing something lasts
NEAR = 0.08                # how near a thing must be to use it without moving, as a share of the room
FELT = 0.25                # how far its feelers reach
ROOM_U = 80.0              # units of floor a share of the room is drawn, until a frame has said (see blocks)
DEPTH_U = 32.0             # units from the wall's foot to the front edge, as drawn (room.BACK to room.FRONT)
STAND_Z = 2.5 / DEPTH_U    # a thing's foot stands this far behind where the organism stands to use it
BLOCK_Z = 2.0 / DEPTH_U    # what stands on the floor is this deep, each way from its foot: it goes round it
WAY_X, WAY_Z = 0.02, 0.025  # the grid it finds its way round things over: across, and from the wall forward
AWAY_MOST = 24 * 3600.0
THERE_S = 600.0            # seconds after the presence last did anything that it is still there
RECENT, RECENT_OWN, RECENT_S = 14, 5, 1800.0
WORDS, MOST_WORDS = 3, 10  # words in a thought at the start, and at most; one more for each part, thing and ability
ANSWER_WORDS = 8           # words a thought that answers the presence may have, however young it is
BARE_S = 600.0             # seconds making none of its surroundings before a bare place presses on it (a quarter of
                           # that the first time, from its birth)
AROUND = 4                 # how much of its surroundings it holds (pieces of scenery, its wall, floor and air if made)
                           # before a bare place no longer presses
LEANINGS = (("stillness", "restlessness"), ("inward", "outward"), ("softness", "edges"), ("dimness", "brightness"),
            ("one", "many"))
USE_S = {"rest": None, "feed": 5.0, "light": 5.0, "play": 6.0, "plain": 5.0}
PLAY, SUP = 8.0, 5.0       # ease from playing with a thing, matter from feeding at one with a mouth
AGAIN_S = 600.0            # seconds within which doing the same thing again is worth half as much each time
# Names nothing it makes may take: they mean something else where its mind picks from a list.
RESERVED = frozenset(str(d) for d in Do) | {"here", "nothing", "body", "wall", "floor", "air", lang.UNMAKE}
UNMAKE_TOLD = 24           # makings it is offered to unmake at most: the oldest of each kind in turn
NUMBERS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen",
           "fourteen", "fifteen", "sixteen")      # what a name is numbered with, when others have it
# Acts a mote of matter landing near it draws it out of.
IDLE = frozenset({Do.PULSE, Do.STILL, Do.GATHER, Do.WANDER, Do.WATCH, Do.LISTEN, Do.FEEL, Do.SHINE})


def home():
    return os.environ.get("MY_ORGANISM_HOME") or os.path.join(os.path.expanduser("~"), ".my-organism")


def ident(text):
    """What a making is known by in the ledger, from a saved file: letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", str(text or ""))[:12]


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def day(now):
    return time.strftime("%Y-%m-%d", time.localtime(now))


def _inside(p, box):
    x0, x1, z0, z1 = box
    return x0 < p[0] < x1 and z0 < p[1] < z1


def _crosses(a, b, box):
    """How far along the way from a to b it first goes inside box, 0 to 1, or None if it never does (Liang and
    Barsky's clipping: only the open box counts, so a way along its edge is clear)."""
    lo, hi = 0.0, 1.0
    for p, q in ((a[0] - b[0], a[0] - box[0]), (b[0] - a[0], box[1] - a[0]),
                 (a[1] - b[1], a[1] - box[2]), (b[1] - a[1], box[3] - a[1])):
        if abs(p) < 1e-12:
            if q <= 1e-9:
                return None
            continue
        r = q / p
        if p < 0:
            lo = max(lo, r)
        else:
            hi = min(hi, r)
    return lo if hi - lo > 1e-6 else None


def ago(seconds):
    if seconds < 8:
        return "just now"
    if seconds < 90:
        return f"{round(seconds / 5) * 5:.0f} seconds ago"
    return f"{round(seconds / 60):.0f} minutes ago"


class Act:
    """What the body is doing now. seconds None: until its handler ends it."""

    def __init__(self, name, now, seconds=None, **data):
        self.name, self.t0, self.seconds, self.data = name, now, seconds, data

    def age(self, now):
        return now - self.t0

    def done(self, now):
        return self.seconds is not None and now - self.t0 >= self.seconds


class Organism:
    def __init__(self, now=None, seed=None):
        now = time.time() if now is None else now
        self.seed = random.randrange(1 << 30) if seed is None else int(seed)
        self.born = now
        self.rng = random.Random(self.seed)
        born = random.Random(f"born-{self.seed}")      # what it is born with never depends on what happens after
        self.name, self.who, self.wants = "", "", ""
        self.matter, self.energy, self.ease = START["matter"], START["energy"], START["ease"]
        self.body = dict(lang.BODY0)
        self.parts, self.things, self.abilities, self.scenery = [], [], [], []
        self.wall, self.floor, self.air = dict(lang.WALL0), dict(lang.FLOOR0), dict(lang.AIR0)
        self.colours = [lang.FIRST] + born.sample(sorted(c for c in lang.COLOURS if c != lang.FIRST), 2)
        self.apt = {w: round(born.uniform(*lang.APT), 2) for w in lang.WHATS if w not in lang.LATER}
        self.leanings = {a: round(born.uniform(-1, 1), 2) for a, _ in LEANINGS}
        for w in lang.LATER:           # each from a stream of its own, so what a seed was born with stays as it was
            self.apt[w] = round(random.Random(f"apt-{self.seed}-{w}").uniform(*lang.APT), 2)
        self.made = []                 # everything it has made, in order: the ledger
        self.ever = {}                 # group -> how many it has ever made in it, for the price
        self.serial = 0
        self.described = 0             # how many things it had made when it last said who it is
        self.plan, self.plan_at = [], float("-inf")    # what its mind last decided, and when
        self.again = 0                 # how many more times it may go over that
        self.moved_at = now            # when it was last somewhere else
        self.today = [day(now), 0]     # the day, and the makings begun in it
        self.last_make = now - COOL + 40.0             # its first making may come 40 seconds into its life
        self.fed = []                  # when it was fed, lately
        self.last_touch = float("-inf")
        self.used = {}                 # what it did -> (times lately, when), for doing it again being worth less
        self.deeds = {}                # what it did -> how often, ever
        self.x, self.face, self.to, self.v = 0.5, 1, None, 0.0
        self.z = lang.LINE             # how far from the wall it stands: 0 against it, 1 at the front edge
        self.toz = None                # how far from the wall it is going; None: it keeps its depth
        self.way = []                  # the corners still to go round after (to, toz), each (x, z)
        self.act = Act(Do.PULSE, now, 4.0)
        self.errand, self.why = [], {}
        self.making = None             # what it has gathered itself to make, while its mind writes it down
        self.unfinished = False        # a making that came to nothing, until the next one works
        self.recent = []               # what happened lately: the timeline its mind is told
        self.talk = []                 # what has been said between it and the presence: {"at", "who", "words"}
        self.bubble, self.later = None, None
        self.news, self.log = [], []
        self.motes = []                # matter it was fed, falling or lying: {"x", "z", "colour", "at", "worth"}
        self.sounds = []               # sounds to be played, for the screen to take
        self.flash = None              # (what, when): something to show for a moment (a touch, a making)
        self.seen_at, self.focused = now, None
        self.changed = None            # when the presence last did something its mind has not thought about
        self.did_at = float("-inf")    # when the presence last did anything
        self._grants = None
        self.before = False            # read from a file saved before it had surroundings: save keeps that file

    # ------------------------------------------------------------ its body ----

    def grants(self):
        """What its parts let it do and sense (language.grants)."""
        if self._grants is None:
            self._grants = lang.grants(self.parts)
        return self._grants

    def spec(self):
        """Its body as body.draw takes it."""
        return {"body": self.body, "parts": self.parts}

    def asleep(self):
        return self.act.name == Do.REST or (self.act.name == Do.USE and self.act.data["thing"]["use"] == "rest")

    def moving(self):
        return self.to is not None and (bool(self.way) or math.hypot(*self._gap()) > 1e-3)

    def at(self):
        """Where it is on the floor, (x, z)."""
        return self.x, self.z

    def gap(self, thing):
        """How far a thing is from it, as a share of the room's width: on the floor from where it would stand to use
        it; on the wall across only, since it reaches up to it from anywhere under it."""
        if thing["on"] == "floor":
            return lang.apart((thing["x"], lang.z_of(thing)), self.at())
        return abs(thing["x"] - self.x)

    def held(self):
        """How many things it has made and still has."""
        return len(self.parts) + len(self.things) + len(self.abilities)

    def around(self):
        """How much of its surroundings it holds: each piece of scenery, and its wall, floor and air if made."""
        return (len(self.scenery) + (self.wall != lang.WALL0) + (self.floor != lang.FLOOR0)
                + bool(lang.has_air(self.air)))

    def words(self, answering=False):
        """How many words a thought of its may have: a few at first, more as it makes more of itself. A thought that
        answers the presence may have at least ANSWER_WORDS."""
        n = min(MOST_WORDS, WORDS + self.held())
        return max(n, ANSWER_WORDS) if answering else n

    def there(self, now):
        """Whether the presence is there."""
        return self.focused is not False and now - self.seen_at < THERE_S

    def lit(self, now):
        """Whether it has light: by day, or from a thing that gives light, or from its own glow."""
        return (phase(time.localtime(now).tm_hour) != "night" or self.grants()["light"]
                or any(t["use"] == "light" for t in self.things))

    def can_reach(self, thing):
        return self.grants()["speed"] > 0 or self.gap(thing) <= NEAR + 1e-9

    def senses(self, thing):
        """Whether it knows a thing of its own is there: it made it, so it does, but where it is it knows only
        with an eye, or with feelers when it is near."""
        g = self.grants()
        return g["see"] or self.gap(thing) <= (FELT if g["feel"] else NEAR) + 1e-9

    def leaning(self):
        """How it leans, in words: its two strongest leanings, then the rest, which it leans toward a little."""
        ranked = sorted(zip(LEANINGS, self.leanings.values()), key=lambda p: -abs(p[1]))
        strong = [f"{'strongly ' if abs(v) > 0.6 else ''}toward {hi if v > 0 else lo}" for (lo, hi), v in ranked[:2]]
        weak = [hi if v > 0 else lo for (lo, hi), v in ranked[2:]]
        return " and ".join(strong) + ", and a little toward " + ", ".join(weak)

    # --------------------------------------------------------- telling of it ----

    def jot(self, kind, words):
        """A line for the side panel's log."""
        self.log.append((time.time(), kind, words))
        del self.log[:-200]
        journal.write("screen." + kind, words=words)

    def tell(self, words):
        """News for the person: not something the organism knows of."""
        self.news.append(words)
        del self.news[:-20]
        self.jot("news", words)

    def say(self, words, now, seconds=4.0, thought=False):
        self.bubble = (words, now, now + seconds, thought)
        self.jot("thinks" if thought else "says", words)

    def happened(self, words, now, own=False):
        """Something happened that the organism knows of: it goes on the timeline its mind is told. What it did
        itself runs together into one entry."""
        last = self.recent[-1] if self.recent else None
        if own and last and last["own"]:
            if last["words"][-1] != words:
                last["words"] = (last["words"] + [words])[-RECENT_OWN:]
            last["at"] = now
        elif last and not own and not last["own"] and last["words"] == [words]:
            last["times"], last["at"] = last["times"] + 1, now
        else:
            self.recent.append({"at": now, "words": [words], "own": own, "times": 1})
            del self.recent[:-RECENT]

    def talked(self, who, words, now, after=None):
        """A line of what has been said between it and the presence: who said it ("you" for the presence, "it" for
        itself) and the words, on one line. after is the line it answers: it goes right after that one, and no later
        than the line said since, or nowhere if that line is no longer kept. The newest TALK lines are kept."""
        words = journal.line(words, 200)
        at = len(self.talk) if after is None else next((i + 1 for i, e in enumerate(self.talk) if e is after), None)
        if words and at is not None:
            if at < len(self.talk):
                now = min(now, self.talk[at]["at"])
            self.talk.insert(at, {"at": now, "who": who, "words": words})
            del self.talk[:-TALK]

    def timeline(self, now):
        """What happened lately, oldest first, as (seconds ago, words, whether it was its own doing)."""
        out = []
        for e in self.recent:
            if now - e["at"] > RECENT_S:
                continue
            words = ("you " + ", then ".join(e["words"])) if e["own"] else e["words"][0]
            if e["times"] > 1:
                words += f" ({e['times']} times)"
            out.append((max(0.0, now - e["at"]), words, e["own"]))
        return out

    # ----------------------------------------------- what the presence can do ----

    def seen(self, now):
        self.seen_at = now
        if self.focused is False:      # a key only comes from a window that has focus
            self.focused = True

    def window_focus(self, on, now):
        self.focused = on
        if on:
            self.seen_at = now

    def _stirred(self, now):
        self.changed = self.did_at = self.seen_at = now

    def touch(self, now):
        """The presence touches it."""
        fresh = max(0.0, min(1.0, (now - self.last_touch) / TOUCH_S))
        self.last_touch = now
        self._eased(TOUCH * fresh)
        self.happened("the presence touched you" if self.grants()["see"] else "something touched you", now)
        self.flash = ("touch", now)
        self.sounds.append("touch")
        self._stirred(now)
        journal.write("touch", ease=round(self.ease, 1), fresh=round(fresh, 2))
        if self.asleep() and self.energy > FRESH:            # tired, it stirs and sleeps on
            self.start(Do.WAKE, now, 1.5)
        elif self.act.name not in HELD and not self.asleep():
            self.start(Do.TOUCHED, now, 1.2)

    def feed(self, now):
        """The presence feeds it: a mote of matter falls into the room, near it. It is worth less each time in a
        row, and now and then is of a colour the organism does not hold yet."""
        self.fed = [t for t in self.fed if now - t < FED_S] + [now]
        worth = FEEDS[min(len(self.fed), len(FEEDS)) - 1]
        new = [c for c in sorted(lang.COLOURS) if c not in self.colours]
        fresh = new and len(self.colours) < lang.MOST_COLOURS and self.rng.random() < NEW_COLOUR
        colour = self.rng.choice(new) if fresh else self.rng.choice(self.colours)
        spread = 0.2 if self.grants()["speed"] > 0 else 0.02
        x, z = clamp(self.x + self.rng.uniform(-spread, spread), *lang.EDGE), self.z
        if spread > 0.1:                                     # near it, in front or behind, and not in a thing
            z = clamp(self.z + self.rng.uniform(-spread, spread) / lang.DEPTH, 0.0, 1.0)
            x, z = self._clear(x, z)
        self.motes.append({"x": round(x, 3), "z": round(z, 3), "colour": colour, "at": now, "worth": worth})
        if len(self.motes) > 6:                              # only so much lies about: the least of it goes
            self.motes.remove(min(self.motes, key=lambda m: m["worth"]))
        self.sounds.append("mote")
        self._stirred(now)
        journal.write("feed", worth=worth, colour=colour, x=round(x, 3), z=round(z, 3))

    def hear(self, words, now):
        """The presence says something. It always reaches the organism, ear or not: the words are kept with what
        has been said between them, and its timeline has that it was spoken to."""
        self.talked("you", words, now)
        self._eased(VOICE * 0.5 ** self._again("spoken", now))
        self.happened("the presence spoke to you", now)
        self.flash = ("sound", now)
        self._stirred(now)
        if self.asleep() and self.energy > FRESH:            # as a touch does: tired, it sleeps on
            self.start(Do.WAKE, now, 1.5)
        elif self.act.name not in HELD and not self.asleep():
            self.start(Do.LISTEN, now, 3.0)

    # ------------------------------------------------------------ its needs ----

    def needs(self, dt, now):
        asleep = self.asleep()
        seep = MATTER_H * (0.5 + self.ease / 100) * (GATHER if self.act.name == Do.GATHER else 1.0)
        seep += FEEDER_H * min(FEEDERS, sum(t["use"] == "feed" for t in self.things))
        self.matter = clamp(self.matter + seep * dt / 3600)
        if asleep:
            on_thing = self.act.name == Do.USE
            self.energy = clamp(self.energy + REST_H * (RESTED if on_thing else 1.0) * dt / 3600)
        else:
            effort = EFFORT if self.moving() or self.act.name in (Do.GATHER, Do.DO) else 1.0
            self.energy = clamp(self.energy - ENERGY_H * effort * dt / 3600)
        wear = EASE_H * (1.0 if self.lit(now) else DARK) * (ASLEEP if asleep else 1.0)
        self.ease = clamp(self.ease - wear * dt / 3600)

    def away(self, seconds, now):
        """Time passed with the window closed: matter seeps in at half the rate, it rests, its ease wears down."""
        seconds = max(0.0, min(AWAY_MOST, seconds))
        self.matter = clamp(self.matter + 0.5 * MATTER_H * seconds / 3600)
        self.energy = clamp(self.energy + REST_H * seconds / 3600)
        self.ease = max(min(self.ease, 25.0), self.ease - EASE_H * ASLEEP * seconds / 3600)
        if seconds >= 3600:
            self.last_make = min(self.last_make, now - 10 * COOL)     # it may make something soon after waking
            self.happened("you woke; a long stillness has passed", now)
        journal.write("away", seconds=round(seconds), matter=round(self.matter, 1), ease=round(self.ease, 1))

    def _eased(self, by):
        """Its ease changed. What eases it eases it less the more at ease it already is (by half at 50, not at all
        at 100), so its ease settles where what it has to ease it meets what wears it down: higher the more it
        has, and not simply full whenever anyone is there."""
        if by > 0:
            by *= (100.0 - self.ease) / 100.0
        self.ease = clamp(self.ease + by)

    def _again(self, what, now):
        """How many times it has done this lately, before this time: each halves what it is worth."""
        n, at = self.used.get(what, (0, now))
        if now - at > AGAIN_S:
            n = 0
        self.used[what] = (n + 1, now)
        return n

    # ------------------------------------------------------ what it can do ----

    def repertoire(self, now=None):
        """What it may choose to do now, as {name: what that is}: the acts its body allows, and its abilities."""
        g = self.grants()
        out = {}
        for do in CHOSEN:
            need = ACTS[do].needs
            if need and not g[need]:
                continue
            if do == Do.USE and not any(self.can_reach(t) for t in self.things):
                continue
            if do == Do.REST and self.energy > FRESH:
                continue
            out[str(do)] = ACTS[do].means
        for a in self.abilities:
            if a["at"] == "here" or any(t["name"] == a["at"] and self.can_reach(t) for t in self.things):
                out[a["name"]] = f"{a['words']} (your own)"
        return out

    def places(self):
        """The things of its own it can get to."""
        return [t["name"] for t in self.things if self.can_reach(t)]

    def thing(self, name):
        return next((t for t in self.things if t["name"] == name), None)

    def ability(self, name):
        return next((a for a in self.abilities if a["name"] == name), None)

    def why_not_direct(self):
        """Why its mind cannot send it anywhere just now, or ""."""
        if self.asleep():
            return "at rest"
        if self.energy < TIRED:
            return "too tired"
        if self.act.name == Do.MAKE:
            return "gathered into a making"
        return ""

    def direct(self, steps, now):
        """Its mind's plan for the next couple of minutes: steps of {"do", "at"}. Only what it can do is kept."""
        can, places = self.repertoire(now), self.places()
        clean, last = [], None
        for s in steps if isinstance(steps, list) else []:
            if not isinstance(s, dict):
                continue
            do, at = str(s.get("do", "")), str(s.get("at", "here"))
            if do not in can or do == last:
                continue
            if at not in places:
                at = "here"
            if do == Do.USE and at == "here":
                continue
            clean.append({"do": do, "at": at})
            last = do
        clean = clean[:8]
        journal.write("direct", steps=clean, refused=self.why_not_direct())
        if self.why_not_direct():
            return []
        self.errand = list(clean)
        self.plan, self.plan_at, self.again = list(clean), now, 1 if clean else 0
        if clean and self.act.name not in HELD | {Do.GO, Do.DO, Do.USE}:
            self._next_step(now)
        return clean

    def _next_step(self, now):
        by = "its mind"
        if not self.errand and self.again and now - self.plan_at < PLAN_S:
            # It goes over what it last decided once more: what it may still do, and never back to rest.
            self.again -= 1
            can = self.repertoire(now)
            self.errand = [dict(s, again=True) for s in self.plan
                           if s["do"] in can and s["do"] != Do.REST and not self._bed(s)]
        while self.errand:
            step = self.errand.pop(0)
            if self._behave(step["do"], step["at"], now, "its plan" if step.get("again") else by):
                return True
        return False

    def _bed(self, step):
        thing = self.thing(step["at"]) if step["do"] == Do.USE else None
        return bool(thing and thing["use"] == "rest")

    def _behave(self, do, at, now, by):
        """Set out to do one thing. Returns whether it could."""
        ability = self.ability(do)
        thing = self.thing(at) if at != "here" else None
        if ability:
            thing = self.thing(ability["at"]) if ability["at"] != "here" else None
            if ability["at"] != "here" and not (thing and self.can_reach(thing)):
                return False
            self._go(*(self._use_spot(thing) if thing else self.at()), now, then=("do", ability))
            words = f"did your {ability['name']}"
        elif do == Do.USE:
            if not (thing and self.can_reach(thing)):
                return False
            if thing["use"] == "rest" and self.energy >= WOKEN:      # rested: it would only get straight up again
                return False
            self._go(*self._use_spot(thing), now, then=("use", thing))
            words = f"went to your {thing['name']}"
        elif do == Do.REST:
            if thing and thing["use"] == "rest" and self.can_reach(thing):
                self._go(*self._use_spot(thing), now, then=("use", thing))
            else:
                self.start(Do.REST, now)
            words = "rested"
        elif do == Do.WANDER:
            if not self.grants()["speed"]:
                return False
            self._set_off(*self._wander_to())
            self.start(Do.WANDER, now)
            words = ACTS[Do.WANDER].done
        elif do in ACTS and Do(do) in CHOSEN:
            need = ACTS[Do(do)].needs
            if need and not self.grants()[need]:
                return False
            self.start(Do(do), now, 2.5 if do == Do.CALL else STEP_S)
            if do == Do.CALL:
                self.sounds.append("call")
            words = ACTS[Do(do)].done
        else:
            return False
        self.why = {"does": do, "at": at, "by": by}
        if by == "its mind":                                # what it chose to do, not what it drifted into
            self.deeds[do] = self.deeds.get(do, 0) + 1
        self.happened(words, now, own=True)
        journal.write("decide", does=do, at=at, by=by)
        return True

    def start(self, name, now, seconds=None, **data):
        if name not in MOVING:
            self.to, self.toz, self.way = None, None, []
        self.act = Act(name, now, seconds, **data)
        journal.write("act", name=str(name), seconds=seconds)
        return self.act

    def _gap(self):
        """How far it still has to go on this leg, across and toward the front, as shares of the width."""
        gz = (self.toz - self.z) * lang.DEPTH if self.toz is not None else 0.0
        return self.to - self.x, gz

    def _use_spot(self, thing):
        """Where it stands to use a thing: in front of it on the floor, against the wall under it on the wall. If
        another thing on the floor stands there, it stands in front of that one, or behind it (see _clear)."""
        return self._clear(thing["x"], lang.z_of(thing), but=thing)

    def _go(self, x, z, now, then):
        """Go to (x, z) and then do something there: ("use", thing), ("do", ability) or ("eat", mote). With no way
        to move it does it where it is."""
        if self.grants()["speed"] > 0 and lang.apart((x, z), self.at()) > 0.02:
            self._set_off(x, z)
            self.start(Do.GO, now, then=then)
        else:
            self._arrive(then, now)

    def _set_off(self, x, z):
        """Set out for a place, round whatever stands in the way."""
        way = self._route(self.at(), (clamp(x, *lang.EDGE), clamp(z, 0.0, 1.0)))
        (self.to, self.toz), self.way = way[0], way[1:]
        self._planned = getattr(self, "_units", None)

    def _stale(self):
        """Whether the way it is on was found for breadths the picture no longer draws: before the first frame, or
        in a window of another size (see blocks). A tenth of a unit is let go, so that it is not found anew at
        every frame while the view eases."""
        now, then = getattr(self, "_units", None), getattr(self, "_planned", None)
        if now is None or now == then:
            return False
        return then is None or abs(now[0] / then[0] - 1) > 0.05 or abs(now[1] - then[1]) > 0.01

    def blocks(self, but=None):
        """What stands on the floor in its way, as boxes (x0, x1, z0, z1) it keeps its middle out of: each thing as
        broad as it is drawn and most of its own body's half on each side, and BLOCK_Z each way from its foot. but:
        a thing left out. Breadths are as the last frame drew them (room sets _units: units of floor a share of the
        room is, and the share of its way a broad body is kept in at each end), and as large as the thing's depth
        is drawn. Its x is a share of its own way, kept in, so each box is moved and stretched to match."""
        units, kept = getattr(self, "_units", None) or (ROOM_U, 0.0)
        lo, hi = lang.EDGE

        def mine(share):                                    # where it stands to be drawn at this share of the room
            return lo + (share - lo - kept * (hi - lo)) / (1 - 2 * kept)

        out = []
        for t in self.things:
            if t["on"] != "floor" or t is but:
                continue
            ex = [lang.extent(s) for s in t["shapes"]]
            wide = (max(max(-e[0], e[1]) for e in ex) if ex else 4.0) + 0.7 * self.body["w"] / 2
            hx = wide * lang.near(lang.z_of(t)) / units
            foot = lang.z_of(t) - STAND_Z
            out.append((mine(t["x"] - hx), mine(t["x"] + hx), foot - BLOCK_Z, foot + BLOCK_Z))
        return out

    def _clear(self, x, z, but=None):
        """A place on the floor moved, if it must be, out of whatever stands there (but that thing): in front of
        it, or behind it if the front edge is too near."""
        for _ in range(12):                                 # out of its box, and the grid's half step round it
            box = next((b for b in self.blocks(but) if _inside((x, z), (b[0] - WAY_X / 2, b[1] + WAY_X / 2,
                                                                        b[2] - WAY_Z, b[3] + WAY_Z))), None)
            if box is None:
                break
            z = box[3] + WAY_Z if box[3] + WAY_Z <= 1 else max(0.0, box[2] - WAY_Z)
        return x, z

    def _route(self, a, b):
        """The corners to go round from a to b, then b. Straight there if nothing stands in the way; else the
        shortest way over a grid of the floor (WAY_X by WAY_Z), its corners cut wherever the way is clear. A thing
        it is in is not in its way, so it can walk out. It joins the grid, and leaves it, at the nearest place it
        can go straight from or to: wedged between two things, it slips out along the gap. If b is in a thing, or
        no such place can see b, it goes to the nearest place instead. Shut off from b, it goes as near as it can,
        never through."""
        boxes = [box for box in self.blocks() if not _inside(a, box)]

        def clear(p, q):
            return all(_crosses(p, q, box) is None for box in boxes)

        if clear(a, b):
            return [b]
        nx, nz = round((lang.EDGE[1] - lang.EDGE[0]) / WAY_X), round(1 / WAY_Z)

        def spot(i, j):
            return lang.EDGE[0] + i * WAY_X, j * WAY_Z

        wide = [(x0 - WAY_X / 2, x1 + WAY_X / 2, z0 - WAY_Z / 2, z1 + WAY_Z / 2) for x0, x1, z0, z1 in boxes]
        free = {(i, j) for i in range(nx + 1) for j in range(nz + 1) if not any(_inside(spot(i, j), x) for x in wide)}

        def nearest(p):                                     # the nearest place on the grid it can go straight to p
            near = min(free, key=lambda c: lang.apart(spot(*c), p))
            if clear(spot(*near), p):
                return near
            return next((c for c in sorted(free, key=lambda c: lang.apart(spot(*c), p)) if clear(spot(*c), p)), near)

        start, goal = nearest(a), nearest(b)
        if not clear(spot(*goal), b):                       # in a thing, or wedged behind one: as near as is clear
            b = spot(*goal)
        best, came, todo = {start: 0.0}, {}, [(0.0, start)]
        while todo:
            _, c = heapq.heappop(todo)
            if c == goal:
                break
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    n = (c[0] + di, c[1] + dj)
                    if n == c or n not in free:
                        continue
                    cost = best[c] + lang.apart(spot(*c), spot(*n))
                    if cost < best.get(n, float("inf")):
                        best[n], came[n] = cost, c
                        heapq.heappush(todo, (cost + lang.apart(spot(*n), spot(*goal)), n))
        if goal not in best:                                # shut off: as near as it can get, and no further
            goal = min(best, key=lambda c: lang.apart(spot(*c), b))
            b = spot(*goal)
        cells = [goal]
        while cells[-1] != start:
            cells.append(came[cells[-1]])
        pts = [a] + [spot(*c) for c in reversed(cells)] + [b]
        out, i = [], 0
        while i < len(pts) - 1:                             # the furthest it can see from each corner
            i = next(j for j in range(len(pts) - 1, i, -1) if j == i + 1 or clear(pts[i], pts[j]))
            out.append(pts[i])
        return out

    def _wander_to(self):
        """Somewhere about the floor to wander to, a little way off in any direction, and not inside anything."""
        turn, far = self.rng.uniform(0, 2 * math.pi), self.rng.uniform(0.15, 0.4)
        x = clamp(self.x + far * math.cos(turn), *lang.EDGE)
        z = clamp(self.z + far * math.sin(turn) / lang.DEPTH, 0.0, 1.0)
        return self._clear(x, z)

    def _arrive(self, then, now):
        what, it = then
        if what == "use":
            self.start(Do.USE, now, USE_S[it["use"]], thing=it)
        elif what == "do":
            self.start(Do.DO, now, it["seconds"], ability=it)
            if it["sound"]:
                self.sounds.append("call")
        elif what == "eat":
            self.start(Do.EAT, now, 1.5, mote=it)

    def _mote(self, now):
        """A mote of matter that has landed where it can get to, or None."""
        far = self.grants()["speed"] > 0
        return next((m for m in self.motes if now - m["at"] >= 0.8
                     and (far or lang.apart((m["x"], m.get("z", self.z)), self.at()) <= NEAR + 1e-9)), None)

    def choose(self, now):
        """What it does when what it was doing is done: what cannot wait, then its mind's plan, then its own
        choice."""
        mote = self._mote(now)
        if mote:
            self._go(mote["x"], mote.get("z", self.z), now, then=("eat", mote))
            return
        if self.energy < TIRED:
            self.errand = []
            bed = next((t for t in self.things if t["use"] == "rest" and self.can_reach(t)), None)
            self._behave(Do.REST, bed["name"] if bed else "here", now, "its body")
            return
        if self._next_step(now):
            return
        can = self.repertoire(now)
        can[str(Do.REST)] = ACTS[Do.REST].means
        toys = [t for t in self.things if self.can_reach(t) and t["use"] != "rest"]
        if not toys:
            can.pop(str(Do.USE), None)
        lean = self.leanings
        restless, outward, bright = lean["stillness"], lean["inward"], lean["dimness"]      # each -1 to 1
        pull = {Do.PULSE: 1.0, Do.STILL: 0.5 * (1 - 0.6 * restless), Do.GATHER: 1.2 if self.matter < 50 else 0.3,
                Do.REST: max(0.0, (DOZE - self.energy) / 10), Do.WANDER: 1.0 + 0.6 * restless,
                Do.USE: 1.5 if self.ease < 50 else 0.6, Do.WATCH: (1.2 if self.there(now) else 0.2) * (1 + 0.5 * outward),
                Do.LISTEN: 0.4 * (1 - 0.5 * outward), Do.CALL: 0.5 * (1 + 0.6 * outward), Do.FEEL: 0.8 * (1 - 0.4 * outward),
                Do.SHINE: (0.6 if self.lit(now) else 1.5) * (1 + 0.6 * bright)}
        own = 0.8 * (1 + 0.4 * restless)                    # an ability of its own
        names = [n for n in can if pull.get(n, own) > 0]
        do = self.rng.choices(names, [pull.get(n, own) for n in names])[0]
        at = "here"
        if do == Do.REST:                                    # worn enough to lie down, it lies on what it made for it
            at = next((t["name"] for t in self.things if t["use"] == "rest" and self.can_reach(t)), "here")
        if do == Do.USE:
            wanted = "play" if self.ease < 50 else None
            at = next((t["name"] for t in toys if t["use"] == wanted), self.rng.choice(toys)["name"])
        if not self._behave(do, at, now, "itself"):
            self.start(Do.PULSE, now, STEP_S)

    # ------------------------------------------------------------ each frame ----

    def tick(self, now, dt):
        dt = max(0.0, dt)
        if dt > 60.0:                                       # the machine slept with the window open
            self.away(dt, now)
            dt = 0.0
        self.needs(dt, now)
        if self.bubble and now >= self.bubble[2]:
            self.bubble = None
        if self.later and not self.bubble and now >= self.later[1]:
            self.say(self.later[0], now, 4.5, thought=True)
            self.later = None
        if self.flash and now - self.flash[1] > 2.0:
            self.flash = None
        if self.to is not None and self.toz is not None and self._stale():    # its way found anew, to the same end
            self._set_off(*(self.way or [(self.to, self.toz)])[-1])
        self._steer(dt, now)
        a = self.act
        if a.name in IDLE and self._mote(now):              # matter has come: it goes to it at once
            self.choose(now)
        elif a.name in MOVING:
            if not self.moving():
                if self.toz is not None:                    # as deep as it was going, exactly: back on its old
                    self.z = self.toz                       # line, it is on it
                self.to, self.toz, self.way = None, None, []
                if a.name == Do.GO:
                    self._arrive(a.data["then"], now)
                else:
                    self.choose(now)
        elif a.name == Do.REST or (a.name == Do.USE and a.seconds is None):
            if self.energy >= WOKEN:
                self.start(Do.WAKE, now, 1.5)
                self.sounds.append("wake")
        elif a.name == Do.MAKE:
            self._making(now)
        elif a.done(now):
            self._ended(a, now)

    def _steer(self, dt, now):
        """Move toward where it is going, easing in and out, and on round each corner without stopping. It turns to
        face the way it goes only when that is somewhat to the side: going straight to the wall or the front it
        faces as it did. v is its speed along the way, never less than 0."""
        speed = self.grants()["speed"]
        if self.to is None or speed <= 0:
            self.v = 0.0
            return
        self.v = abs(self.v)
        gx, gz = self._gap()
        gap = math.hypot(gx, gz)
        while gap <= 1e-3 and self.way:                     # at a corner: on to the next
            self._corner()
            gx, gz = self._gap()
            gap = math.hypot(gx, gz)
        if gap < 1e-3:
            self._there()
            return
        if abs(gx) > 0.3 * gap:
            self.face = 1 if gx > 0 else -1
        ahead = [(self.to, self.z if self.toz is None else self.toz)] + self.way
        left = gap + sum(lang.apart(p, q) for p, q in zip(ahead, ahead[1:]))
        want = min(speed, max(0.02, left * 3))
        self.v += (want - self.v) * min(1.0, dt * 6)
        step = self.v * dt
        if step >= gap and self.way:
            self._corner()
        elif step >= gap:
            self._there()
        else:
            self.x = clamp(self.x + step * gx / gap, *lang.EDGE)
            self.z = clamp(self.z + step * gz / gap / lang.DEPTH, 0.0, 1.0)
        self.moved_at = now

    def _there(self):
        """Where it was going, exactly."""
        self.x, self.v = self.to, 0.0
        if self.toz is not None:
            self.z = self.toz

    def _corner(self):
        """At a corner, exactly, and on toward the next."""
        self.x = self.to
        if self.toz is not None:
            self.z = self.toz
        self.to, self.toz = self.way.pop(0)

    def _ended(self, a, now):
        """An act has run its time: what it did comes of it, and it chooses again."""
        if a.name == Do.EAT:
            self._ate(a.data["mote"], now)
        elif a.name == Do.DO:
            ab = a.data["ability"]
            k = 0.5 ** self._again("do:" + ab["name"], now)
            self._eased(ab["needs"]["ease"] * k)             # for better or worse, less each time
            self.energy = clamp(self.energy + min(0.0, ab["needs"]["energy"]) * k)     # it costs; it never restores
        elif a.name == Do.USE:
            use = a.data["thing"]["use"]
            if use == "play":
                self._eased(PLAY * 0.5 ** self._again("play", now))
                self.energy = clamp(self.energy - 3.0)
            elif use == "feed":
                if self.grants()["voice"] and not self._again("sup", now):
                    self.matter = clamp(self.matter + SUP)
                if not self._again("hue", now):
                    self._hue(a.data["thing"], now)
            elif use in ("light", "plain"):
                self._eased(2.0 * 0.5 ** self._again(use, now))
        elif a.name == Do.WATCH and self.there(now):        # the small things each sense is for
            self._eased(1.5 * 0.5 ** self._again("watch", now))
        elif a.name == Do.CALL:
            self._eased(2.0 * 0.5 ** self._again("call", now))
            self.energy = clamp(self.energy - 1.0)
        elif a.name == Do.SHINE and phase(time.localtime(now).tm_hour) == "night":
            self._eased(2.0 * 0.5 ** self._again("shine", now))
        elif a.name == Do.FEEL and any(self.gap(t) <= FELT for t in self.things):
            self._eased(1.0 * 0.5 ** self._again("feel", now))
        self.choose(now)

    def _hue(self, thing, now):
        """Matter it takes in at a thing that feeds it now and then brings a colour it does not hold, as what it is
        fed does."""
        new = [c for c in sorted(lang.COLOURS) if c not in self.colours]
        if new and len(self.colours) < lang.MOST_COLOURS and self.rng.random() < NEW_COLOUR:
            colour = self.rng.choice(new)
            self.colours.append(colour)
            self.tell(f"It holds {colour} now.")
            self.happened(f"took in {colour} at your {thing['name']}, a colour you did not hold", now, own=True)
            journal.write("hue", colour=colour, thing=thing["name"])

    def _ate(self, mote, now):
        if mote not in self.motes:
            return
        self.motes.remove(mote)
        worth = mote["worth"] * (MOUTHFUL if self.grants()["voice"] else 1.0)
        self.matter = clamp(self.matter + worth)
        self._eased(2.0)
        new = mote["colour"] not in self.colours and len(self.colours) < lang.MOST_COLOURS
        if new:
            self.colours.append(mote["colour"])
            self.tell(f"It holds {mote['colour']} now.")
        self.happened(f"matter came to you: {mote['colour']}" + (", a colour you did not hold" if new else ""), now)
        self.sounds.append("absorb")
        self.changed = now
        journal.write("ate", worth=round(worth, 1), colour=mote["colour"], new=new, matter=round(self.matter, 1))

    # ---------------------------------------------------- making itself ----

    def _made_today(self, now):
        if self.today[0] != day(now):
            self.today = [day(now), 0]
        return self.today[1]

    def may_make(self, now):
        """Why it cannot make anything just now, or ""."""
        if self.making:
            return "already making something"
        if self.asleep():
            return "at rest"
        n = self._made_today(now)
        if PER_DAY is not None and n >= PER_DAY:
            return "enough made for today"
        wait = self.last_make + COOL - now
        return "still settling from the last making" if wait > 0 else ""

    def _room_for(self, what):
        group = lang.WHATS[what].group
        if group == lang.PARTS:
            if what == "mouth" and any(p["kind"] == "mouth" for p in self.parts):
                return False
            if what == "lobe" and sum(p["kind"] == "lobe" for p in self.parts) >= lang.MOST_LOBES:
                return False
            return len(self.parts) < lang.MOST_PARTS
        if group == lang.THINGS:
            sides = ("floor",) if what == "rest-thing" else ("floor", "wall")
            return len(self.things) < lang.MOST_THINGS and any(self._spots(on) for on in sides)
        if group == lang.ABILITIES:
            return len(self.abilities) < lang.MOST_ABILITIES
        return True

    def _spots(self, on):
        """Where a new thing could stand on this side of the room. With no way to move, only within its reach."""
        within = None if self.grants()["speed"] else (self.x, self.z, NEAR)
        return lang.spots(on, self.things, within)

    def _stand(self, what, raw, clean, size):
        """A new thing put where there is room for it: beside it if it cannot move, and on the other side of the
        room (floor or wall) if the side it was written for is full. Raises ValueError if there is nowhere."""
        if not self._spots(clean["on"]) and what != "rest-thing" and isinstance(raw, dict):
            other = "wall" if clean["on"] == "floor" else "floor"
            name = clean["name"]
            clean = dict(lang.check_thing(dict(raw, on=other), clean["use"], self.colours, size), name=name)
        clean.pop("z", None)                                # on the floor, as deep as it stands as it makes it
        z = round(clamp(self.z, *lang.THING_Z), 2)
        if clean["on"] == "floor" and z != lang.LINE:
            clean["z"] = z
        free = self._spots(clean["on"])
        if not free:
            raise ValueError("there is no room left for it" if self.grants()["speed"] else "there is no room beside it")
        return lang.place(clean, self.things, None if self.grants()["speed"] else (self.x, self.z, NEAR))

    def price(self, what, size="small"):
        """What a making costs it now. Things and scenery are dearer by how many it holds, so a full room costs what
        a full room costs and unmaking or a fade brings the price back down; the rest by how many it ever made."""
        group = lang.WHATS[what].group
        n = {lang.THINGS: len(self.things), lang.SCENE: len(self.scenery)}.get(group, self.ever.get(group, 0))
        return lang.price(what, size, n, self.apt.get(what, 1.0))

    def affordable(self, now):
        """What it could make now, as {what: {size: price}}: what it has room for and matter enough for. Empty
        while it may not make anything."""
        if self.may_make(now):
            return {}
        out = {}
        for what, w in lang.WHATS.items():
            if not self._room_for(what):
                continue
            sizes = lang.SIZES if w.group in lang.SIZED else lang.SIZES[:1]
            prices = {s: self.price(what, s) for s in sizes}
            prices = {s: p for s, p in prices.items() if p <= self.matter}
            if prices:
                out[what] = prices
        return out

    def unmakeable(self, now):
        """The names of what it made long enough ago to unmake: UNMAKE_TOLD at most, the oldest of each kind in turn
        (parts, things, scenery, abilities), so that a full kind is always among them."""
        if self.may_make(now):
            return []
        old = {e["id"] for e in self.made if now - e["at"] >= UNMAKE_AFTER and not e.get("unmade")}
        kinds = [[m for m in held if m["id"] in old]
                 for held in (self.parts, self.things, self.scenery, self.abilities)]
        chosen = set()
        for i in range(max(map(len, kinds))):
            for kind in kinds:
                if i < len(kind) and len(chosen) < UNMAKE_TOLD:
                    chosen.add(kind[i]["id"])
        return [m["name"] for kind in kinds for m in kind if m["id"] in chosen]

    def pressures(self, now):
        """What presses on it now, in its own terms: what a making must answer."""
        g, out = self.grants(), []
        if self.matter >= SPILLING:
            out.append("spilling with matter")
        if self.energy < 35:
            out.append("tired")
        if self.ease < DULL + 15:
            out.append("dull")
        lately = [w for s, w, own in self.timeline(now) if not own and s < 300]
        if any("touched" in w for w in lately):
            out.append("touched")
        if any(w.startswith("matter came") for w in lately):
            out.append("fed")
        if any(w.startswith("the presence spoke") for w in lately) or any(
                e["who"] == "you" and now - e["at"] < 300 for e in self.talk[-4:]):
            out.append("a voice")
        if not self.lit(now) and g["see"]:                   # without an eye it does not know it is dark
            out.append("the dark")
        beyond = any(not self.can_reach(t) for t in self.things)
        if not g["speed"] and (beyond or (self.leanings["stillness"] > 0 and now - self.moved_at > AGED)):
            out.append("stuck where you are")                # something is out of its reach, or it is restless
        fresh = UNSEEN_S if self.changed is None else max(UNSEEN_S, now - self.changed + 1)   # till it is thought on
        unseen = [w for s, w, own in self.timeline(now) if not own and s < fresh
                  and (w.startswith("something") or w.startswith("matter came"))]
        if not g["see"] and unseen:                          # something has just happened that it could not see
            out.append("blind to the room")
        if now - max(self.did_at, self.born) > 900:
            out.append("alone")
        if self.around() < AROUND:                           # it holds little of where it is, and has not made any
            made = [e["at"] for e in self.made if e["what"] in ("scenery", "wall", "floor", "air")]
            if now - max(made + [self.born]) >= (BARE_S if made else BARE_S / 4):   # of it for a while
                out.append("a bare place")
        if self.unfinished:
            out.append("a making that came to nothing")
        if self.wants:
            out.append("what you want to become")
        out.append("restless")
        return out

    def begin_making(self, what, size, why, moved_by, now, target=""):
        """It sets out to make something (or unmake target). Returns whether it may: it must be something it can
        pay for now. It then gathers itself (Do.MAKE) until finish_making or fail_making."""
        if what == lang.UNMAKE:
            return self.unmake(target, now)
        prices = self.affordable(now).get(what)
        if not prices:
            journal.write("make.refused", what=what, reason=self.may_make(now) or "cannot pay for it, or no room")
            return False
        size = size if size in prices else min(prices, key=prices.get)              # else the cheapest
        self.today[1] += 1
        self.making = {"what": what, "size": size, "price": prices[size], "since": now,
                       "why": lang.few_words(why, 8, 60), "moved_by": lang.few_words(moved_by, 6, 40)}
        self.errand, self.plan = [], []
        self.start(Do.MAKE, now)
        self.sounds.append("gather")
        journal.write("make.begin", **self.making)
        self.tell(f"It gathers itself to make {self._article(what)}.")
        return True

    @staticmethod
    def _article(what):
        w = what.replace("-thing", " thing") if what != "plain-thing" else "thing"
        return {"body": "itself anew", "wall": "its wall anew", "floor": "its floor anew", "air": "its air anew",
                "scenery": "scenery"}.get(what, ("an " if w[0] in "aeiou" else "a ") + w)

    def _making(self, now):
        m = self.making
        if not m:
            self.start(Do.PULSE, now, 2.0)
        elif "raw" in m and now - m["since"] >= 4.0:          # one made by chance, with no mind to write it
            self.finish_making(m["raw"], now, by="instinct")
        elif now - m["since"] > m.get("most", MAKE_MOST):    # its mind, once asked, is given as long as a call can take
            self.fail_making("it took too long", now)

    def _unique(self, name, reserved=RESERVED):
        taken = {m["name"] for m in self.parts + self.things + self.abilities + self.scenery}
        short = " ".join(name.split()[:2])                  # with a number after it, still a name of three words
        for called in [name] + [f"{short[:min(18, 23 - len(n))].strip()} {n}" for n in NUMBERS]:
            if called not in taken | reserved:
                return called
        raise ValueError(f"it already has enough called {name}")

    def finish_making(self, raw, now, by="its mind"):
        """What it gathered itself to make, written down (raw): checked, paid for, and now part of it. Returns the
        ledger's entry, or None if it came to nothing."""
        m = self.making
        if not m:
            return None
        what, size = m["what"], m["size"]
        try:
            if m["price"] > self.matter + 1e-6:
                raise ValueError("it no longer has the matter")
            group, clean = lang.check(what, raw, self.colours, size, lang.hosts_of(self.parts),
                                      [t["name"] for t in self.things], self.grants()["voice"])
            self.serial += 1
            ident = f"m{self.serial}"
            if group == lang.PARTS:
                self.parts.append(dict(clean, name=self._unique(clean["name"]), id=ident))
                name = self.parts[-1]["name"]
            elif group == lang.THINGS:
                if not self.grants()["speed"]:              # it cannot go to it, so it makes it beside it
                    clean["x"] = clamp(self.x + self.rng.choice((-0.06, 0.06)), *lang.EDGE)
                clean = self._stand(what, raw, clean, size)
                self.things.append(dict(clean, name=self._unique(clean["name"]), id=ident))
                name = self.things[-1]["name"]
            elif group == lang.ABILITIES:
                self.abilities.append(dict(clean, name=self._unique(clean["name"]), id=ident))
                name = self.abilities[-1]["name"]
            elif group == lang.SCENE:                      # at its most, the oldest piece fades to make room
                name = self._unique(clean["name"])         # named first: if it cannot be, nothing has faded
                faded = self.scenery.pop(0) if len(self.scenery) >= lang.MOST_SCENERY else None
                self.scenery.append(dict(clean, name=name, id=ident))
            elif group == lang.BODY:
                self.body, name = clean, "body"
            else:
                setattr(self, what, clean)
                name = what
        except ValueError as e:
            journal.write("make.rejected", what=what, error=str(e), raw=raw)
            self.fail_making(str(e), now)
            return None
        self._grants = None
        self.matter = clamp(self.matter - m["price"])
        if group == lang.SCENE and faded:
            self._faded(faded, now)
        self.ever[lang.WHATS[what].group] = self.ever.get(lang.WHATS[what].group, 0) + 1
        entry = {"id": ident, "what": what, "name": name, "size": size, "paid": m["price"], "at": now,
                 "why": m["why"], "moved_by": m["moved_by"], "by": by}
        self.made.append(entry)
        self.making, self.unfinished, self.last_make = None, False, now
        self._eased(MADE)
        self.flash = ("bloom", now)
        self.sounds.append("bloom")
        self.start(Do.BLOOM, now, 1.5)
        called = "" if name in (what, "body") else f", and calls it {name}"
        self.happened(f"made {self._article(what)}" + (f", and call it {name}" if called else ""), now, own=True)
        self.tell(f"It made {self._article(what)}{called}." + (f" ({m['why']})" if m["why"] else ""))
        journal.write("made", entry=entry, making=clean, raw=raw, matter=round(self.matter, 1))
        return entry

    def _faded(self, gone, now):
        """A piece of scenery faded to make room for a new one: half of what it cost comes back."""
        entry = next((e for e in self.made if e["id"] == gone["id"]), None) or {"paid": 0.0}
        entry["unmade"] = now
        self.matter = clamp(self.matter + lang.BACK * entry["paid"])
        self.happened(f"your {gone['name']} faded to make room", now)
        self.tell(f"Its {gone['name']} faded to make room.")
        journal.write("faded", name=gone["name"], back=lang.BACK * entry["paid"])

    def fail_making(self, reason, now):
        """A making came to nothing: nothing is paid, and it must wait as after any making."""
        m, self.making = self.making, None
        if not m:
            return
        self.unfinished, self.last_make = True, now
        journal.write("make.failed", what=m["what"], reason=reason)
        self.tell(f"It could not make {self._article(m['what'])} ({reason}).")
        self.happened("gathered yourself to make something, and it came to nothing", now, own=True)
        if self.act.name == Do.MAKE:
            self.start(Do.PULSE, now, 3.0)

    def unmake(self, name, now):
        """Take back something it made: it is gone, and part of what it cost returns."""
        if name not in self.unmakeable(now):
            journal.write("make.refused", what=lang.UNMAKE, target=name, reason="nothing of that name to unmake")
            return False
        was = lang.hosts_of(self.parts)                      # what its parts sat on, by name, before
        lobes = [p for p in self.parts if p["kind"] == "lobe"]
        for held in (self.parts, self.things, self.scenery, self.abilities):
            gone = next((m for m in held if m["name"] == name), None)
            if gone:
                held.remove(gone)
                break
        if gone.get("kind") == "lobe":                       # what sat on it sits on the body now; the lobes
            i = 1 + lobes.index(gone)                        # after it are each known by the name before theirs
            for p in self.parts:
                if p["on"] == was[i]:
                    p["on"] = "body"
                elif p["on"] in was[i + 1:]:
                    p["on"] = was[was.index(p["on"]) - 1]
        for a in self.abilities:
            if a["at"] == name:
                a["at"] = "here"
        entry = next((e for e in self.made if e["id"] == gone["id"]), None) or {"paid": 0.0}
        entry["unmade"] = now
        self.matter = clamp(self.matter + lang.BACK * entry["paid"])
        self.today[1] = self._made_today(now) + 1
        self.last_make, self._grants = now, None
        self.errand = [s for s in self.errand if name not in (s["do"], s["at"])]
        self.plan = [s for s in self.plan if name not in (s["do"], s["at"])]
        if not self.grants()["speed"]:                       # what lies out of its reach now is lost to it
            self.motes = [m for m in self.motes
                          if lang.apart((m["x"], m.get("z", self.z)), self.at()) <= NEAR + 1e-9]
        doing = self.act.data
        if ((self.act.name in MOVING and not self.grants()["speed"])           # it can no longer get there
                or gone in (doing.get("thing"), doing.get("ability"), doing.get("then", (None, None))[1])):
            self.start(Do.PULSE, now, 1.0)                   # what it was doing was done with what is gone
        self.flash = ("unmake", now)
        self.sounds.append("unmake")
        self.happened(f"unmade your {name}", now, own=True)
        self.tell(f"It unmade its {name}.")
        journal.write("unmade", name=name, back=lang.BACK * entry["paid"])
        return True

    def by_chance(self, now, chance=0.5):
        """With no mind to judge: now and then it makes something it can pay for, by chance, leaning to what it
        lacks. It waits till its matter is up to WELL, so that it is not always spent on whatever is cheapest.
        Returns whether it began a making."""
        can = self.affordable(now)
        if not can or self.matter < WELL or self.rng.random() > chance:
            return False
        g = self.grants()
        lack = {"eye": not g["see"], "mouth": not g["voice"],
                "leg": not g["speed"], "wing": not g["speed"], "tentacle": not g["speed"]}
        edges, many = self.leanings["softness"], self.leanings["one"]          # each -1 to 1
        taste = {"spike": 1 + 0.6 * edges, "lobe": 1 - 0.6 * edges, "tail": 1 - 0.3 * edges,
                 "feeler": 1 + 0.4 * many, "tentacle": 1 + 0.4 * many}
        n = len(self.scenery)                               # with no mind, its room settles: scenery stops at its most
        taste["scenery"] = 1.5 if n < 4 else 0.6 if n < lang.MOST_SCENERY else 0.0
        taste["air"] = 0.2 if lang.has_air(self.air) else 0.6
        for w in ("wall", "floor"):
            taste[w] = 0.4 if getattr(self, w)["colour"] else 1.0
        weights = [(3.0 if lack.get(w) else 1.0) * taste.get(w, 1.0) for w in can]
        what = self.rng.choices(list(can), weights)[0]
        size = self.rng.choice(list(can[what]))
        if not self.begin_making(what, size, "", "restless", now):
            return False
        raw, far = None, any(s["place"] in ("far", "sky") for s in self.scenery)
        while raw is None or (what == "scenery" and raw["place"] in ("far", "sky") and self.wall.get("kind") != "open"
                              or what == "wall" and far and raw["kind"] != "open"):
            raw = instinct.raw(what, self.rng, self.colours, lang.hosts_of(self.parts),       # a wall hides far and sky
                               [t["name"] for t in self.things], self.making["size"])
        self.making["raw"] = raw
        return True

    def named(self, name, who, wants):
        """Who it says it is: its mind's words, made safe."""
        name = lang.word(name, 16).split(" ")[0]
        if name and name != self.name:
            self.tell(f"It calls itself {name}." if not self.name else f"It calls itself {name} now.")
            self.name = name
        said = lang.few_words(who, 34, 240)
        if said and len(said) < len(journal.line(who, 2000).strip()) and "." in said[:-1]:
            said = said[:said[:-1].rindex(".") + 1]          # too long: it is kept up to its last whole sentence
        self.who = said or self.who
        self.wants = lang.few_words(wants, 12, 90)
        journal.write("who", name=self.name, who=self.who, wants=self.wants)

    # ---------------------------------------------------------------- keeping ----

    def to_dict(self, now):
        return {"v": 1, "seed": self.seed, "born": self.born, "name": self.name, "who": self.who, "wants": self.wants,
                "matter": self.matter, "energy": self.energy, "ease": self.ease, "x": self.x, "z": self.z,
                "face": self.face, "body": self.body, "parts": self.parts, "things": self.things,
                "abilities": self.abilities,
                "scenery": self.scenery, "wall": self.wall, "floor": self.floor, "air": self.air,
                "colours": self.colours, "apt": self.apt,
                "leanings": self.leanings, "made": self.made, "ever": self.ever, "serial": self.serial,
                "described": self.described,
                "today": self.today, "last_make": self.last_make, "fed": self.fed, "deeds": self.deeds,
                "unfinished": self.unfinished, "recent": self.recent, "talk": self.talk,
                "used": {k: list(v) for k, v in self.used.items() if now - v[1] <= AGAIN_S},
                "moved_at": self.moved_at, "motes": self.motes, "did_at": self.did_at if self.did_at > float("-inf") else None,
                "last_touch": self.last_touch if self.last_touch > float("-inf") else None, "asleep": self.asleep(), "last_seen": now}

    @classmethod
    def from_dict(cls, d, now):
        """An organism from its saved file. Everything it made is checked again, as when it was made, so a file
        cannot say more than the language can."""
        o = cls(now=float(d["born"]), seed=int(d["seed"]))
        o.rng = random.Random(o.seed ^ int(now))
        o.name = lang.word(d.get("name"), 16)
        o.who, o.wants = lang.few_words(d.get("who"), 34, 240), lang.few_words(d.get("wants"), 12, 90)
        for need in ("matter", "energy", "ease"):
            setattr(o, need, lang._num(d, need, 0.0, 100.0, START[need]))
        o.x, o.face = lang._num(d, "x", *lang.EDGE, 0.5), -1 if d.get("face") == -1 else 1
        o.z = lang._num(d, "z", 0.0, 1.0, lang.LINE)
        held = [c for c in d.get("colours", []) if c in lang.COLOURS][:lang.MOST_COLOURS]
        o.colours = list(dict.fromkeys([lang.FIRST] + held)) if held else o.colours
        o.apt = {w: lang._num(d.get("apt") or {}, w, *lang.APT, o.apt[w]) for w in lang.WHATS}
        o.leanings = {a: lang._num(d.get("leanings") or {}, a, -1.0, 1.0, o.leanings[a]) for a, _ in LEANINGS}

        def kept(raw, check):
            """One saved making, checked again and under a name nothing else has; None if it does not hold. One
            saved as air, from before air could be made, keeps its name, so an ability done at it still is."""
            try:
                clean = check(raw)
                name = o._unique(lang.word(raw.get("name")) or clean.get("name") or "thing", RESERVED - {"air"})
                return dict(clean, name=name, id=ident(raw.get("id"))
                            or f"x{len(o.parts + o.things + o.abilities + o.scenery)}")
            except (ValueError, AttributeError, TypeError):
                return None

        try:
            o.body = lang.check_body(d.get("body"), o.colours)
        except ValueError:
            pass
        for raw in (d.get("parts") or [])[:lang.MOST_PARTS]:
            kind = raw.get("kind") if isinstance(raw, dict) else None
            part = kept(raw, lambda r: lang.check_part(r, kind, o.colours, "large", lang.hosts_of(o.parts)))
            if part:
                o.parts.append(part)
        for raw in (d.get("things") or [])[:lang.MOST_THINGS]:
            use = raw.get("use") if isinstance(raw, dict) else None
            thing = kept(raw, lambda r: lang.check_thing(r, use, o.colours))
            if thing:
                o.things.append(thing)
        names = [t["name"] for t in o.things]
        for raw in (d.get("abilities") or [])[:lang.MOST_ABILITIES]:
            ability = kept(raw, lambda r: lang.check_ability(r, names, True))
            if ability:
                o.abilities.append(ability)
        for raw in (d.get("scenery") if isinstance(d.get("scenery"), list) else [])[:lang.MOST_SCENERY]:
            piece = kept(raw, lambda r: lang.check_scenery(r, o.colours))
            if piece:
                o.scenery.append(piece)
        air = d.get("air")                                  # only air that was made: anything else is clear
        if isinstance(air, dict) and air.get("colour") and lang._num(air, "much", 0.0, 1.0, 0.0) > 0:
            o.air = lang.check_paint(air, "air", o.colours)
        o.before = "scenery" not in d                      # saved before it had surroundings (save keeps a copy)
        for where in ("wall", "floor"):
            if isinstance(d.get(where), dict) and d[where].get("colour"):
                try:
                    setattr(o, where, lang.check_paint(d[where], where, o.colours))
                except ValueError:
                    pass
        ledger = d.get("made") if isinstance(d.get("made"), list) else []
        held = {m["id"] for m in o.parts + o.things + o.abilities + o.scenery}   # what it still has is kept
        for e in [e for e in ledger[:-200] if isinstance(e, dict) and e.get("id") in held] + ledger[-200:]:
            if not isinstance(e, dict) or e.get("what") not in lang.WHATS:
                continue
            entry = {"id": ident(e.get("id")), "what": e["what"], "name": lang.word(e.get("name")),
                     "size": e.get("size") if e.get("size") in lang.SIZES else lang.SIZES[0],
                     "paid": lang._num(e, "paid", 0.0, 1000.0, 0.0), "at": lang._num(e, "at", 0.0, now, now),
                     "why": lang.few_words(e.get("why"), 8, 60), "moved_by": lang.few_words(e.get("moved_by"), 6, 40),
                     "by": lang.word(e.get("by"), 12)}
            if isinstance(e.get("unmade"), (int, float)):
                entry["unmade"] = min(float(e["unmade"]), now)
            o.made.append(entry)
        ever = d.get("ever") if isinstance(d.get("ever"), dict) else {}
        o.ever = {g: int(lang._num(ever, g, 0, 1000, 0)) for g in (lang.PARTS, lang.BODY, lang.THINGS, lang.ABILITIES,
                                                                   lang.PAINT, lang.SCENE) if g in ever}
        o.serial = int(lang._num(d, "serial", 0, 1e9, len(o.made)))
        o.described = int(lang._num(d, "described", 0, len(o.made), 0))
        today = d.get("today")
        if isinstance(today, list) and len(today) == 2 and today[0] == day(now):
            o.today = [today[0], int(today[1])]
        else:
            o.today = [day(now), 0]
        o.last_make = lang._num(d, "last_make", float("-inf"), now, now - COOL)
        o.fed = [min(float(t), now) for t in (d.get("fed") if isinstance(d.get("fed"), list) else [])
                 if isinstance(t, (int, float)) and not isinstance(t, bool)][-8:]
        deeds = d.get("deeds") if isinstance(d.get("deeds"), dict) else {}
        o.deeds = {lang.word(k, 28): int(lang._num(deeds, k, 0, 1e9, 0)) for k in list(deeds)[:60] if lang.word(k, 28)}
        o.unfinished = bool(d.get("unfinished"))
        for e in (d.get("recent") if isinstance(d.get("recent"), list) else [])[-RECENT:]:
            if isinstance(e, dict) and isinstance(e.get("words"), list) and e["words"]:
                words = [journal.line(w, 240) for w in e["words"]][-RECENT_OWN:]
                o.recent.append({"at": lang._num(e, "at", 0.0, now, now),     # a save from when it could not hear
                                 "words": ["the presence spoke to you" if w.startswith("a tremor in the air") else w
                                           for w in words],
                                 "own": bool(e.get("own")), "times": int(lang._num(e, "times", 1, 999, 1))})
        for e in (d.get("talk") if isinstance(d.get("talk"), list) else [])[-TALK:]:
            if isinstance(e, dict) and e.get("who") in ("you", "it") and isinstance(e.get("words"), str):
                o.talked(e["who"], e["words"], lang._num(e, "at", 0.0, now, now))
        for m in (d.get("motes") if isinstance(d.get("motes"), list) else [])[-6:]:
            if isinstance(m, dict):
                o.motes.append({"x": round(lang._num(m, "x", *lang.EDGE, o.x), 3),
                                "z": round(lang._num(m, "z", 0.0, 1.0, o.z), 3),
                                "colour": m["colour"] if isinstance(m.get("colour"), str)
                                and m["colour"] in lang.COLOURS else lang.FIRST,
                                "at": lang._num(m, "at", 0.0, now, now), "worth": lang._num(m, "worth", 0.0, FEEDS[0], 0.0)})
        for key, v in list((d.get("used") if isinstance(d.get("used"), dict) else {}).items())[:60]:
            if isinstance(key, str) and len(key) <= 40 and isinstance(v, list) and len(v) == 2:
                o.used[key] = (int(lang._num({"n": v[0]}, "n", 0, 1000, 0)), lang._num({"at": v[1]}, "at", 0.0, now, now))
        o.moved_at = lang._num(d, "moved_at", 0.0, now, now)
        o.did_at = lang._num(d, "did_at", float("-inf"), now, float("-inf"))
        o.last_touch = lang._num(d, "last_touch", float("-inf"), now, float("-inf"))
        apart = max(0.0, now - lang._num(d, "last_seen", 0.0, now, now))
        o.away(apart, now)
        o.act = Act(Do.REST, now) if d.get("asleep") and o.energy < WOKEN else Act(Do.PULSE, now, 2.0)
        o.seen_at = now
        return o


def save(o, now, where=None):
    """Save it. The first time over a file from before it had surroundings, that file is kept beside it once, as
    organism.before-surroundings.json: an older checkout would read the new file and cut it down."""
    path = os.path.join(where or home(), "organism.json")
    if o.before:
        before = os.path.join(os.path.dirname(path), "organism.before-surroundings.json")
        if os.path.exists(path) and not os.path.exists(before):
            with contextlib.suppress(OSError):
                shutil.copy2(path, before)
        o.before = False
    files.write(path, o.to_dict(now))


def load(now, where=None):
    """The saved organism, or None if there is none. Raises files.Damaged if it cannot be read."""
    try:
        d = files.read(os.path.join(where or home(), "organism.json"))
    except FileNotFoundError:
        return None
    except RecursionError as e:                              # a file nested too deep to read
        raise files.Damaged(str(e)) from e
    try:
        return Organism.from_dict(d, now)
    except (KeyError, TypeError, ValueError, AttributeError, ArithmeticError, RecursionError) as e:
        raise files.Damaged(str(e)) from e
