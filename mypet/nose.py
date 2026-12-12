"""The dog's nose: what the room smells of, and where.

Smell is a dog's main sense, yet about three-quarters of dog-cognition studies test what dogs see
(Horowitz & Franks 2020). So the room has a scent map. A scent is a source at a spot along the room's
width (0 is the left wall, 1 the right), of some kind (food, its person, the park, the ball), with a
strength that fades with a half-life of minutes to hours. Some spots always smell a little of
something: its bed of itself, its person's chair of its person, the door of outside. That background
is familiar and draws no interest. What is laid on top of it is new: food in the bowl, the spot where
it was petted, the park it brings home on its fur, the place the ball landed.

Novelty is what draws the nose. A scent the dog has sniffed is familiar for a while, and so worth less;
the familiarity fades again, and a fresh smell laid on an old one is partly new. The strongest new
scent is what seeking goes after (canine.Canine.drives and brain.Pet.want), and a scent it smells is a
cue it can learn from (learn.py), like a word or the time of day.

Every number below is a design choice after the research named next to it, not a measurement.
Nothing here calls Claude. Time is always passed in.
"""

from . import learn

# How long each kind of scent takes to fade to half, in seconds. Design choices, in the "minutes to
# hours" range the design asks for: food and crumbs go quickest once eaten, a person's touch lasts half
# an hour, the outdoors brought in on its fur an hour. Any other kind (a place it visits) fades like the park.
HALF = {"food": 20 * 60.0, "crumbs": 10 * 60.0, "person": 30 * 60.0, "ball": 15 * 60.0, "park": 60 * 60.0}
OUTSIDE_HALF = 60 * 60.0
FAMILIAR_HALF = 60 * 60.0   # seconds for a sniffed scent to become half new again: habituation to a smell
                            # recovers with time, as habituation does (Thompson & Spencer 1966). A design choice.
MERGE = 0.06                # a scent of the same kind laid this close to another adds to it
GONE = 0.02                 # a fresh scent fainter than this (above its background) is gone
MOST = 12                   # sources kept; the faintest go first
SMELL_REACH = 0.15          # how far across the room (a share of its width) a scent reaches the dog's nose
SMELL_AT = 0.25             # smelt this strongly, a scent is a cue it notices and may learn from
AT = 0.05                   # this close, the dog is at a source and sniffing it investigates it
SNIFF_LEARN = 0.6           # share of what is still new about a scent that one bout of sniffing takes in. So a
                            # strong fresh smell draws two or three bouts before it is old news, the way a dog
                            # comes back to a new smell a few times. A design choice.
NOVEL_FULL = 0.5            # novelty at which a scent pulls as hard as a scent can
NOTICE = 0.08               # novelty below this is not worth going over to


