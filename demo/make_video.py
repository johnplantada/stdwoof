"""Make a video of my-pet from the game's own code: demo/my-pet-demo.mp4.

This is not a screen recording. The real Game runs through a scripted session on a game clock; a small
stand-in terminal reads exactly what the game writes (every text row, every colour) and is given each
picture the game would have sent to Ghostty. Each frame of that becomes a frame of video.

What the dog says back is replayed from answers Claude Haiku gave in real test calls, so making the
video spends nothing. Idle thoughts are switched off for the demo, so only the scripted moments happen.

    .venv/bin/python demo/make_video.py        (needs ffmpeg)
"""

import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from mypet import brain, main, mind  # noqa: E402

FPS = 15
COLS, ROWS = 89, 23                     # a full-screen Ghostty window on the laptop, at Jp's font size
CW, CH, FONT_PX = 14, 28, 23            # one cell of the video, in pixels
CAPTION_H = 64
BG = (24, 23, 22)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "my-pet-demo.mp4")
MENLO = "/System/Library/Fonts/Menlo.ttc"
SYMBOLS = "/System/Library/Fonts/Apple Symbols.ttf"

# Answers Claude Haiku gave in real calls (2026-12-11), their plans cut to the first few steps.
REPLIES = {
    "ball": {"tone": "excited", "thought": "my person wants to play. yes! yes!",
           "does": [{"thing": "", "do": "invite-play", "to": ""},
                    {"thing": "duck", "do": "carry", "to": "person"},
                    {"thing": "", "do": "invite-play", "to": ""}]},
    "sit": {"tone": "neutral", "thought": "sit? i know this one. sitting.",
          "does": [{"thing": "", "do": "sit", "to": ""},
                   {"thing": "", "do": "invite-play", "to": ""}]},
    "day": {"tone": "soothing", "thought": "my person sounds tired. i'll go close.",
          "does": [{"thing": "", "do": "cuddle", "to": ""},
                   {"thing": "", "do": "sit", "to": ""}]},
    "walk": {"tone": "excited", "thought": "walk? the door word. going now!",
           "does": [{"thing": "", "do": "zoomies", "to": ""},
                    {"thing": "", "do": "wait-door", "to": ""},
                    {"thing": "", "do": "sit", "to": ""},
                    {"thing": "", "do": "wait-door", "to": ""}]},
}
THINK_S = 3.5                           # how long the dog listens before the answer, as a real call takes


def typed(at, words, gap=0.07):
    """Keys for typing words into the talk line, starting at a time."""
    keys = [(at, "enter")]
    for i, ch in enumerate(words):
        keys.append((at + 0.5 + i * gap, ch))
    keys.append((at + 0.8 + len(words) * gap, "enter"))
    return keys


CAPTIONS = [
    (0, "Biscuit lives in a little room in your terminal."),
    (2.5, "space pets them."),
    (6, "f fills the bowl. They trot over and eat."),
    (16.5, "t asks for the trick in focus, once. Spin is still new, and this try goes wrong."),
    (22.5, "r or g in the next few seconds rewards a try. The bar is how strong the trick is."),
    (27, "return opens the talk line. Claude Haiku is the dog's mind and decides how they take it."),
    (39, "They know Sit as a trick, but not yet the word. Haiku goes by the gist, and they sit."),
    (50, "They don't know English, but they know a tired voice."),
    (61, "Ask about a walk and they race about, then wait by the door."),
    (82, "Later that night: s sends them to bed."),
]
KEYS = ([(3, " "), (6.5, "f"), (17, "t")] + typed(27.5, "want to play ball?") + typed(39.5, "sit!")
        + typed(50.5, "I had a long day at work") + typed(61.5, "who's a good boy? want to go for a walk?")
        + [(83.5, "s")])
NIGHT_AT = 82                           # the clock jumps forward to 11 pm here
END = 96


def pick_reply(prompt):
    said = prompt.rsplit('its person said: "', 1)[-1].split('"')[0].lower()
    for key in ("ball", "walk", "sit", "day"):
        if key in said:
            return REPLIES[key]
    return REPLIES["day"]


# ------------------------------------------------------------ the terminal ----

