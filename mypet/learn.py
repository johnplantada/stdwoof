"""What the dog has learned from experience: which things it notices come before which good or bad
outcomes, and which words it knows.

This is a Rescorla-Wagner table (Rescorla & Wagner 1972), the standard model of Pavlovian learning.
A cue is anything the dog can notice: a word it heard, a key its person pressed (the sound of the
bowl, the leash), a fresh smell (nose.py), the time of day, the part of the room it is in, or what it was doing. An outcome
is food, praise or touch, play, a walk, or being scolded. Each time an outcome comes, every cue
noticed just before it moves its value for that outcome by a share of the surprise:

    V[cue][outcome] += salience(cue) x (reward - sum of V[c][outcome] for the cues present)

So the cues present share what they predict (a loud cue overshadows a faint one), and a cue that
already predicts the outcome fully learns nothing more. A cue that comes and is not followed by
anything loses a little of what it predicted (extinction), and so does something the dog did and then
did again with nothing in between.

The words the dog knows are read from the same table: a word is known once it predicts something
strongly enough. A dog can only hold so many words (its vocabulary capacity, a trait); its own
name it always knows. No Claude call is made here, and nothing in it depends on one.

Every number below is a design choice after the research named next to it, not a measurement.
"""

import re
import time



def fade(elapsed, half):
    """What is left of something that halves every half seconds, after elapsed seconds: 1 at first, 0.5 after
    one half-life. Memories, smells, boredom, arousal and context all fade this way."""
    return 0.5 ** (max(0.0, elapsed) / half)


OUTCOMES = ("food", "praise", "play", "walk", "scold")

# What each outcome is worth to a dog. Design choices: food and a walk at 1; praise and touch close
# to food, after Berns' fMRI work in which most dogs' caudate answered praise about as much as food
# (Cook, Prichard, Spivak & Berns 2016); play close too; being scolded a punisher, weaker than food
# is a reward.
REWARD = {"food": 1.0, "praise": 0.9, "play": 0.9, "walk": 1.0, "scold": -0.6}

# How readily each kind of cue is learned (its salience, alpha in Rescorla-Wagner). Design choices:
# a word or a sound its person makes stands out; what it was doing a little less; the time of day and
# the part of the room are always there and so faint, as background context is in conditioning studies.
# A fresh scent stands out well above the room it is in, since smell is a dog's main sense (Horowitz &
# Franks 2020), but a little below a word or a sound its person makes on purpose.
SALIENCE = {"word": 0.3, "key": 0.3, "scent": 0.2, "did": 0.15, "place": 0.05, "daypart": 0.03}

WINDOW = 15.0       # seconds a cue still counts as coming just before an outcome. A design choice:
                    # conditioning works best with a short gap between cue and outcome (contiguity).
EXTINCTION = 0.3    # a cue with nothing after it unlearns at this share of the learning rate: a design
                    # choice, slower than learning, as extinction is in operant and Pavlovian studies
CONTEXT_HALF = 3600.0  # seconds for what the time of day and the place predict to halve. Context is there
                      # all the time, mostly with nothing happening, so it keeps losing what it predicts
                      # (in Rescorla-Wagner terms, long stretches of trials with no outcome); without this
                      # it would come to predict everything and block the words from learning anything.
                      # A design choice.
KNOWN = 0.25        # a word that predicts something this strongly (either way) is a word it knows.
                    # A design choice.
ANTICIPATE = 0.4    # what known words predict past this, the dog acts on it before it happens: runs to
                    # the door at "walk". A design choice.

# Little words a dog does not pick out of a sentence. A design choice: dogs attend to stressed content
# words and to tone, and these are almost never the stressed word.
STOP = frozenset("""a an the to of and or but is are am was be been do does did you your i me my we us our
it its it's this that these those for in on at with so if then just can will would want wanna go going
gonna got have has had what who where when how why oh hey there some any very
not don't im i'm you're who's let's lets please""".split())

PLACES = ((0.2, "bowl"), (0.4, "bed"), (0.55, "middle"), (0.72, "window"), (1.01, "door"))


def daypart(now):
    h = time.localtime(now).tm_hour
    return ("night" if h < 6 else "morning" if h < 12 else "afternoon" if h < 17 else "evening" if h < 22
            else "night")


def place(x):
    """The part of the room at x (a share of its width): bowl, bed, middle, window, or door. The door
    is by its person's chair, where walks start and end."""
    return next(name for edge, name in PLACES if x < edge)


def tokens(text):
    """The words in what was said, lowercase, in order."""
    return re.findall(r"[a-z][a-z']*", str(text or "").lower())


def kind(cue):
    return cue.split(":", 1)[0]


