"""The pet's mind: Claude Haiku, through the claude command line tool and its existing login.

The body (brain.Pet) does things; the mind decides what the dog wants next, what it thinks, what it
makes of what you say to it, and what is worth remembering. Every question runs on a thread, so the
picture never waits for an answer. Each one is an ordinary `claude -p` run: your settings, tools,
hooks and MCP servers load as they would for any other, and the dog's own instructions are added to
Claude Code's system prompt rather than replacing it.

If `claude` is not found, or a call fails, the dog lives on its own simple habits and the screen
says so. What the dog remembers is kept in memory.json beside pet.json, and every so often, while
the dog sleeps, the mind reads it back and says who the dog has become.

When to think is not decided here but by the dog's lower brain (canine.py): a thought comes when its
person has stirred it up, or now and then when nothing has, and never sooner than its temperament
allows. A new thing to learn is worked out in a nap, and the memories are gone over in sleep.
"""

import json
import os
import queue
import shutil
import subprocess
import threading
import time

from . import brain, canine, journal, learned

MODEL = os.environ.get("MY_PET_MODEL", "haiku")
PER_HOUR = int(os.environ.get("MY_PET_THOUGHTS_PER_HOUR", "30"))   # calls of its own an hour, at most
REFLECT_AFTER = 8                 # new memories before the mind, asleep, looks again at who the dog is
KEEP = 40                         # memories kept
TIMEOUT = 120                     # seconds a call may take: your MCP servers start with each one

INTENTS = ("none", "feed", "play", "walk", "sleep", "train", "pet")

WANT_SCHEMA = {"type": "object", "additionalProperties": False,
               "required": ["want", "trick", "own", "dream", "thought", "remember"],
               "properties": {
                   "own": {"type": "string", "description": "Something the dog taught itself (an ability or a place on its own "
                                                     "list), by its exact name, if that is what it wants. Else empty."},
                   "dream": {"type": "string", "description": "Rarely: only if the dog longs for something to do or "
                                                       "somewhere to go that is not a want, a trick or on its own list. "
                                                       "A few words, like 'dig in the rug' or 'go to the beach'. Else empty."},

                   "want": {"type": "string", "enum": list(brain.WANTS)},
                   "trick": {"type": "string", "description": "Only for show-off: a trick it knows. Else empty."},
                   "thought": {"type": "string", "description": "Its inner thought: at most 8 words, lowercase."},
                   "remember": {"type": "string", "description": "Usually empty. Only something new and notable that the dog would remember tomorrow, in one short line."}}}

CHAT_SCHEMA = {"type": "object", "additionalProperties": False,
               "required": ["intent", "trick", "want", "own", "dream", "sound", "thought", "remember"],
               "properties": {
                   "own": {"type": "string", "description": "Something the dog taught itself (an ability or a place on its own "
                                                     "list), by its exact name, if the person asks for it or it is what the dog wants. Else empty."},
                   "dream": {"type": "string", "description": "Rarely: only if the person offers, or the dog longs for something to do or "
                                                       "somewhere to go that is not a want, a trick or on its own list. "
                                                       "A few words, like 'dig in the rug' or 'go to the beach'. Else empty."},

                   "intent": {"type": "string", "enum": list(INTENTS),
                              "description": "What the person is offering or asking for, if the dog would get it."},
                   "trick": {"type": "string",
                             "description": "If the person asked for a trick the dog knows: its exact name. Else empty."},
                   "want": {"type": "string", "enum": ["none"] + list(brain.WANTS)},
                   "sound": {"type": "string", "description": "What the dog does out loud: a bark, a whine, "
                                                              "*tilts head*, *wags*... at most 4 words."},
                   "thought": {"type": "string", "description": "Its inner thought: at most 10 words, lowercase."},
                   "remember": {"type": "string", "description": "Usually empty. Only something new and notable that the dog would remember tomorrow, in one short line."}}}

REFLECT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["personality", "likes", "dislikes"],
                  "properties": {
                      "personality": {"type": "string", "description": "Two short sentences, third person."},
                      "likes": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                      "dislikes": {"type": "array", "items": {"type": "string"}, "maxItems": 3}}}


