"""The dog's brain below words: how stirred up it is, what it feels most, when it gets drowsy, and
what it does next.

Claude decides what the dog does (mind.py), a couple of minutes at a time. This module tells it what pulls at
the dog: each thing the dog can do of its own accord competes for the body, with a worth right now (values),
and Claude picks from them by what just happened (offers). When there is no plan from Claude (no mind, nobody
there, the hour's calls used up, or an answer still on its way) the one worth most wins here instead (choose).
This module also says when it is time to think. Nothing here calls Claude, so the whole dog works with the
mind switched off.

How it maps onto research. Each value is a design choice, loosely based on the work named:

- Arousal (the locus coeruleus and its noradrenaline). Things that happen to the dog stir it up, and
  the stir fades away with a half-life. Only a stir from outside counts. The dog's own acts don't
  stir it, so it can't stir itself into a loop of thoughts.
- Habituation. The same thing again and again, such as petting every few seconds, stirs it less
  each time.
- Reward (the caudate). Praise and touch from its person count as much as food. In Cook et al.
  2016, most dogs' caudate responded about as much to praise as to food, or more.
- Feelings (Panksepp's subcortical systems, shared by all mammals): SEEKING (sniff, explore, look
  for food), PLAY, CARE (be near its person), PANIC (lonely) and plain tiredness. The strongest one
  is what its mind is told it wants most of all (urge).
- Polyphasic sleep. Dogs sleep in bouts through the day and night. Pointer dogs spent about 35% of
  the day asleep, in a cycle of about 83 minutes: 45 minutes asleep, 38 awake (Lucas et al. 1977, PubMed 203958).
  Other studies say 43-60% of the day. Left alone, the dog here gets drowsy after an awake bout and
  naps.
- Sleep on it. Dogs that slept after learning new commands did better later, and the number of
  sleep spindles predicted the gain (Kis et al. 2017; Iotchev & Kis 2017). So a new thing the dog
  wants to learn is worked out during a nap, and only one per nap. That also spaces lessons out:
  beagles trained once a week needed fewer sessions than beagles trained daily (Meyer & Ladewig 2008).
- Action selection. Behaviour comes from drives and what is around competing, after Blumberg's
  dog Silas (MIT, 1996) and the AIBO behaviour engine. Each behaviour is worth
      (drive x trigger + learned value) x (1 - boredom)
  The drive comes from needs and feelings, the trigger from what is there now, and boredom (Blumberg's
  "level of interest") rises while a behaviour runs and fades once it stops, so the dog moves on.
  The learned value comes from learning by reward (learn.py): what the behaviour, and what is around
  it now, have been followed by before (learned_value). Boredom dulls that too, or a dog whose games
  have paid off would never tire of asking for one; only a scolding is never dulled.
- Smell leads seeking. Smell is a dog's main sense (Horowitz & Franks 2020), so sniffing is drawn by
  the newest scent in the room (nose.py), and a bowl that smells of food draws a hungry dog more.
- Needs that cannot wait. Hunger and tiredness pull harder and harder near the end of their range,
  the way drive-reduction models of motivation (Hull 1943) treat a deficit. Near starving or exhausted
  they beat anything else even at full boredom, so no special rule is needed for them.
- Individual dogs. Dogs differ in measurable traits such as reactivity, sociability, boldness and
  whether food or praise pulls harder (Jones & Gosling 2005 review; Cook et al. 2016 for food against
  praise). Each dog draws its own on top of its breed, and they drift slowly with what happens to it:
  dog personality is fairly stable but not fixed (Fratkin et al. 2013 meta-analysis), and a puppy is
  shaped more than a grown dog (the socialisation period, Scott & Fuller 1965). Vocabulary capacity is
  long-tailed: most dogs learn a few dozen words at most, and a rare gifted learner hundreds (Fugazza
  et al. 2021).
- Your attention, not your beliefs. Dogs track whether a person can see them: they take forbidden food
  more when the person's eyes are closed, their back is turned or they are not looking (Call et al.
  2003; Huber & Lonardo 2023 review), and there is no good evidence that they reason about what a person
  believes. So the dog here knows only whether you are attending (you pressed or typed something
  lately, and the window has focus where the terminal says): begging and showing off pull mostly while
  you attend, sneaking to the bowl mostly while you don't. Nothing stands for what you think.
- Attachment. Dogs treat their person as a secure base and greet them after a separation (Topal et al.
  1998), more after two hours apart than after half an hour, though not more after four than after two
  (Rehn & Keeling 2011). The bond with its person grows from good things that come from them, and how
  much it minds being left (separation distress) is one of its traits; a Bernese, moderately.
- Breed. Brain networks differ by breed (Hecht et al. 2019), and so does behaviour such as
  excitability and energy (MacLean et al. 2019). The Bernese mountain dog numbers below come from
  breed descriptions, not measurements: a calm, gentle, devoted dog that is slow to get worked up,
  boisterous as a puppy, and that settles down as it grows.
- Drift. The breed is where a dog starts, not who it ends up. How it is lived with moves its own
  traits (Traits): play makes it more playful, walks and new things bolder (more curious), training and
  touch steadier (less reactive), and company makes it mind being left less. Without what feeds them,
  playful, boldness and steadiness fade over days toward a set point near where it was born, and time
  alone makes it mind being left more. The traits scale its feelings and how easily it is stirred. A
  puppy changes fastest and a grown dog slowest, after the socialisation period of Scott & Fuller 1965.
  When a trait has moved far enough, the dog's person is told once, in plain words, who it has become.
  The traits, what moves them and every rate are choices made here, not measurements.
"""

