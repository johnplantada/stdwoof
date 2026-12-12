"""What the dog remembers: things that happened, each kept as a record, that fade with time and are
firmed up in sleep.

A record says what happened, where, who with, what came of it (an outcome learn.py knows, or none),
and how strongly it was felt, 0 to 1. The record is the truth. Claude Haiku may put one into words, for
the log and for the description of who the dog has become, but those words are only a caption: nothing
reads them to decide anything. Nothing here calls Claude, so the dog remembers just the same with the
mind switched off.

How it maps onto research. Each number below is a design choice, loosely after the work named:

- Memory of an event weakens with delay. Dogs asked to repeat an action they had watched did worse
  after a longer wait (Fugazza et al. 2016, episodic-like memory in dogs). So each record's strength
  halves over a half-life, and once it is too faint it is forgotten.
- What is strongly felt lasts longer: arousal at the time makes a memory stick (McGaugh 2004 review).
  So the half-life grows with the feeling.
- Sleep firms up what came before it: dogs that slept after learning did better later (Kis et al.
  2017). So each sleep long enough boosts, once, the records made since the last one, and they fade
  more slowly after. The strongly felt ones that had an outcome are gone over again in sleep, which
  teaches the table of what predicts what (learn.py) a little more, the way the brain replays the day
  in sleep (Wilson & McNaughton 1994, in rats).
- The same thing again soon after is one memory that grows stronger, not many.
"""

import time

from . import journal, learn

HOUR = 3600.0
BASE_HALF = 2 * HOUR   # seconds for a memory felt not at all to halve
FELT_HALF = 10.0       # a memory felt fully halves (1 + this) times as slowly: about 22 hours
START = (0.4, 0.6)     # strength when it is made: the first, plus the second times how strongly it was felt
RECALL = 0.15          # strength at which it can still be called up
FORGET = 0.03          # fainter than this, it is gone
KEEP = 200             # records kept at most; the faintest go first
SAME_S = 600.0         # the same thing again within this many seconds strengthens the one memory
REPEAT = 0.3           # by this share of what it still lacks
SLEEP_MIN = 300.0      # seconds of sleep that firm up the memories before it
SLEEP_BOOST = 0.3      # a sleep adds this share of what a memory still lacks
SLEEP_HALF = 2.0       # and it fades this many times as slowly after
STRONG = 0.6           # a memory felt this strongly, with an outcome, is gone over again in sleep
REPLAY = 0.3           # what going over it teaches, as a share of what the event itself taught
MOST_CUES = 6          # cues kept with a record, to go over again in sleep


def half_life(feel):
    return BASE_HALF * (1 + FELT_HALF * feel * feel)


def clip(v):
    try:
        return max(0.0, min(1.0, float(v)))
    except (TypeError, ValueError):
        return 0.0


