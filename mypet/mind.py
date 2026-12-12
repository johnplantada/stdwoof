"""The pet's mind: Claude Haiku, through the claude command line tool and its existing login.

The mind decides what the dog does. With each thought it plans the dog's next couple of minutes, up to
things.MOST_STEPS steps picked from a list: the behaviours that pull at the dog now (canine.Canine.offers) and
the things in the room (things.py). Code makes the list and checks every step, and the plan gives way to sleep,
pressing needs and you. A call per choice would be hundreds an hour, and the dog would stand waiting for each
one; a plan keeps it to PER_HOUR, and the next is asked for before the last runs out (Mind._wants_plan). With no
plan to follow, the dog's lower brain (canine.py) chooses, in code. While the dog sleeps, describes who it has become from its traits and strongest memories. That
description is for you; it never steers a choice.

What the mind is told each time is above all what just happened (brain.Pet.timeline): your words, what you did and
what the dog did, with how long ago. When you do something, it is asked within a couple of seconds what the dog does
about it, if the hour's calls allow (Mind._to_react), and an answer that something of yours has overtaken is dropped (Mind._still_so).

What you say goes to Haiku whole, in one call that hears the tone (friendly, stern, excited, soothing or neutral)
and decides what the dog does about it. The tone teaches the dog the words in it, in code (brain.Pet.respond), and a
trick whose name it has learned is done in code too. With no mind, or no answer it can use, what the dog does is
worked out from the words it knows and the tone alone, and the tone is guessed from the punctuation.

Every question runs on a thread, so the picture never waits for an answer. Each one is a `claude -p` run with your login and nothing else of your setup: no CLAUDE.md,
skills, plugins, hooks, MCP servers or tools, and the dog's own instructions as the whole system
prompt. That keeps a call to the dog's own couple of thousand words, not Claude Code's tens of thousands.

If `claude` is not found, or a call fails, the dog goes on living by its lower brain (it still learns,
trains, and answers what you say); its worded thoughts shrink to a few plain ones from a list, it leaves the
things in the room alone, and the screen says why. What the dog remembers is kept in memory.json beside pet.json, as records of what happened that
the dog makes itself and that fade (episodes.py); the mind does not choose them. It may put the newest
one into words for the log, when a thought was told of it, but the record is the truth. Every so often, while the dog sleeps, the mind
reads the strongest back and says who the dog has become.

Nobody there, no call: an idle thought ten minutes after your last key, click or return to the window
is a plain one from the list, since no one would read it. One such thought an hour still
goes to the mind, so a dog left alone may still come to wish for something. What the calls of this
run have cost, as `claude` reports it at list price, is kept in SPENT for the settings screen.

When to think: when its person has just done something (Mind._to_react), when its plan is running out
(Mind._wants_plan), and otherwise when the dog's lower brain says so (canine.Canine.time_to_think): stirred up,
or now and then when nothing has happened, and never sooner than its temperament allows. Now and
then the narrator may name a new thing the dog longs for, but only one that grows out of something it
has known itself: the code checks both that the root is one of its own experiences and that the wish
has a word of it in it (shares_a_word). It is worked out in a nap, and the memories are gone over in sleep.
"""

import json
import os
import queue
import random
import shutil
import subprocess
import threading
import time

from . import brain, canine, episodes, files, journal, learn, learned, things

MODEL = os.environ.get("MY_PET_MODEL", "haiku")
PER_HOUR = int(os.environ.get("MY_PET_THOUGHTS_PER_HOUR", "30"))   # calls of its own an hour, at most
REFLECT_AFTER = 8                 # new memories before the mind, asleep, looks again at who the dog is
STRONGEST = 12                    # memories the description of the dog is drawn from
FEEL = 0.3                        # how strongly a memory was felt, when nothing says (old memories too)
REACT_S = 1.5                     # seconds after you do something before the mind is asked what to do about it
REACT_GAP = 10.0                  # fewest seconds between such a thought and the one before. The same thing over
                                  # and over is worth a thought only as often as any other (canine.Temperament.gap)
FRESH_S = 120.0                   # seconds the last thing you did is what the dog's next doings start from
BORED = 0.5                       # bored this much of a behaviour, the mind is told so
DREAM_CHANCE = 0.1                # share of thoughts that may carry a wish: a design choice, to keep wishes rare
TIMEOUT = 120                     # seconds a call may take
MAX_CALL_USD = 0.25               # a guard: a call is cut off once it has cost this, still paid for, its answer lost
AWAY_S = 600.0                    # seconds after your last key, click or return to the window: nobody there
ALONE_EVERY = 3600.0              # seconds between idle thoughts that still go to the mind while nobody is there

# Thoughts with no mind to word them: a few plain ones, by what it set out to do.
PLAIN = {"beg-food": "food?", "nap": "so sleepy", "lie-down": "comfy", "sit": "…", "wander": "what's over there",
         "sniff": "sniff sniff", "watch-window": "something out there?", "invite-play": "play? play?",
         "cuddle": "my person", "show-off": "look at me", "sulk": "all alone", "zoomies": "zoom!",
         "walk": "walk!", "food": "dinner!", "play": "ball!", "touch": "♥", "wait-door": "walk? walk?",
         "feed": "food?", "comfort": "my person", "scolded": "uh oh", "puzzled": "?", "praise": "good me",
         "sneak-food": "bowl… quiet…", "greet": "you're back!"}

