"""The organism in your terminal: the picture, the few keys, and the words round it.

The screen is kept quiet. One line says what the organism calls itself and how it is; the picture is its room;
one line says the last thing that happened; one line is the keys. You can touch it (space, or a click on it), feed
it (f) and talk to it (return). You cannot tell it what to be. i shows who it says it is and everything it has
made, in order; l shows or hides its thoughts and what its mind was asked, in a window 90 columns wide or more;
m is the sound; q leaves.

What you paste is only ever words for the talk line: a line break in it is a space, and none of it is a key.
Beside organism.json this keeps screen.json (whether the log and the sound are on) and mind.json (when its mind
was asked in the last hour and the thoughts it had left, so that leaving and coming back asks no more of Claude).

The terminal itself (the picture as a kitty image or half blocks, keys, clicks, sizes) is mypet/main.py's.
"""

import argparse
import codecs
import fcntl
import math
import os
import re
import select
import signal
import sys
import termios
import textwrap
import time
import tty
import unicodedata

from mypet import files, journal
from mypet import main as term
from mypet import mind as claude
from mypet import sound
from mypet.main import ACCENT, BOLD, DIM, ESC, GOOD, INK, ITAL, RESET, THINK, WARN, bar, fg, fit, visible

from . import language as lang
from . import life, mind, room, voice
from .acts import ACTS, Do

FPS = term.FPS
KEYS = ((" ", "space touch"), ("f", "f feed"), ("enter", "⏎ talk"), ("i", "i who"), ("l", "l log"), ("m", "m sound"),
        ("q", "q leave"))


PASTE, PASTED = b"\x1b[200~", b"\x1b[201~"         # what a terminal puts round text that was pasted
UNFINISHED = re.compile(rb"\x1b(\[(<[0-9;]*|[0-9;]*)|O)?$")      # the start of a key, a click or a mark, and no more


def cells(text):
    """How many cells of the screen a line takes: some characters are two wide."""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def cut(text, width):
    """A line cut to so many cells."""
    out, used = "", 0
    for c in text:
        used += 2 if unicodedata.east_asian_width(c) in "WF" else 1
        if used > width:
            break
        out += c
    return out


def partial(data):
    """How many bytes at the end of what was read are the start of a letter whose rest has not come."""
    for n in range(1, min(4, len(data)) + 1):
        b = data[-n]
        if b >= 0xC0:
            return n if n < (2 if b < 0xE0 else 3 if b < 0xF0 else 4) else 0
        if b < 0x80:
            break
    return 0


def wrap(text, width):
    """A line wrapped to so many cells: at spaces where it can be, and through a word too wide to fit."""
    out, line = [], ""
    for word in text.split():
        while cells(word) > width:                          # a word wider than a line is broken across lines
            if line:
                out.append(line)
                line = ""
            head = cut(word, width) or word[:1]
            out.append(head)
            word = word[len(head):]
        if not word:
            continue
        if line and cells(line) + 1 + cells(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}" if line else word
    if line:
        out.append(line)
    return out


class Prefs:
    """The two things kept about the screen: whether the log is shown, and the sound."""

    def __init__(self, where=None):
        self.path = os.path.join(where or life.home(), "screen.json")
        self.d = {"panel": True, "sound": True}
        try:
            self.d.update({k: bool(v) for k, v in files.read(self.path).items() if k in self.d})
        except (OSError, ValueError, AttributeError, RecursionError):   # none, or one that cannot be read
            pass

    def get(self, key):
        return self.d[key]

    def flip(self, key):
        self.d[key] = not self.d[key]
        files.write(self.path, self.d)
        return self.d[key]


