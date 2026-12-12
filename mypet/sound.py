"""What you hear: the dog's voice, its bowl, its toys and the park.

There are no sound files. Each sound is made here with a little arithmetic the first time it is wanted
(a bark is a buzz that slides up and down in pitch through a throat, a crunch is bursts of noise) and
kept as a WAV in a temporary folder while the game runs. The player the machine already has plays it:
afplay on a Mac, paplay, pw-play or aplay on Linux.

Ears watches the dog once a frame and says what there is to hear. It only looks: the dog does not know
it is heard, and nothing here changes what it does. Player makes and plays the sounds on a thread of its
own, so the picture never waits. A sound that cannot be played is dropped without a word.

    .venv/bin/python -m mypet.sound            plays every sound, with its name
    .venv/bin/python -m mypet.sound bark howl  plays just those
"""

import array
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

from . import brain
from .acts import Do

RATE = 22050
VOICES = 4                # most sounds at once; one more than this is dropped
AGAIN_S = 0.12            # real seconds before the same sound may start again
PLAYERS = (("afplay",), ("paplay",), ("pw-play",), ("aplay", "-q"))
PITCH = (1.6, 1.25, 1.0)  # how high its voice is: puppy, young dog, grown dog


# ------------------------------------------------------------- making sounds ----

def curve(points, u):
    """The height at u (0-1) of a line through points (u, height)."""
    for (a, x), (b, y) in zip(points, points[1:]):
        if u <= b:
            return x + (y - x) * max(0.0, u - a) / (b - a)
    return points[-1][1]


def voice(seconds, pitch, loud, throat, breath=0.0, rough=0.0, seed=1):
    """A sound from a throat: harmonics of a pitch that moves (pitch, in Hz), strongest near the
    throat's own notes (throat: (Hz, width, strength)), with some breath in it. rough shakes the pitch."""
    rng = random.Random(seed)
    n = int(seconds * RATE)
    out, turn, air, shake = [0.0] * n, 0.0, 0.0, 0.0
    gains = []
    for i in range(n):
        u = i / n
        if i % 64 == 0:                       # the slow parts need working out only now and then
            hz, level = curve(pitch, u), curve(loud, u)
            shake = rng.uniform(-rough, rough)
            gains = [(k, sum(s * math.exp(-((k * hz - f) / w) ** 2) for f, w, s in throat) + 0.25 / k)
                     for k in range(1, 15) if k * hz < RATE * 0.42]
        turn += 2 * math.pi * hz * (1 + shake) / RATE
        air += 0.35 * (rng.uniform(-1, 1) - air)
        out[i] = level * (sum(g * math.sin(k * turn) for k, g in gains) + breath * air * 3)
    return out


def noise(seconds, loud, low, high, seed=1):
    """Breath: noise between two pitches (Hz), as loud as the curve says."""
    rng = random.Random(seed)
    a, b = (1 - math.exp(-2 * math.pi * f / RATE) for f in (high, low))
    n = int(seconds * RATE)
    out, x, y, under = [0.0] * n, 0.0, 0.0, 0.0
    for i in range(n):
        x += a * (rng.uniform(-1, 1) - x)
        y += a * (x - y)
        under += b * (y - under)
        out[i] = (y - under) * curve(loud, i / n)
    return out


def ping(seconds, hz, to=None, fade=5.0):
    """A thing struck: a note that slides from hz to to and dies away."""
    to = hz if to is None else to
    n, turn, out = int(seconds * RATE), 0.0, []
    for i in range(n):
        u = i / n
        turn += 2 * math.pi * (hz + (to - hz) * u) / RATE
        out.append(math.sin(turn) * math.exp(-fade * u) * min(1.0, i / 40))
    return out


def lay(*parts):
    """Parts laid over each other: (when it starts, how loud, samples)."""
    out = [0.0] * max(int(at * RATE) + len(s) for at, _, s in parts)
    for at, level, s in parts:
        j = int(at * RATE)
        for i, v in enumerate(s):
            out[i + j] += v * level
    return out