NARRATE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["thought", "does", "dream", "grows_from"],
                  "properties": {
                      "thought": {"type": "string", "description": "The dog's state as a thought: at most 8 words, lowercase."},
                      "does": things.schema(wants=brain.WANTS),    # deciding() puts in what it can do now
                      "dream": {"type": "string", "description": "Usually empty. Only when the prompt allows it: a new thing "
                                                               "to do or place to go, a few words, like 'dig in the rug'."},
                      "grows_from": {"type": "string", "description": "If there is a dream: the thing it has known that "
                                                                    "the dream grows out of, exactly as listed. Else empty."}}}


def deciding(schema, pet, now):
    """NARRATE_SCHEMA or CHAT_SCHEMA with only what the dog can do now to pick from. Left out of the prompt
    alone, Haiku still picked the rest from the schema."""
    does = things.schema(pet.house.offered(), pet.offers(now))
    return dict(schema, properties=dict(schema["properties"], does=does))


# What you said: its tone, for what the dog learns from it, and what the dog does about it, in one call.
CHAT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["tone", "thought", "does"],
               "properties": {
                   "tone": {"type": "string", "enum": list(brain.TONES),
                            "description": "How its person said it, as a dog hears a voice."},
                   "thought": NARRATE_SCHEMA["properties"]["thought"],
                   "does": things.schema(wants=brain.WANTS)}}

REFLECT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["personality", "likes", "dislikes"],
                  "properties": {
                      "personality": {"type": "string", "description": "Two short sentences, third person."},
                      "likes": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                      "dislikes": {"type": "array", "items": {"type": "string"}, "maxItems": 3}}}


class Memory:
    """memory.json: the dog's memories of what happened (episodes.Episodes, shared with the dog), who it
    has become in its mind's words, and the last few things said."""

    def __init__(self, where=None, now=None):
        self.path = os.path.join(where or brain.home(), "memory.json")
        self.personality, self.likes, self.dislikes = "", [], []
        self.events = episodes.Episodes()
        self.talk = []                 # the last few things said, as (who, words)
        try:
            d = files.read(self.path)
        except (FileNotFoundError, files.Damaged):
            d = None
        if d is not None:
            # an old file has "lines" of words Haiku chose to keep: they become records (episodes.py)
            self.events = episodes.Episodes.from_saved(d.get("events"), d.get("lines"), now)
            self.describe(d)
            try:
                self.events.since = int(d.get("since", 0))
            except (TypeError, ValueError):
                pass
            self.talk = [tuple(x) for x in d.get("talk", []) if isinstance(x, (list, tuple)) and len(x) == 2]

    def describe(self, d):
        """Who the dog has become, from Claude's answer or a save file: words safe to put on the screen."""
        def few(v):
            return [w for w in (journal.line(x, 40) for x in v) if w][:3] if isinstance(v, list) else []
        self.personality = journal.line(d.get("personality"), 300)
        self.likes, self.dislikes = few(d.get("likes")), few(d.get("dislikes"))

    def attach(self, pet):
        """The dog and its mind share one store of memories. What the dog remembered before (its own
        store) is taken in."""
        if pet.episodes is not self.events:
            self.events.merge(pet.episodes)
            pet.episodes = self.events
        pet.settle_away()              # a sleep while the window was closed firms up these, not an empty store

    @property
    def since(self):
        return self.events.since

    @since.setter
    def since(self, n):
        self.events.since = n

    def add(self, line, now, feel=FEEL, who=""):
        """Remember something in words: a record with only a what (who taught itself what, say)."""
        self.events.record(line, now, who=who, feel=feel)

    def said(self, who, words):
        self.talk.append((who, journal.line(words, 200)))
        journal.write("said", who=who, words=self.talk[-1][1])
        del self.talk[:-8]

    def recent(self, n=8):
        return self.events.recent(n)

    def strongest(self, now, n=STRONGEST):
        """The n strongest memories now, oldest first, each as a line."""
        return [self.events.text(r) for r in self.events.strongest(n, now)]

    def save(self):
        files.write(self.path, {"events": self.events.to_list(), "personality": self.personality,
                                "likes": self.likes, "dislikes": self.dislikes, "since": self.since,
                                "talk": self.talk})


# ----------------------------------------------------------------- prompts ----

daypart = learn.daypart


def local_tone(words):
    """The tone with no mind to hear it, from the punctuation and capitals alone, never the words: a
    shout or ! is excited, a question friendly (a voice that rises), anything else neutral."""
    letters = [c for c in words if c.isalpha()]
    if "!" in words or (len(letters) > 2 and all(c.isupper() for c in letters)):
        return "excited"
    if "?" in words:
        return "friendly"
    return "neutral"


