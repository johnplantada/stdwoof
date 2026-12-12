"""The journal: everything that happens, written down as it happens, one JSON object a line.

It is for you, not for the dog: the dog never reads it. Each day has its own file in the log folder
beside pet.json (~/.my-pet/log/2026-12-07.jsonl), and files older than KEEP_DAYS are removed when the
game starts. Every line has a time ("t") and a kind; the rest depends on the kind:

  start, quit            the game opening and closing, with the settings it ran on
  key, click, setting    what you pressed, clicked and changed
  focus                  the window gained or lost focus, where the terminal reports it
  you.said               what you said to the dog, whole (Claude is told it too, with what else just happened)
  stir                   something stirred the dog's lower brain, and how much
  think, think.skipped, think.plain
                         the lower brain called for a thought, and why; or the hourly budget said no; or
                         nobody was there, so it was a plain one and no call
  claude.request         a question to Claude, whole: system prompt, prompt, schema, model
  claude.raw             what the claude command gave back, whole, with its timing, tokens and cost
  claude.response        the answer as the game took it, or the error, and how long it took
  decide                 what the dog set out to do and who decided (by): its mind, or itself, its lower
                         brain, and then why (value, drive, trigger, boredom); or what the body made of
                         what you said
  direct, direct.refused what its mind planned for it to do next, or why it was not sent
  chippy                 the little man in the background came, and what he does
  narrated               the thought that came with the plan
  heard                  what the dog caught of what you said: its name and the words it knows
  outcome                something good or bad happened, and the cues that learned they predict it
  try                    a try at a trick, whether it worked, and how strong the trick was
  reinforced, unrewarded a try was rewarded (and the trick grew stronger), or not (and it weakened)
  act                    the dog starting something
  dream, dream.refused   a wish for something new, kept to sleep on or turned down
  dream.grounded         a wish grew out of something the dog has known, so it may be kept
  dream.work-out         the nap in which the wish is worked out
  learned, learned.rejected   the new thing as written and as checked, or why it was refused
  memory                 a record of something that happened: what, where, who with, what came of it,
                         how strongly it was felt, and its strength
  memory.consolidated    a sleep firmed up the memories before it, and went over the strongest again
  memory.worded          the mind put the newest memory into words, for the log
  sniffed                it investigated a scent: what it found and where
  greet                  its person came back: how long apart, how strong the greeting, the bond
  said                   a line of talk kept
  personality            who the dog has become, after going over its memories
  drift                  a trait of the dog's has become marked: which, how far, and in what words
  restored, damaged      a saved file could not be read, and came back from its backup, or did not
  mind                   the mind turned on or off, or giving up
  state                  every half minute: needs, arousal, strongest feeling, traits, what it is doing
  screen.*               every line of the side panel (thinks, says, news, you, mind, error)

Nothing is written until open() is called, so the tests leave no files. MY_PET_LOG=0 turns it off.

    ./pet --log        read the journal as it is written, in another window
"""

import io
import json
import os
import threading
import time

KEEP_DAYS = 14

local = threading.local()          # .call: the id of the Claude call this thread is making
_lock = threading.Lock()
_dir = None
_file, _day = None, None


def plain(text, keep=""):
    """Text with nothing in it a terminal would act on: no escape codes, nor any other control character.
    Line breaks and tabs become spaces, but for those in keep."""
    return "".join(c if c.isprintable() or c in keep else " " if c.isspace() else "" for c in str(text))


def line(text, most=None):
    """Text for one line on the screen or in a prompt: nothing a terminal would act on (plain), runs of space as
    one, and cut to most characters."""
    return " ".join(plain("" if text is None else text).split())[:most]


def folder(home):
    return os.path.join(home, "log")


def open(home):
    """Start writing, in the log folder under home. Old days are cleared away."""
    global _dir
    if os.environ.get("MY_PET_LOG", "1") == "0":
        return
    _dir = folder(home)
    os.makedirs(_dir, mode=0o700, exist_ok=True)
    try:
        os.chmod(_dir, 0o700)          # what you say to the dog is in here: for you only
    except OSError:
        pass
    today = time.strftime("%Y-%m-%d") + ".jsonl"           # today's file may not be there yet: it is one of the 14
    days = sorted(f for f in os.listdir(_dir) if f.endswith(".jsonl") and f != today)
    for old in days[:-(KEEP_DAYS - 1)]:
        try:
            os.remove(os.path.join(_dir, old))
        except OSError:
            pass


def close():
    global _dir, _file, _day
    with _lock:
        if _file:
            _file.close()
        _dir, _file, _day = None, None, None


def on():
    return _dir is not None