PUFF = ((0, 0), (0.15, 1), (0.45, 0.6), (1, 0))      # a burst that starts fast and dies away
SWELL = ((0, 0), (0.3, 1), (0.7, 0.9), (1, 0))       # one that comes and goes


def _bark(p, seed=1, seconds=0.2):
    return voice(seconds, ((0, 210 * p), (0.25, 430 * p), (1, 190 * p)), ((0, 0), (0.08, 1), (0.5, 0.8), (1, 0)),
                 ((650 * p, 350, 1.0), (1400 * p, 500, 0.6)), breath=0.35, rough=0.06, seed=seed)


def _yips(p):
    return lay((0, 0.8, _bark(p * 1.25, 2, 0.13)), (0.24, 1, _bark(p * 1.35, 3, 0.13)))


def _whine(p):
    return voice(0.75, ((0, 520 * p), (0.3, 760 * p), (0.6, 700 * p), (1, 480 * p)), SWELL,
                 ((900 * p, 400, 0.5),), breath=0.05, rough=0.012)


def _whimper(p):
    return lay(*((at, level, voice(0.2, ((0, 700 * p), (1, 480 * p)), PUFF, ((900 * p, 400, 0.4),), breath=0.08))
                 for at, level in ((0, 1), (0.28, 0.7), (0.52, 0.5))))


def _huh(p):
    return voice(0.3, ((0, 330 * p), (0.4, 350 * p), (1, 620 * p)), SWELL, ((700 * p, 300, 0.5),), breath=0.1)


def _growl(p):
    return voice(0.9, ((0, 85 * p), (0.5, 100 * p), (1, 80 * p)), SWELL, ((450, 300, 1.0),), breath=0.3, rough=0.25)


def _howl(p):
    return voice(1.9, ((0, 260 * p), (0.25, 500 * p), (0.7, 480 * p), (1, 300 * p)), SWELL,
                 ((600 * p, 300, 0.6),), breath=0.06, rough=0.01)


def _yawn(p):
    return voice(1.1, ((0, 420 * p), (0.3, 620 * p), (1, 210 * p)), SWELL, ((800 * p, 400, 0.4),), breath=0.3)


def _snore(p):
    n = noise(1.1, SWELL, 120, 900)
    rattle = [v * (0.45 + 0.55 * math.sin(2 * math.pi * 27 * i / RATE)) for i, v in enumerate(n)]
    return lay((0, 1, rattle), (1.4, 0.45, noise(0.9, PUFF, 300, 1800, 2)))


def _pant(p):
    return lay(*((i * 0.2, 1 if i % 2 else 0.6, noise(0.16, SWELL, 700 + 300 * (i % 2), 3500, i)) for i in range(8)))


def _sniff(p):
    return lay(*((i * 0.17, 1, noise(0.11, SWELL, 1500, 5000, i)) for i in range(3)))


def _crunch(p):
    return lay(*((at + j * 0.03, 1 - j * 0.2, noise(0.05, PUFF, 900, 4500, 10 * i + j))
                 for i, at in enumerate((0, 0.36, 0.7)) for j in range(4)))


def _lap(p):
    return lay(*((i * 0.24, 1, ping(0.07, 420, 900, 4)) for i in range(4)),
               *((i * 0.24, 0.8, noise(0.08, PUFF, 800, 3000, i)) for i in range(4)))


def _pour(p):
    rng = random.Random(5)
    return lay(*((rng.uniform(0, 0.8) ** 1.1, rng.uniform(0.3, 1), ping(0.05, rng.uniform(1300, 3200), fade=7))
                 for _ in range(55)))


def _bounce(p):
    return lay((0, 1, ping(0.14, 210, 95, 4)), (0, 0.5, noise(0.02, PUFF, 500, 3000)))


def _squeak(p):
    """The duck: in as it is bitten, out as it is let go. It is the same duck however big the dog is."""
    return lay((0, 1, voice(0.13, ((0, 900), (0.5, 1750), (1, 1500)), PUFF, ((1800, 900, 1.0),), breath=0.1)),
               (0.17, 0.5, voice(0.12, ((0, 1500), (1, 1050)), PUFF, ((1500, 800, 0.8),), breath=0.2, seed=2)))


