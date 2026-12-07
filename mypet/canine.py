"""The dog's brain below words: how stirred up it is, what it feels most, and when it gets drowsy.

Claude Haiku is the dog's cortex: it puts a want and a thought into words. This module is the older
brain underneath, and it decides when the cortex is asked at all. It never calls Claude.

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
  is passed to the cortex, and it leads what the dog does when it is left alone.
- Polyphasic sleep. Dogs sleep in bouts through the day and night. Pointer dogs spent about 35% of
  the day asleep, in a cycle of about 83 minutes: 45 minutes asleep, 38 awake (Lucas et al. 1977, PubMed 203958).
  Other studies say 43-60% of the day. Left alone, the dog here gets drowsy after an awake bout and
  naps.
- Sleep on it. Dogs that slept after learning new commands did better later, and the number of
  sleep spindles predicted the gain (Kis et al. 2017; Iotchev & Kis 2017). So a new thing the dog
  wants to learn is worked out during a nap, and only one per nap. That also spaces lessons out:
  beagles trained once a week needed fewer sessions than beagles trained daily (Meyer & Ladewig 2008).
- Breed. Brain networks differ by breed (Hecht et al. 2019), and so does behaviour such as
  excitability and energy (MacLean et al. 2019). The Bernese mountain dog numbers below come from
  breed descriptions, not measurements: a calm, gentle, devoted dog that is slow to get worked up,
  boisterous as a puppy, and that settles down as it grows.
- Drift. The breed is where a dog starts, not who it ends up. How it is lived with slowly moves four
  traits (playful, curious, steady, clingy), and they in turn scale its feelings and how easily it
  is stirred. A puppy changes fastest and a grown dog slowest, after the socialisation period of
  Scott & Fuller 1965, in which early weeks shape a dog more than later ones. The traits, what moves
  them and every rate are choices made here, not measurements.
"""

import random
from dataclasses import dataclass

from . import journal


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
    words: str               # how the cortex is told what kind of dog it is


BERNESE = Temperament(
    breed="Bernese mountain dog", reactivity=0.55, settle=45.0, gap=40.0, idle=(150.0, 300.0),
    awake=(25.0, 45.0), nap=(15.0, 35.0), puppy=1.6,
    words="a Bernese mountain dog: calm, gentle and devoted to their person, a little sensitive, slow to get "
          "worked up and quick to settle; boisterous as a puppy, an easygoing couch-lover once grown")

# How much each kind of thing stirs the dog, before temperament and habituation.
STIR = {"food": 0.6, "play": 0.7, "walk": 0.8, "touch": 0.4, "talk": 0.5, "train": 0.5, "news": 0.4}
THINK_AT = 0.3               # stirred up past this, the next thought comes soon
SETTLE_S = 2.0               # seconds after being stirred before it thinks about it
HABIT_S = 60.0               # the same kind of thing within this many seconds counts for less
ALONE_S = 300.0              # seconds with nothing from its person before it may nap by day
SLEEP_ON_IT = (90.0, 180.0)  # seconds of the short nap it takes to work out something new


# Drift: who this one dog becomes. Each trait runs 0-1, and 0.5 is the breed as it comes.
# trait: (what its person does that raises it, and how far toward 1 each time; has become, when high; when low)
DRIFT = {
    "playful": ({"play": 0.04}, "more playful than most", "not much for games"),
    "curious": ({"walk": 0.05, "new": 0.05}, "nosy and keen to explore", "a homebody"),
    "steady": ({"train": 0.02, "touch": 0.01}, "steady and hard to rattle", "easily worked up"),
    "clingy": ({}, "clingy, never far from their person", "happy in their own company"),
}
FADE_TO, FADE_S = 0.3, 7 * 86400.0      # playful, curious and steady fade to this, halving the distance in a week
LONELY_TO, LONELY_S = 0.9, 5 * 86400.0  # clingy creeps to this as time goes by, halving the distance in five days
COMPANY_TO, COMPANY = 0.2, 0.03         # each thing its person does with it pulls clingy this far of the way down
PLASTIC = (1.0, 0.65, 0.4)              # how fast it changes: puppy, young dog, grown
HIGH, LOW, EDGE = 0.65, 0.35, 0.03      # past these a trait is marked; EDGE keeps it from flickering
FEEL, STIRS = 1.5, 1.35                 # the most a trait scales a feeling, or how easily it is stirred