def doing(pet):
    return {"sleep": "asleep", "eat": "eating", "fetch": "playing fetch", "walk": "out on a walk",
            "trick": "doing a trick", "wander": "wandering about", "sit": "sitting", "lie": "lying down",
            "sniff": "sniffing around", "watch": "watching the window", "sulk": "sulking",
            "happy": "wagging", "do": f"doing their own thing ({pet.act.data.get('thing', {}).get('name', '')})",
            "go-do": "trotting off to do their own thing", "go-door": "trotting to the door",
            "go-sniff": f"following its nose to a smell of {pet.act.data.get('kind', 'something')}",
            "go-sneak": "creeping to its bowl", "sneak": "licking its bowl", "go-greet": "running to its person",
            "greet": "greeting its person",
            "go-thing": "trotting to something in the room", "pick": "picking up a toy",
            "use": "busy with something in the room", "go-put": "carrying a toy in its mouth",
            "visit": f"at the {pet.act.data.get('thing', {}).get('name', 'park')}"}.get(pet.act.name, "standing about")


# What the mind is told about dogs, to reason from: the findings the rest of the game leans on (docs/research.md), in
# plain words. Findings, not a script of what to do when: what a dog would do next is the model's to work out.
HOW_DOGS_ARE = """How dogs are, from research on real ones:
- They live in the moment. What just happened, and what usually comes after it, moves them more than any plan.
- They learn what predicts what. A word, a sound, a place or a time of day that has come before food, play, a walk or a \
scolding makes them expect it, and they go to where it happens and wait (Rescorla & Wagner 1972).
- They hear how a thing is said apart from the words, and know only a few words (Andics et al. 2016).
- Praise and touch from their person are worth about as much as food to most dogs (Cook et al. 2016).
- Smell is their main sense. A new smell is looked into first, and is soon old news (Horowitz & Franks 2020).
- Their person is their safe base: they stay near, check back, and greet them after time apart, more after longer \
(Topal et al. 1998; Rehn & Keeling 2011).
- They notice whether their person is watching. They beg and show off to someone who is, and help themselves when no one \
is (Call et al. 2003; Huber & Lonardo 2023). They do not reason about what a person believes.
- The same thing over and over matters less each time, and interest comes back after a rest (Thompson & Spencer 1966; \
Blumberg 1996).
- Scolded, they shrink from the voice: ears back, looking away, keeping low and apart. It is not guilt, and they make \
up slowly or when called kindly (Horowitz 2009).
- What felt strong is remembered, and the rest fades (McGaugh 2004; Fugazza et al. 2016).
- Being stirred up takes a while to settle. They rest a great deal, in short bouts all day (Lucas et al. 1977).
- Puppies are quicker to be stirred, to play and to tire of things than grown dogs. Dogs differ, and a breed leans one way."""


def narrator(pet):
    """The mind's instructions: what dogs are like, and to work out from what just happened what this one does."""
    return (f"You are the mind of {pet.name}, a {pet.stage_name} and {pet.canine.t.words}, in a small game.\n\n"
            f"{HOW_DOGS_ARE}\n\n"
            f"You are told what happened lately, how {pet.name} is, and what it can do. Work out what a real dog like this "
            f"would do next, starting from the last thing that happened to it and following on as that wears off. What "
            f"its person says it takes in as a dog does, but allow that it knows its person's ways well. It cannot do a "
            f"trick it has not learned.\n"
            f"does: its next two minutes, {things.MOST_STEPS - 2} to {things.MOST_STEPS} steps of about ten seconds each, in "
            f"order, only from the lists given. A step is a behaviour of its own (thing empty) or something to do with a "
            f"thing in the room. The number by a behaviour is how hard its body and habits pull at it, for when nothing "
            f"has happened to outweigh them. Each step takes it where it needs to be, so none is needed to get there. A nap is a long sleep and ends the plan.\n"
            f"thought: its thought at the first step, in its own voice, as me and my, at most 8 words, lowercase, such as "
            f"'ooh. what's that smell?' or 'warm floor. good floor.'. No human reasoning or words it would not know; its person is my person or you, never he or she.")


# What each behaviour is, for the mind: from the bare names it guessed, and went wandering to get to you.
MEANS = {"nap": "goes to its bed for a long sleep", "wander": "strolls about with nowhere to be",
         "sniff": "follows its nose to a smell", "sit": "sits where it is", "lie-down": "lies down to rest, awake",
         "watch-window": "looks out of the window", "invite-play": "bows to its person, asking for a game",
         "beg-food": "goes to its bowl and whines for food", "cuddle": "goes straight to its person and leans on them",
         "show-off": "does a trick it knows", "sulk": "shrinks away, ears back, and keeps apart",
         "zoomies": "tears about the room", "wait-door": "goes to the door and waits to be let out",
         "sneak-food": "creeps to its bowl, hoping no one sees"}


def pulls(pet, now):
    """What its mind may have it do, and why it would, for the prompt."""
    bits = []
    for b, v in pet.offers(now).items():
        paid = ", rewarded before" if v["learned"] >= 0.05 else ", scolded before" if v["learned"] <= -0.05 else ""
        bored = ", bored of it just now" if v["boredom"] >= BORED else ""
        # with no pull, why it has none only argues against what may be just the thing now (a sulk, when scolded)
        why = f": {v['drive_words']}; {v['trigger_words']}" if v["pull"] >= 0.05 else ""
        what = MEANS.get(b, "an ability of its own")
        bits.append(f"- {b} ({what}) {max(0.0, v['pull']):.1f}{why}{paid}{bored}")
    return "\n".join(bits)