class Game:
    PANEL_MIN_COLS = 90
    THOUGHT_ROWS = 3                   # the most rows a thought is written on
    HINT_S = 30
    LOG_STYLE = {"thinks": ("~", THINK, ITAL), "says": ("\"", INK, ""), "you": ("›", ACCENT, ""),
                 "news": (" ", INK, ""), "mind": ("·", DIM, ""), "error": ("!", WARN, "")}

    def __init__(self, o, the_mind, out, fd, mode, speed=1.0, prefs=None, player=None, where=None):
        self.o, self.mind, self.where = o, the_mind, where
        self.prefs = prefs if prefs is not None else Prefs(where)
        self.player = player
        self.out, self.fd, self.mode, self.speed = out, fd, mode, speed
        self.real0, self.game0 = time.time(), time.time()
        self.started = None
        self.chat = None               # the words being typed, while the talk line is open
        self.pasting = False           # between the marks a terminal puts round pasted text
        self.held = b""                # the start of a key, a click or such a mark, read without its end
        self.pasted = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        self.counted = getattr(the_mind, "count", 0)   # the calls its mind had made when they were last kept
        self.cols, self.rows, self.room, self.panel_w = 80, 24, 80, 0      # until the first frame lays it out
        try:
            self.cols, self.rows = (max(1, int(v)) for v in term.term_size(fd)[:2])
        except (OSError, TypeError, ValueError):
            pass
        self.band, self.band_top, self.px_w, self.px_h = 4, 1, 320, 80
        self.clear = 0.0               # the share of the picture kept free over the organism, for its thoughts
        self.show_who = False
        self.about_rows = 0
        self.rows_drawn, self.panel_drawn, self.said = {}, {}, []
        self.buttons = []              # (row, col from, col to, key)
        self.turn = 0
        self.resized = True
        self.quit = False
        self.last_save = time.time()

    def now(self):
        return self.game0 + (time.time() - self.real0) * self.speed

    def write(self, s):
        self.out.write(s.encode() if isinstance(s, str) else s)

    def row(self, r, text):
        if r < self.rows and self.rows_drawn.get(r) != text:
            self.rows_drawn[r] = text
            self.write(f"{ESC}[{r + 1};1H{ESC}[2K{text}{RESET}")

    # -- layout

    def layout(self):
        cols, rows, pw, ph = term.term_size(self.fd)
        cols, rows = max(1, cols), max(1, rows)             # a terminal that will not say how big it is
        self.cols, self.rows = cols, rows
        self.about_rows = len(self.about())
        self.band = max(4, min(40, rows - 2 - max(1, self.about_rows)))
        self.band_top = 1
        # A thought sits over its head, a row clear of it: the view leaves that many rows free up there.
        self.clear = (self.THOUGHT_ROWS + 1 + self.bubble_top()) / self.band
        want = self.prefs.get("panel") and cols >= self.PANEL_MIN_COLS
        self.panel_w = min(56, max(30, cols * 2 // 5)) if want else 0
        self.room = cols - self.panel_w
        cell_w, cell_h = (pw / cols if pw else 8), (ph / rows if ph else 16)
        w, h = self.room * cell_w, self.band * cell_h
        k = min(1.0, term.MAX_PX_H / h)
        self.px_w, self.px_h = max(40, round(w * k)), max(20, round(h * k))
        if self.mode == "blocks":
            self.px_w, self.px_h = self.room * 4, self.band * 8
        self.rows_drawn, self.panel_drawn, self.said = {}, {}, []
        self.write(f"{ESC}[2J" + ("\x1b_Ga=d,d=A,q=2\x1b\\" if self.mode == "kitty" else ""))

    def about(self):
        """Who it says it is, and everything it has made, in order: as lines that fit. Empty while not shown."""
        if not self.show_who or self.chat is not None:
            return []
        o = self.o
        wide = max(8, self.cols - 2)
        lines = wrap(o.who or "It has not said who it is yet.", wide)
        if o.wants:
            lines += wrap(f"Becoming: {o.wants}", wide)
        made = []
        for e in o.made:
            what = e["what"].replace("-thing", " thing") if e["what"] != "plain-thing" else "thing"
            called = "" if e["name"] in (e["what"], "body") else f" “{e['name']}”"
            made.append(f"{what}{called}{' (unmade)' if e.get('unmade') else ''}")
        facts = [f"Made: {', '.join(made) or 'nothing yet'}", f"Holds: {', '.join(o.colours)}",
                 f"Leans {o.leaning()}"]
        lines += wrap("  · ".join(facts), wide)
        most = max(1, self.rows - 10)
        if len(lines) > most:
            lines = lines[:most]
            lines[-1] = cut(lines[-1], wide - 2) + " …"
        return lines

    # -- the thought bubble

    def bubble_top(self):
        """The highest row of the picture a thought may be written on: the very top is left, where there is room."""
        return 1 if self.band > 8 else 0

    def bubble(self):
        """What it thinks, laid out on whole cells over it: (lines, thought, the box in cells as col, row, width,
        height, the cell its tail points at). None when it is quiet."""
        b = self.o.bubble
        if not b:
            return None
        words, _, _, thought = b
        C, band = self.room, self.band
        wide = max(8, min(34, C - 8))
        lines = (wrap(words, wide) or [cut(words, wide)])[:self.THOUGHT_ROWS]
        tw = max(cells(x) for x in lines)
        hx, hy = room.head(self.o, self.px_w, self.px_h, self.clear)
        hc, hr = hx / self.px_w * C, hy / self.px_h * band
        col = max(2, min(C - tw - 2, round(hc - tw / 2 + self.o.face * min(6, tw / 3))))
        bottom = min(band - 1, int(hr) - 2)
        top = max(self.bubble_top(), bottom - len(lines) + 1)
        return lines, thought, (col, top, tw, len(lines)), (hc, hr)

    def draw_bubble(self, b):
        said = []
        if b:
            lines, thought, (col, top, _, _), _ = b
            ink = fg((84, 92, 140)) + ITAL if thought else fg((58, 44, 36)) + BOLD
            paper = f"{ESC}[48;2;{room.PAPER[0]};{room.PAPER[1]};{room.PAPER[2]}m" if self.mode == "blocks" else ""
            said = [(self.band_top + top + i, col, line, paper + ink) for i, line in enumerate(lines)]
        if self.mode == "kitty" and said == self.said:
            return
        if self.mode == "kitty":
            for r, c, line, _ in self.said:
                self.write(f"{ESC}[{r + 1};{c + 1}H" + " " * cells(line))
        for r, c, line, style in said:
            self.write(f"{ESC}[{r + 1};{c + 1}H{style}{line}{RESET}")
        self.said = said

    def bubble_box(self, b):
        if not b:
            return None
        _, thought, (col, top, tw, n), (hc, hr) = b
        C, band = self.room, self.band
        return {"box": ((col - 1) / C, (top - 0.3) / band, (col + tw + 1) / C, (top + n + 0.3) / band),
                "to": (hc / C, (hr - 0.4) / band), "thought": thought}

    # -- drawing

    def header(self, now):
        o, m = self.o, self.mind
        name = f"{BOLD}{fg(ACCENT)}{o.name}{RESET}" if o.name else f"{fg(DIM)}{ITAL}unnamed{RESET}"
        doing = "making something" if o.act.name == Do.MAKE else ACTS[Do(o.act.name)].doing
        spare = self.cols - 5 - len(o.name or "unnamed")    # what is left of the row for what it is doing
        if spare >= 4:
            left = f" {name}{fg(DIM)} · {fit(doing, spare)}"
        else:
            left = f" {fg(DIM)}{fit(o.name or 'unnamed', max(1, self.cols - 2))}"
        if m.state != "ready":
            why = {"turned off": "its mind is off", claude.NOT_FOUND: "no Claude", claude.SIGNED_OUT: claude.SIGNED_OUT}
            state = f"{fg(WARN if m.reason == claude.SIGNED_OUT else DIM)}by instinct · {fit(why.get(m.reason, m.reason), 28)}"
        elif m.thinking:
            state = f"{fg(THINK)}● {fg(DIM)}thinking"
        else:
            state = f"{fg(GOOD)}● {fg(DIM)}{m.model or 'ready'}"
        bars = f"{fg(DIM)}matter {bar(o.matter)}  {fg(DIM)}energy {bar(o.energy)}  {fg(DIM)}ease {bar(o.ease)}   "
        for right in (bars + state + " ", state + " ", ""):
            gap = self.cols - visible(left) - visible(right)
            if gap > 0:
                break
        self.row(0, left + " " * max(0, gap) + right)

    def draw(self):
        o, now = self.o, self.now()
        if self.started is None:
            self.started = now
        self.write(f"{ESC}[?2026h")
        if self.resized or len(self.about()) != self.about_rows:
            self.layout()
            self.resized = False
        self.header(now)

        b = self.bubble()
        im = room.frame(o, now, now, self.px_w, self.px_h, bubble=self.bubble_box(b), clear=self.clear)
        if self.mode == "kitty":
            self.write(f"{ESC}[{self.band_top + 1};1H")
            self.write(term.kitty_frame(im, self.room, self.band, self.turn))
            self.turn += 1
        else:
            for i, line in enumerate(term.block_rows(im, self.room, self.band)):
                self.write(f"{ESC}[{self.band_top + i + 1};1H{line}")
        self.draw_bubble(b)
        self.draw_panel()

        r = self.band_top + self.band
        about = self.about()
        self.buttons = []
        if self.chat is not None:
            shown = self.chat
            while cells(shown) > max(1, self.cols - 6):     # the end of what is typed is what is shown
                shown = shown[1:]
            self.row(r, f" {fg(ACCENT)}{BOLD}›{RESET} {fg(INK)}{shown}{ESC}[7m {RESET}")
            self.row(r + 1, f" {fg(DIM)}{fit('return says it · esc lets it go', self.cols - 2)}")
        else:
            if about:
                for line in about:
                    self.row(r, f" {fg(THINK)}{ITAL}{line}")
                    r += 1
                r -= 1
            else:
                first = now - self.started < self.HINT_S and not o.made and not o.news
                news = ("It makes itself. You can touch it, feed it, talk to it." if first else
                        o.news[-1] if o.news else "")
                self.row(r, f" {fg(DIM)}{fit(news, self.cols - 2)}")
            line, col = " ", 1
            chip = f"{ESC}[48;2;52;50;48m"
            for key, label in KEYS:
                mark, rest = label.split(" ", 1)
                text = f" {label} "
                if col + len(text) >= self.cols:
                    break
                self.buttons.append((r + 1, col, col + len(text), key))
                line += f"{chip} {fg(ACCENT)}{BOLD}{mark}{RESET}{chip}{fg(INK)} {rest} {RESET} "
                col += len(text) + 1
            self.row(r + 1, line)
        self.write(f"{ESC}[?2026l")
        self.out.flush()

    def panel_lines(self, rows, width):
        out = []
        for t, kind, words in reversed(self.o.log):
            mark, colour, style = self.LOG_STYLE.get(kind, (" ", INK, ""))
            stamp = time.strftime("%H:%M", time.localtime(t))
            wrapped = wrap(words, max(8, width - 8)) or [""]
            out[:0] = [f"{fg(DIM)}{stamp if i == 0 else '     '} {fg(colour)}{mark if i == 0 else ' '} {style}"
                       f"{cut(line, max(8, width - 8))}" for i, line in enumerate(wrapped)]
            if len(out) >= rows:
                break
        return out[-rows:] if rows else []

    def draw_panel(self):
        """Its thoughts and what its mind was asked, newest at the bottom, in a column right of the room."""
        if not self.panel_w:
            return
        width = self.panel_w - 2
        head = f"{BOLD}{fg(INK)}Thoughts & makings{RESET}"
        hint = f"{fg(DIM)}l hides"
        head += " " * max(1, width - visible(head) - visible(hint)) + hint
        body = self.panel_lines(self.band - 1, width) or [f"{fg(DIM)}{ITAL}Nothing yet."]
        lines = [head] + [""] * (self.band - 1 - len(body)) + body
        edge = fg((70, 68, 64)) + "│" + RESET
        for i, text in enumerate(lines[:self.band]):
            r = self.band_top + i
            if self.panel_drawn.get(r) != text:
                self.panel_drawn[r] = text
                self.write(f"{ESC}[{r + 1};{self.room + 1}H{edge} {text}{RESET}{ESC}[K")

    # -- input

    def press(self, key):
        o, now = self.o, self.now()
        if key in ("focus-in", "focus-out"):
            journal.write("focus", on=key == "focus-in")
            o.window_focus(key == "focus-in", now)
            if key == "focus-out" and self.player:
                self.player.hush()
            return
        o.seen(now)
        if self.chat is not None:
            if key == "enter":
                words, self.chat = self.chat.strip(), None
                if words:
                    self.mind.hear(o, words, now)
            elif key == "esc":
                self.chat = None
            elif key == "backspace":
                self.chat = self.chat[:-1]
            elif key == "ctrl-c":
                self.chat, self.quit = None, True
            elif len(key) == 1 and key.isprintable() and len(self.chat) < 200:
                self.chat += key
            return
        journal.write("key", key="space" if key == " " else key)
        if key in ("q", "ctrl-c"):
            self.quit = True
        elif key == "enter":
            self.chat = ""
        elif key == " ":
            o.touch(now)
        elif key == "f":
            o.feed(now)
        elif key == "i":
            self.show_who = not self.show_who
        elif key == "l":
            if self.prefs.flip("panel") and self.cols < self.PANEL_MIN_COLS:
                o.tell(f"The log needs a window at least {self.PANEL_MIN_COLS} columns wide.")
            self.resized = True
        elif key == "m":
            if self.player and self.player.why:
                o.tell(f"No sound: {self.player.why}.")
            else:
                on = self.prefs.flip("sound")
                if not on and self.player:
                    self.player.hush()
                o.tell("Sound on." if on else "Sound off.")

    def take(self, data, more=True):
        """What was read from the terminal, as keys and clicks. What was pasted is only ever words for the talk
        line: a line break in it is a space, and none of it is a key. A key, a click or a paste mark cut in two by
        the end of what was read is held until the rest of it comes (more says whether it still may)."""
        data, self.held = self.held + data, b""
        while data:
            if self.pasting:
                if PASTED not in data:                      # the end mark may be cut in two
                    keep = next((n for n in range(len(PASTED) - 1, 0, -1) if data.endswith(PASTED[:n])), 0)
                    if keep:
                        data, self.held = data[:-keep], data[-keep:]
                text, end, data = data.partition(PASTED)
                self.pasting = not end
                text = self.pasted.decode(text, final=bool(end))    # a letter cut in two by a read is kept whole
                if self.chat is not None:
                    for c in text:
                        if c.isprintable() or c.isspace():
                            self.press(" " if c.isspace() else c)
            else:
                cut_off = UNFINISHED.search(data) if more and PASTE not in data else None
                keep = len(data) - cut_off.start() if cut_off else partial(data) if more else 0
                if keep:
                    data, self.held = data[:-keep], data[-keep:]
                keys, start, data = data.partition(PASTE)
                self.pasting = bool(start)
                for k in term.keys(keys):
                    if isinstance(k, tuple):
                        self.click(k[1], k[2])
                    else:
                        self.press(k)
                    if self.quit:
                        return

    def idle(self):
        """Nothing more came with it: an esc on its own was the esc key. A longer start of something is kept
        until its rest comes, since nobody types that."""
        if self.held == b"\x1b" and not self.pasting:
            self.take(b"", more=False)

    def click(self, col, row):
        journal.write("click", col=col, row=row)
        self.o.seen(self.now())
        if self.chat is None:
            for r, a, b, key in self.buttons:
                if row == r and a <= col < b:
                    self.press(key)
                    return
        if self.band_top <= row < self.band_top + self.band and col < self.room:
            a, y0, b, y1 = room.box(self.o, self.px_w, self.px_h, self.clear)     # on it, or in a cell beside it
            down = (row - self.band_top + 0.5) / self.band
            if a - 1 / self.room <= (col + 0.5) / self.room <= b + 1 / self.room \
                    and y0 - 1 / self.band <= down <= y1 + 1 / self.band:
                self.o.touch(self.now())

    # -- the loop

    def step(self, dt):
        o, now = self.o, self.now()
        o.tick(now, dt * self.speed)
        self.mind.step(o, now)
        if self.mind.count != self.counted:                 # a call was made: kept at once, so that a sitting cut
            self.counted = self.mind.count                  # short does not forget it
            self.keep_mind()
        heard, o.sounds = o.sounds, []
        if self.player and self.prefs.get("sound") and o.focused is not False:
            for event in heard:
                voice.play(self.player, event, lang.voice_of(o.parts))
        if time.time() - self.last_save > 30:
            self.save()
            journal.write("state", doing=str(o.act.name), matter=round(o.matter), energy=round(o.energy),
                          ease=round(o.ease), x=round(o.x, 3), mind=self.mind.state, made=len(o.made))

    def save(self):
        life.save(self.o, self.now(), self.where)
        self.keep_mind()
        self.last_save = time.time()

    def keep_mind(self):
        """Keep when its mind was asked, so that leaving and coming back asks no more of Claude."""
        try:
            files.write(mind_path(self.where), dict(self.mind.kept(self.now()), at=time.time()))
        except OSError:
            pass


def mind_path(where=None):
    return os.path.join(where or life.home(), "mind.json")


def carried(the_mind, where=None):
    """Hand the mind what its last sitting kept: the calls it made in the last hour, and the thoughts it had left."""
    try:
        before = files.read(mind_path(where))
        the_mind.carry(before, time.time() - float(before["at"]))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError, RecursionError):
        pass                                                # none kept, or nothing that can be read


def run(o, the_mind, speed, mode, prefs=None, where=None):
    fd = sys.stdin.fileno()
    out = sys.stdout.buffer
    old = termios.tcgetattr(fd)
    player = sound.Player()
    voice.register()
    game = Game(o, the_mind, out, fd, mode, speed, prefs, player, where)
    signal.signal(signal.SIGWINCH, lambda *_: setattr(game, "resized", True))
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda *_: setattr(game, "quit", True))
    try:
        tty.setraw(fd)
        out.write(f"{ESC}[?1049h{ESC}[?25l{ESC}[?1000h{ESC}[?1006h{ESC}[?1004h{ESC}[?2004h".encode())
        out.flush()
        last = time.time()
        while not game.quit:
            frame_end = last + 1 / FPS
            while True:
                wait = frame_end - time.time()
                if wait <= 0:
                    break
                r, _, _ = select.select([fd], [], [], wait)
                if r:
                    data = os.read(fd, 4096)
                    if not data:
                        game.quit = True
                        break
                    game.take(data)
                    if game.quit:
                        break
            if not select.select([fd], [], [], 0)[0]:       # nothing more is waiting to be read
                game.idle()
            if game.quit:
                break
            t = time.time()
            game.step(t - last)
            last = t
            if not game.quit:
                game.draw()
    finally:
        game.save()
        player.close()
        try:
            out.write(("\x1b_Ga=d,d=A,q=2\x1b\\" if mode == "kitty" else "").encode())
            out.write(f"{ESC}[?2004l{ESC}[?1004l{ESC}[?1006l{ESC}[?1000l{ESC}[?25h{ESC}[?1049l".encode())
            out.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except (OSError, termios.error):
            pass