class Canine:
    """One dog's lower brain. Time is always passed in."""

    def __init__(self, temperament=BERNESE, now=0.0, rng=None, kept=None):
        self.t = temperament
        kept = kept or {}
        self.traits = {k: _unit(kept.get("traits", {}).get(k, 0.5)) for k in DRIFT}
        self.marked = {k: kept.get("marked", {}).get(k, 0) if kept.get("marked", {}).get(k, 0) in (-1, 0, 1) else 0
                       for k in DRIFT}
        self.rng = rng or random.Random()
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
            self.arousal *= 0.5 ** ((now - self._at) / (self.t.settle / self.lean("steady", STIRS)))
            self._at = now
        return self.arousal

    def stir(self, kind, now, stage=2, person=True):
        """Something happened to it. Returns how much it was stirred."""
        n, last = self.habit.get(kind, (0, -1e9))
        n = n + 1 if now - last < HABIT_S else 0
        self.habit[kind] = (n, now)
        amount = STIR.get(kind, 0.4) * self.t.reactivity / self.lean("steady", STIRS) * self.youth(stage) * 0.5 ** n
        self.arousal = min(1.0, self.level(now) + amount)
        self.stirred = now
        journal.write("stir", by=kind, amount=round(amount, 3), arousal=round(self.arousal, 3), repeats=n,
                      from_you=person)
        if person:
            self.last_you = now
            self.lived(kind, stage, 0.5 ** n)
        return amount

    def state_word(self, now):
        a = self.level(now)
        return "calm" if a < 0.15 else "alert" if a < 0.45 else "excited"

    # -- when the cortex is asked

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
        """How strongly each of its feelings pulls, 0-1."""
        alone = min(1.0, (now - self.last_you) / 1800)
        playful, curious, clingy = (self.lean(k, FEEL) for k in ("playful", "curious", "clingy"))
        return {"seeking": (0.2 + 0.6 * pet.hunger / 100) * curious,
                "play": max(0.0, (pet.energy - 30) / 70) * (pet.happy / 100) * (1.2 if pet.stage == 0 else 0.8) * playful,
                "care": (0.25 + 0.6 * alone) * clingy,            # a Bernese wants to be near its person
                "panic": max(0.0, (40 - pet.happy) / 40) * alone * clingy,
                "rest": max(0.0, (60 - pet.energy) / 60)}

    def urge(self, pet, now):
        f = self.feelings(pet, now)
        return max(f, key=f.get)

    URGE_WORDS = {"seeking": "to sniff about and find something good", "play": "to play",
                  "care": "to be near their person", "panic": "their person, and feels a bit lonely",
                  "rest": "a rest"}

    def describe(self, pet, now):
        return f"{self.state_word(now)}, and most of all wants {self.URGE_WORDS[self.urge(pet, now)]}"


    # -- drift: who it becomes

    def lean(self, trait, most):
        """How much a trait scales something: 1 at the breed's 0.5, most at 1, 1/most at 0."""
        return most ** (2 * (self.traits[trait] - 0.5))

    def lived(self, kind, stage=2, weight=1.0):
        """Its person did something with it (or it learned something new: 'new'). weight is less for
        the same thing over and over, so petting it a hundred times in a row counts for little."""
        k = PLASTIC[min(stage, 2)] * weight
        for trait, (raises, _, _) in DRIFT.items():
            if kind in raises:
                self.traits[trait] += raises[kind] * k * (1 - self.traits[trait])
        if kind != "new":
            self.traits["clingy"] += COMPANY * k * (COMPANY_TO - self.traits["clingy"])

    def passed(self, seconds, stage=2):
        """Time went by. What nothing feeds fades, and it grows clingier."""
        if seconds <= 0:
            return
        k = PLASTIC[min(stage, 2)] * seconds
        fade, lonely = 1 - 0.5 ** (k / FADE_S), 1 - 0.5 ** (k / LONELY_S)
        for trait in ("playful", "curious", "steady"):
            self.traits[trait] += fade * (FADE_TO - self.traits[trait])
        self.traits["clingy"] += lonely * (LONELY_TO - self.traits["clingy"])

    def became(self):
        """Traits that have just become marked, as (trait, value, words). Asking marks them."""
        out = []
        for trait, (_, high, low) in DRIFT.items():
            x, was = self.traits[trait], self.marked[trait]
            now_ = (1 if x > HIGH - (EDGE if was == 1 else 0) else
                    -1 if x < LOW + (EDGE if was == -1 else 0) else 0)
            if now_ != was:
                self.marked[trait] = now_
                if now_:
                    out.append((trait, x, high if now_ == 1 else low))
        return out

    def marks(self):
        """What this dog has become, in words, for each marked trait."""
        return [DRIFT[k][self.marked[k]] for k in DRIFT if self.marked[k]]

    def nature(self):
        """The traits as they stand, 0-100 with 50 the breed as it comes, for the screen."""
        return " · ".join(f"{k} {round(v * 100)}" for k, v in self.traits.items())

    def words(self):
        """How the cortex is told what kind of dog this is: the breed, then how this one turned out."""
        marks = self.marks()
        return self.t.words + (f"; this one has turned out {' and '.join(marks)}" if marks else "")

    def keep(self):
        return {"traits": {k: round(v, 6) for k, v in self.traits.items()}, "marked": dict(self.marked)}


def _unit(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.5
    return max(0.0, min(1.0, v)) if v == v else 0.5


def per_hour(calls, now, limit):
    """True if another call fits in the last hour's budget. calls is a list of call times, trimmed here."""
    calls[:] = [t for t in calls if now - t < 3600]
    return len(calls) < limit

