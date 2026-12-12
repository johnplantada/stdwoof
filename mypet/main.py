"""my-pet: a puppy that lives in your terminal. Run ./pet.

The screen, top to bottom: who the dog is and how it is; the room it lives in, drawn fresh every frame,
with what it says or thinks in a bubble over its head; one line for what just happened and the trick in
training (or, when you press return, a line to talk to it on); and one line of things you can do and
tricks it knows. In a wide window a column on the right of the room logs its thoughts and what its mind
did (l shows or hides it).

In Ghostty (or kitty) the room is a real picture sent with the kitty graphics protocol, two pictures
taking turns so the cells are never empty in between. Anywhere else it is drawn in half-block
characters. Every frame is sent whole (synchronized output), and a text row is only written again
when it changes.

Every key and click tells the dog its person is there (brain.Pet.seen). Where the terminal reports
focus (focus events, ESC [?1004h, which Ghostty, kitty and most others send), losing focus tells it
you have looked away.
"""

import argparse
import base64
import fcntl
import math
import os
import select
import shutil
import signal
import struct
import sys
import termios
import textwrap
import time
import tty
import zlib

from PIL import Image

from . import acts, brain, canine, chippy, files, journal, learned, mind, scene, settings, sound

FPS = 15
MAX_PX_H = 260                # the picture is never drawn taller than this; the terminal scales it up
ESC = "\x1b"

# colours for words
INK = (226, 220, 208)
DIM = (128, 124, 118)
ACCENT = (232, 176, 96)
GOOD = (132, 196, 120)
WARN = (226, 120, 96)
THINK = (164, 176, 220)


def fg(c):
    return f"{ESC}[38;2;{c[0]};{c[1]};{c[2]}m"


RESET = f"{ESC}[0m"
BOLD = f"{ESC}[1m"
ITAL = f"{ESC}[3m"


# ------------------------------------------------------------------ terminal ----

def term_size(fd):
    """(cols, rows, pixel width, pixel height) of the window."""
    try:
        rows, cols, pw, ph = struct.unpack("HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\0" * 8))
    except OSError:
        cols, rows = os.get_terminal_size(fd)
        pw = ph = 0
    return cols, rows, pw, ph


def graphics(env):
    want = env.get("MY_PET_GRAPHICS")
    if want in ("kitty", "blocks"):
        return want
    term, program = env.get("TERM", ""), env.get("TERM_PROGRAM", "")
    if program == "ghostty" or "ghostty" in term or term == "xterm-kitty" or env.get("KITTY_WINDOW_ID"):
        return "kitty"
    return "blocks"


def _kitty(ctrl, payload):
    b64 = base64.b64encode(payload)
    if len(b64) <= 4096:
        return b"\x1b_G" + ctrl.encode() + b";" + b64 + b"\x1b\\"
    out = []
    for i in range(0, len(b64), 4096):
        more = 1 if i + 4096 < len(b64) else 0
        head = (ctrl + f",m={more}") if not i else f"m={more}"
        out.append(b"\x1b_G" + head.encode() + b";" + b64[i:i + 4096] + b"\x1b\\")
    return b"".join(out)


def kitty_frame(im, cols, rows, turn):
    """A picture over cols by rows cells where the cursor is, and the last one taken away. It sits under
    the text (z=-1), so the dog's words can be written over it."""
    raw = im.tobytes()
    me, other = 81 + turn % 2, 81 + (turn + 1) % 2
    return (_kitty(f"a=T,i={me},p=1,f=24,s={im.width},v={im.height},o=z,c={cols},r={rows},C=1,z=-1,q=2",
                   zlib.compress(raw, 1))
            + f"\x1b_Ga=d,d=I,i={other},q=2\x1b\\".encode())


def block_rows(im, cols, rows):
    """The picture as rows of half blocks: each character is two pixels, top and bottom."""
    small = im.resize((cols, rows * 2), Image.Resampling.BOX)
    px = small.load()
    out = []
    for r in range(rows):
        parts, last = [], None
        for c in range(cols):
            top, bot = px[c, 2 * r], px[c, 2 * r + 1]
            if (top, bot) != last:
                parts.append(f"{ESC}[38;2;{top[0]};{top[1]};{top[2]};48;2;{bot[0]};{bot[1]};{bot[2]}m")
                last = (top, bot)
            parts.append("▀")
        out.append("".join(parts) + RESET)
    return out


def bar(v, n=5):
    """A need as five little blocks: more is better."""
    filled = round(max(0, min(100, v)) / 100 * n)
    c = GOOD if v > 55 else ACCENT if v > 25 else WARN
    return fg(c) + "■" * filled + fg((70, 68, 64)) + "■" * (n - filled) + RESET


def visible(s):
    """How many cells a string with colour codes in it takes."""
    out, i = 0, 0
    while i < len(s):
        if s[i] == ESC:
            j = s.find("m", i)
            i = j + 1 if j >= 0 else len(s)
            continue
        out += 1
        i += 1
    return out


def fit(s, width):
    """Cut a plain string to width cells."""
    return s if len(s) <= width else s[:max(0, width - 1)] + "…"


# ------------------------------------------------------------------ the game ----