class Screen:
    """Just enough of a terminal to read what the game writes: cursor moves, clears and colours."""

    CSI = re.compile(r"\x1b\[([0-9;?<]*)([A-Za-z])")
    APC = re.compile(r"\x1b_G.*?\x1b\\", re.S)

    def __init__(self, cols, rows):
        self.cols, self.rows = cols, rows
        self.clear()
        self.r = self.c = 0
        self.reset()

    def reset(self):
        self.fg, self.bg, self.bold, self.ital, self.inv = main.INK, None, False, False, False

    def clear(self):
        self.cells = [[(" ", main.INK, None, False, False) for _ in range(self.cols)] for _ in range(self.rows)]

    def write(self, data):
        text = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
        text = self.APC.sub("", text)
        i = 0
        while i < len(text):
            if text[i] == "\x1b":
                m = self.CSI.match(text, i)
                if m:
                    self.csi(m.group(1), m.group(2))
                    i = m.end()
                    continue
                i += 1
                continue
            self.put(text[i])
            i += 1

    def flush(self):
        pass

    def csi(self, params, final):
        if params.startswith("?"):
            return
        nums = [int(n) if n else 0 for n in params.split(";")] if params else []
        if final == "H":
            self.r, self.c = max(0, (nums[0] if nums else 1) - 1), max(0, (nums[1] if len(nums) > 1 else 1) - 1)
        elif final == "J":
            self.clear()
        elif final == "K" and 0 <= self.r < self.rows:
            self.cells[self.r] = [(" ", main.INK, None, False, False) for _ in range(self.cols)]
        elif final == "m":
            nums = nums or [0]
            j = 0
            while j < len(nums):
                n = nums[j]
                if n == 0:
                    self.reset()
                elif n == 1:
                    self.bold = True
                elif n == 3:
                    self.ital = True
                elif n == 7:
                    self.inv = True
                elif n in (38, 48) and j + 4 < len(nums) and nums[j + 1] == 2:
                    colour = tuple(nums[j + 2:j + 5])
                    if n == 38:
                        self.fg = colour
                    else:
                        self.bg = colour
                    j += 4
                j += 1

    def put(self, ch):
        if 0 <= self.r < self.rows and 0 <= self.c < self.cols:
            fg, bg = self.fg, self.bg
            if self.inv:
                fg, bg = (bg or BG), fg
            self.cells[self.r][self.c] = (ch, fg, bg, self.bold, self.ital)
        self.c += 1


class Fonts:
    def __init__(self):
        self.regular = ImageFont.truetype(MENLO, FONT_PX, index=0)
        self.bold = ImageFont.truetype(MENLO, FONT_PX, index=1)
        self.ital = ImageFont.truetype(MENLO, FONT_PX, index=2)
        self.symbols = ImageFont.truetype(SYMBOLS, FONT_PX + 2)
        self.caption = ImageFont.truetype(MENLO, 20, index=0)
        self.small = ImageFont.truetype(MENLO, 14, index=0)
        self._has = {}

    def has(self, ch):
        """Whether Menlo draws this character itself."""
        if ch not in self._has:
            self._has[ch] = self.regular.getmask(ch).getbbox() is not None and ch not in "▰▱⏎"
        return self._has[ch]

    def pick(self, ch, bold, ital):
        if not self.has(ch):
            return self.symbols
        return self.bold if bold else self.ital if ital else self.regular


def render(screen, picture, band_top, band_rows, fonts, caption):
    W, H = COLS * CW, ROWS * CH
    im = Image.new("RGB", (W, H + CAPTION_H), BG)
    d = ImageDraw.Draw(im)
    for r, row in enumerate(screen.cells):
        y = r * CH
        for c, (ch, fg, bg, bold, ital) in enumerate(row):
            x = c * CW
            if bg:
                d.rectangle([x, y, x + CW - 1, y + CH - 1], fill=bg)
            if ch != " ":
                d.text((x + CW / 2, y + CH / 2), ch, font=fonts.pick(ch, bold, ital), fill=fg, anchor="mm")
    if picture is not None:
        im.paste(picture.resize((W, band_rows * CH), Image.Resampling.LANCZOS), (0, band_top * CH))
        for r in range(band_top, band_top + band_rows):    # the dog's words sit over the picture (z=-1)
            for c, (ch, fg, bg, bold, ital) in enumerate(screen.cells[r]):
                if ch != " ":
                    d.text((c * CW + CW / 2, r * CH + CH / 2), ch, font=fonts.pick(ch, bold, ital), fill=fg,
                           anchor="mm")
    d.rectangle([0, H, W, H + CAPTION_H], fill=(14, 14, 13))
    d.text((18, H + 12), caption, font=fonts.caption, fill=(236, 230, 218))
    d.text((18, H + 40), "Rendered from the game's own code, not a screen recording. "
                         "The dog's replies are replayed from real Claude Haiku answers.",
           font=fonts.small, fill=(120, 116, 110))
    return im