import math
import random
import time
from dataclasses import dataclass

from . import journal, learn
from .acts import Want


@dataclass(frozen=True)
class Temperament:
    breed: str
    reactivity: float        # how much a thing done to it stirs it, 0-1
    settle: float            # seconds for being stirred up to halve
    gap: float               # fewest seconds between two thoughts of its own, once grown
    idle: tuple              # seconds between thoughts when nothing stirs it
    awake: tuple             # minutes of an awake bout, left alone, before it gets drowsy
    nap: tuple               # minutes of a daytime nap
    puppy: float             # how much more a puppy is stirred, and how much sooner it thinks
    words: str               # how its mind is told what kind of dog it is
    sociable: float = 0.5    # the breed's middle for each dog's own traits, 0-1
    bold: float = 0.5
    food: float = 0.5        # food against praise: 1 lives for food, 0 for its person's praise
    separation: float = 0.5  # how much it minds being left: a Bernese, moderately (breed descriptions)
    playful: float = 0.5     # how much it wants to play


BERNESE = Temperament(
    breed="Bernese mountain dog", reactivity=0.55, settle=45.0, gap=40.0, idle=(150.0, 300.0),
    awake=(25.0, 45.0), nap=(15.0, 35.0), puppy=1.6, sociable=0.65, bold=0.4, food=0.5,
    separation=0.5,
    words="a Bernese mountain dog: calm, gentle and devoted to their person, a little sensitive, slow to get "
          "worked up and quick to settle; boisterous as a puppy, an easygoing couch-lover once grown")

# How much each kind of thing stirs the dog, before temperament and habituation. Touch and praise sit
# close to food, as the reward research has them (Cook et al. 2016). "cue" is a thing it has learned
# means something good is coming, scaled by how sure it is (anticipation).
STIR = {"food": 0.6, "play": 0.7, "walk": 0.8, "touch": 0.55, "praise": 0.55, "talk": 0.5, "train": 0.5,
        "news": 0.4, "cue": 0.7, "greet": 0.8}
THINK_AT = 0.3               # stirred up past this, the next thought comes soon
SETTLE_S = 2.0               # seconds after being stirred before it thinks about it
HABIT_S = 60.0               # the same kind of thing within this many seconds counts for less
ALONE_S = 300.0              # seconds with nothing from its person before it may nap by day
SLEEP_ON_IT = (90.0, 180.0)  # seconds of the short nap it takes to work out something new

# -- one dog's own traits. Design choices, after the research named in the module docstring.
TRAIT_SPREAD = 0.15          # how far one dog's trait sits from its breed's middle, as a standard deviation
TRAIT_RANGE = (0.05, 0.95)   # no dog is all one thing
VOCAB = (20.0, 0.75, 5, 400)  # words it can ever learn: lognormal median and spread, then the fewest and most.
                              # With these, about 1 dog in 33 can learn over 80 words and 1 in 300 over 150:
                              # a long tail, after Fugazza et al. 2021's rare gifted word learners.