class Game:
    BUTTONS = (("f", "Feed", 0), ("p", "Play", 0), ("w", "Walk", 0), ("s", "Sleep", 0), ("t", "Train", 0),
               ("⏎", "⏎ Talk", 0), ("l", "Log", 0), (",", ", Settings", 0))   # key, label, which letter of the label is the key
    REWARDS = (("r", "r Treat", 0), ("g", "g Praise", 0))   # shown after Train while a try waits for its reward
    HINT_S = 40                        # how long the keys you cannot see are told, at the start

    # the settings screen: label, key in settings (None for the name), what it is for
    SETTINGS = (("Name", None, "What you call your dog. Return to type a new name."),
                ("Model", "model", "Which Claude model the mind asks. ← → picks one; return types any the claude command takes."),
                ("Thoughts an hour", "thoughts_per_hour", "Most calls an hour. What you say is always answered, and counts."),
                ("New things a day", "learn_per_day", "Most new things it may teach itself in a day."),
                ("Mind", "mind", "Off: no Claude; the dog lives on its own habits. Cost: claude's list price."),
                ("Side panel", "panel", "Its thoughts and what its mind did, on the right. l shows or hides it."),
                ("Sound", "sound", "Its voice, its bowl, its toys and the park. m turns it on or off."))
    PANEL_MIN_COLS = 90                # narrower than this, the room keeps the whole width
    LOG_STYLE = {"thinks": ("~", THINK, ITAL), "says": ("\"", INK, ""), "you": ("›", ACCENT, ""),
                 "news": (" ", INK, ""), "mind": ("·", DIM, ""), "error": ("!", WARN, "")}

    def __init__(self, pet, memory, the_mind, out, fd, mode, speed=1.0, prefs=None, player=None, guest=None):
        self.pet, self.memory, self.mind = pet, memory, the_mind
        self.prefs = prefs if prefs is not None else settings.Settings()
        self.player = player           # sound.Player, or None for a game nobody hears
        self.ears = sound.Ears()
        self.guest = guest             # chippy.Chippy, or None for a room he never comes to
        self.setting = None            # which setting is chosen, while the settings screen is open
        self.editing = None            # the words being typed into a setting
        self.setting_rows = []         # (row, which setting)
        self.mind_at = (0, 0, 0)       # where the mind's state is on the top line
        self.out, self.fd, self.mode, self.speed = out, fd, mode, speed
        self.real0, self.game0 = time.time(), time.time()
        self.started = None            # game time of the first frame
        self.chat = None               # the words being typed, while the talk line is open
        self.rows_drawn = {}
        self.said = []                 # the bubble's words on screen: (row, col, text)
        self.turn = 0
        self.resized = True
        self.buttons = []              # (row, col from, col to, key)
        self.tricks_at = []            # (row, col from, col to, trick name)
        self.name_at = (0, 0, 0)
        self.last_x = pet.x
        self.quit = False
        self.last_save = time.time()
        self.show_who = False
        self.about_rows = 0            # lines it takes to tell who the dog is, while that is shown
        self.panel_drawn = {}          # the panel's rows as last written

    def now(self):
        return self.game0 + (time.time() - self.real0) * self.speed

    # -- layout

    def layout(self):
        """Top to bottom: one line for who the dog is, the picture, one line for what is going on (more when
        it tells who the dog has become) and one for what you can do."""
        cols, rows, pw, ph = term_size(self.fd)
        self.cols, self.rows = cols, rows
        self.about_rows = len(self.about())
        self.band = max(4, min(40, rows - 2 - max(1, self.about_rows)))    # the room makes way for who it is
        self.band_top = 1                      # 0-based row
        want = self.prefs.get("panel") and cols >= self.PANEL_MIN_COLS
        self.panel_w = min(56, max(30, cols * 2 // 5)) if want else 0
        self.room = cols - self.panel_w        # columns the picture takes, left of the panel
        self.cell_w = pw / cols if pw else 8
        self.cell_h = ph / rows if ph else 16
        h = self.band * self.cell_h
        w = self.room * self.cell_w
        k = min(1.0, MAX_PX_H / h)
        self.px_w, self.px_h = max(40, round(w * k)), max(20, round(h * k))
        if self.mode == "blocks":
            self.px_w, self.px_h = self.room * 4, self.band * 8
        self.hud = self.mode == "kitty" and scene.hud_fits(self.px_w, self.px_h)
        self.rows_drawn = {}
        self.panel_drawn = {}
        self.said = []
        self.write(f"{ESC}[2J" + ("\x1b_Ga=d,d=A,q=2\x1b\\" if self.mode == "kitty" else ""))

    def about(self):
        """Who the dog has become, as lines that fit the window: its mind's words, then the facts. Empty
        while it is not shown. In a low window the end is cut, so the room keeps 8 rows or so."""
        if not self.show_who or self.chat is not None or self.setting is not None:
            return []
        p = self.pet
        facts = [f"{label} {', '.join(what)}" for label, what in (("Likes", self.memory.likes),
                                                                  ("Dislikes", self.memory.dislikes)) if what]
        marks, born = p.traits.marks(born=False), p.traits.marks(born=True)   # made so by its life, or always so
        if marks:
            facts.append(f"Has become {', '.join(marks)}")
        if born:
            facts.append(f"Born {', '.join(born)}")
        facts += [f"Bond {p.bond:.2f}", "Knows: " + ", ".join(f"{w} {s:.2f}" for w, s in self.known_words()),
                  p.traits.nature()]
        if p.learned and p.learned.things:
            does, goes = p.learned.names("ability"), p.learned.names("place")
            facts += [f"Taught themself: {', '.join(does) or 'nothing yet'}", f"Places: {', '.join(['park'] + goes)}"]
        wide = max(8, self.cols - 2)
        lines = textwrap.wrap(self.memory.personality or f"{p.name} is still finding out who they are.", wide)
        lines += textwrap.wrap("  · ".join(facts), wide)
        most = max(1, self.rows - 10)
        if len(lines) > most:
            lines = lines[:most]
            lines[-1] = fit(lines[-1] + " …", wide)
        return lines

    def write(self, s):
        if isinstance(s, str):
            s = s.encode()
        self.out.write(s)

    def row(self, r, text):
        """Write a row of words, but only if it changed."""
        if self.rows_drawn.get(r) == text:
            return
        self.rows_drawn[r] = text
        self.write(f"{ESC}[{r + 1};1H{ESC}[2K{text}{RESET}")

    # -- the bubble

    def bubble(self):
        """What the dog says or thinks, laid out on whole cells over its head: (lines, thought, the box in
        cells as col, row, width, height, the cell the tail points at). None when it is quiet."""
        p = self.pet
        if p.bubble and p.bubble[0] != "♥":          # a heart is drawn in the picture
            words, _, _, thought = p.bubble
        elif self.mind.listening:
            words, thought = "…", True
        else:
            return None
        C, band = self.room, self.band
        wide = max(8, min(38, C - 8))
        lines = textwrap.wrap(words, wide) or [words]
        if len(lines) > 3:
            lines = lines[:3]
            lines[2] = fit(lines[2] + " …", wide)
        tw = max(len(x) for x in lines)
        hx, hy = scene.head(p, self.px_w, self.px_h)
        hc, hr = hx / self.px_w * C, hy / self.px_h * band
        face = 1 if p.act.name in acts.OUT else p.face
        col = round(hc - tw / 2 + face * min(6, tw / 3))
        col = max(2, min(C - tw - 2, col))
        bottom = min(band - 1, int(hr) - 2)          # the last row of words; a row is left for the tail
        top = max(1 if band > 8 else 0, bottom - len(lines) + 1)
        if self.hud:                                  # keep clear of the meters in the top corner
            hud_cols = math.ceil(scene.HUD_W * self.px_h / 100 / self.px_w * C) + 1
            if top < scene.HUD_H / 100 * band + 0.5 and col + tw + 1 > C - hud_cols:
                col = max(2, C - hud_cols - tw - 2)
        return lines, thought, (col, top, tw, len(lines)), (hc, hr)

    def draw_bubble(self, b):
        """The words of the bubble, on top of the picture. In a kitty picture the terminal's own letters
        sit over the drawn bubble; in half blocks the cells are painted the bubble's colour."""
        said = []
        if b:
            lines, thought, (col, top, _, _), _ = b
            ink = fg((84, 92, 140)) + ITAL if thought else fg((58, 44, 36)) + BOLD
            paper = f"{ESC}[48;2;{scene.PAPER[0]};{scene.PAPER[1]};{scene.PAPER[2]}m" if self.mode == "blocks" else ""
            for i, line in enumerate(lines):
                said.append((self.band_top + top + i, col, line, paper + ink))
        if self.mode == "kitty" and said == self.said:
            return
        if self.mode == "kitty":
            for r, c, line, _ in self.said:          # rub out what was there
                self.write(f"{ESC}[{r + 1};{c + 1}H" + " " * len(line))
        for r, c, line, style in said:
            self.write(f"{ESC}[{r + 1};{c + 1}H{style}{line}{RESET}")
        self.said = said

    def bubble_box(self, b):
        """The bubble in fractions of the picture, for scene.frame: half a cell of paper round the words."""
        if not b:
            return None
        _, thought, (col, top, tw, n), (hc, hr) = b
        C, band = self.room, self.band
        return {"box": ((col - 1) / C, (top - 0.3) / band, (col + tw + 1) / C, (top + n + 0.3) / band),
                "to": (hc / C, (hr - 0.4) / band), "thought": thought}

    # -- drawing

    def draw(self):
        p, now = self.pet, self.now()
        if self.started is None:
            self.started = now
        self.write(f"{ESC}[?2026h")
        if self.resized or len(self.about()) != self.about_rows:
            self.layout()
            self.resized = False
        C = self.cols
        about = self.about()

        # who the dog is, and how it is
        mood = p.mood()
        self.name_at = (0, 1, 1 + len(p.name))
        left = f" {BOLD}{fg(ACCENT)}{p.name}{RESET}{fg(DIM)} · {p.stage_name} · day {p.days_old(now)} · {mood}"
        m = self.mind
        if m.state != "ready":
            state = (f"{fg(DIM)}mind off" if m.reason == "turned off" else
                     f"{fg(DIM)}{m.reason}" if m.reason == mind.NOT_FOUND else
                     f"{fg(WARN)}{m.reason}" if m.reason == mind.SIGNED_OUT else
                     f"{fg(WARN)}no mind: {fit(m.reason, 30)}")
        elif m.listening or m.thinking:
            state = f"{fg(THINK)}● {fg(DIM)}thinking"
        else:
            state = f"{fg(GOOD)}● {fg(DIM)}{mind.MODEL}"
        right = state + " "
        if not self.hud:
            right = f"{fg(DIM)}full {bar(100 - p.hunger)}  {fg(DIM)}fun {bar(p.happy)}  {fg(DIM)}energy {bar(p.energy)}   " + right
        gap = C - visible(left) - visible(right)
        if gap <= 0:
            right = state + " "
            gap = C - visible(left) - visible(right)
        self.row(0, left + " " * max(1, gap) + (right if gap > 0 else ""))
        self.mind_at = (0, C - visible(state) - 1, C) if gap > 0 else (0, 0, 0)

        if self.setting is not None:
            self.draw_settings()
            return

        # the picture, with the bubble drawn in it
        b = self.bubble()
        im = scene.frame(p, now, now, self.px_w, self.px_h, p.moving() or abs(p.x - self.last_x) > 1e-4,
                         hud=self.hud, bubble=self.bubble_box(b),
                         guest=self.guest.view(time.monotonic()) if self.guest else None)
        self.last_x = p.x
        if self.mode == "kitty":
            self.write(f"{ESC}[{self.band_top + 1};1H")
            self.write(kitty_frame(im, self.room, self.band, self.turn))
            self.turn += 1
        else:
            for i, line in enumerate(block_rows(im, self.room, self.band)):
                self.write(f"{ESC}[{self.band_top + i + 1};1H{line}")
        self.draw_bubble(b)
        self.draw_panel()

        # what is going on: the talk line, who the dog is, or the news and the trick in training
        r = self.band_top + self.band
        if self.chat is not None:
            shown = self.chat[-(C - 6):]
            self.row(r, f" {fg(ACCENT)}{BOLD}›{RESET} {fg(INK)}{shown}{ESC}[7m {RESET}")
        elif about:
            for line in about:
                self.row(r, f" {fg(THINK)}{ITAL}{line}")
                r += 1
            r -= 1                                      # the buttons go under the last of them
        else:
            train = self.training(now)
            if now - self.started < self.HINT_S:
                news = "space pets · return talks · l log · m sound · , settings · i about · q quits"
            else:
                news = p.news[-1] if p.news else ""
            room = C - visible(train) - 4
            self.row(r, f" {fg(DIM)}{fit(news, room)}" + " " * max(1, room - len(fit(news, room)) + 2) + train)

        # what you can do, and the tricks it knows
        self.buttons, self.tricks_at = [], []
        if self.chat is not None:
            self.row(r + 1, f" {fg(DIM)}return says it · esc lets it go")
            self.write(f"{ESC}[?2026l")
            self.out.flush()
            return
        line, col = " ", 1
        chip = f"{ESC}[48;2;52;50;48m"
        buttons = list(self.BUTTONS)
        if p.awaiting:                                  # a try waits for its reward: offer one, after Train
            i = next(k for k, b in enumerate(buttons) if b[0] == "t") + 1
            buttons[i:i] = self.REWARDS
        for key, label, at in buttons:
            text = f" {label} "
            self.buttons.append((r + 1, col, col + len(text), key))
            if key == "⏎":
                body = f"{fg(ACCENT)}{BOLD}⏎{RESET}{chip}{fg(INK)}{label[1:]}"
            else:
                body = f"{fg(ACCENT)}{BOLD}{label[at]}{RESET}{chip}{fg(INK)}{label[at + 1:]}"
            line += f"{chip} {body} {RESET} "
            col += len(text) + 1
        known = [t["name"] for t in p.plan.tricks if p.level(t["name"]) >= brain.OPENS_AT]
        chips, at = [], C - 1
        for i, name in reversed(list(enumerate(known[:9], 1))):
            star = "★" if p.level(name) >= p.top(p.plan.get(name)) else ""
            w = len(f"{i} {name}{star}")
            if at - w - 2 < col + 2:
                break
            at -= w
            self.tricks_at.append((r + 1, at, at + w, name))
            chips.insert(0, (at, f"{fg(ACCENT)}{i} {fg(INK)}{name}{fg(GOOD)}{star}{RESET}"))
            at -= 2
        for a, text in chips:
            line += " " * (a - col) + text
            col = a + visible(text)
        self.row(r + 1, line)
        self.write(f"{ESC}[?2026l")
        self.out.flush()

    def panel_lines(self, rows, width):
        """The newest of the log that fits in rows, oldest first: a time, a mark, and the words wrapped."""
        out = []
        for t, kind, words in reversed(self.pet.log):
            mark, colour, style = self.LOG_STYLE.get(kind, (" ", INK, ""))
            stamp = time.strftime("%H:%M", time.localtime(t))
            wrapped = textwrap.wrap(words, max(8, width - 8)) or [""]
            entry = [f"{fg(DIM)}{stamp if i == 0 else '     '} {fg(colour)}{mark if i == 0 else ' '} {style}{line}"
                     for i, line in enumerate(wrapped)]
            out[:0] = entry
            if len(out) >= rows:
                break
        return out[-rows:] if rows else []

    def draw_panel(self):
        """Thoughts and what the mind did, newest at the bottom, in a column right of the room."""
        if not self.panel_w:
            return
        width = self.panel_w - 2
        head = f"{BOLD}{fg(INK)}Thoughts & log{RESET}"
        hint = f"{fg(DIM)}l hides"
        head += " " * max(1, width - visible(head) - visible(hint)) + hint
        body = self.panel_lines(self.band - 1, width)
        if not body:
            body = [f"{fg(DIM)}{ITAL}Nothing yet. Its thoughts and the mind's calls show here."]
        lines = [head] + [""] * (self.band - 1 - len(body)) + body
        edge = fg((70, 68, 64)) + "│" + RESET
        for k, text in enumerate(lines[:self.band]):
            r = self.band_top + k
            if self.panel_drawn.get(r) == text:
                continue
            self.panel_drawn[r] = text
            self.write(f"{ESC}[{r + 1};{self.room + 1}H{edge} {text}{RESET}{ESC}[K")

    def toggle_panel(self):
        on = not self.prefs.get("panel")
        self.prefs.set("panel", on)
        if on and self.cols < self.PANEL_MIN_COLS:
            self.pet.tell(f"The log needs a window at least {self.PANEL_MIN_COLS} columns wide.")
        self.resized = True

    def setting_value(self, i):
        """What a setting is now, as words, and whether it can be changed here."""
        _, key, _ = self.SETTINGS[i]
        if key is None:
            return self.pet.name, True
        if key == "mind":                  # what the mind is doing, which failures can differ from
            m = self.mind
            word = "on" if m.state == "ready" else f"off: {m.reason}" if m.reason not in ("", "turned off") else "off"
            if mind.SPENT.calls:
                word += f" · ${mind.SPENT.usd:.2f} this run"
            return word, not self.prefs.locked(key)
        if key == "sound" and self.player and self.player.why:
            return f"off: {self.player.why}", False
        v = self.prefs.get(key)
        return ("on" if v else "off") if isinstance(v, bool) else str(v), not self.prefs.locked(key)

    def draw_settings(self):
        """The settings, in words where the room was; the two lines below say what the chosen one is for."""
        C, top = self.cols, self.band_top
        self.setting_rows = []
        lines = [f" {BOLD}{fg(INK)}Settings", ""]
        for i, (label, key, _) in enumerate(self.SETTINGS):
            value, free = self.setting_value(i)
            value = fit(value, max(8, C - 27))         # a long reason or the cost must not wrap onto the next row
            here = i == self.setting
            if here and self.editing is not None:
                shown = f"{fg(INK)}{self.editing}{ESC}[7m {RESET}"
            elif free:
                shown = (f"{fg(DIM)}‹ {fg(ACCENT)}{BOLD}{value}{RESET} {fg(DIM)}›" if here and key
                         else f"{fg(ACCENT if here else INK)}{BOLD if here else ''}{value}")
            else:
                shown = f"{fg(INK)}{value}" + (f"  {fg(DIM)}set by {self.prefs.locked(key)}" if self.prefs.locked(key) else "")
            mark = f"{fg(ACCENT)}›" if here else " "
            self.setting_rows.append((top + len(lines), i))
            lines.append(f" {mark} {fg(INK if here else DIM)}{label:<18}{RESET}{shown}")
        lines += ["", f" {fg(DIM)}Saved in {fit(self.prefs.path.replace(os.path.expanduser('~'), '~'), C - 12)}"]
        for k in range(self.band):
            self.row(top + k, lines[k] if k < len(lines) else "")
        r = top + self.band
        _, key, about = self.SETTINGS[self.setting]
        if key and self.prefs.locked(key):
            about = f"Set by {self.prefs.locked(key)} for this run. Run without it to change it here."
        elif key == "mind" and self.mind.state != "ready":
            about = mind.FIX.get(self.mind.reason, about)
        self.row(r, f" {fg(DIM)}{fit(about, C - 2)}")
        if self.editing is not None:
            hint = "return keeps it · esc lets it go"
        else:
            hint = "↑ ↓ choose · ← → change · return types · esc closes"
        self.buttons, self.tricks_at = [], []
        self.row(r + 1, f" {fg(DIM)}{hint}")
        self.write(f"{ESC}[?2026l")
        self.out.flush()

    def open_settings(self, on):
        self.setting = 0 if on else None
        self.editing = None
        self.resized = True                # the whole screen is drawn again: the picture comes and goes

    def settings_press(self, key):
        i = self.setting
        _, name, _ = self.SETTINGS[i]
        if self.editing is not None:
            if key == "enter":
                self.keep_typed(name, self.editing)
                self.editing = None
            elif key == "esc":
                self.editing = None
            elif key == "backspace":
                self.editing = self.editing[:-1]
            elif len(key) == 1 and key.isprintable() and len(self.editing) < (20 if name is None else 60):
                self.editing += key
            return
        if key in ("esc", ",", "q", "ctrl-c"):
            self.open_settings(False)
            if key == "ctrl-c":
                self.quit = True
        elif key == "up":
            self.setting = (i - 1) % len(self.SETTINGS)
        elif key == "down":
            self.setting = (i + 1) % len(self.SETTINGS)
        elif key in ("left", "right", " ") and name:
            self.change(name, -1 if key == "left" else 1)
        elif key == "enter":
            if name in (None, "model") and (name is None or not self.prefs.locked(name)):
                self.editing = self.setting_value(i)[0]
            elif name:
                self.change(name, 1)

    def change(self, key, step):
        if self.prefs.locked(key):
            return
        if key == "mind":
            on = self.mind.state != "ready"
            self.prefs.set("mind", on)
            self.mind.turn(on)
        else:
            self.prefs.nudge(key, step)
            if key == "sound":
                self.hush()
                if self.player and self.prefs.get("sound"):
                    self.player.play("bark", self.pet.stage)      # so you hear that it is on
        journal.write("setting", name=key, now=self.prefs.get(key))

    def toggle_sound(self):
        if self.player and self.player.why:
            self.pet.tell(f"No sound: {self.player.why}.")
            return
        self.change("sound", 1)
        self.pet.tell("Sound on." if self.prefs.get("sound") else "Sound off.")

    def hush(self):
        if self.player:
            self.player.hush()

    def listen(self, now):
        """Play what there is to hear. It is quiet while you are in another window; the ears keep up all
        the same, so coming back does not bring the sounds you missed."""
        heard = self.ears.hear(self.pet, now)
        if self.player and self.prefs.get("sound") and self.pet.focused is not False:
            for name in heard:
                self.player.play(name, self.pet.stage)

    def keep_typed(self, key, text):
        p = self.pet
        if key is None:
            new = journal.line(text, 20)
            if new and new != p.name:
                old, p.name = p.name, new
                p.tell(f"{old} is called {new} now.")
                self.save()
        else:
            model = settings.clean_model(text)
            if model:
                self.prefs.set("model", model)

    def known_words(self):
        """The words the dog knows, with how well: its name first, which it always knows."""
        return [(self.pet.name, 1.0)] + list(self.pet.assoc.known().items())

    def training(self, now):
        """The trick in training, short: its name, its strength, and whether it can train now."""
        p = self.pet
        if not p.focus:
            return ""
        t = p.plan.get(p.focus)
        lv, top = p.level(t["name"]), p.top(t)
        filled = round(min(1.0, p.strength(t["name"]) / brain.MASTERED) * 8)
        if lv >= top:
            pips, status = f"{fg(GOOD)}★", f"{fg(GOOD)}mastered"
        else:
            pips = fg(GOOD) + "▰" * filled + fg((80, 78, 72)) + "▱" * (8 - filled)
            why = p.why_not_train(now)
            if p.awaiting:
                status = f"{fg(ACCENT)}{BOLD}reward? r · g"
            elif why is None:
                status = f"{fg(GOOD)}{BOLD}" + (f"try {p.session['tries'] + 1}/{brain.TRIALS}" if p.in_session(now)
                                                else "ready")
            elif p.rest_left(now) > 0 and "resting" in why:
                status = f"{fg(DIM)}rest {brain.clock(p.rest_left(now))}"
            else:
                status = f"{fg(WARN)}{fit(why, 28)}"
        many = len(p.open_tricks()) > 1
        name = f"{fg(DIM)}‹ {fg(INK)}{t['name']} {fg(DIM)}›" if many else f"{fg(INK)}{t['name']}"
        return (f"{name}{RESET}  {pips}{RESET}  {fg(DIM)}{min(lv, top)}/{top}  {status}{RESET}")

    # -- input

    def press(self, key):
        p, now = self.pet, self.now()
        if key in ("focus-in", "focus-out"):           # the window gained or lost focus
            journal.write("focus", on=key == "focus-in")
            p.window_focus(key == "focus-in", now)
            if key == "focus-out":
                self.hush()
            return
        p.seen(now)                                     # any key at all: you are there
        if self.setting is not None:
            self.settings_press(key)
            return
        if self.chat is not None:
            if key == "enter":
                words, self.chat = self.chat.strip(), None
                if words:
                    self.mind.hear(p, words, now)
            elif key == "esc":
                self.chat = None
            elif key == "backspace":
                self.chat = self.chat[:-1]
            elif len(key) == 1 and key.isprintable() and len(self.chat) < 300:
                self.chat += key
            return
        journal.write("key", key="space" if key == " " else key)
        if key in ("q", "ctrl-c"):
            self.quit = True
        elif key == "enter":
            self.chat = ""
        elif key == "f":
            p.feed(now)
        elif key == "p":
            p.play(now)
        elif key == "w":
            p.walk(now)
        elif key == "s":
            p.sleep(now)
        elif key == "t":
            p.train(now)
            self.save()                    # a try is worth keeping at once
        elif key == "r":
            p.treat(now)
        elif key == "g":
            p.praise(now)
        elif key == " ":
            p.pet(now)
        elif key == "i":
            self.show_who = not self.show_who
        elif key == "l":
            self.toggle_panel()
        elif key == "m":
            self.toggle_sound()
        elif key == ",":
            self.open_settings(True)
        elif key == "left":
            p.choose_trick(-1)
        elif key == "right":
            p.choose_trick(1)
        elif key.isdigit() and key != "0":
            known = [t["name"] for t in p.plan.tricks if p.level(t["name"]) >= brain.OPENS_AT]
            i = int(key) - 1
            if i < len(known):
                p.show_off(known[i], now)

    def click(self, col, row):
        """A click at a 0-based cell."""
        journal.write("click", col=col, row=row)
        self.pet.seen(self.now())
        if self.setting is not None:
            for r, i in self.setting_rows:
                if row == r:
                    if i == self.setting and self.editing is None:
                        self.settings_press("enter" if self.SETTINGS[i][1] in (None, "model") else "right")
                    elif self.editing is None:
                        self.setting = i
                    return
            return
        r, a, b = self.name_at
        if row == r and a <= col < b:
            self.press("i")
            return
        r, a, b = self.mind_at
        if row == r and a <= col < b:
            self.press(",")
            return
        if self.chat is None:
            for r, a, b, key in self.buttons:
                if row == r and a <= col < b:
                    self.press("enter" if key == "⏎" else key)
                    return
        for r, a, b, name in self.tricks_at:
            if row == r and a <= col < b:
                self.pet.show_off(name, self.now())
                return
        if self.band_top <= row < self.band_top + self.band and col < self.room:
            _, share = scene.where(self.pet, self.px_w, self.px_h)
            if abs(col / self.room - share) < 0.08:
                self.pet.pet(self.now())

    # -- the loop

    def step(self, dt):
        now = self.now()
        self.pet.tick(now, dt * self.speed)
        self.listen(now)
        if self.guest:
            came = self.guest.step(time.monotonic(), self.room_seen())
            if came:
                journal.write("chippy", does=came)
        self.mind.step(self.pet, now)
        if time.time() - self.last_save > 30:
            self.save()
            p = self.pet
            journal.write("state", doing=p.act.name, mood=p.mood(), hunger=round(p.hunger), energy=round(p.energy),
                          happy=round(p.happy), arousal=round(p.canine.level(now), 3), feeling=p.canine.urge(p, now),
                          x=round(p.x, 3), mind=self.mind.state, waiting=p.intent,
                          traits={n: round(getattr(p.traits, n), 3) for n in canine.Traits.NAMES})

    def room_seen(self):
        """Whether the room is on the screen, and nothing says you are looking elsewhere."""
        return self.setting is None and self.pet.act.name not in acts.OUT and self.pet.focused is not False

    def save(self):
        brain.save(self.pet, self.now())
        self.memory.save()
        self.last_save = time.time()


def keys(data):
    """Turn bytes read from the terminal into key names and clicks."""
    out, i = [], 0
    text = data.decode("utf-8", "replace")
    while i < len(text):
        ch = text[i]
        if ch == ESC:
            if text.startswith("[<", i + 1):
                end = i + 3
                while end < len(text) and text[end] not in "Mm":
                    end += 1
                try:
                    b, x, y = (int(v) for v in text[i + 3:end].split(";"))
                    if text[end] == "M" and b == 0:
                        out.append(("click", x - 1, y - 1))
                except (ValueError, IndexError):
                    pass
                i = end + 1
                continue
            if text.startswith("[C", i + 1) or text.startswith("OC", i + 1):
                out.append("right")
                i += 3
                continue
            if text.startswith("[D", i + 1) or text.startswith("OD", i + 1):
                out.append("left")
                i += 3
                continue
            if text.startswith("[I", i + 1) or text.startswith("[O", i + 1):    # focus in, focus out
                out.append("focus-in" if text[i + 2] == "I" else "focus-out")
                i += 3
                continue
            if text.startswith("[A", i + 1) or text.startswith("OA", i + 1):
                out.append("up")
                i += 3
                continue
            if text.startswith("[B", i + 1) or text.startswith("OB", i + 1):
                out.append("down")
                i += 3
                continue
            if i + 1 < len(text) and text[i + 1] in "[O":
                j = i + 2
                while j < len(text) and not text[j].isalpha() and text[j] != "~":
                    j += 1
                i = j + 1
                continue
            out.append("esc")
            i += 1
            continue
        if ch in "\r\n":
            out.append("enter")
        elif ch in "\x7f\x08":
            out.append("backspace")
        elif ch == "\x03":
            out.append("ctrl-c")
        elif ch == "\x04":
            out.append("ctrl-c")
        elif ch.isprintable():
            out.append(ch)
        i += 1
    return out


def run(pet, memory, the_mind, speed, mode, prefs=None, soon=False):
    fd = sys.stdin.fileno()
    out = sys.stdout.buffer
    old = termios.tcgetattr(fd)
    game = Game(pet, memory, the_mind, out, fd, mode, speed, prefs, sound.Player(),
                chippy.Chippy(time.monotonic(), soon=soon))
    if prefs is None or prefs.get("sound"):
        game.player.ready(pet.stage)
    signal.signal(signal.SIGWINCH, lambda *_: setattr(game, "resized", True))
    for sig in (signal.SIGTERM, signal.SIGHUP):   # SIGHUP: the terminal window was closed
        signal.signal(sig, lambda *_: setattr(game, "quit", True))
    try:
        tty.setraw(fd)
        out.write(f"{ESC}[?1049h{ESC}[?25l{ESC}[?1000h{ESC}[?1006h{ESC}[?1004h".encode())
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
                    if not data:           # the terminal has gone away
                        game.quit = True
                        break
                    for k in keys(data):
                        if isinstance(k, tuple):
                            game.click(k[1], k[2])
                        else:
                            game.press(k)
                    if game.quit:
                        break
            t = time.time()
            game.step(t - last)
            last = t
            if not game.quit:
                game.draw()
    finally:
        game.save()                        # first, so a closed window cannot stop it
        game.player.close()
        try:
            out.write(("\x1b_Ga=d,d=A,q=2\x1b\\" if mode == "kitty" else "").encode())
            out.write(f"{ESC}[?1004l{ESC}[?1006l{ESC}[?1000l{ESC}[?25h{ESC}[?1049l".encode())
            out.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except (OSError, termios.error):
            pass                           # no terminal left to put back


# What a new person is told about Claude before they name their dog, by what mind.trouble() said.
ABOUT_CLAUDE = {
    "": "Claude decides what your puppy does and puts its thoughts into words, through\n"
        "your own login. For that, what it is doing and what you type to it are\n"
        "sent to Anthropic. ./pet --no-mind turns this off.",
    mind.SIGNED_OUT: "Claude can decide what your puppy does and put its thoughts into words, but you\n"
                     "are signed out. To add it, run claude auth login, then ./pet. Your puppy is fine\n"
                     "without, and nothing is sent.",
    mind.NOT_FOUND: "Claude can decide what your puppy does and put its thoughts into words, but\n"
                    "Claude Code isn't installed. Your puppy is fine without, and nothing is sent.\n"
                    "To add it later: claude.com/claude-code",
    "turned off": "Claude is off, so your puppy chooses for itself and its thoughts are simple\n"
                  "ones, and nothing is sent.",
}


def about_ghostty(find=shutil.which, exists=os.path.exists):
    """What a new person in a terminal that cannot show pictures is told, before they name their dog."""
    have = find("ghostty") or any(exists(os.path.join(d, "Ghostty.app"))
                                  for d in ("/Applications", os.path.expanduser("~/Applications")))
    return ("This terminal can only draw your puppy in coloured blocks. Ghostty shows a real picture.\n"
            + ("You have Ghostty: ctrl-c here, then run ./pet in it." if have else
               "It is free, at ghostty.org. Your puppy will be there too if you switch later."))


def put_away(home):
    """Keep the last dog's files as .old, for a new puppy."""
    for name in ("pet.json", "memory.json", "learned.json"):
        old = os.path.join(home, name)
        for f, kept in ((old, old + ".old"), (old + ".bak", old + ".old.bak")):
            if os.path.exists(f):
                os.replace(f, kept)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pet", description="A puppy that lives in your terminal.")
    ap.add_argument("--new", action="store_true", help="adopt a new puppy (the old one is kept as pet.json.old)")
    ap.add_argument("--speed", type=float, default=1.0, help="run time this many times faster, for testing")
    ap.add_argument("--blocks", action="store_true", help="draw with half-block characters, not pictures")
    ap.add_argument("--no-mind", action="store_true", help="no Claude: the dog lives on its own simple habits")
    ap.add_argument("--chippy", action="store_true", help="bring Chippy a few seconds after the start, to see him")
    ap.add_argument("--plan", default=brain.PLAN_FILE, help="the training plan file")
    ap.add_argument("--log", action="store_true", help="read the journal as it is written: every question to "
                                                       "Claude and its answer, dreams, decisions (ctrl-c stops)")
    a = ap.parse_args(argv)
    if a.log:
        journal.show(brain.home())
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("pet needs a terminal window.")
    try:
        plan = brain.load_plan(a.plan)
    except (ValueError, OSError) as e:
        sys.exit(f"The training plan has a problem: {e}")
    home = brain.home()
    os.makedirs(home, mode=0o700, exist_ok=True)
    files.keep_private(home)
    lock = open(os.path.join(home, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("Your pet is already open in another window.")
    now = time.time()
    journal.open(home)
    path = os.path.join(home, "pet.json")
    prefs = settings.Settings(forced={"mind": (False, "--no-mind")} if a.no_mind else None)
    settings.apply(prefs)
    why_not = mind.trouble() if prefs.get("mind") else "turned off"
    mode = "blocks" if a.blocks else graphics(os.environ)
    try:
        pet = None if a.new else brain.load(plan, now)
    except files.Damaged:
        sys.exit(f"Your pet's file is damaged, and so is its backup: {path}\n"
                 "Nothing has been changed. ./pet --new adopts a new puppy and keeps the old files.")
    if pet is None:
        print(f"A puppy has come to live in your terminal.\n\n{ABOUT_CLAUDE[why_not]}\n")
        if (mode == "blocks" and not a.blocks and os.environ.get("MY_PET_GRAPHICS") != "blocks"
                and not os.environ.get("TMUX")):           # inside tmux it may well be Ghostty already
            print(f"{about_ghostty()}\n")
        try:
            name = journal.plain(input("What will you call them? [Biscuit] ")).strip() or "Biscuit"
        except (KeyboardInterrupt, EOFError):
            print("\nNo puppy today. ./pet when you are ready.")
            return
        if a.new:                                  # only now, so thinking better of it keeps the old dog
            put_away(home)
        pet = brain.Pet(name[:20], plan, now=now)
        pet.tell(f"{pet.name} sniffs around their new home.")
        brain.save(pet, now)
    memory = mind.Memory(now=now)
    memory.attach(pet)                             # the dog and its mind remember into one store
    pet.learned = learned.Store()
    the_mind = mind.Mind(memory, store=pet.learned, why_not=why_not)
    journal.write("start", name=pet.name, stage=pet.stage_name, days_old=pet.days_old(now), model=mind.MODEL,
                  thoughts_per_hour=mind.PER_HOUR, learn_per_day=learned.PER_DAY, mind=the_mind.state,
                  why_no_mind=the_mind.reason, drawn_as=mode, speed=a.speed, memories=len(memory.events.records),
                  personality=memory.personality, knows=[t["name"] for t in pet.learned.things.values()])
    run(pet, memory, the_mind, a.speed, mode, prefs, a.chippy)
    journal.write("quit", name=pet.name, doing=pet.act.name)
    journal.close()
    try:
        print(f"{pet.name} will be here when you come back.", flush=True)
    except OSError:
        pass


if __name__ == "__main__":
    main()
