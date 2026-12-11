"""The pet's mind: Claude Haiku, through the claude command line tool and its existing login.

The dog's lower brain (canine.py) decides what it does by itself, in code. The mind directs one part of
its life: with a thought it may send the dog to do something with the things in the room, a few steps from a
fixed list (things.py), which code checks and which wait for sleep, pressing needs and you. Otherwise the mind
puts the dog's state into a few words (a thought), hears the tone of what you say to it, and, while the
dog sleeps, describes who it has become from its traits and strongest memories. That description is for
you; it never steers a choice.

What you say: the dog understands only the words it has learned (learn.py) and its own name. Haiku sees
your sentence in one place only, the tone call, which gives back a tone of voice (friendly, stern,
excited, soothing or neutral) and nothing about what the words mean: dogs hear intonation apart from
the words (Andics et al. 2016). What the dog does about it is decided in code from the known words and
the tone (brain.Pet.respond). The thought about it is narrated from the known words and the tone,
never from your sentence. With no mind, the tone is guessed from the punctuation alone. Every question runs on a thread, so the picture never waits for an
answer. Each one is a `claude -p` run with your login and nothing else of your setup: no CLAUDE.md,
skills, plugins, hooks, MCP servers or tools, and the dog's own instructions as the whole system
prompt. That keeps a call to the dog's few hundred words, not Claude Code's tens of thousands.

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

When to think is not decided here but by the dog's lower brain: a thought comes when its person has
stirred it up, or now and then when nothing has, and never sooner than its temperament allows. Now and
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
DREAM_CHANCE = 0.1                # share of thoughts that may carry a wish: a design choice, to keep wishes rare
TIMEOUT = 120                     # seconds a call may take
NOT_FOUND = "Claude isn't installed"
SIGNED_OUT = "signed out of Claude"
FIX = {NOT_FOUND: "Install Claude Code (claude.com/claude-code), then turn this on.",
       SIGNED_OUT: "Run claude auth login in another window, then turn this on."}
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
                      "does": things.schema(),
                      "dream": {"type": "string", "description": "Usually empty. Only when the prompt allows it: a new thing "
                                                               "to do or place to go, a few words, like 'dig in the rug'."},
                      "grows_from": {"type": "string", "description": "If there is a dream: the thing it has known that "
                                                                    "the dream grows out of, exactly as listed. Else empty."}}}


def narrate_schema(pet):
    """NARRATE_SCHEMA with only the things the dog is not bored of to pick from. Left out of the prompt
    alone, Haiku still picked them from the schema."""
    if not pet.house.lately:
        return NARRATE_SCHEMA
    return dict(NARRATE_SCHEMA, properties=dict(NARRATE_SCHEMA["properties"], does=things.schema(pet.house.offered())))


TONE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["tone"],
               "properties": {"tone": {"type": "string", "enum": list(brain.TONES),
                                       "description": "How it was said, as a dog hears a voice. Nothing about meaning."}}}

CHAT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["thought"],
               "properties": {
                   "thought": {"type": "string", "description": "Its inner thought: at most 10 words, lowercase."}}}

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
            return [w for w in (learned.words(x, 40) for x in v) if w][:3] if isinstance(v, list) else []
        self.personality = learned.words(d.get("personality"), 300)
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
        self.talk.append((who, " ".join(str(words).split())[:200]))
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


def system(pet):
    """For a thought about what you said. Who the dog has become is never in here: that is for you, not
    for its choices."""
    return (f"You narrate the inner state of {pet.name}, a {pet.stage_name} and {pet.canine.t.words}, in a small "
            f"game. {pet.name}'s person just said something. {pet.name} caught only the tone and the few words it "
            f"knows; the rest was just sound, and you are not told it. {pet.name} has already done something about "
            f"it, in code; you never choose and cannot change it. Put its state into a thought: at most 10 words, "
            f"lowercase, simple and in the moment. No human reasoning, no human words it would not know.")


TONE_SYSTEM = ("You hear a voice the way a dog does: the tone, not the words. Say only which tone a sentence "
               "is said in: friendly, stern, excited, soothing or neutral. Say nothing about what it means.")


def tone_prompt(words):
    return f'Said to a dog: "{words}"\nWhich tone is it said in?'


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


def narrator(pet):
    """The narrator's instructions: it words the dog's state, and directs what it does with the things in
    the room. Everything else the dog does is chosen in code."""
    return (f"You narrate the inner state of {pet.name}, a {pet.stage_name} and {pet.canine.t.words}, in a small "
            f"game. Put its state into a thought: at most 8 words, lowercase, simple and in the moment, led by smells, "
            f"food, play, rest and its person. No human reasoning, no plans, no human words it would not know. "
            f"{pet.name} chose what it is doing now by itself, and you cannot change that. But you direct what it does "
            f"next with the things in the room, in does, as a real dog in this mood would, from the list you are "
            f"given: one step, or two or three that belong together, like carrying a toy somewhere and then lying "
            f"down with it. Leave does empty when it would rather rest or be with its person. When you do send it, "
            f"let the thought lead there.")


def reasons(pet, now):
    """Why it is doing what it does, in a few words: the top drive, the trigger, and what bores it."""
    why = pet.why or {}
    if why.get("by") == "what it heard":
        bits = [f"it heard its person say \"{why.get('heard', '')}\" in a {why.get('tone', 'neutral')} voice, "
                f"and {why.get('does', '')}"]
    elif why.get("by") == "its mind":
        bits = [f"it felt like it: it {why.get('does', '')}"]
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


def narrate_prompt(pet, now, happened, known=None, memory=""):
    """The chosen act and its reasons, for a thought. known lists what it has known for itself, when
    this thought may carry a wish; else None and there is no wish. memory is the plain line of a
    memory made just now, which the thought may then become the caption of."""
    lines = [f"It is {daypart(now)}. {pet.name} is {doing(pet)}, and feels {pet.canine.state_word(now)}.",
             f"Why: {reasons(pet, now) or 'nothing in particular'}."]
    if happened:
        lines.append(f"Just now: {' '.join(happened)}")
    if memory:
        lines.append(f"It has just {memory}.")
    cannot = pet.why_not_direct()
    lines.append(f"It is {cannot} to do anything with the things in the room: leave does empty." if cannot
                 else f"Most of all it wants {pet.canine.URGE_WORDS[pet.canine.urge(pet, now)]}. "
                 + pet.house.describe(pet.rewarded_things(), pet.rng))
    if known:
        lines.append(f"Rarely, and only if it truly fits: a new thing to do or a new place to go may grow out of one "
                     f"of these, which {pet.name} has known: {', '.join(known)}. Then put it in dream, using a word "
                     f"of the one it grows from (like 'sniff out a bone' from sniff, or 'a bigger park' from park), "
                     f"and that one, exactly as written, in grows_from. Usually leave both empty.")
    else:
        lines.append("Leave dream and grows_from empty.")
    lines.append(f"What is {pet.name} thinking?")
    return "\n".join(lines)


def chat_prompt(pet, now, heard, tone, did):
    """What it made of what you said, for a thought: only the words it knows and the tone, never what
    you typed. heard is the line it caught, such as "… walk … Biscuit"."""
    return "\n".join([f"It is {daypart(now)}. {pet.name} feels {pet.canine.state_word(now)}.",
                      f'{pet.name} heard: "[{tone}] {heard}" (… is sound it did not understand).',
                      f"{pet.name} {did}.",
                      f"What is {pet.name} thinking?"])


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
        raise RuntimeError(NOT_FOUND)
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


def trouble(find=shutil.which, run=subprocess.run):
    """Why Claude cannot be asked (NOT_FOUND or SIGNED_OUT), or "" if it seems it can. It asks the claude
    command, which makes no call to a model. Only a plain "not logged in" counts: a command too old to
    say, or another provider's login, gets the benefit of the doubt, and a real call finds out."""
    exe = find("claude")
    if not exe:
        return NOT_FOUND
    try:
        d = json.loads(run([exe, "auth", "status"], capture_output=True, text=True, timeout=5,
                           stdin=subprocess.DEVNULL).stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return ""
    out = isinstance(d, dict) and d.get("loggedIn") is False and d.get("apiProvider", "firstParty") == "firstParty"
    return SIGNED_OUT if out else ""


class Mind:
    def __init__(self, memory, asker=ask, store=None, why_not=None):
        """why_not is what trouble() said, if it has been asked; without it, only the command is looked for."""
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
        if why_not is None:
            why_not = "" if shutil.which("claude") or asker is not ask else NOT_FOUND
        self.state, self.reason = ("absent", why_not) if why_not else ("ready", "")
        self.failures = 0
        self.asked = {}                # kind -> when the call now out was made, for the log
        self.call_ids, self.count = {}, 0   # kind -> the journal's name for the call now out

    def turn(self, on):
        """The settings screen turned the mind on or off."""
        journal.write("mind", turned="on" if on else "off")
        why_not = "turned off" if not on else trouble() if self.asker is ask else ""
        if why_not:
            self.state, self.reason = "absent", why_not
        else:
            self.state, self.reason, self.failures = "ready", "", 0

    def _run(self, kind, system_text, prompt, schema):
        journal.local.call = self.call_ids.get(kind)
        try:
            ans = self.asker(system_text, prompt, schema)
            self.answers.put((kind, ans, None))
        except Exception as e:      # anything at all: the dog carries on without its mind
            self.answers.put((kind, None, journal.plain(e) or "no answer"))   # it goes on the screen

    def _start(self, kind, system_text, prompt, schema):
        threading.Thread(target=self._run, args=(kind, system_text, prompt, schema), daemon=True).start()

    ASKS = {"tone": "the tone of what you said", "chat": "a thought about what you said", "narrate": "a thought",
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
            v = str(ans.get(key, "") or "").strip()
            if v:
                bits.append(f"{key} {v}")
        bits += [things.words(s) for s in things.check(ans.get("does"))]
        if kind == "learn":
            bits.append(f"{ans.get('kind', '')} {ans.get('name', '')}".strip())
        pet.jot("mind", f"{kind} answered in {took:.1f}s" + (": " + ", ".join(bits) if bits else ""))

    def hear(self, pet, words, now):
        """You said something to the dog. It catches its name and the words it knows. Your sentence goes
        to Haiku only to hear its tone; what the dog does is worked out in code once the tone is back.
        With no mind, the tone is guessed from punctuation and it answers at once."""
        words = " ".join(words.split())[:300]
        if not words:
            return
        self.memory.attach(pet)
        self.memory.said("you", words)
        journal.write("you.said", words=words, mind=self.state)
        pet.jot("you", words)
        heard = dict(pet.hear(words, now), fallback=local_tone(words))
        pet.canine.thought(now, pet.stage)       # what it makes of your words is its thought for now
        if self.state != "ready" or self.listening:
            # no mind, or still hearing the tone of what was said before: this one is answered now, by
            # its punctuation, and what was said before still waits for its own tone (self.heard)
            pet.wake(now)
            pet.stir("talk", now)
            self._answer_heard(pet, heard, heard["fallback"], now, narrate=False)
            return
        self.heard = heard
        self.listening = True
        pet.listen(now)
        self.calls.append(now)
        self._ask("tone", pet, TONE_SYSTEM, tone_prompt(words), TONE_SCHEMA)

    def _answer_heard(self, pet, heard, tone, now, narrate=True):
        """The tone is known: the dog acts on what it caught (in code), and the mind may word a thought
        from the known words and the tone alone."""
        if heard is None:
            return
        did = pet.respond(heard, tone, now)          # the dog remembers it itself (brain.Pet.respond)
        if narrate and self.state == "ready":
            self.calls.append(now)
            self.thinking = True
            self._ask("chat", pet, system(pet), chat_prompt(pet, now, heard["line"], tone, did),
                      CHAT_SCHEMA)
        else:
            self._plain_thought(pet, now)

    def _failed(self, err, pet):
        if "not logged in" in err.lower() or "run /login" in err.lower():    # trying again will not help
            if self.state == "ready":
                self.state, self.reason = "absent", SIGNED_OUT
                journal.write("mind", state="absent", reason=err)
                pet.tell("You are signed out of Claude. Settings (,) says how to bring the thoughts back.",
                         to_mind=False)
            return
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
            if kind == "tone":
                self.listening = False
                if err:
                    self._failed(err, pet)
                else:
                    self.failures = 0
                heard, self.heard = self.heard, None
                tone = str((ans or {}).get("tone", "")).strip().lower()
                if err or tone not in brain.TONES:
                    tone = (heard or {}).get("fallback", "neutral")
                self._answer_heard(pet, heard, tone, now, narrate=not err)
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
        why = pet.canine.time_to_think(now, pet.stage)
        if not why:
            return
        pet.canine.thought(now, pet.stage)
        if self.state == "ready" and not canine.per_hour(self.calls, now, PER_HOUR):
            journal.write("think.skipped", why=why, reason=f"{PER_HOUR} calls an hour already")
            pet.jot("mind", f"lets a thought go by: {PER_HOUR} an hour already")
            return                     # thought enough this hour: it lets this one go by
        happened = pet.events[-3:] if why == "stirred" else []
        feel = pet.canine.level(now)
        journal.write("think", why=why, arousal=round(feel, 3), feeling=pet.canine.urge(pet, now),
                      events=happened, calls_this_hour=len(self.calls), mind=self.state)
        pet.events.clear()                # the dog remembered what happened itself, as records
        if self.state != "ready" or self._alone(pet, now, why):
            self._plain_thought(pet, now)
            return
        self.calls.append(now)
        self.thinking = True
        self.known = pet.experiences() if self._may_wish(now) else None
        self.about = self.memory.events.fresh(now)
        memory = episodes.Episodes.text(self.about) if self.about else ""
        self._ask("narrate", pet, narrator(pet), narrate_prompt(pet, now, happened, self.known, memory),
                  narrate_schema(pet))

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
                pet.tell(f"{pet.name}: {self.memory.personality}", to_mind=False)    # for you; never in a prompt
            return
        if kind == "learn":
            self._learned(ans, pet, now)
            return
        thought = learned.words(ans.get("thought", ""), 70).rstrip(".").lower()
        journal.write("narrated", thought=thought, does=(pet.why or {}).get("does", ""))
        if kind == "narrate":
            about, self.about = self.about, None
            if thought:
                pet.say(thought, now, 4.5, thought=True)
                self.memory.events.word(about, thought)    # a caption for the memory it was told of; the record stays the truth
            if ans.get("does"):
                pet.direct(ans["does"], now)
            self._wish(ans, pet, now)
            return
        if thought:                       # a thought about what it heard: it may follow the sound it made
            self.memory.said(pet.name, f"({thought})")
            self._show(pet, thought, now)

    # -- learning something new

    def _wish(self, ans, pet, now):
        """A wish in a thought is kept only if this thought was allowed one and it grows out of
        something the dog has known for itself. Then it sleeps on it."""
        wish = learned.words(ans.get("dream", ""), 60)
        known, self.known = self.known, None
        if not wish:
            return False
        grows = learned.words(ans.get("grows_from", ""), 40).lower()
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
            pet.note(f"{pet.name} wished to {wish}, but has dreamed enough for today.")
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