def _gnaw(p):
    """Teeth on bone: a dull knock, and a scrape after it."""
    return lay((0, 1, ping(0.05, 900, 600, 6)), (0.02, 0.9, noise(0.13, PUFF, 500, 2200)),
               (0.2, 0.5, noise(0.14, SWELL, 700, 2600, 2)))


def _dig(p):
    """One paw and then the other through the soil."""
    return lay(*((i * math.pi / 16, 1 - 0.15 * (i % 2), noise(0.13, PUFF, 250, 1700, i)) for i in range(4)))


def _rustle(p):
    return lay(*((at, level, noise(0.3, SWELL, 1200, 4200, i)) for i, (at, level) in enumerate(((0, 0.7), (0.22, 1), (0.5, 0.5)))))


def _box(p):
    """Claws and a shoulder against cardboard."""
    return lay((0, 0.8, ping(0.08, 170, 120, 5)), (0.02, 1, noise(0.25, PUFF, 200, 1300)), (0.26, 0.6, noise(0.2, SWELL, 300, 1600, 2)))


def _click(p):
    return lay((0, 1, ping(0.03, 2300, 1700, 8)), (0.05, 0.6, ping(0.03, 1500, 1200, 8)))


def _thud(p):
    """Something soft dropped on the floor."""
    return lay((0, 1, ping(0.12, 130, 70, 6)), (0, 0.6, noise(0.07, PUFF, 150, 900)))


def _thump(p):
    """Its tail against the floor."""
    return lay(*((at, level, ping(0.1, 230, 130, 6)) for at, level in ((0, 1), (0.19, 0.8), (0.38, 0.9), (0.57, 0.6))))


def _birds(p):
    rng = random.Random(9)
    parts, at = [], 0.0
    for _ in range(4):
        hz = rng.uniform(2600, 4200)
        for k in range(rng.randint(2, 4)):
            parts.append((at + k * 0.11, 1, ping(0.09, hz, hz * rng.uniform(0.75, 1.25), 3)))
        at += rng.uniform(0.6, 0.95)
    return lay(*parts)


# how each sound is made, and how loud it is at its loudest (0-1): all of them soft, the bark the least
SOUNDS = {
    "bark": (_bark, 0.5), "yips": (_yips, 0.4), "whine": (_whine, 0.22), "whimper": (_whimper, 0.2),
    "huh": (_huh, 0.2), "growl": (_growl, 0.3), "howl": (_howl, 0.35), "yawn": (_yawn, 0.25),
    "snore": (_snore, 0.2), "pant": (_pant, 0.2), "sniff": (_sniff, 0.14), "crunch": (_crunch, 0.25),
    "lap": (_lap, 0.15), "pour": (_pour, 0.22), "bounce-hard": (_bounce, 0.4), "bounce": (_bounce, 0.24),
    "bounce-soft": (_bounce, 0.1), "thump": (_thump, 0.4), "birds": (_birds, 0.12),
    "squeak": (_squeak, 0.2), "gnaw": (_gnaw, 0.2), "dig": (_dig, 0.2), "rustle": (_rustle, 0.12),
    "box": (_box, 0.2), "click": (_click, 0.2), "thud": (_thud, 0.35), "thud-soft": (_thud, 0.15),
}


def make(name, stage=2):
    """A sound as 16-bit samples, for a dog at this stage."""
    how, peak = SOUNDS[name]
    raw = how(PITCH[stage])
    k = peak * 32767 / (max(abs(v) for v in raw) or 1.0)
    return array.array("h", (int(v * k) for v in raw))


def write(path, samples):
    if sys.byteorder == "big":
        samples = samples[:]
        samples.byteswap()
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(samples.tobytes())


# ------------------------------------------------------------ playing sounds ----