class Memory:
    def __init__(self, where=None):
        self.path = os.path.join(where or brain.home(), "memory.json")
        self.lines, self.personality, self.likes, self.dislikes, self.since = [], "", [], [], 0
        self.talk = []                 # the last few things said, as (who, words)
        try:
            with open(self.path) as f:
                d = json.load(f)
            self.lines = d.get("lines", [])
            self.personality = d.get("personality", "")
            self.likes, self.dislikes = d.get("likes", []), d.get("dislikes", [])
            self.since = d.get("since", 0)
            self.talk = [tuple(x) for x in d.get("talk", [])]
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def add(self, line, now):
        line = " ".join(str(line).split())[:140]
        if not line or any(line.lower() == old["text"].lower() for old in self.lines[-6:]):
            return
        self.lines.append({"t": now, "text": line})
        journal.write("memory", words=line, kept=min(len(self.lines), KEEP))
        del self.lines[:-KEEP]
        self.since += 1

    def said(self, who, words):
        self.talk.append((who, " ".join(str(words).split())[:200]))
        journal.write("said", who=who, words=self.talk[-1][1])
        del self.talk[:-8]

    def recent(self, n=8):
        return [m["text"] for m in self.lines[-n:]]

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"lines": self.lines, "personality": self.personality, "likes": self.likes,
                       "dislikes": self.dislikes, "since": self.since, "talk": self.talk}, f, indent=1)
        os.replace(tmp, self.path)


# ----------------------------------------------------------------- prompts ----

def daypart(now):
    h = time.localtime(now).tm_hour
    return ("night" if h < 6 else "morning" if h < 12 else "afternoon" if h < 17 else "evening" if h < 22
            else "night")


def system(pet, memory):
    who = f"\n\nWho {pet.name} is so far: {memory.personality}" if memory.personality else ""
    likes = (f"\nLoves: {', '.join(memory.likes) or 'not sure yet'}. Dislikes: {', '.join(memory.dislikes) or 'not sure yet'}."
             if memory.likes or memory.dislikes else "")
    return (f"You are the mind of {pet.name}, a {pet.stage_name} and {pet.canine.words()}. {pet.name} lives in "
            f"a little room inside a terminal window on a Mac, with one person who looks after them. You think like a real dog: simple, in the "
            f"moment, led by food, play, sleep, smells, walks and your person. You understand tone, your name, "
            f"and a handful of words a dog learns (walk, ball, treat, dinner, good, no, sit and the other cues you "
            f"have been taught); everything else is just a friendly or unfriendly sound. You never speak human "
            f"words. Thoughts are short, lowercase, warm and doggy.{who}{likes}")


def doing(pet):
    return {"sleep": "asleep", "eat": "eating", "fetch": "playing fetch", "walk": "out on a walk",
            "trick": "doing a trick", "wander": "wandering about", "sit": "sitting", "lie": "lying down",
            "sniff": "sniffing around", "watch": "watching the window", "sulk": "sulking",
            "happy": "wagging", "do": f"doing their own thing ({pet.act.data.get('thing', {}).get('name', '')})",
            "go-do": "trotting off to do their own thing",
            "visit": f"at the {pet.act.data.get('thing', {}).get('name', 'park')}"}.get(pet.act.name, "standing about")


def state(pet, memory, now):
    known = [t["name"] for t in pet.plan.tricks if pet.level(t["name"]) >= brain.OPENS_AT]
    lines = [f"It is {daypart(now)}. {pet.name} is {pet.mood()} and {doing(pet)}.",
             f"Inside, {pet.name} is {pet.canine.describe(pet, now)}.",
             f"Hunger {pet.hunger:.0f}/100 (100 is starving). Energy {pet.energy:.0f}/100. "
             f"Happiness {pet.happy:.0f}/100.",
             f"Tricks {pet.name} knows: {', '.join(known) if known else 'none yet'}."]
    if pet.focus:
        lines.append(f"Being taught now: {pet.focus} (level {pet.level(pet.focus)}).")
    store = pet.learned
    if store is not None:
        own = [f"{t['name']} ({t['words']})" for t in store.things.values() if t["kind"] == "ability"]
        places = store.names("place")
        lines.append(f"Things {pet.name} taught themself to do: {', '.join(own) if own else 'none yet'}. "
                     f"Places {pet.name} knows: {', '.join(['park'] + places)}.")
        left = store.left_today(now)
        lines.append(f"{pet.name} can still dream up {left} new thing{'s' if left != 1 else ''} today."
                     if left else f"{pet.name} has dreamed up all the new things they can for today.")
    old = memory.recent(6)
    if old:
        lines.append("Remembers: " + " ".join(f"({m})" for m in old))
    return lines


def want_prompt(pet, memory, now, happened):
    lines = state(pet, memory, now)
    lines.append(f"Just now: {' '.join(happened)}" if happened else "Nothing new has happened for a while.")
    lines.append(f"What does {pet.name} want to do next, and what is {pet.name} thinking?")
    return "\n".join(lines)