class Episodes:
    """One dog's memories of what happened. Time is always passed in."""

    def __init__(self):
        self.records = []              # oldest first
        self.since = 0                 # new records since its mind last went over them

    # -- making and fading

    def strength(self, rec, now):
        """How strong a memory is now, 0 to 1: its strength when last firmed up, halved per half-life."""
        return rec["s"] * learn.fade(now - rec["at"], rec["half"])

    def record(self, what, now, where="", who="", outcome="", feel=0.3, cues=(), words="", amount=1.0):
        """Something happened. If the same thing happened a little while ago it is that memory, stronger;
        otherwise a new one. Returns the record."""
        what = journal.line(what, 140)
        if not what:
            return None
        feel = clip(feel)
        for rec in reversed(self.records):
            if now - rec["t"] > SAME_S:
                break
            if rec["what"] == what and rec["who"] == who:
                s = self.strength(rec, now)
                rec.update(s=round(s + REPEAT * (1 - s), 4), at=now, feel=max(rec["feel"], feel),
                           n=rec.get("n", 1) + 1)
                rec["half"] = max(rec["half"], half_life(rec["feel"]))
                return rec
        rec = {"t": now, "what": what, "where": where, "who": who, "outcome": outcome, "feel": round(feel, 3),
               "s": round(START[0] + START[1] * feel, 4), "at": now, "half": half_life(feel), "slept": False,
               "words": words, "cues": list(cues)[:MOST_CUES], "amount": round(amount, 3), "n": 1}
        self.records.append(rec)
        self.since += 1
        journal.write("memory", what=what, where=where, who=who, outcome=outcome, feel=rec["feel"],
                      strength=rec["s"])
        self.tidy(now)
        return rec

    def tidy(self, now):
        """Forget what has faded too far, and keep no more than KEEP."""
        self.records = [r for r in self.records if self.strength(r, now) >= FORGET]
        if len(self.records) > KEEP:
            keep = sorted(self.records, key=lambda r: self.strength(r, now), reverse=True)[:KEEP]
            self.records = [r for r in self.records if any(r is k for k in keep)]

    def consolidate(self, now, assoc=None, before=None):
        """A sleep long enough to count is over. Each memory made since the last one is firmed up once,
        and the strongly felt ones with an outcome teach assoc (learn.Associations) a little more. With
        before, only memories made before that time count (the sleep ended then).
        Returns (how many were firmed up, how many were gone over)."""
        firmed = replayed = 0
        for rec in self.records:
            if rec["slept"] or (before is not None and rec["t"] >= before):
                continue
            s = self.strength(rec, now)
            rec.update(s=round(s + SLEEP_BOOST * (1 - s), 4), at=now, slept=True, half=rec["half"] * SLEEP_HALF)
            firmed += 1
            if assoc is not None and rec["feel"] >= STRONG and rec["outcome"] and rec["cues"]:
                assoc.outcome(rec["outcome"], now, cues=rec["cues"], amount=rec.get("amount", 1.0), rate=REPLAY)
                replayed += 1
        if firmed:
            journal.write("memory.consolidated", firmed=firmed, replayed=replayed)
        self.tidy(now)
        return firmed, replayed

    # -- calling up

    def recall(self, what, now):
        """How strongly it can call up something that happened (by its words), 0 if it cannot. The game does
        not ask; the forgetting check against Fugazza et al. 2016 does (docs/testing.md)."""
        best = max((self.strength(r, now) for r in self.records if what in r["what"]), default=0.0)
        return best if best >= RECALL else 0.0

    @staticmethod
    def text(rec):
        """A memory in a line: Haiku's words for it if it has some, else plainly from the record."""
        if rec.get("words"):
            return rec["words"]
        bits = [rec["what"]]
        if rec.get("where"):
            bits.append(f"by the {rec['where']}")
        if rec.get("who") == "you":
            bits.append("with its person")
        return " ".join(bits)

    def recent(self, n=8):
        return [self.text(r) for r in self.records[-n:]]

    def strongest(self, n, now):
        """The n strongest memories now (the newer first on a tie), oldest first."""
        order = sorted(range(len(self.records)), key=lambda i: (self.strength(self.records[i], now), i), reverse=True)
        return [self.records[i] for i in sorted(order[:n])]

    def fresh(self, now, within=60.0):
        """The newest memory, if it was made (not firmed up or repeated: its time "t") in the last
        within seconds and has no words yet: the one a thought now may put into words. Else None."""
        rec = self.records[-1] if self.records else None
        if rec is None or rec.get("words") or now - rec["t"] > within:
            return None
        return rec

    def word(self, rec, words):
        """Haiku put this memory into words, having been told of it: kept as its caption, for the log.
        Returns it, or None if it is gone or already worded."""
        if rec is None or not words or rec.get("words") or not any(r is rec for r in self.records):
            return None
        rec["words"] = journal.line(words, 140)
        journal.write("memory.worded", what=rec["what"], words=rec["words"])
        return rec

    def merge(self, other):
        """Take in another store's records (the dog's own, before the mind's was opened)."""
        mine = {id(r) for r in self.records}
        self.records = sorted(self.records + [r for r in other.records if id(r) not in mine], key=lambda r: r["t"])
        self.since += other.since

    # -- keeping

    def to_list(self):
        return [dict(r) for r in self.records]

    @classmethod
    def from_saved(cls, events, lines, now=None):
        """Records from memory.json. An old file has lines of words (what Haiku chose to keep), never
        fading: each becomes a record with those words, starting to fade from now."""
        now = time.time() if now is None else now
        e = cls()
        for r in events if isinstance(events, list) else []:
            if not isinstance(r, dict) or not str(r.get("what", "")).strip():
                continue
            try:
                feel = clip(r.get("feel", 0.3))
                rec = {"t": float(r.get("t", now)), "what": str(r["what"])[:140], "where": str(r.get("where", ""))[:20],
                       "who": str(r.get("who", ""))[:20], "outcome": str(r.get("outcome", ""))[:10], "feel": feel,
                       "s": clip(r.get("s", START[0] + START[1] * feel)), "at": float(r.get("at", now)),
                       "half": max(60.0, float(r.get("half", half_life(feel)))), "slept": bool(r.get("slept")),
                       "words": str(r.get("words", ""))[:140],
                       "cues": [str(c) for c in r.get("cues", []) if isinstance(c, str)][:MOST_CUES],
                       "amount": float(r.get("amount", 1.0)), "n": int(r.get("n", 1))}
            except (TypeError, ValueError):
                continue
            e.records.append(rec)
        for line in lines if isinstance(lines, list) else []:
            if not isinstance(line, dict) or not str(line.get("text", "")).strip():
                continue
            feel = clip(line.get("feel", 0.3))
            text = journal.line(line["text"], 140)
            try:
                t = float(line.get("t", now))
            except (TypeError, ValueError):
                t = now
            e.records.append({"t": t, "what": text, "where": "", "who": "", "outcome": "", "feel": feel,
                              "s": round(START[0] + START[1] * feel, 4), "at": now, "half": half_life(feel),
                              "slept": False, "words": text, "cues": [], "amount": 1.0, "n": 1})
        e.records.sort(key=lambda r: r["t"])
        return e