def just_happened(pet, now):
    """What just happened, for the prompt: your words, what you did and what the dog did, with how long ago,
    and the last thing of yours picked out when it is fresh."""
    line = pet.timeline(now)
    if not line:
        return ["Nothing has happened lately."]
    out = ["What happened lately, oldest first:"] + [f"- {brain.ago(s)}: {words}" for s, words, _ in line]
    yours = [(s, words) for s, words, own in line if not own]
    if yours and yours[-1][0] < FRESH_S:
        out.append(f"The last thing that happened to it, {brain.ago(yours[-1][0])}: {yours[-1][1]}. What it does next "
                   f"starts from that.")
    else:
        out.append("Nothing new has happened to it for a while.")
    return out


def reasons(pet, now):
    """Why it is doing what it does, in a few words: the top drive, the trigger, and what bores it."""
    why = pet.why or {}
    if why.get("by") == "what it heard":
        bits = [f"it heard its person say \"{why.get('heard', '')}\" in a {why.get('tone', 'neutral')} voice, "
                f"and {why.get('does', '')}"]
    elif why.get("by") == "its mind":
        does = why.get("does", "")
        bits = [f"it felt like it: it {brain.does_words(does) if does in brain.WANTS or does.startswith('learned:') else does}"]
    elif why.get("by") == "its person":
        bits = [f"its person just started this ({why.get('does', '')})"]
    elif why:
        bits = [f"it chose {why.get('does', '').replace('learned:', '')}", f"pulled by {why.get('drive_words', '')}",
                f"because of {why.get('trigger_words', '')}"]
        if why.get("boredom", 0) >= 0.3:
            bits.append("though it is getting bored of it")
    else:
        bits = []
    c = pet.canine
    others = {b: c.boredom(b, now) for b in c.bored if b != c.running}
    tired_of = max(others, key=others.get) if others else None
    if tired_of and others[tired_of] >= 0.3:
        bits.append(f"bored of {tired_of.replace('learned:', '')}")
    return "; ".join(bits)


def narrate_prompt(pet, now, known=None, memory="", said=False):
    """What the dog is doing and why, how it is, and what it may do next, for a thought and a plan. known
    lists what it has known for itself, when this thought may carry a wish; else None and there is no wish. memory is the plain line of a
    memory made just now, which the thought may then become the caption of. said: its person just spoke, and
    this is what it makes of it."""
    lines = [f"It is {daypart(now)}. {pet.name} is {doing(pet)}, and feels {pet.canine.state_word(now)}.",
             f"Why: {reasons(pet, now) or 'nothing in particular'}."]
    lines += just_happened(pet, now)
    if said:
        words = pet.assoc.known()
        lines.append(f"The only words it knows are its name{', ' + ', '.join(sorted(words)) if words else ''}. In tone, say how "
                     f"its person said that last thing.")
    if memory:
        lines.append(f"It has just {memory}.")
    cannot = pet.why_not_direct()
    if cannot:
        lines.append(f"It is {cannot} to be sent anywhere, and its body decides: leave does empty.")
    else:
        lines.append(f"Hunger {pet.hunger:.0f} of 100, energy {pet.energy:.0f}, spirits {pet.happy:.0f}. Most of all it "
                     f"wants {pet.canine.URGE_WORDS[pet.canine.urge(pet, now)]}.")
        lines.append(f"Behaviours, and how hard each pulls at it:\n{pulls(pet, now)}")
        lines.append(pet.house.describe(pet.rewarded_things(), pet.rng))
        if pet.directed() and pet.errand:
            lines.append(f"It is already going to do this next: {', then '.join(brain.step_words(s) for s in pet.errand)}. "
                         f"Plan what comes after that.")
    if said:
        pass                                  # what its person says never starts a wish
    elif known:
        lines.append(f"Rarely, and only if it truly fits: a new thing to do or a new place to go may grow out of one "
                     f"of these, which {pet.name} has known: {', '.join(known)}. Then put it in dream, using a word "
                     f"of the one it grows from (like 'sniff out a bone' from sniff, or 'a bigger park' from park), "
                     f"and that one, exactly as written, in grows_from. Usually leave both empty.")
    else:
        lines.append("Leave dream and grows_from empty.")
    lines.append(f"What is {pet.name} thinking?" if cannot else f"What is {pet.name} thinking, and what does it do next?")
    return "\n".join(lines)


def reflect_prompt(pet, memory, now=None):
    """Who the dog is, from its traits and its strongest memories now. What comes back is shown to you
    and never goes into another prompt."""
    if now is None:
        now = max((r["at"] for r in memory.events.records), default=0.0)
    return (f"{pet.name} is a {pet.stage_name}, {pet.canine.t.breed}. Its own traits, 0 to 1 against other dogs: "
            f"{pet.traits.words()}. Its bond with its person: {pet.bond:.2f}.\n"
            f"Its strongest memories, oldest first:\n"
            + "\n".join(f"- {m}" for m in memory.strongest(now))
            + f"\nWho has {pet.name} become? Describe it from these traits and memories only. Be specific, and kind.")


PLAIN_WORDS = {"a", "an", "the", "to", "of", "in", "on", "at", "by", "and", "or", "go", "do", "some", "my",
               "its", "with", "for", "from", "new", "smell", "more", "bigger", "big", "little", "other"}