class Player:
    """Plays sounds by name on a thread of its own. why says why it cannot, or is empty."""

    def __init__(self, env=None, find=shutil.which, spawn=subprocess.Popen):
        env = os.environ if env is None else env
        self.cmd = next(([find(c[0]), *c[1:]] for c in PLAYERS if find(c[0])), None)
        self.why = "" if self.cmd else "no sound player found"
        if env.get("SSH_CONNECTION"):         # it would play in the room the other machine is in
            self.cmd, self.why = None, "you are here over ssh"
        self.spawn = spawn
        self.jobs = queue.PriorityQueue()     # (what goes first, its number, sound, stage, hushes so far)
        self.asked = 0
        self.playing = []
        self.hushes = 0                       # a sound asked for before the last hush is not played
        self.lock = threading.Lock()          # over playing and hushes
        self.last = {}                        # sound -> when it was last asked for
        self.thread = None

    def play(self, name, stage=2):
        t = time.monotonic()
        if t - self.last.get(name, -9.0) >= AGAIN_S:
            self.last[name] = t
            self._ask(0, name, stage)

    def ready(self, stage):
        """Make every sound for a dog at this stage, behind anything waiting to be heard, so the first
        bark is not late."""
        for name in SOUNDS:
            self._ask(1, name, stage)

    def _ask(self, order, name, stage):
        if not self.cmd:
            return
        if self.thread is None:
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
        self.asked += 1
        self.jobs.put((order, self.asked, name, stage, self.hushes))

    def _run(self):
        made = {}
        try:
            with tempfile.TemporaryDirectory(prefix="my-pet-sound-", ignore_cleanup_errors=True) as d:
                while True:
                    order, _, name, stage, hushes = self.jobs.get()
                    if name is None:
                        return
                    path = made.get((name, stage))
                    if path is None:
                        path = made[name, stage] = os.path.join(d, f"{name}-{stage}.wav")
                        write(path, make(name, stage))
                    if order == 0:
                        self._start(path, hushes)
        except OSError:                       # no room to keep it, or the player would not start
            self.cmd, self.why = None, "the sound would not play"

    def _start(self, path, hushes):
        with self.lock:
            self.playing = [c for c in self.playing if c.poll() is None]
            if hushes == self.hushes and len(self.playing) < VOICES:
                self.playing.append(self.spawn([*self.cmd, path], stdin=subprocess.DEVNULL,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

    def hush(self):
        """Stop what is playing, and drop what is waiting to."""
        with self.lock:
            self.hushes += 1
            for c in self.playing:
                if c.poll() is None:
                    c.terminate()

    def close(self):
        self.hush()
        if self.thread:
            self.jobs.put((-1, 0, None, 0, 0))
            self.thread.join(2)


# ------------------------------------------------------------ what there is to hear ----

# what the dog says in its bubble -> the sound of it. The first word found wins, so the things it taught
# itself, whose sounds Claude wrote ("awoo!", "*happy bark*"), are heard too when they are a sound it has.
SAID = (("howl", "howl"), ("awoo", "howl"), ("growl", "growl"), ("grr", "growl"), ("whimper", "whimper"),
        ("ears back", "whimper"), ("whine", "whine"), ("snore", "snore"), ("zzz", "snore"), ("yawn", "yawn"),
        ("pant", "pant"), ("crunch", "crunch"), ("munch", "crunch"), ("sniff", "sniff"), ("snuf", "sniff"),
        ("yip", "yips"), ("yap", "yips"), ("bounces", "yips"), ("!!!", "yips"), ("woof", "bark"), ("bark", "bark"),
        ("arf", "bark"), ("ruff", "bark"), ("bork", "bark"), ("wag", "thump"), ("♥", "thump"))

BARKS_AT = (1 / 6, 5 / 6)     # how far into the speak trick its mouth opens widest (dog.move)

# act -> (sound, first heard so many seconds in, then every so many, for so many seconds). It snores only
# as it drops off, not all night.
WHILE = {
    "eat": ("crunch", 0.2, 1.3, 5.2),
    "sneak": ("lap", 0.4, 1.6, 3.2),
    "sniff": ("sniff", 0.2, 2.2, 3.0),
    "sleep": ("snore", 3.0, 5.0, 30.0),
    "walk": ("birds", 1.0, 5.0, 14.0),
    # with the things in the room (things.py), in step with dog.thing_pose. Shaking the rope starts with a
    # growl from its bubble.
    "use-squeak": ("squeak", 0.1, 2 * math.pi / 9, 3.0),
    "use-chew": ("gnaw", 0.8, 2 * math.pi / 8, 8.6),
    "use-drink": ("lap", 0.1, 4 * math.pi / 13, 3.2),
    "use-shake": ("growl", 1.5, 9.0, 3.0),
    "use-snuggle": ("rustle", 0.2, 0.9, 1.8),
    "use-hide": ("box", 0.1, 2.8, 8.0),
    "use-dig": ("dig", 0.1, math.pi / 4, 3.2),
}


def said(words):
    """The sound of the words in a bubble, or None."""
    if words == "?":
        return "huh"
    low = words.lower()
    return next((s for w, s in SAID if w in low), None)


class Ears:
    """Watches the dog from frame to frame, and hears what is new."""

    def __init__(self):
        self.act = self.bubble = self.ball = None
        self.age = 0.0                        # how far into the act it was last time
        self.bounces = 0
        self.flying, self.falls = None, 0     # the toy in the air, and how often it has come down
        self.lamp = False                     # how the dog left the lamp. False: not looked yet

    def hear(self, p, now):
        """The sounds that began since the last call."""
        out = []
        fresh = p.act is not self.act
        was, age = (-1.0 if fresh else self.age), p.act.age(now)
        self.act, self.age = p.act, age
        speaking = p.act.name == Do.TRICK and p.act.data["move"] == "speak" and p.act.data["how"] != "fumble"

        b = p.bubble
        if b is not self.bubble and (not b or now >= b[1]):      # a bubble can be set to start a little later
            self.bubble = b
            if b and not b[3] and not speaking:                  # a thought is not heard
                out.append(said(b[0]))

        if speaking:
            full = brain.MOVES["speak"] * (1.4 if p.act.data["how"] == "slow" else 1.0)
            if any(was < full * u <= age for u in BARKS_AT):
                out.append("bark")
        elif p.act.name == Do.GO_EAT and fresh and p.act.data.get("fill") is not None:
            out.append("pour")
        doing = f"use-{p.act.data['step']['do']}" if p.act.name == Do.USE else p.act.name
        if doing in WHILE:
            name, first, every, until = WHILE[doing]
            if age >= first and age < until and (was < first or (age - first) // every > (was - first) // every):
                out.append(name)

        ball = p.ball
        if ball is not self.ball:
            self.ball, self.bounces = ball, 0
        if ball is not None and ball.bounces > self.bounces:
            self.bounces = ball.bounces
            out.append("bounce-hard" if ball.squash > 0.9 else "bounce" if ball.squash > 0.45 else "bounce-soft")

        flying = p.house.flying               # a toy it tossed: the duck squeaks as it lands, and bounces
        if flying is not self.flying:
            self.flying, self.falls = flying, 0
        if flying and flying[1].bounces > self.falls:
            if flying[0] == "duck":
                out.append("bounce-soft" if self.falls else "squeak")
            else:
                out.append("thud-soft" if self.falls else "thud")
            self.falls = flying[1].bounces
        if p.house.lamp != self.lamp:         # it pulled the cord
            if self.lamp is not False:
                out.append("click")
            self.lamp = p.house.lamp
        return [s for s in out if s]


if __name__ == "__main__":
    player = Player()
    if player.why:
        sys.exit(f"No sound: {player.why}.")
    for wanted in sys.argv[1:] or SOUNDS:
        if wanted not in SOUNDS:
            sys.exit(f"There is no {wanted}. There are: {', '.join(SOUNDS)}.")
        for which in (0, 2) if SOUNDS[wanted][0] in (_bark, _yips, _whine, _howl) else (2,):
            print(wanted, "(puppy)" if which == 0 else "")
            player.play(wanted, which)
            time.sleep(len(make(wanted, which)) / RATE + 0.6)
    player.close()