def chat_prompt(pet, memory, now, words):
    lines = state(pet, memory, now)
    if memory.talk:
        lines.append("Said lately: " + " / ".join(f"{who}: {w}" for who, w in memory.talk[-6:]))
    lines.append(f'Your person says to {pet.name}: "{words}"')
    lines.append(f"How does {pet.name} take it, and what does {pet.name} do?")
    return "\n".join(lines)


def reflect_prompt(pet, memory):
    return (f"Here is what {pet.name}, a {pet.stage_name}, remembers, oldest first:\n"
            + "\n".join(f"- {m}" for m in memory.recent(KEEP))
            + (f"\nUntil now they were described as: {memory.personality}" if memory.personality else "")
            + f"\nWho has {pet.name} become? Be specific to these memories, and kind.")


# ----------------------------------------------------------------- calling ----

def ask(system_text, prompt, schema, model=None, binary=None):
    """One question to Claude through the claude command line tool. Returns the answer as a dict.
    Raises RuntimeError with a short reason when there is no answer."""
    exe = binary or shutil.which("claude")
    if not exe:
        raise RuntimeError("the claude command was not found")
    argv = [exe, "-p", "--model", model or MODEL, "--effort", "low", "--output-format", "json",
            "--json-schema", json.dumps(schema), "--append-system-prompt", system_text,
            "--no-session-persistence"]
    t0 = time.time()
    shown = [a if a not in (system_text, argv[9]) else "…" for a in argv]     # those two are in the request's own line

    def raw(output, error=None, stderr=""):
        cost = output.get("total_cost_usd") if isinstance(output, dict) else None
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
        self.dreamed = False           # the last answer started it learning something new
        self.wish = None               # something new it wants to work out, in its next nap
        self.answers = queue.Queue()
        self.thinking = False          # a thought is being asked for
        self.listening = False         # what you said is being thought about
        self.own = True                # it has thoughts of its own, not only answers to you
        self.calls = []                # when each call was made, for the hourly budget
        self._reflected = None         # the sleep it last went over its memories in
        self.state, self.reason = ("ready", "") if shutil.which("claude") or asker is not ask else (
            "absent", "the claude command was not found")
        self.failures = 0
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
            self.answers.put((kind, None, str(e)))

    def _start(self, kind, system_text, prompt, schema):
        threading.Thread(target=self._run, args=(kind, system_text, prompt, schema), daemon=True).start()

    ASKS = {"chat": "what you said", "want": "what next", "reflect": "who it has become", "learn": "how to"}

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
        for key in ("want", "intent", "trick", "own", "dream", "sound"):
            v = str(ans.get(key, "") or "").strip()
            if v and v != "none":
                bits.append(f"{key} {v}")
        if kind == "learn":
            bits.append(f"{ans.get('kind', '')} {ans.get('name', '')}".strip())
        if ans.get("remember"):
            bits.append(f"remembers \"{ans['remember']}\"")
        pet.jot("mind", f"{kind} answered in {took:.1f}s" + (": " + ", ".join(bits) if bits else ""))

    def hear(self, pet, words, now):
        """You said something to the dog."""
        words = " ".join(words.split())[:300]
        if not words:
            return
        self.memory.said("you", words)
        journal.write("you.said", words=words, mind=self.state)
        pet.jot("you", words)
        if self.state != "ready":
            pet.tell(f"{pet.name} tilts their head. (No mind: {self.reason}.)")
            pet.react_puzzled(now)
            return
        self.listening = True
        pet.listen(now)
        pet.canine.thought(now, pet.stage)       # what it makes of your words is its thought for now
        self.calls.append(now)
        self._ask("chat", pet, system(pet, self.memory), chat_prompt(pet, self.memory, now, words), CHAT_SCHEMA)

    def step(self, pet, now):
        """Called every frame: act on any answer, notice what happened, think when it is time."""
        while True:
            try:
                kind, ans, err = self.answers.get_nowait()
            except queue.Empty:
                break
            if ans is not None or err:
                self._jot_answer(kind, ans or {}, err, pet)
            if kind == "chat":
                self.listening = False
            elif kind == "learn":
                wish, self.learning = self.learning, None
                if err:
                    pet.tell(f"{pet.name} could not work out how to {wish}. ({err})")
                    continue
            else:
                self.thinking = False
            if err:
                self.failures += 1
                if kind == "chat":
                    pet.tell(f"{pet.name} looks at you, puzzled. ({err})")
                    pet.react_puzzled(now)
                if self.failures >= 3:
                    self.state, self.reason = "absent", err
                    journal.write("mind", state="absent", reason=err, after="3 failures in a row")
                    pet.jot("error", f"mind gave up after 3 failures: {err}")
                continue
            self.failures = 0
            self._apply(kind, ans, pet, now)
        if self.state != "ready" or self.thinking or self.listening or self.learning:
            return
        if pet.asleep():
            self._asleep(pet, now)
            return
        if not self.own:
            return
        why = pet.canine.time_to_think(now, pet.stage)
        if not why:
            return
        pet.canine.thought(now, pet.stage)
        if not canine.per_hour(self.calls, now, PER_HOUR):
            journal.write("think.skipped", why=why, reason=f"{PER_HOUR} calls an hour already")
            pet.jot("mind", f"lets a thought go by: {PER_HOUR} an hour already")
            return                     # thought enough this hour: it lets this one go by
        happened = pet.events[-3:] if why == "stirred" else []
        journal.write("think", why=why, arousal=round(pet.canine.level(now), 3), feeling=pet.canine.urge(pet, now),
                      events=happened, calls_this_hour=len(self.calls))
        for line in happened:
            self.memory.add(line, now)
        pet.events.clear()
        self.calls.append(now)
        self.thinking = True
        self._ask("want", pet, system(pet, self.memory), want_prompt(pet, self.memory, now, happened), WANT_SCHEMA)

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
                and len(self.memory.lines) >= REFLECT_AFTER):
            self._reflected = nap
            journal.write("think", why="asleep: going over its memories", memories=len(self.memory.lines),
                          new=self.memory.since)
            self.memory.since = 0
            self.calls.append(now)
            self.thinking = True
            self._ask("reflect", pet, "You describe a dog from what it remembers.", reflect_prompt(pet, self.memory),
                        REFLECT_SCHEMA)

    def _apply(self, kind, ans, pet, now):
        if ans.get("remember"):
            self.memory.add(ans["remember"], now)
        if kind == "reflect":
            self.memory.personality = str(ans.get("personality", ""))[:300]
            self.memory.likes = [str(x)[:40] for x in ans.get("likes", [])][:3]
            self.memory.dislikes = [str(x)[:40] for x in ans.get("dislikes", [])][:3]
            journal.write("personality", words=self.memory.personality, likes=self.memory.likes,
                          dislikes=self.memory.dislikes)
            if self.memory.personality:
                pet.tell(f"{pet.name}: {self.memory.personality}")
            return
        if kind == "learn":
            self._learned(ans, pet, now)
            return
        thought = str(ans.get("thought", "")).strip()[:70]
        self.dreamed = False
        own = self._own_or_dream(ans, pet, now)
        if kind == "want":
            pet.intend(str(ans.get("want", "")), str(ans.get("trick", "")), thought, now, learned=own)
            return
        sound = str(ans.get("sound", "")).strip()[:30]
        self.memory.said(pet.name, f"{sound} ({thought})" if sound else f"({thought})")
        intent = str(ans.get("intent", "none"))
        if self.dreamed and intent == "walk":
            intent = "none"            # it waits for the new place it is dreaming up, not the park
        pet.answer(intent, str(ans.get("trick", "")), str(ans.get("want", "none")), sound, thought, now, learned=own)

    # -- learning something new

    def _own_or_dream(self, ans, pet, now):
        """The name of something the dog taught itself that the answer asks for, if any. A wish for
        something new starts it learning, if it still may today."""
        own = learned.words(ans.get("own", ""), 40)
        if self.store is None:
            return ""
        if own and self.store.find(own):
            return own
        wish = learned.words(ans.get("dream", ""), 60)
        if not wish:
            return ""
        if self.store.find(wish):
            return wish
        self.dreamed = self.learn(wish, pet, now)
        return ""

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
        pet.canine.lived("new", pet.stage)
        pet.drifted()
        if thing["kind"] == "place":
            pet.tell(f"{pet.name} dreamed up a new place: the {thing['name']} ({thing['words']}).")
            self.memory.add(f"dreamed up the {thing['name']}", now)
        else:
            pet.tell(f"{pet.name} taught themself something new: {thing['name']} ({thing['words']}).")
            self.memory.add(f"taught themself to {thing['name']}", now)
        if pet.asleep() and pet.nap_until is not None:
            pet.nap_until = min(pet.nap_until, now + 15)    # it wakes up soon, knowing how
        if pet.act.name in brain.BUSY:
            pet.intent = ("learned", thing["name"])
        else:
            pet.do_learned(thing, now)