def content_words(text):
    """The words of a line that carry what it is about: lowercase, split at anything not a letter,
    without the little words and the ones any wish may use (a new, bigger, other …)."""
    out, w = [], ""
    for c in text.lower() + " ":
        if c.isalpha():
            w += c
        elif w:
            if w not in PLAIN_WORDS and len(w) > 2:
                out.append(w)
            w = ""
    return out


def shares_a_word(wish, grows_from):
    """Whether a wish has in it something of what it grows from: one word the same, or one the start
    of the other (sniff and sniffing, park and parks). This is how the code, not Haiku's say-so, keeps a
    wish grounded: from the park a bigger park, but not a beach it has never smelt."""
    mine = content_words(grows_from)
    for a in content_words(wish):
        for b in mine:
            if a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a))):
                return True
    return False


# ----------------------------------------------------------------- calling ----

class Spent:
    """What the calls of this run have cost, as `claude` reports it (list price). Calls run on threads."""

    def __init__(self):
        self.usd, self.calls, self._lock = 0.0, 0, threading.Lock()

    def add(self, cost):
        if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost >= 0:
            with self._lock:
                self.usd += cost
                self.calls += 1


SPENT = Spent()


def command(exe, system_text, schema_text, model):
    """The claude command for one call. Your login is all of your setup it uses: --safe-mode leaves out
    your CLAUDE.md, skills, plugins, hooks and MCP servers, --tools "" Claude Code's tools, and
    --system-prompt puts the dog's instructions in place of Claude Code's own."""
    return [exe, "-p", "--model", model, "--effort", "low", "--output-format", "json",
            "--json-schema", schema_text, "--system-prompt", system_text, "--tools", "", "--safe-mode",
            "--strict-mcp-config", "--disable-slash-commands", "--max-budget-usd", f"{MAX_CALL_USD:.2f}",
            "--no-session-persistence"]