def write(kind, **data):
    """One line. Never raises: a journal that cannot be written must not stop the game."""
    global _file, _day
    if _dir is None:
        return
    now = time.time()
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)) + f".{int(now % 1 * 1000):03d}", "kind": kind}
    call = getattr(local, "call", None)
    if call and "call" not in data:
        rec["call"] = call
    rec.update(data)
    try:
        line = json.dumps(rec, ensure_ascii=False, default=str)
        with _lock:
            if _dir is None:
                return
            day = rec["t"][:10]
            if day != _day:
                if _file:
                    _file.close()
                _file, _day = io.open(os.path.join(_dir, day + ".jsonl"), "a", encoding="utf-8",
                                      opener=lambda p, flags: os.open(p, flags, 0o600)), day
            _file.write(line + "\n")
            _file.flush()
    except (OSError, TypeError, ValueError):
        pass


# ------------------------------------------------------------------ reading ----

DIM, BOLD, WARN, OFF = "\x1b[2m", "\x1b[1m", "\x1b[33m", "\x1b[0m"


def _block(title, text):
    lines = str(text).splitlines() or [""]
    return [f"    {DIM}{title}{OFF}"] + ["      " + ln for ln in lines]


def _safe(v):
    """A value from the journal with no control characters in its words, however deep they are."""
    if isinstance(v, str):
        return plain(v, keep="\n")
    if isinstance(v, dict):
        return {_safe(k): _safe(x) for k, x in v.items()}
    return [_safe(x) for x in v] if isinstance(v, list) else v


def pretty(rec):
    """A journal line as a few lines for a person to read."""
    rec = _safe(rec)
    kind = rec.get("kind", "?")
    rest = {k: v for k, v in rec.items() if k not in ("t", "kind")}
    head = f"{DIM}{rec.get('t', '')[11:]}{OFF} {BOLD}{kind}{OFF}"
    out = []
    if kind == "claude.request":
        head += f"  {rest.get('call', '')}  {rest.get('model', '')}"
        out += _block("system prompt", rest.get("system", "")) + _block("prompt", rest.get("prompt", ""))
        out += _block("answer must fit", json.dumps(rest.get("schema"), ensure_ascii=False))
    elif kind == "claude.raw":
        head += f"  {rest.get('call', '')}  {rest.get('seconds', '?')}s"
        if rest.get("cost_usd") is not None:
            head += f"  ${rest['cost_usd']:.4f}"
        if rest.get("error"):
            head += f"  {WARN}{rest['error']}{OFF}"
        out += _block("command", " ".join(rest.get("command", [])))
        out += _block("gave back", json.dumps(rest.get("output"), indent=1, ensure_ascii=False))
        if rest.get("stderr"):
            out += _block("stderr", rest["stderr"])
    elif kind == "claude.response":
        head += f"  {rest.get('call', '')}  {rest.get('seconds', '?')}s"
        if rest.get("error"):
            head += f"  {WARN}{rest['error']}{OFF}"
        else:
            out += _block("answer", json.dumps(rest.get("answer"), indent=1, ensure_ascii=False))
    elif kind in ("learned", "learned.rejected"):
        head += f"  {rest.get('name', '')}  {WARN + str(rest['error']) + OFF if rest.get('error') else ''}"
        out += _block("as Claude wrote it", json.dumps(rest.get("raw"), indent=1, ensure_ascii=False))
        if rest.get("thing") is not None:
            out += _block("as kept", json.dumps(rest.get("thing"), indent=1, ensure_ascii=False))
    else:
        words = rest.pop("words", None)
        bits = "  ".join(f"{k}={json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v}" for k, v in rest.items())
        head += ("  " + words if words else "") + ("  " + DIM + bits + OFF if bits else "")
    return [head] + out


def show(home, last=40, follow=True, out=print):
    """Print the end of today's journal, then each new line as it is written. ctrl-c stops."""
    d = folder(home)
    days = sorted(f for f in os.listdir(d) if f.endswith(".jsonl")) if os.path.isdir(d) else []
    if not days:
        out(f"No journal yet in {d}. Start the game first.")
        return
    path = os.path.join(d, days[-1])
    out(f"{DIM}{path}{OFF}")
    with io.open(path, encoding="utf-8") as f:
        lines = f.readlines()
        for line in lines[-last:]:
            _print(line, out)
        if not follow:
            return
        try:
            while True:
                line = f.readline()
                if not line:
                    newer = os.path.join(d, time.strftime("%Y-%m-%d") + ".jsonl")
                    if newer != path and os.path.exists(newer):     # midnight: on to the new day's file
                        f.close()
                        path, f = newer, io.open(newer, encoding="utf-8")
                        continue
                    time.sleep(0.3)
                    continue
                _print(line, out)
        except KeyboardInterrupt:
            pass


def _print(line, out):
    try:
        for ln in pretty(json.loads(line)):
            out(ln)
    except (ValueError, TypeError):
        out(plain(line.rstrip()))