# -- drift: who this one dog becomes. Every rate here is a design choice, not a measurement.
# What its person does (or "new": it taught itself something) and how it pulls each trait:
# trait: {kind: (how far of the way each time, toward)}. Play makes it playful, walks and new things bolder
# (more curious), training and touch steadier (less reactive): these move within days and fade back
# without what feeds them (SET_POINT). Kindness makes it more social, food pulls it toward food, touch and
# training toward praise, and play a little bolder: these move only slowly and do not fade, since dog
# personality is fairly stable but not fixed (Fratkin et al. 2013).
SLOW = 0.002
DRIFT = {
    "playful": {"play": (0.04, 1.0)},
    "boldness": {"walk": (0.05, 1.0), "new": (0.05, 1.0), "play": (SLOW, 0.8)},
    "reactivity": {"train": (0.02, 0.0), "touch": (0.01, 0.0)},
    "sociability": {"touch": (SLOW, 0.9), "play": (SLOW, 0.8), "talk": (SLOW, 0.8)},
    "food_vs_praise": {"food": (SLOW, 0.8), "touch": (SLOW, 0.2), "train": (SLOW, 0.3)},
}
# Where each trait goes with time when nothing feeds it: (how far from where this dog was born, seconds
# to halve the distance). Play, boldness and steadiness fade without what feeds them; time alone makes
# it mind being left more. Sociability and food against praise do not fade.
SET_POINT = {"playful": (-0.2, 7 * 86400.0), "boldness": (-0.2, 7 * 86400.0),
             "reactivity": (0.2, 7 * 86400.0), "separation": (0.4, 5 * 86400.0)}
COMPANY = (0.03, -0.3)       # each thing its person does pulls separation this far of the way to born + this
PLASTIC = (1.0, 0.65, 0.4)   # how fast it changes: puppy, young dog, grown (Scott & Fuller 1965)
HIGH, LOW, EDGE = 0.65, 0.35, 0.05   # past these a trait is marked; EDGE keeps it from flickering
                                     # (0.05: a day's fading after a day of play stays inside it)
FEEL = 1.5                   # the most playful, boldness and separation scale a feeling, or its inverse
# What a dog has become, in plain words, when a trait is high or low.
BECAME = {"playful": ("more playful than most", "not much for games"),
          "boldness": ("nosy and keen to explore", "a homebody"),
          "reactivity": ("easily worked up", "steady and hard to rattle"),
          "separation": ("clingy, never far from their person", "happy in their own company")}
# How the traits are shown on the i screen, 0-100.
SHOWN = (("playful", "playful"), ("boldness", "bold"), ("reactivity", "easily stirred"),
         ("sociability", "sociable"), ("separation", "minds being left"), ("food_vs_praise", "food over praise"))


def _clamp(v):
    lo, hi = TRAIT_RANGE
    return max(lo, min(hi, v))