def ask(system_text, prompt, schema, model=None, binary=None):
    """One question to Claude through the claude command line tool. Returns the answer as a dict.
    Raises RuntimeError with a short reason when there is no answer."""
    exe = binary or shutil.which("claude")
    if not exe:
        raise RuntimeError("the claude command was not found")
    schema_text = json.dumps(schema)
    argv = command(exe, system_text, schema_text, model or MODEL)
    t0 = time.time()
    shown = ["…" if a is system_text or a is schema_text else a for a in argv]   # those two are in the request's own line

    def raw(output, error=None, stderr=""):
        cost = output.get("total_cost_usd") if isinstance(output, dict) else None
        SPENT.add(cost)
        journal.write("claude.raw", command=shown, seconds=round(time.time() - t0, 2), cost_usd=cost, error=error,
                      output=output, stderr=stderr[-2000:])

    try:
        out = subprocess.run(argv, input=prompt, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raw(None, "Claude took too long")
        raise RuntimeError("Claude took too long")
    try:
        d = json.loads(out.stdout)
    except json.JSONDecodeError:
        raw(out.stdout[-4000:], "not JSON", out.stderr)
        raise RuntimeError((out.stderr or out.stdout or "no answer").strip().splitlines()[-1][:120])
    if d.get("is_error") or not isinstance(d.get("structured_output"), dict):
        raw(d, "no answer that fits", out.stderr)
        raise RuntimeError(str(d.get("result") or d.get("subtype") or "no answer")[:120])
    raw(d, None, out.stderr)
    return d["structured_output"]


class Mind:
    def __init__(self, memory, asker=ask, store=None):
        self.memory, self.asker, self.store = memory, asker, store
        self.learning = None           # what the dog is working out how to do, while it is asked for
        self.wish = None               # something new it wants to work out, in its next nap
        self.answers = queue.Queue()
        self.thinking = False          # a thought is being asked for
        self.listening = False         # what you said is being thought about
        self.own = True                # it has thoughts of its own, not only answers to you
        self.dream_chance = DREAM_CHANCE
        self.rng = random.Random()
        self.known = None              # what the thought now asked for may grow a wish from, or None
        self.about = None              # the memory the thought now asked for was told of, to caption
        self.heard = None              # what the dog caught of what you said, while its tone is being heard
        self.calls = []                # when each call was made, for the hourly budget
        self._reflected = None         # the sleep it last went over its memories in
        self.alone_at = float("-inf")  # when an idle thought last went to the mind with nobody there
        self.state, self.reason = ("ready", "") if shutil.which("claude") or asker is not ask else (
            "absent", "the claude command was not found")
        self.failures = 0
        self.decided_from = {}         # kind -> the dog's time when the call now out was made
        self.asked = {}                # kind -> when the call now out was made, for the log
        self.call_ids, self.count = {}, 0   # kind -> the journal's name for the call now out

    def turn(self, on):
        """The settings screen turned the mind on or off."""
        journal.write("mind", turned="on" if on else "off")
        if not on:
            self.state, self.reason = "absent", "turned off"
        elif shutil.which("claude") or self.asker is not ask:
            self.state, self.reason, self.failures = "ready", "", 0
        else:
            self.state, self.reason = "absent", "the claude command was not found"

    def _run(self, kind, system_text, prompt, schema):
        journal.local.call = self.call_ids.get(kind)
        try:
            ans = self.asker(system_text, prompt, schema)
            self.answers.put((kind, ans, None))
        except Exception as e:      # anything at all: the dog carries on without its mind
            self.answers.put((kind, None, journal.plain(e) or "no answer"))   # it goes on the screen

    def _start(self, kind, system_text, prompt, schema):
        threading.Thread(target=self._run, args=(kind, system_text, prompt, schema), daemon=True).start()

    ASKS = {"chat": "what to do about what you said", "narrate": "what next",
            "reflect": "who it has become", "learn": "how to"}

    def _ask(self, kind, pet, system_text, prompt, schema, about=""):
        """Start a call, and put it in the side panel's log."""
        self.asked[kind] = time.time()
        self.count += 1
        self.call_ids[kind] = f"{kind}-{self.count}"
        journal.write("claude.request", call=self.call_ids[kind], what=self.ASKS[kind], about=about, model=MODEL,
                      system=system_text, prompt=prompt, schema=schema)
        pet.jot("mind", f"asks {MODEL}: {self.ASKS[kind]}{' ' + about if about else ''}")
        self._start(kind, system_text, prompt, schema)

    def _jot_answer(self, kind, ans, err, pet):
        took = time.time() - self.asked.pop(kind, time.time())
        journal.write("claude.response", call=self.call_ids.pop(kind, None), seconds=round(took, 2), error=err,
                      answer=None if err else ans)
        if err:
            pet.jot("error", f"{kind} failed after {took:.1f}s: {err}")
            return
        bits = []
        for key in ("tone", "dream", "grows_from"):
            v = str(ans.get(key, "")).strip()
            if v:
                bits.append(f"{key} {v}")
        if kind in ("narrate", "chat"):
            wants, own = pet.choices()
            steps = things.check(ans.get("does"), list(wants) + ["learned:" + n for n in own])
            bits += [brain.step_words(s) for s in steps]
        if kind == "learn":
            bits.append(f"{ans.get('kind', '')} {ans.get('name', '')}".strip())
        pet.jot("mind", f"{kind} answered in {took:.1f}s" + (": " + ", ".join(bits) if bits else ""))

    def hear(self, pet, words, now):
        """You said something to the dog. It catches its name and the words it knows, and Haiku, told your
        sentence and what else just happened, hears the tone and decides what the dog does about it. With no
        mind, the tone is guessed from punctuation and it answers at once, in code."""
        words = journal.line(words, 300)
        if not words:
            return
        self.memory.attach(pet)
        self.memory.said("you", words)
        journal.write("you.said", words=words, mind=self.state)
        pet.jot("you", words)
        heard = dict(pet.hear(words, now), fallback=local_tone(words))
        heard["said"] = pet.happened(f'its person said: "{words}"', now)
        pet.canine.thought(now, pet.stage)       # what it makes of your words is its thought for now
        if self.state != "ready" or self.listening:
            # no mind, or still hearing the tone of what was said before: this one is answered now, by
            # its punctuation, and what was said before still waits for its own tone (self.heard)
            pet.wake(now)
            pet.stir("talk", now)
            self._answer_heard(pet, heard, heard["fallback"], now)
            return
        self.heard = heard
        self.listening = True
        pet.listen(now)
        self.calls.append(now)
        pet.changed = None                       # this is the asking
        self.decided_from["chat"] = now
        self._ask("chat", pet, narrator(pet), narrate_prompt(pet, now, said=True), deciding(CHAT_SCHEMA, pet, now))

    def _still_so(self, kind, pet):
        """Whether nothing its person did since a call was made has overtaken the answer. If something has, the
        answer is for a moment that is gone: your words have a call of their own, and for anything else the mind
        is asked again (_to_react)."""
        if pet.did_at <= self.decided_from.get(kind, pet.did_at):
            return True
        journal.write("direct.refused", reason="its person did something else since")
        return False

    def _answer_heard(self, pet, heard, tone, now, ans=None):
        """The tone is known: the dog does what its mind decided (ans), or with no answer what code makes of the
        words it knows and the tone (brain.Pet.respond)."""
        if heard is None:
            return
        ans = ans or {}
        heard["said"]["words"][-1] += f" ({tone} voice)"
        steps = ans.get("does") if ans.get("does") and self._still_so("chat", pet) else ()
        pet.respond(heard, tone, now, steps)         # the dog remembers it itself
        thought = self._thought(ans)
        if not thought:
            self._plain_thought(pet, now)
            return
        journal.write("narrated", thought=thought, does=(pet.why or {}).get("does", ""))
        self.memory.said(pet.name, f"({thought})")
        pet.happened(f'thought: "{thought}"', now, own=True)
        self._show(pet, thought, now)

    @staticmethod
    def _thought(ans):
        return journal.line(ans.get("thought", ""), 70).rstrip(".").lower()

    def _failed(self, err, pet):
        self.failures += 1
        if self.failures >= 3:
            self.state, self.reason = "absent", err
            journal.write("mind", state="absent", reason=err, after="3 failures in a row")
            pet.jot("error", f"mind gave up after 3 failures: {err}")

    def step(self, pet, now):
        """Called every frame: act on any answer, notice what happened, think when it is time."""
        self.memory.attach(pet)
        while True:
            try:
                kind, ans, err = self.answers.get_nowait()
            except queue.Empty:
                break
            if ans is not None or err:
                self._jot_answer(kind, ans or {}, err, pet)
            if kind == "chat":
                self.listening = False
                if err:
                    self._failed(err, pet)
                else:
                    self.failures = 0
                heard, self.heard = self.heard, None
                tone = str((ans or {}).get("tone", "")).strip().lower()
                if err or tone not in brain.TONES:
                    tone = (heard or {}).get("fallback", "neutral")
                self._answer_heard(pet, heard, tone, now, None if err else ans)
                continue
            if kind == "learn":
                wish, self.learning = self.learning, None
                if err:
                    pet.tell(f"{pet.name} could not work out how to {wish}. ({err})")
                    continue
            else:
                self.thinking = False
                if err:
                    self.known = self.about = None   # no thought came, so no wish rides on it
            if err:
                self._failed(err, pet)
                continue
            self.failures = 0
            self._apply(kind, ans, pet, now)
        if self.thinking or self.listening or self.learning:
            return
        if pet.asleep():
            if self.state == "ready":
                self._asleep(pet, now)
            return
        if not self.own:
            return
        why = ("you" if self._to_react(pet, now) else pet.canine.time_to_think(now, pet.stage)
               or ("plan" if self._wants_plan(pet, now) else None))
        if not why:
            return
        pet.changed = None
        pet.canine.thought(now, pet.stage)
        if self.state == "ready" and not canine.per_hour(self.calls, now, PER_HOUR):
            journal.write("think.skipped", why=why, reason=f"{PER_HOUR} calls an hour already")
            pet.jot("mind", f"lets a thought go by: {PER_HOUR} an hour already")
            return                     # thought enough this hour: it lets this one go by
        feel = pet.canine.level(now)
        journal.write("think", why=why, arousal=round(feel, 3), feeling=pet.canine.urge(pet, now),
                      happened=[w for _, w, _ in pet.timeline(now)[-3:]], calls_this_hour=len(self.calls), mind=self.state)
        if self.state != "ready" or self._alone(pet, now, why):
            self._plain_thought(pet, now)
            return
        self.calls.append(now)
        self.thinking = True
        self.known = pet.experiences() if self._may_wish(now) else None
        self.about = self.memory.events.fresh(now)
        memory = episodes.Episodes.text(self.about) if self.about else ""
        self.decided_from["narrate"] = now
        self._ask("narrate", pet, narrator(pet), narrate_prompt(pet, now, self.known, memory),
                  deciding(NARRATE_SCHEMA, pet, now))

    def _to_react(self, pet, now):
        """Whether its person has just done something, and it is time to ask what the dog does about it."""
        if self.state != "ready" or pet.changed is None or now - pet.changed < REACT_S:
            return False
        c = pet.canine
        again = any(n > 0 and at == pet.changed for n, at in c.habit.values())
        return now - c.last_thought >= (c.t.gap / c.youth(pet.stage) if again else REACT_GAP)

    def _wants_plan(self, pet, now):
        """Whether to ask what the dog does next before the idle timer would: its plan is done or on its last
        step, someone is there to see, and it is free to be sent. These are spread evenly over the hour, so
        the calls do not run out early in it."""
        if self.state != "ready" or PER_HOUR <= 0 or len(pet.errand) > 1 or pet.why_not_direct():
            return False
        return now - pet.seen_at < AWAY_S and now - pet.canine.last_thought >= 3600 / PER_HOUR

    def _alone(self, pet, now, why):
        """Whether this thought is an idle one with nobody there to read it, and so a plain one rather
        than a call. Nobody is there AWAY_S after the last key, click or return to the window. A window
        out of focus is not enough: the dog may still be in sight in a pane beside the one you type in.
        One such thought every ALONE_EVERY still goes to the mind."""
        if why != "idle" or now - pet.seen_at < AWAY_S:
            return False
        if now - self.alone_at < ALONE_EVERY:
            journal.write("think.plain", why=why, reason="nobody there")
            return True
        self.alone_at = now
        return False

    def _may_wish(self, now):
        """Whether this thought may carry a wish: rarely, while it is not already working one out, and
        only while it still may learn today."""
        return (self.store is not None and not self.wish and not self.learning
                and self.store.left_today(now) > 0 and self.rng.random() < self.dream_chance)

    def _plain_thought(self, pet, now):
        """No mind to put it into words: a plain thought from a short list, so the dog still shows a little."""
        does = (pet.why or {}).get("does", "")
        words = PLAIN.get(does) or PLAIN.get(pet.act.name)
        if words:
            self._show(pet, words, now, 4.0)

    @staticmethod
    def _show(pet, thought, now, seconds=4.5):
        """A thought in the bubble, or just after the sound now in it."""
        if pet.bubble and not pet.bubble[3] and pet.bubble[2] > now:
            pet.later = (thought, pet.bubble[2])
        else:
            pet.say(thought, now, seconds, thought=True)

    def _asleep(self, pet, now):
        """Asleep it has no thoughts of its own. It works out what it wished to learn, and goes over
        what it remembers, each at most once a sleep."""
        nap = pet.act.t0
        if pet.act.age(now) < 3 or not canine.per_hour(self.calls, now, PER_HOUR):
            return
        if self.wish:
            self._work_out(pet, now)
            return
        if (self._reflected != nap and self.memory.since >= REFLECT_AFTER
                and len(self.memory.events.records) >= REFLECT_AFTER):
            self._reflected = nap
            journal.write("think", why="asleep: going over its memories", memories=len(self.memory.events.records),
                          new=self.memory.since)
            self.memory.since = 0
            self.calls.append(now)
            self.thinking = True
            self._ask("reflect", pet, "You describe a dog from its traits and what it remembers.",
                      reflect_prompt(pet, self.memory, now), REFLECT_SCHEMA)

    def _apply(self, kind, ans, pet, now):
        ans = ans if isinstance(ans, dict) else {}
        if kind == "reflect":
            self.memory.describe(ans)
            journal.write("personality", words=self.memory.personality, likes=self.memory.likes,
                          dislikes=self.memory.dislikes)
            if self.memory.personality:
                pet.tell(f"{pet.name}: {self.memory.personality}")    # for you; never in a prompt
            return
        if kind == "learn":
            self._learned(ans, pet, now)
            return
        if not self._still_so("narrate", pet):
            self.about = None
            return
        thought = self._thought(ans)
        journal.write("narrated", thought=thought, does=(pet.why or {}).get("does", ""))
        about, self.about = self.about, None             # what is left is a thought, with its plan
        if thought:
            pet.say(thought, now, 4.5, thought=True)
            self.memory.events.word(about, thought)    # a caption for the memory it was told of; the record stays the truth
        if ans.get("does"):
            pet.direct(ans["does"], now)
        self._wish(ans, pet, now)

    # -- learning something new

    def _wish(self, ans, pet, now):
        """A wish in a thought is kept only if this thought was allowed one and it grows out of
        something the dog has known for itself. Then it sleeps on it."""
        wish = journal.line(ans.get("dream", ""), 60)
        known, self.known = self.known, None
        if not wish:
            return False
        grows = journal.line(ans.get("grows_from", ""), 40).lower()
        if known is None:
            journal.write("dream.refused", wish=wish, reason="this thought was not one that may wish")
            return False
        if grows not in [k.lower() for k in known]:
            journal.write("dream.refused", wish=wish, grows_from=grows, reason="not grown from anything it has known")
            return False
        if not shares_a_word(wish, grows):
            journal.write("dream.refused", wish=wish, grows_from=grows, reason="nothing in it of what it grows from")
            return False
        if self.store.find(wish):
            return False               # it knows that one already
        journal.write("dream.grounded", wish=wish, grows_from=grows)
        return self.learn(wish, pet, now)

    def learn(self, wish, pet, now):
        """The dog wishes for something new to do, or somewhere to go. It sleeps on it: the wish is
        worked out in its next nap, which comes soon."""
        if self.store is None or self.learning or self.wish or self.state != "ready":
            journal.write("dream.refused", wish=wish, reason="already working something out" if self.learning or self.wish
                          else "no mind, or nowhere to keep it")
            return False
        if self.store.left_today(now) <= 0:
            journal.write("dream.refused", wish=wish, reason="has dreamed enough for today")
            return False
        self.wish = wish
        journal.write("dream", wish=wish, left_today=self.store.left_today(now), next="it will sleep on it")
        pet.canine.sleep_on_it = True
        pet.tell(f"{pet.name} wants to {wish}, and will sleep on it.")
        pet.say("hmm… how do i…", now, 4.0, thought=True)
        return True

    def _work_out(self, pet, now):
        wish, self.wish = self.wish, None
        pet.canine.sleep_on_it = False
        if self.store.left_today(now) <= 0:
            return
        self.store.spend(now)
        self.learning = wish
        journal.write("dream.work-out", wish=wish, left_today=self.store.left_today(now))
        self.calls.append(now)
        pet.tell(f"{pet.name} dreams about how to {wish}…")
        pet.say("zzz… how do i…", now, 4.0, thought=True)
        known = [t["name"] for t in self.store.things.values()]
        self._ask("learn", pet, learned.GUIDE, learned.prompt(pet.name, pet.stage_name, wish, known), learned.SCHEMA,
                  about=wish)

    def _learned(self, ans, pet, now):
        try:
            thing = learned.check(ans)
        except ValueError as e:
            journal.write("learned.rejected", error=str(e), raw=ans)
            pet.tell(f"{pet.name} could not quite work it out ({e}).")
            return
        journal.write("learned", name=thing["name"], what=thing["kind"], raw=ans, thing=thing)
        self.store.add(thing, now)
        pet.traits.lived("new", pet.stage)        # something new: it grows a little bolder
        pet.drifted()
        if thing["kind"] == "place":
            pet.tell(f"{pet.name} dreamed up a new place: the {thing['name']} ({thing['words']}).")
            self.memory.add(f"dreamed up the {thing['name']}", now, feel=0.6, who="itself")
        else:
            pet.tell(f"{pet.name} taught themself something new: {thing['name']} ({thing['words']}).")
            self.memory.add(f"taught themself to {thing['name']}", now, feel=0.6, who="itself")
        if pet.asleep() and pet.nap_until is not None:
            pet.nap_until = min(pet.nap_until, now + 15)    # it wakes up soon, knowing how
        if pet.act.name in brain.BUSY:
            pet.intent = ("learned", thing["name"])
        else:
            pet.do_learned(thing, now)