# What a new person is told about Claude before it begins, by what mypet.mind.trouble() said.
ABOUT_CLAUDE = {
    "": "Claude is its judgement, through your own login: it decides what the organism does and what it\n"
        "makes of itself. For that, what the organism is and what happens to it are sent to Anthropic.\n"
        "So are the last things said between you, what you type included. ./grow --no-mind turns Claude off.",
    claude.SIGNED_OUT: "Claude is meant to be its judgement, but you are signed out. Without it the organism\n"
                       "grows by chance, and nothing is sent. To add it: claude auth login, then ./grow.",
    claude.NOT_FOUND: "Claude is meant to be its judgement, but Claude Code isn't installed. Without it the\n"
                      "organism grows by chance, and nothing is sent. To add it: claude.com/claude-code",
    "turned off": "Claude is off, so it grows by chance, and nothing is sent.",
}


def put_away(home):
    """Keep the last organism's file as .old, for a new one."""
    old = os.path.join(home, "organism.json")
    for f, kept in ((old, old + ".old"), (old + ".bak", old + ".old.bak")):
        if os.path.exists(f):
            os.replace(f, kept)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="grow", description="An organism that makes itself, in your terminal.")
    ap.add_argument("--new", action="store_true", help="begin a new organism (the old one is kept as organism.json.old)")
    ap.add_argument("--speed", type=float, default=1.0, help="run time this many times faster, to watch it grow "
                                                             f"(Claude is still asked at most {mind.PER_HOUR} times "
                                                             "an hour by the clock)")
    ap.add_argument("--blocks", action="store_true", help="draw with half-block characters, not pictures")
    ap.add_argument("--no-mind", action="store_true", help="no Claude: it grows by chance")
    ap.add_argument("--model", default=None, help="one Claude model for all its mind does (haiku, sonnet, opus, …); "
                                                  "without this or MY_ORGANISM_MODEL, each job has its own")
    ap.add_argument("--log", action="store_true", help="read the journal as it is written: every question to "
                                                       "Claude and its answer, every making (ctrl-c stops)")
    a = ap.parse_args(argv)
    if not (math.isfinite(a.speed) and 0 < a.speed <= 600):
        ap.error("--speed must be a number above 0, and 600 at most")
    home = life.home()
    os.environ["MY_PET_HOME"] = home          # anything of the dog's engine that asks keeps to the organism's folder
    if a.log:
        journal.show(home)
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("grow needs a terminal window.")
    os.makedirs(home, mode=0o700, exist_ok=True)
    lock = open(os.path.join(home, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("The organism is already open in another window.")
    now = time.time()
    journal.open(home)
    why_not = "turned off" if a.no_mind or mind.PER_HOUR < 2 else claude.trouble()   # under two calls an hour: off
    mode = "blocks" if a.blocks else term.graphics(os.environ)
    path = os.path.join(home, "organism.json")
    try:
        o = None if a.new else life.load(now)
    except files.Damaged:
        sys.exit(f"The organism's file is damaged, and so is its backup: {path}\n"
                 "Nothing has been changed. ./grow --new begins a new one and keeps the old files.")
    if o is None:
        print("A little grey matter has come to be in a bare room in your terminal.\n\n"
              "It makes itself: its body, its room, what it can do. You can touch it, feed it and talk\n"
              f"to it. What it becomes is its own doing.\n\n{ABOUT_CLAUDE[why_not]}\n")
        try:
            input("Return to begin. ")
        except (KeyboardInterrupt, EOFError):
            print("\nNot today. ./grow when you are ready.")
            return
        if a.new:
            put_away(home)
        now = time.time()                  # its life begins when you press return, not while you read
        o = life.Organism(now=now)
        life.save(o, now)
    the_mind = mind.Mind(why_not=why_not, model=a.model, speed=a.speed)
    carried(the_mind)
    journal.write("start", name=o.name, made=len(o.made),
                  model=the_mind.one or mind.MODELS, thoughts_per_hour=mind.PER_HOUR,
                  makes_per_day=life.PER_DAY, mind=the_mind.state, why_no_mind=the_mind.reason, drawn_as=mode,
                  speed=a.speed, seed=o.seed, colours=o.colours)
    run(o, the_mind, a.speed, mode)
    journal.write("quit", name=o.name, doing=str(o.act.name), made=len(o.made))
    journal.close()
    try:
        print(f"{o.name or 'It'} will be here when you come back.", flush=True)
    except OSError:
        pass


if __name__ == "__main__":
    main()