def _num(v, default):
    """A number from a save file, or default for anything else (text, nan, None)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return v if v == v else default


class Traits:
    """One dog's own make-up, on top of its breed: each 0-1, 0.5 in the middle.

    reactivity      how much a thing done to it stirs it, against others of its breed; training and
                    touch steady it, and it creeps back up without them
    sociability     how much it wants to be with its person
    boldness        how readily it goes at things: sniffing about, zoomies, the window, showing off;
                    walks and new things raise it (it grows curious), and it fades without them
    food_vs_praise  1 lives for food, 0 for its person's praise (Cook et al. 2016 found both kinds)
    separation      how much it minds being left by its person (separation distress); it creeps up with
                    time alone, and company brings it down
    playful         how much it wants to play; play raises it, and it fades without play
    vocab_capacity  how many words it could ever learn; it never drifts

    Each dog is born with its own (seeded), and they drift with how it is lived with (lived) and with
    time (passed): a puppy fastest, a grown dog slowest. When one has moved far enough to say so, became()
    tells it once, in plain words.
    """

    NAMES = ("reactivity", "sociability", "boldness", "food_vs_praise", "separation", "playful")

    def __init__(self, reactivity=0.5, sociability=0.5, boldness=0.5, food_vs_praise=0.5, vocab_capacity=20,
                 separation=0.5, playful=0.5):
        self.reactivity, self.sociability, self.boldness = reactivity, sociability, boldness
        self.food_vs_praise, self.vocab_capacity = food_vs_praise, int(vocab_capacity)
        self.separation, self.playful = separation, playful
        self.born = {n: getattr(self, n) for n in self.NAMES}    # where it started: time pulls back toward it
        self.marked = {}
        self.mark_quietly()

    @classmethod
    def seeded(cls, seed, temperament=None):
        """The traits a dog is born with, the same every time for the same seed."""
        t = temperament or BERNESE
        r = random.Random(f"traits-{seed}")

        def draw(middle):
            return round(_clamp(r.gauss(middle, TRAIT_SPREAD)), 3)
        median, spread, fewest, most = VOCAB
        vocab = int(max(fewest, min(most, r.lognormvariate(math.log(median), spread))))
        # separation, then playful, are drawn last, so a dog keeps the traits it had before there were these
        return cls(draw(0.5), draw(t.sociable), draw(t.bold), draw(t.food), vocab, draw(t.separation),
                   draw(t.playful))

    # -- drift

    def set_point(self, name):
        offset, _ = SET_POINT[name]
        return _clamp(self.born[name] + offset)

    def lived(self, kind, stage=2, weight=1.0):
        """Its person did something with it (or it taught itself something: 'new'). weight is less for the
        same thing over and over, so petting it a hundred times in a row counts for little."""
        k = PLASTIC[min(stage, 2)] * weight
        for name, pulls in DRIFT.items():
            if kind in pulls:
                rate, toward = pulls[kind]
                v = getattr(self, name)
                setattr(self, name, _clamp(v + rate * k * (toward - v)))
        if kind != "new":                 # company: it minds being left a little less
            rate, offset = COMPANY
            toward = _clamp(self.born["separation"] + offset)
            self.separation = _clamp(self.separation + rate * k * (toward - self.separation))

    def passed(self, seconds, stage=2):
        """Time went by. What nothing feeds fades toward its set point, and it minds being left more."""
        if seconds <= 0:
            return
        k = PLASTIC[min(stage, 2)] * seconds
        for name, (_, half) in SET_POINT.items():
            v = getattr(self, name)
            setattr(self, name, _clamp(v + (1 - learn.fade(k, half)) * (self.set_point(name) - v)))

    def lean(self, name, most=FEEL):
        """How much a trait scales something: 1 at 0.5, most at 1, 1/most at 0."""
        return most ** (2 * (getattr(self, name) - 0.5))

    # -- who it has become

    def _mark(self, name):
        x, was = getattr(self, name), self.marked.get(name, 0)
        return (1 if x > HIGH - (EDGE if was == 1 else 0) else
                -1 if x < LOW + (EDGE if was == -1 else 0) else 0)

    def mark_quietly(self):
        """Mark what it already is without saying so: a dog born shy has not become shy."""
        for name in BECAME:
            self.marked[name] = self._mark(name)

    def became(self):
        """Traits that have just become marked, as (trait, value, words). Asking marks them."""
        out = []
        for name, (high, low) in BECAME.items():
            now_ = self._mark(name)
            if now_ != self.marked.get(name, 0):
                self.marked[name] = now_
                if now_:
                    out.append((name, getattr(self, name), high if now_ == 1 else low))
        return out

    def marks(self, born=None):
        """What this dog is, in words, for each marked trait: all of them, only those it was born with
        (born=True), or only those it has become (born=False)."""
        def was_born(n):
            v = self.born[n]
            return self.marked[n] == (1 if v > HIGH else -1 if v < LOW else 0)
        return [BECAME[n][0 if self.marked[n] == 1 else 1] for n in BECAME
                if self.marked.get(n) and (born is None or born == was_born(n))]

    def nature(self):
        """The traits as they stand, 0-100, for the screen."""
        return " · ".join(f"{label} {round(getattr(self, n) * 100)}" for n, label in SHOWN)

    # -- keeping

    def to_dict(self):
        return {**{n: round(getattr(self, n), 4) for n in self.NAMES}, "vocab_capacity": self.vocab_capacity,
                "marked": dict(self.marked)}

    @classmethod
    def from_dict(cls, d, seed, temperament=None, nature=None):
        """Traits from a save file. An old file has none: the dog gets the ones its seed gives. A file
        from the four-trait drift (nature: playful, curious, steady, clingy, 0.5 the breed as it came)
        keeps how far each had moved, on top of the traits its seed gives: curious is boldness, steady
        is reactivity the other way, clingy is separation."""
        t = cls.seeded(seed, temperament)
        marked = None
        if isinstance(d, dict):
            for n in cls.NAMES:
                setattr(t, n, _clamp(_num(d.get(n), getattr(t, n))))
            t.vocab_capacity = int(_num(d.get("vocab_capacity"), t.vocab_capacity))
            marked = d.get("marked")
        elif isinstance(nature, dict):
            old = nature.get("traits") if isinstance(nature.get("traits"), dict) else {}
            for was, name, sign in (("playful", "playful", 1), ("curious", "boldness", 1),
                                    ("steady", "reactivity", -1), ("clingy", "separation", 1)):
                moved = max(0.0, min(1.0, _num(old.get(was), 0.5))) - 0.5
                setattr(t, name, _clamp(getattr(t, name) + sign * moved))
            m = nature.get("marked") if isinstance(nature.get("marked"), dict) else {}
            marked = {name: sign * m[was] for was, name, sign in (("playful", "playful", 1), ("curious", "boldness", 1),
                      ("steady", "reactivity", -1), ("clingy", "separation", 1)) if was in m}
        t.mark_quietly()
        if isinstance(marked, dict):      # what it had already said it became, so loading says nothing new
            for name in BECAME:
                if marked.get(name) in (-1, 0, 1) and not isinstance(marked.get(name), bool):
                    t.marked[name] = marked[name]
        return t

    def words(self):
        """The traits in plain words, for whoever describes the dog."""
        def how(v, low, high):
            return low if v < 0.4 else high if v > 0.6 else "in between"
        marks = self.marks()
        return (f"reactivity {self.reactivity:.2f} ({how(self.reactivity, 'calmer than most', 'easily stirred')}), "
                f"sociability {self.sociability:.2f} ({how(self.sociability, 'independent', 'loves company')}), "
                f"boldness {self.boldness:.2f} ({how(self.boldness, 'cautious', 'bold')}), "
                f"playful {self.playful:.2f} ({how(self.playful, 'not much for games', 'loves to play')}), "
                f"food against praise {self.food_vs_praise:.2f} ({how(self.food_vs_praise, 'lives for praise', 'lives for food')}), "
                f"minds being left {self.separation:.2f} ({how(self.separation, 'easy alone', 'pines when left')}), "
                f"could learn about {self.vocab_capacity} words"
                + (f"; it has turned out {' and '.join(marks)}" if marks else ""))

# -- choosing what to do. Design choices, after Blumberg's Silas and drive-reduction models.
BORED_RISE = 0.15            # boredom added the moment a behaviour starts
BORED_PER_S = 0.03           # and for each second it goes on
BORED_HALF = 180.0           # seconds for boredom with a behaviour to halve once it stops
BORED_MAX = 0.8              # boredom never takes away more than this share: interest dulls, it never vanishes
NEED_TOP = 10.0              # how hard a need pulls at its end (starving, exhausted). Even at full boredom
                             # (x 0.2) and the least food-minded dog (x 0.84) that is 1.7, past any other
                             # value, which is at most 1: so no special rule is needed for a starving dog
NEED_SHAPE = 16              # how late a need's pull climbs: hardly at all below 70 of 85, then steeply
NOISE = 0.04                 # a little randomness, so two close values don't always fall the same way
WITH_YOU_S = 120.0           # seconds since its person did something, while it still counts them as there
SNIFF_BASE = 0.4             # how much the floor draws the nose with nothing new to smell; a new scent adds
                             # up to the rest, so seeking goes after smells (Horowitz & Franks 2020). A design choice.
BOWL_SMELL = 0.2             # how much more the bowl draws a dog when it smells of food. A design choice.
LEARNED = 0.5                # how much what it has learned weighs against its drives, which are at most 1
# What a behaviour goes after, and where: what it has learned about that outcome there adds to its value.
SEEKS = {Want.BEG_FOOD: ("food", "bowl"), Want.SNEAK_FOOD: ("food", "bowl"), Want.CUDDLE: ("praise", "door"), Want.INVITE_PLAY: ("play", None),
         Want.SHOW_OFF: ("praise", None), Want.WAIT_DOOR: ("walk", "door")}


# -- your attention. Design choices, after Call et al. 2003 and the Huber & Lonardo 2023 review.
UNSEEN = 0.25                # how much begging and showing off pull while you are not attending, and how
                             # much sneaking to the bowl pulls while you are: a quarter, so each is several
                             # times likelier one way than the other
SCAVENGE = 0.3               # how much a smelly bowl draws a dog that is not hungry, as a share of its seeking:
                             # dogs pick at food left out even when fed
BOND_PULL = (0.8, 0.4)       # wanting its person is this much, plus this times the bond


def need(level, end):
    """How hard a need pulls: about 0 well short of its end, NEED_TOP at it (end is 85 for 85/100)."""
    return NEED_TOP * min(1.5, max(0.0, level / end)) ** NEED_SHAPE


class Canine:
    """One dog's lower brain. Time is always passed in."""

    def __init__(self, temperament=BERNESE, now=0.0, rng=None, traits=None):
        self.t = temperament
        self.traits = traits or Traits()      # a plain middle-of-the-road dog unless it is given its own
        self.rng = rng or random.Random()
        self.bored = {}                # behaviour -> (boredom, when it was worked out)
        self.running = None            # the behaviour it chose that is going on now
        self.done = {}                 # behaviour -> how many times it has chosen it, ever
        self.arousal, self._at = 0.0, now
        self.stirred = None            # when it was last stirred
        self.habit = {}                # kind -> (how many in a row, when last)
        self.last_thought = now - temperament.gap   # its first thought may come at once
        self.next_idle = now + self.rng.uniform(5.0, 20.0)
        self.last_you = now            # when its person last did something with it
        self.sleep_on_it = False       # it wants to work something new out, so it will nap soon
        self.woke(now)

    # -- how young it is

    def youth(self, stage):
        """1 for a grown dog, temperament.puppy for a puppy, halfway between for a young dog."""
        return (self.t.puppy, 1 + (self.t.puppy - 1) / 2, 1.0)[min(stage, 2)]

    # -- being stirred up

    def level(self, now):
        if now > self._at:
            self.arousal *= learn.fade(now - self._at, self.t.settle * self.reactive())   # a steadier dog settles sooner
            self._at = now
        return self.arousal

    def stir(self, kind, now, stage=2, person=True, scale=1.0):
        """Something happened to it. Returns how much it was stirred. scale is for a cue it is more or
        less sure of."""
        n, last = self.habit.get(kind, (0, -1e9))
        n = n + 1 if now - last < HABIT_S else 0
        self.habit[kind] = (n, now)
        amount = STIR.get(kind, 0.4) * scale * self.t.reactivity * self.youth(stage) * 0.5 ** n * self.reactive()
        self.arousal = min(1.0, self.level(now) + amount)
        self.stirred = now
        journal.write("stir", by=kind, amount=round(amount, 3), arousal=round(self.arousal, 3), repeats=n,
                      from_you=person)
        if person:
            self.last_you = now
            self.traits.lived(kind, stage, 0.5 ** n)     # how it is lived with: its traits drift
        return amount

    def reactive(self):
        """Its own reactivity against its breed's: 0.75 to 1.25 times as stirred, and as long to settle.
        A design choice: a narrow band, so the breed's character still shows through."""
        return 0.75 + 0.5 * self.traits.reactivity

    def state_word(self, now):
        a = self.level(now)
        return "calm" if a < 0.15 else "alert" if a < 0.45 else "excited"

    # -- when its mind is asked

    def time_to_think(self, now, stage=2):
        """'stirred' or 'idle' when it is time for a thought of its own, else None."""
        gap = self.t.gap / self.youth(stage)
        if now - self.last_thought < gap:
            return None
        if (self.stirred is not None and self.level(now) >= THINK_AT and now - self.stirred >= SETTLE_S
                and self.stirred > self.last_thought):
            return "stirred"
        if now >= self.next_idle:
            return "idle"
        return None

    def thought(self, now, stage=2):
        """It has just thought something, of its own accord or because it was spoken to."""
        self.last_thought = now
        lo, hi = self.t.idle
        y = self.youth(stage)
        self.next_idle = now + self.rng.uniform(lo / y, hi / y)

    # -- sleep

    def woke(self, now):
        self.begin(None, now)          # whatever it chose before it slept is over
        self.awake_since = now
        self.bout = self.rng.uniform(*self.t.awake) * 60

    def drowsy(self, now):
        """Left alone long enough after an awake bout, or wanting to sleep on something, it naps."""
        if self.level(now) >= 0.15:
            return False
        if self.sleep_on_it:
            return True
        return now - self.awake_since >= self.bout and now - self.last_you >= ALONE_S

    def nap_seconds(self):
        if self.sleep_on_it:
            return self.rng.uniform(*SLEEP_ON_IT)
        return self.rng.uniform(*self.t.nap) * 60

    # -- feelings

    def feelings(self, pet, now):
        """How strongly each of its feelings pulls, 0-1. Being alone is counted from the last time its
        person did anything at all, a key or a word; a dog that minds being left (its separation trait)
        feels lonely sooner. Its traits scale them: boldness its seeking, playful its play, and separation
        its wanting its person, each between 1/FEEL and FEEL times."""
        last = max(self.last_you, getattr(pet, "seen_at", self.last_you))
        alone = min(1.0, (now - last) / 1800)
        tr = self.traits
        return {"seeking": (0.2 + 0.6 * pet.hunger / 100) * tr.lean("boldness"),
                "play": max(0.0, (pet.energy - 30) / 70) * (pet.happy / 100) * (1.2 if pet.stage == 0 else 0.8)
                * tr.lean("playful"),
                "care": (0.25 + 0.6 * alone) * tr.lean("separation"),   # a Bernese wants to be near its person
                # lonely: low spirits while alone, plus, for a dog that minds it, being alone itself
                # (0.4 times the trait: a design choice, enough to sulk now and then, not to pine all day)
                "panic": min(1.0, alone * (max(0.0, (40 - pet.happy) / 40) + 0.4 * self.traits.separation)),
                "rest": max(0.0, (60 - pet.energy) / 60)}

    def urge(self, pet, now):
        f = self.feelings(pet, now)
        return max(f, key=f.get)

    URGE_WORDS = {"seeking": "to sniff about and find something good", "play": "to play",
                  "care": "to be near their person", "panic": "their person, and feels a bit lonely",
                  "rest": "a rest"}


    # -- choosing what to do

    def boredom(self, behaviour, now):
        """How tired of a behaviour it is, 0 to BORED_MAX: rising while it runs, fading after."""
        level, at = self.bored.get(behaviour, (0.0, now))
        if behaviour == self.running:
            level += BORED_PER_S * max(0.0, now - at)
        else:
            level *= learn.fade(now - at, BORED_HALF)
        return min(BORED_MAX, level)

    def begin(self, behaviour, now):
        """A behaviour starts (None: its person started something, and what it chose is over)."""
        for b in set(self.bored) | {self.running} - {None}:
            self.bored[b] = (self.boredom(b, now), now)
        self.running = behaviour
        if behaviour is not None:
            self.bored[behaviour] = (min(BORED_MAX, self.bored.get(behaviour, (0.0, now))[0] + BORED_RISE), now)
            self.done[behaviour] = self.done.get(behaviour, 0) + 1

    def learned_value(self, behaviour, pet, now):
        """What doing this has paid off before (its own did: cue, a reward for it being a lesson), and
        what the cues around now (words just heard, the time of day, the place it would go) say about
        the outcome it goes after. Negative when it was scolded for it. 0 for a dog that has learned
        nothing."""
        a = getattr(pet, "assoc", None)
        if a is None:
            return 0.0
        own = sum(a.v.get("did:" + behaviour, {}).values())
        seeks, where = SEEKS.get(behaviour, (None, None))
        around = a.expect(a.present(now, pet.context(now, where)))[seeks] if seeks else 0.0
        return round(LEARNED * (own + around), 4)

    def with_you(self, now):
        """1 if its person did something lately, falling to 0.3 when they have been gone a while."""
        return 1.0 if now - self.last_you < WITH_YOU_S else 0.3

    def drives(self, pet, now):
        """Each behaviour's drive and trigger, with a few words for each. See the module docstring."""
        f = self.feelings(pet, now)
        tr = self.traits
        a = self.level(now)
        you = self.with_you(now)
        hour = time.localtime(now).tm_hour
        day = 7 <= hour < 19
        known = pet.known_tricks()
        food = need(pet.hunger, 85) * (0.8 + 0.4 * tr.food_vs_praise)
        tired = need(100 - pet.energy, 85)
        social = 0.6 + 0.8 * tr.sociability
        bold = 0.6 + 0.8 * tr.boldness
        energy = max(0.0, (pet.energy - 40) / 60)
        calm = max(0.0, 1 - a / THINK_AT)
        nose = getattr(pet, "nose", None)
        pull = nose.pull(now) if nose else 0.0
        new = nose.best(now) if nose else None
        smell = (f"a new smell of {new['kind']} by the {learn.place(new['x'])}" if new and pull >= 0.2
                 else "smells on the floor")
        bowl = min(1.0, pet.smell_at("food", "bowl", now)) if nose else 0.0
        seen = pet.attending(now) if hasattr(pet, "attending") else True   # is its person attending?
        watched, unwatched = (1.0, UNSEEN) if seen else (UNSEEN, 1.0)
        bond = getattr(pet, "bond", 0.5)

        def capped(v):
            return min(1.0, v)
        return {
            Want.BEG_FOOD: (food, "hunger", (1.0 - BOWL_SMELL + BOWL_SMELL * bowl) * watched,
                         ("the bowl smells of food" if bowl >= 0.3 else "the bowl is over there")
                         + ("" if seen else ", but no one is watching")),
            # Sneaking: the bowl while no one is watching. Hunger pulls, and so does a smelly bowl a little
            # even when it is fed; an empty bowl that smells of nothing hardly draws it at all.
            Want.SNEAK_FOOD: (max(food, SCAVENGE * f["seeking"] * bold), "hunger, or the smell of the bowl",
                           (0.2 + 0.8 * bowl) * unwatched,
                           ("no one is watching" if not seen else "its person is watching")
                           + (", and the bowl smells of food" if bowl >= 0.3 else "")),
            Want.NAP: (max(tired, 0.5 * f["rest"]), "tiredness", 1.0, "its bed is right there"),
            Want.LIE_DOWN: (capped(0.7 * f["rest"] + 0.2 + 0.2 * calm), "wanting a rest", 1.0,
                         "a quiet room" if calm > 0.5 else "a comfy spot"),
            Want.SIT: (0.3, "nothing much to do", 1.0 - 0.5 * a, "it is quiet"),
            Want.WANDER: (capped(0.5 * f["seeking"] + 0.1), "wanting to look about", 0.8, "the room"),
            Want.SNIFF: (capped(f["seeking"]), "wanting to sniff about", SNIFF_BASE + (1 - SNIFF_BASE) * pull, smell),
            Want.WATCH_WINDOW: (capped(0.4 * f["seeking"] * bold), "curiosity", 1.0 if day else 0.3,
                             "daylight at the window" if day else "the dark window"),
            Want.INVITE_PLAY: (capped(f["play"]), "wanting to play", you,
                            "its person is here" if you == 1 else "its person is quiet"),
            Want.CUDDLE: (capped(f["care"] * social * (BOND_PULL[0] + BOND_PULL[1] * bond)), "wanting its person",
                       0.6 + 0.4 * you,
                       "its person is here" if you == 1 else "missing its person"),
            Want.SHOW_OFF: (capped(0.5 * f["play"] + 0.4 * (1 - tr.food_vs_praise)), "wanting praise",
                         (1.0 if known else 0.0) * watched,
                         "a trick it knows, and its person is watching" if seen else "a trick it knows"),
            Want.SULK: (capped(f["panic"]), "loneliness", 1.0, "no one about"),
            Want.ZOOMIES: (capped(f["play"] * energy * bold), "bursting energy", 0.2 + 0.8 * a,
                        "all stirred up" if a >= 0.3 else "a quiet room"),
            # Waiting for a walk is worth little until it has learned when walks come (learned_value).
            Want.WAIT_DOOR: (capped(0.05 + 0.1 * energy), "wanting a walk", 0.5 + 0.5 * (you == 1), "the way out"),
        }

    def values(self, pet, now, choices, own=()):
        """What each behaviour is worth now: {behaviour: reasons}, value first.
        own is the abilities it taught itself, which compete as 'learned:<name>'."""
        d = self.drives(pet, now)
        f = self.feelings(pet, now)
        for name in own:                  # its own abilities: something to do when it feels like doing things
            d["learned:" + name] = (min(1.0, 0.6 * max(f["play"], f["seeking"])), "feeling like doing its thing",
                                    0.8, "something it taught itself")
        out = {}
        for b in list(choices) + ["learned:" + n for n in own]:
            if b not in d:
                continue
            drive, drive_words, trigger, trigger_words = d[b]
            bored = self.boredom(b, now)
            learned = self.learned_value(b, pet, now)
            interest = 1 - bored
            worth = drive * trigger * interest + (learned * interest if learned > 0 else learned)
            out[b] = {"value": worth, "drive": round(drive, 3),
                      "drive_words": drive_words, "trigger": round(trigger, 3), "trigger_words": trigger_words,
                      "boredom": round(bored, 3), "learned": learned}
        return out

    def offers(self, pet, now, choices, own=()):
        """What its mind may pick from now: {behaviour: reasons}, the strongest pull first. pull is the worth
        before boredom. What hardly pulls is offered too, since what just happened may call for it (a fed dog
        told it is dinner time). What it cannot do (no trick to show) is not, nor what a scolding outweighs."""
        vals = self.values(pet, now, choices, own)
        for v in vals.values():
            v["pull"] = round(v["drive"] * v["trigger"] + v["learned"], 2)
        can = [b for b, v in vals.items() if v["trigger"] > 0 and (v["learned"] >= 0 or v["pull"] > 0)]
        return {b: vals[b] for b in sorted(can, key=lambda b: -vals[b]["pull"])}

    def choose(self, pet, now, choices, own=()):
        """The behaviour worth most now, with its reasons. A little noise breaks near ties."""
        vals = self.values(pet, now, choices, own)
        best = max(vals, key=lambda b: vals[b]["value"] + self.rng.uniform(0, NOISE))
        return best, dict(vals[best], value=round(vals[best]["value"], 3))


def per_hour(calls, now, limit):
    """True if another call fits in the last hour's budget. calls is a list of call times, trimmed here."""
    calls[:] = [t for t in calls if now - t < 3600]
    return len(calls) < limit

