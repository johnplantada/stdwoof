"""my-pet: a puppy that lives in your terminal. Run ./pet.

The screen, top to bottom: who the dog is and how it is; what it is saying or thinking; the room it
lives in, drawn fresh every frame; what just happened; the trick it is being trained in; the tricks it
knows; the things you can do; and, when you press return, a line to talk to it on.

In Ghostty (or kitty) the room is a real picture sent with the kitty graphics protocol, two pictures
taking turns so the cells are never empty in between. Anywhere else it is drawn in half-block
characters. Every frame is sent whole (synchronized output), and a text row is only written again
when it changes.
"""

import argparse
import base64
import fcntl
import os
import select
import signal
import struct
import sys
import termios
import time
import tty
import zlib

from PIL import Image

from . import brain, learned, mind, scene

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
    """A picture over cols by rows cells where the cursor is, and the last one taken away."""
    raw = im.tobytes()
    me, other = 81 + turn % 2, 81 + (turn + 1) % 2
    return (_kitty(f"a=T,i={me},p=1,f=24,s={im.width},v={im.height},o=z,c={cols},r={rows},C=1,q=2",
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
    BUTTONS = (("f", "Feed"), ("p", "Play"), ("w", "Walk"), ("s", "Sleep"), ("t", "Train"), ("⏎", "Talk"))

    def __init__(self, pet, memory, the_mind, out, fd, mode, speed=1.0):
        self.pet, self.memory, self.mind = pet, memory, the_mind
        self.out, self.fd, self.mode, self.speed = out, fd, mode, speed
        self.real0, self.game0 = time.time(), time.time()
        self.chat = None               # the words being typed, while the talk line is open
        self.rows_drawn = {}
        self.turn = 0
        self.resized = True
        self.buttons = []              # (row, col from, col to, key)
        self.tricks_at = []            # (row, col from, col to, trick name)
        self.last_x = pet.x
        self.quit = False
        self.last_save = time.time()
        self.show_who = False

    def now(self):
        return self.game0 + (time.time() - self.real0) * self.speed

    # -- layout

    def layout(self):
        cols, rows, pw, ph = term_size(self.fd)
        self.cols, self.rows = cols, rows
        self.band = max(4, min(22, rows - 7))
        self.band_top = 2                      # 0-based row
        self.cell_w = pw / cols if pw else 8
        self.cell_h = ph / rows if ph else 16
        h = self.band * self.cell_h
        w = cols * self.cell_w
        k = min(1.0, MAX_PX_H / h)
        self.px_w, self.px_h = max(40, round(w * k)), max(20, round(h * k))
        if self.mode == "blocks":
            self.px_w, self.px_h = cols * 4, self.band * 8
        self.rows_drawn = {}
        self.write(f"{ESC}[2J" + (f"\x1b_Ga=d,d=A,q=2\x1b\\" if self.mode == "kitty" else ""))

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

    # -- drawing

    def draw(self):
        p, now = self.pet, self.now()
        self.write(f"{ESC}[?2026h")
        if self.resized:
            self.layout()
            self.resized = False
        C = self.cols

        mood = p.mood()
        left = f" {BOLD}{fg(ACCENT)}{p.name}{RESET}{fg(DIM)} · {p.stage_name} · day {p.days_old(now)} · {mood}"
        right = f"full {bar(100 - p.hunger)}  fun {bar(p.happy)}  energy {bar(p.energy)} "
        gap = C - visible(left) - visible(right)
        self.row(0, left + " " * max(1, gap) + (right if gap > 0 else ""))

        # what it says or thinks, over its head
        px, share = scene.where(p, self.px_w, self.px_h)
        bub = ""
        if p.bubble:
            words, _, _, thought = p.bubble
            text = f"( {words} )" if thought else f"“{words}”" if words not in ("…", "?", "♥") else words
            text = fit(text, C - 2)
            col = max(0, min(C - len(text), round(share * C) - len(text) // 2))
            style = fg(THINK) + ITAL if thought else fg(INK) + BOLD
            bub = " " * col + style + text
        elif self.mind.listening:
            col = max(0, round(share * C) - 1)
            bub = " " * col + fg(DIM) + "…"
        self.row(1, bub)

        im = scene.frame(p, now, now, self.px_w, self.px_h, p.moving() or abs(p.x - self.last_x) > 1e-4)
        self.last_x = p.x
        if self.mode == "kitty":
            self.write(f"{ESC}[{self.band_top + 1};1H")
            self.write(kitty_frame(im, C, self.band, self.turn))
            self.turn += 1
        else:
            for i, line in enumerate(block_rows(im, C, self.band)):
                self.write(f"{ESC}[{self.band_top + i + 1};1H{line}")

        r = self.band_top + self.band
        if self.show_who:
            who = self.memory.personality or f"{p.name} is still finding out who they are."
            if p.learned and p.learned.things:
                does, goes = p.learned.names("ability"), p.learned.names("place")
                who += (f"  · Taught themself: {', '.join(does) or 'nothing yet'}"
                        f"  · Places: {', '.join(['park'] + goes)}")
            self.row(r, f" {fg(THINK)}{ITAL}{fit(who, C - 2)}")
        else:
            self.row(r, f" {fg(DIM)}{fit(p.news[-1], C - 2) if p.news else ''}")

        # training
        if p.focus:
            t = p.plan.get(p.focus)
            lv, top = p.level(t["name"]), p.top(t)
            need = t["sessions"][min(lv, top - 1)]
            done = top if lv >= top else p.progress(t["name"])
            pips = fg(GOOD) + "▰" * done + fg((80, 78, 72)) + "▱" * (need - done) + RESET if lv < top else fg(GOOD) + "★"
            why = p.why_not_train(now)
            if lv >= top:
                status = f"{fg(GOOD)}mastered"
            elif why is None:
                status = f"{fg(GOOD)}{BOLD}ready — press t"
            elif p.rest_left(now) > 0 and "resting" in why:
                status = f"{fg(DIM)}rest {brain.clock(p.rest_left(now))}"
            else:
                status = f"{fg(WARN)}{fit(why, 40)}"
            many = len(p.open_tricks()) > 1
            self.row(r + 1, f" {fg(DIM)}Training {fg(INK)}{BOLD}{t['name']}{RESET}  {pips}  "
                            f"{fg(DIM)}level {min(lv, top)}/{top}  {status}{RESET}"
                            + (f"{fg(DIM)}   ← → other tricks" if many else ""))
        else:
            self.row(r + 1, f" {fg(DIM)}Nothing to train yet.")

        # tricks it knows: a number shows one off
        known = [t["name"] for t in p.plan.tricks if p.level(t["name"]) >= brain.OPENS_AT]
        self.tricks_at = []
        line, col = f" {fg(DIM)}Knows ", 7
        if not known:
            line += "nothing yet — train a trick to level 2 and it shows up here"
        for i, name in enumerate(known[:9], 1):
            label = f"{i} {name}"
            if col + len(label) + 3 > C:
                break
            self.tricks_at.append((r + 2, col, col + len(label), name))
            star = "★" if p.level(name) >= p.top(p.plan.get(name)) else ""
            line += f"{fg(ACCENT)}{i} {fg(INK)}{name}{fg(GOOD)}{star}{RESET}   "
            col += len(label) + len(star) + 3
        self.row(r + 2, line)

        # buttons
        self.buttons = []
        line, col = " ", 1
        for key, label in self.BUTTONS:
            text = f" {key} {label} "
            self.buttons.append((r + 3, col, col + len(text), key))
            line += f"{ESC}[48;2;52;50;48m{fg(ACCENT)}{BOLD} {key} {RESET}{ESC}[48;2;52;50;48m{fg(INK)}{label} {RESET} "
            col += len(text) + 1
        m = self.mind
        if m.state != "ready":
            state = f"{fg(WARN)}no mind: {fit(m.reason, 30)}"
        elif m.listening or m.thinking:
            state = f"{fg(THINK)}● thinking"
        else:
            state = f"{fg(GOOD)}● {mind.MODEL}"
        if col + visible(state) + 2 < C:
            line += " " * max(1, C - col - visible(state) - 1) + state
        self.row(r + 3, line)

        # the talk line
        if self.chat is not None:
            shown = self.chat[-(C - 6):]
            self.row(r + 4, f" {fg(ACCENT)}{BOLD}›{RESET} {fg(INK)}{shown}{ESC}[7m {RESET}"
                            f"{fg(DIM)}   return says it · esc lets it go")
        else:
            self.row(r + 4, f" {fg(DIM)}return talk to {p.name} · space pet · i who {p.name} is · q quit")
        self.write(f"{ESC}[?2026l")
        self.out.flush()

    # -- input

    def press(self, key):
        p, now = self.pet, self.now()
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
            self.save()                    # a session is worth keeping at once
        elif key == " ":
            p.pet(now)
        elif key == "i":
            self.show_who = not self.show_who
        elif key == "left":
            p.choose_trick(-1)
        elif key == "right":
            p.choose_trick(1)
        elif key.isdigit() and key != "0":
            known = [t["name"] for t in p.plan.tricks if p.level(t["name"]) >= brain.OPENS_AT]
            i = int(key) - 1
            if i < len(known):
                p.show_off(known[i], now)
        elif key == "ctrl-c":
            self.quit = True

    def click(self, col, row):
        """A click at a 0-based cell."""
        if self.chat is None or row == self.band_top + self.band + 4:
            for r, a, b, key in self.buttons:
                if row == r and a <= col < b:
                    self.press("enter" if key == "⏎" else key)
                    return
        for r, a, b, name in self.tricks_at:
            if row == r and a <= col < b:
                self.pet.show_off(name, self.now())
                return
        if self.band_top <= row < self.band_top + self.band:
            _, share = scene.where(self.pet, self.px_w, self.px_h)
            if abs(col / self.cols - share) < 0.08:
                self.pet.pet(self.now())

    # -- the loop

    def step(self, dt):
        now = self.now()
        self.pet.tick(now, dt * self.speed)
        self.mind.step(self.pet, now)
        if time.time() - self.last_save > 30:
            self.save()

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


def run(pet, memory, the_mind, speed, mode):
    fd = sys.stdin.fileno()
    out = sys.stdout.buffer
    old = termios.tcgetattr(fd)
    game = Game(pet, memory, the_mind, out, fd, mode, speed)
    signal.signal(signal.SIGWINCH, lambda *_: setattr(game, "resized", True))
    for sig in (signal.SIGTERM, signal.SIGHUP):   # SIGHUP: the terminal window was closed
        signal.signal(sig, lambda *_: setattr(game, "quit", True))
    try:
        tty.setraw(fd)
        out.write(f"{ESC}[?1049h{ESC}[?25l{ESC}[?1000h{ESC}[?1006h".encode())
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
        try:
            out.write((f"\x1b_Ga=d,d=A,q=2\x1b\\" if mode == "kitty" else "").encode())
            out.write(f"{ESC}[?1006l{ESC}[?1000l{ESC}[?25h{ESC}[?1049l".encode())
            out.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
        except (OSError, termios.error):
            pass                           # no terminal left to put back


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pet", description="A puppy that lives in your terminal.")
    ap.add_argument("--new", action="store_true", help="adopt a new puppy (the old one is kept as pet.json.old)")
    ap.add_argument("--speed", type=float, default=1.0, help="run time this many times faster, for testing")
    ap.add_argument("--blocks", action="store_true", help="draw with half-block characters, not pictures")
    ap.add_argument("--no-mind", action="store_true", help="no Claude: the dog lives on its own simple habits")
    ap.add_argument("--plan", default=brain.PLAN_FILE, help="the training plan file")
    a = ap.parse_args(argv)
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("pet needs a terminal window.")
    try:
        plan = brain.load_plan(a.plan)
    except (ValueError, OSError) as e:
        sys.exit(f"The training plan has a problem: {e}")
    home = brain.home()
    os.makedirs(home, exist_ok=True)
    lock = open(os.path.join(home, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("Your pet is already open in another window.")
    now = time.time()
    path = os.path.join(home, "pet.json")
    if a.new and os.path.exists(path):
        os.replace(path, path + ".old")
        for other in ("memory.json", "learned.json"):
            old = os.path.join(home, other)
            if os.path.exists(old):
                os.replace(old, old + ".old")
    pet = brain.load(plan, now)
    if pet is None:
        print("A puppy has come to live in your terminal.")
        name = input("What will you call them? [Biscuit] ").strip() or "Biscuit"
        pet = brain.Pet(name[:20], plan, now=now)
        pet.tell(f"{pet.name} sniffs around their new home.")
        brain.save(pet, now)
    memory = mind.Memory()
    pet.learned = learned.Store()
    the_mind = mind.Mind(memory, asker=(lambda *x: (_ for _ in ()).throw(RuntimeError("off"))) if a.no_mind else mind.ask,
                         store=pet.learned)
    if a.no_mind:
        the_mind.state, the_mind.reason = "absent", "turned off"
    mode = "blocks" if a.blocks else graphics(os.environ)
    run(pet, memory, the_mind, a.speed, mode)
    try:
        print(f"{pet.name} will be here when you come back.", flush=True)
    except OSError:
        pass


if __name__ == "__main__":
    main()