# --------------------------------------------------------------- the demo ----

class DemoMind(mind.Mind):
    """The real Mind, answering from REPLIES after the time a real call takes, on the game clock."""

    def __init__(self, memory, clock):
        super().__init__(memory, asker=lambda *a: None)
        self.state, self.clock, self.pending = "ready", clock, []
        self.own = False                 # it only answers what is said to it

    def _start(self, kind, system_text, prompt, schema):
        if kind == "chat":
            self.pending.append((self.clock() + THINK_S, kind, pick_reply(prompt)))
        else:
            self.thinking = False

    def step(self, pet, now):
        for item in [p for p in self.pending if p[0] <= now]:
            self.pending.remove(item)
            self.answers.put((item[1], item[2], None))
        super().step(pet, now)


def main_():
    home = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".demo-home")
    os.environ["MY_PET_HOME"] = home
    os.makedirs(home, exist_ok=True)
    start = time.mktime((2026, 12, 6, 14, 0, 0, 0, 0, -1))
    clock = {"t": start}

    plan = brain.load_plan(brain.PLAN_FILE)
    pet = brain.Pet("Biscuit", plan, now=start - 3 * 86400, seed=6 * 1234)
    pet.growth, pet.hunger, pet.energy, pet.happy = 32, 58, 85, 70
    pet.training = {"Sit": {"level": 2, "progress": 1}, "Spin": {"level": 1, "progress": 1}}
    pet._opened = set(pet.open_tricks())
    pet.focus = "Spin"
    pet.x, pet.act = 0.55, brain.Act("sit", start, 3.0)
    pet.tell("Biscuit sniffs around.")

    memory = mind.Memory(home)
    the_mind = DemoMind(memory, lambda: clock["t"])
    screen = Screen(COLS, ROWS)
    shot = {}

    main.term_size = lambda fd: (COLS, ROWS, COLS * 9, ROWS * 18)
    main.kitty_frame = lambda im, cols, rows, turn: (shot.__setitem__("im", im), b"")[1]
    game = main.Game(pet, memory, the_mind, screen, None, "kitty")
    game.now = lambda: clock["t"]
    game.save = lambda: None

    fonts = Fonts()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{COLS * CW}x{ROWS * CH + CAPTION_H}", "-r", str(FPS), "-i", "-",
                           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart",
                           OUT], stdin=subprocess.PIPE)
    keys, caps = sorted(KEYS), list(CAPTIONS)
    caption, jumped = "", False
    frames = int(END * FPS)
    stills = {int(s * FPS) for s in (5, 12, 19, 25, 31, 36, 44, 55, 66, 74, 92)}
    for i in range(frames):
        v = i / FPS
        if v >= NIGHT_AT and not jumped:
            clock["t"] += 9 * 3600
            pet.x, pet.act, pet.energy = 0.6, brain.Act("idle", clock["t"], 2.0), 40
            jumped = True
        while keys and keys[0][0] <= v:
            game.press(keys.pop(0)[1])
        while caps and caps[0][0] <= v:
            caption = caps.pop(0)[1]
        game.step(1 / FPS)
        game.draw()
        frame = render(screen, shot.get("im"), game.band_top, game.band, fonts, caption)
        ff.stdin.write(frame.tobytes())
        if i in stills:
            frame.save(os.path.join(home, f"still-{i // FPS:02d}.png"))
        clock["t"] += 1 / FPS
    ff.stdin.close()
    ff.wait()
    print(f"wrote {OUT}: {frames} frames, {END} s")


if __name__ == "__main__":
    main_()