class Associations:
    """One dog's table of what predicts what, and so the words it knows. Time is always passed in."""

    def __init__(self, capacity=20):
        self.v = {}                # cue -> {outcome: value}
        self.fresh = {}            # cue -> when it was last noticed, while it may still predict something
        self.paid = set()          # fresh cues something has followed already: they will not unlearn
        self._faded = None         # when the context last faded
        self.capacity = int(capacity)

    # -- noticing

    def words(self):
        return [c[5:] for c in self.v if c.startswith("word:")]

    def strength(self, word):
        """How well it knows a word: the most the word predicts, either way, 0 to about 1."""
        row = self.v.get("word:" + word)
        return max(map(abs, row.values()), default=0.0) if row else 0.0

    def known(self):
        """The words it knows, strongest first: {word: strength}."""
        out = {w: self.strength(w) for w in self.words()}
        return dict(sorted(((w, s) for w, s in out.items() if s >= KNOWN), key=lambda ws: -ws[1]))

    def _room_for(self, cue):
        """A word is only learned while there is room for it. When the dog is full, a new word may take
        the place of the weakest one it hardly knows; a word it knows is never pushed out."""
        if kind(cue) != "word" or cue in self.v:
            return True
        held, weakest, low = 0, None, None         # one pass: how many words, and the weakest of them
        for c, row in self.v.items():
            if c.startswith("word:"):
                held += 1
                s = max(map(abs, row.values()), default=0.0)
                if low is None or s < low:
                    weakest, low = c, s
        if held < self.capacity:
            return True
        if weakest is not None and low < KNOWN:
            del self.v[weakest]
            self.fresh.pop(weakest, None)
            self.paid.discard(weakest)
            return True
        return False

    def notice(self, cue, now):
        """The dog noticed something. Returns False if it has no room to learn it (a word past its
        vocabulary)."""
        if not self._room_for(cue):
            return False
        self.v.setdefault(cue, {})
        if kind(cue) == "did" and cue in self.fresh and cue not in self.paid:
            self._unlearn(cue)                 # done again before WINDOW was up: last time came to nothing
        self.fresh[cue] = now
        self.paid.discard(cue)
        return True

    def present(self, now, context=()):
        """What counts as coming just before now: what it noticed in the last WINDOW seconds, and context."""
        cues = [c for c, t in self.fresh.items() if now - t <= WINDOW]
        return cues + [c for c in context if c not in cues]

    # -- learning

    def expect(self, cues):
        """What these cues together predict: {outcome: sum of values}."""
        return {o: sum(self.v.get(c, {}).get(o, 0.0) for c in cues) for o in OUTCOMES}

    def outcome(self, what, now, context=(), amount=1.0, cues=None, exclude=(), rate=1.0):
        """Something good or bad happened. The cues just before it (or the cues given) learn that they
        predict it. amount scales its worth: a warm tone of voice is a smaller praise than a pat. rate
        scales how much is learned: below 1 for an event gone over again in sleep (episodes.py).
        Returns the cues that learned."""
        cues = list(cues) if cues is not None else self.present(now, context)
        cues = [c for c in cues if c not in exclude]
        for c in context:
            if c not in cues and c not in exclude:
                cues.append(c)
        for c in cues:
            if not self._room_for(c):
                continue
            self.v.setdefault(c, {})
        cues = [c for c in cues if c in self.v]
        reward = REWARD[what] * amount
        total = sum(self.v[c].get(what, 0.0) for c in cues)
        for c in cues:
            row = self.v[c]
            row[what] = round(row.get(what, 0.0) + rate * SALIENCE.get(kind(c), 0.1) * (reward - total), 4)
            if c in self.fresh:
                self.paid.add(c)               # it was followed by something: no extinction for it
        return cues

    def expire(self, now):
        """Cues noticed more than WINDOW seconds ago with nothing after them unlearn a little, and the
        context fades with time."""
        if self._faded is not None and now > self._faded:
            k = fade(now - self._faded, CONTEXT_HALF)
            for c, row in self.v.items():
                if kind(c) in ("place", "daypart"):
                    for o in row:
                        row[o] *= k
        self._faded = now
        for c, t in list(self.fresh.items()):
            if now - t <= WINDOW:
                continue
            del self.fresh[c]
            if c in self.paid:
                self.paid.discard(c)
            else:
                self._unlearn(c)

    def _unlearn(self, cue):
        """Nothing came after this cue: it predicts everything a little less."""
        row = self.v.get(cue, {})
        rate = SALIENCE.get(kind(cue), 0.1) * EXTINCTION
        for o in row:
            row[o] = round(row[o] * (1 - rate), 4)

    # -- keeping

    def to_dict(self):
        return {"v": {c: {o: round(x, 4) for o, x in row.items() if abs(x) >= 0.001} for c, row in self.v.items()
                      if any(abs(x) >= 0.001 for x in row.values())}}

    @classmethod
    def from_dict(cls, d, capacity):
        """The table from a save file. An old file has none: the dog has learned nothing yet."""
        a = cls(capacity)
        rows = d.get("v") if isinstance(d, dict) else None
        if not isinstance(rows, dict):
            return a
        for c, row in rows.items():
            if not isinstance(c, str) or ":" not in c or not isinstance(row, dict):
                continue
            clean = {}
            for o, x in row.items():
                try:
                    if o in OUTCOMES:
                        clean[o] = max(-1.5, min(1.5, float(x)))
                except (TypeError, ValueError):
                    pass
            a.v[c] = clean
        return a