class ScentMap:
    """The room's scents. Each source is a dict: kind, x, the background strength it never falls below
    (floor), the fresh strength above that when it was laid (fresh, at), its half-life, and how
    familiar the dog was with it after sniffing (known, known_at)."""

    def __init__(self, background=()):
        """background is (kind, x, strength) for the spots that always smell a little: familiar from birth."""
        self.sources = [self._new(kind, x, 0.0, 0.0, floor=s, known=1.0) for kind, x, s in background]
        self.met = {}               # kind -> times it has sniffed it out, ever

    @staticmethod
    def _new(kind, x, fresh, now, floor=0.0, known=0.0):
        return {"kind": kind, "x": round(x, 3), "floor": floor, "fresh": fresh, "at": now,
                "half": HALF.get(kind, OUTSIDE_HALF), "known": known, "known_at": now}

    # -- strength and newness

    @staticmethod
    def extra(s, now):
        """How strong a source's fresh part is now, above its background."""
        return s["fresh"] * learn.fade(now - s["at"], s["half"])

    @classmethod
    def strength(cls, s, now):
        return s["floor"] + cls.extra(s, now)

    @staticmethod
    def familiar(s, now):
        """How familiar the dog is with a source, 0-1. Background always is (fully familiar)."""
        return s["known"] * learn.fade(now - s["known_at"], FAMILIAR_HALF)

    def novelty(self, s, now):
        """What is new in it: the fresh part, less what the dog already knows of it."""
        return self.extra(s, now) * (1 - min(1.0, self.familiar(s, now)))

    def best(self, now):
        """The source with the most new smell, if any is worth going over to, else None."""
        s = max(self.sources, key=lambda s: self.novelty(s, now), default=None)
        return s if s is not None and self.novelty(s, now) >= NOTICE else None

    def pull(self, now):
        """How hard the newest scent pulls, 0-1."""
        s = self.best(now)
        return min(1.0, self.novelty(s, now) / NOVEL_FULL) if s else 0.0

    def at(self, kind, x, now):
        """How strongly the fresh part of a kind of scent reaches a spot, 0 to about 1."""
        return max((self.extra(s, now) * reach(s["x"], x) for s in self.sources if s["kind"] == kind), default=0.0)

    def smelt(self, x, now):
        """The kinds of fresh scent a nose at x would notice: {kind: how strongly}, at least SMELL_AT."""
        out = {}
        for s in self.sources:
            v = self.extra(s, now) * reach(s["x"], x)
            if v >= SMELL_AT and v > out.get(s["kind"], 0.0):
                out[s["kind"]] = round(v, 3)
        return out

    # -- what happens to it

    def lay(self, kind, x, amount, now):
        """Something left a smell at x: added to a source of the same kind there, or a new one. What is
        added is new to the dog in proportion to how much of the smell it makes."""
        s = next((s for s in self.sources if s["kind"] == kind and abs(s["x"] - x) <= MERGE), None)
        if s is None:
            self.sources.append(self._new(kind, x, min(1.0, amount), now))
        else:
            old = self.extra(s, now)
            new = min(1.0, old + amount)
            s["known"] = self.familiar(s, now) * (old / new if new > 0 else 1.0)
            s["fresh"], s["at"], s["known_at"] = new, now, now
        self._tidy(now)

    def weaken(self, kind, x, share, now):
        """A smell at x mostly went (the bowl licked clean): its fresh part is cut to share of itself."""
        for s in self.sources:
            if s["kind"] == kind and abs(s["x"] - x) <= MERGE:
                s["fresh"], s["at"] = self.extra(s, now) * share, now

    def investigate(self, x, now):
        """The dog sniffed at x: every source there becomes more familiar. Returns the kinds it found new."""
        found = []
        for s in self.sources:
            if abs(s["x"] - x) <= AT + 1e-9:
                if self.novelty(s, now) >= NOTICE:
                    found.append(s["kind"])
                    self.met[s["kind"]] = self.met.get(s["kind"], 0) + 1
                s["known"], s["known_at"] = self.familiar(s, now) + (1 - self.familiar(s, now)) * SNIFF_LEARN, now
        return found

    def _tidy(self, now):
        self.sources = [s for s in self.sources if s["floor"] > 0 or self.extra(s, now) >= GONE]
        if len(self.sources) > MOST:
            keep = sorted(self.sources, key=lambda s: -self.strength(s, now))[:MOST]
            self.sources = [s for s in self.sources if s in keep]

    # -- keeping

    def to_dict(self, now):
        self._tidy(now)
        return {"sources": [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}
                            for s in self.sources], "met": dict(self.met)}

    @classmethod
    def from_dict(cls, d, background=()):
        """The map from a save file. An old file has none: just the background smells. A source that
        cannot be read is left out."""
        m = cls(background)
        if not isinstance(d, dict):
            return m
        kept = []
        for raw in d.get("sources") or []:
            try:
                s = cls._new(str(raw["kind"]), max(0.0, min(1.0, float(raw["x"]))),
                             max(0.0, min(1.0, float(raw.get("fresh", 0.0)))), float(raw.get("at", 0.0)),
                             floor=max(0.0, min(1.0, float(raw.get("floor", 0.0)))),
                             known=max(0.0, min(1.0, float(raw.get("known", 0.0)))))
                s["known_at"] = float(raw.get("known_at", s["at"]))
                s["half"] = max(60.0, float(raw.get("half", s["half"])))
            except (KeyError, TypeError, ValueError):
                continue
            kept.append(s)
        if kept:
            back = {(s["kind"], s["x"]) for s in kept if s["floor"] > 0}
            m.sources = [s for s in m.sources if (s["kind"], s["x"]) not in back] + kept
        met = d.get("met")
        if isinstance(met, dict):
            m.met = {str(k): int(v) for k, v in met.items() if isinstance(v, (int, float))}
        return m


def reach(sx, x):
    """How much of a scent at sx reaches a nose at x: all of it there, none past SMELL_REACH."""
    return max(0.0, 1 - abs(sx - x) / SMELL_REACH)
