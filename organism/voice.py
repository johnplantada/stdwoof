"""What you hear of the organism: its room answering what happens in it, and the call it makes once it has a mouth.

As with the dog (mypet/sound.py) there are no sound files. Each sound is a little arithmetic, made the first time
it is wanted, and the dog's Player plays it. The fixed sounds are quiet and plain: notes struck, and breath. None of
them comes from a throat, so nothing here sounds like an animal. The call is the one sound that is the organism's
own. The voice its mouth was made with says what shape it is (a hum, a chirp, a click, a drone or a croak), how
high it is, and whether it rises or falls, and the call is built from that.

    .venv/bin/python -m organism.voice              plays every fixed sound, then every shape of call
    .venv/bin/python -m organism.voice bloom croak  plays just those
"""

import math
import random
import sys
import time

from mypet import sound
from mypet.sound import PUFF, RATE, SWELL, lay, noise, ping

from . import language as lang

FIXED = ("touch", "mote", "absorb", "gather", "bloom", "unmake", "wake")
HZ = (80.0, 900.0, 300.0)        # a call's pitch in Hz: lowest, highest, plain (as language.check_part has it)
LOUD = (0.2, 0.5)                # no sound is quieter or louder than this at its loudest
FIFTH = 1.5


# -------------------------------------------------------- the fixed sounds ----
# Each takes p, the dog's pitch for its age, because sound.make hands it to every sound. The organism has no use
# for it.

def _touch(p):
    """Something soft, pressed and let go: a low note that sags, and a smaller one that comes back up."""
    return lay((0, 1, ping(0.2, 290, 200, 5)), (0.15, 0.45, ping(0.22, 230, 300, 5)),
               (0, 0.2, noise(0.03, PUFF, 300, 1400)))


def _mote(p):
    """A mote of matter let fall into the room: one small glassy note."""
    return lay((0, 1, ping(0.22, 1320, fade=6)), (0, 0.4, ping(0.14, 1320 * FIFTH, fade=7)),
               (0, 0.2, ping(0.3, 660, fade=5)))


def _absorb(p):
    """The mote taken in: a breath drawn, then a note that drops away into it."""
    return lay((0, 0.5, noise(0.2, SWELL, 300, 1500)), (0.12, 1, ping(0.26, 440, 150, 4.5)),
               (0.4, 0.3, ping(0.14, 170, 210, 5)))


def _gather(p):
    """Matter drawn in from all round: a breath that climbs, and specks that come faster and faster."""
    rng = random.Random(7)
    breath = [(0.3 * i, level, noise(0.7, SWELL, low, high, i))
              for i, (level, low, high) in enumerate(((1, 120, 380), (0.8, 260, 800), (0.6, 550, 1700)))]
    specks = [(1.15 * (k / 12) ** 0.6, rng.uniform(0.25, 0.5), ping(0.05, 800 + 110 * k + rng.uniform(0, 300), fade=7))
              for k in range(12)]
    return lay(*breath, *specks)


def _bloom(p):
    """A making appearing: four notes, each a fifth above the last, opening upward, and a shimmer as they start."""
    return lay(*((0.075 * i, 1 - 0.17 * i, ping(0.9, 262 * FIFTH ** i, fade=4.5)) for i in range(4)),
               (0, 0.12, noise(0.25, PUFF, 2500, 7000)))


def _unmake(p):
    """A making taken back: the same notes coming down, each one sagging, and a breath let out under them."""
    return lay(*((0.11 * i, 0.7 + 0.1 * i, ping(0.45, hz, hz * 0.84, 4.5))
                 for i, hz in enumerate(262 * FIFTH ** k for k in (3, 2, 1, 0))),
               (0.3, 0.35, noise(0.6, SWELL, 150, 700)))


def _wake(p):
    """Coming out of rest: a breath, and two low notes, the second higher and longer."""
    return lay((0, 0.35, noise(0.5, SWELL, 250, 1100)), (0.1, 0.7, ping(0.45, 175, 196, 4)),
               (0.38, 1, ping(0.75, 262, 294, 4)))


# how each fixed sound is made, and how loud it is at its loudest (0-1), as sound.SOUNDS has them
HOW = {"touch": (_touch, 0.28), "mote": (_mote, 0.2), "absorb": (_absorb, 0.26), "gather": (_gather, 0.2),
       "bloom": (_bloom, 0.35), "unmake": (_unmake, 0.3), "wake": (_wake, 0.25)}


def register():
    """Put the fixed sounds among the dog's, as org-<name>, so a Player can make them. Doing it again changes
    nothing."""
    for name, how in HOW.items():
        sound.SOUNDS[f"org-{name}"] = how


# ---------------------------------------------------------------- its call ----
# Each shape takes the pitch its call is centred on (Hz) and its slide (-1 falling to 1 rising).

def _ends(pitch, slide, octaves=1.0):
    """Where a call starts and ends in pitch: so many octaves apart at the fullest slide, with its own pitch half
    way."""
    half = 2 ** (slide * octaves / 2)
    return pitch / half, pitch * half


def _rattle(samples, hz):
    """A sound broken into beats, so many a second, nearly silent between them."""
    return [v * (0.1 + 0.9 * max(0.0, math.sin(2 * math.pi * hz * i / RATE)) ** 1.5) for i, v in enumerate(samples)]


def _hum(pitch, slide):
    """A closed sound: one soft note, nearly pure, that comes and goes."""
    lo, hi = _ends(pitch, slide)
    return sound.voice(0.7, ((0, lo), (0.5, pitch), (1, hi)), SWELL, ((0, 1.2 * pitch, 1.0), (480, 260, 0.3)),
                       breath=0.02)


def _chirp(pitch, slide):
    """Three quick bright notes, each flicking upward. A slide moves each note on from the last, and tips the
    flick the same way."""
    lo, hi = _ends(pitch, slide)
    tip = 2 ** (slide / 4)
    return lay(*((0.13 * i, 1 - 0.12 * i,
                  sound.voice(0.1, ((0, hz * 0.8 / tip), (0.5, hz * 1.25), (1, hz * 1.12 * tip)), PUFF,
                              ((2.5 * hz, 1.5 * hz, 1.0), (hz, 0.6 * hz, 0.5)), breath=0.04, seed=i + 1))
                 for i, hz in enumerate((lo, pitch, hi))))


def _click(pitch, slide):
    """Four knocks with no note held: three close together and one after. Each is struck an octave above the
    call's pitch, where a knock can be heard to have one."""
    lo, hi = _ends(pitch, slide)
    bend, parts = 1 + 0.15 * slide, []
    for i, at in enumerate((0, 0.075, 0.15, 0.31)):
        hz = 2 * lo * (hi / lo) ** (i / 3)
        parts += [(at, 1, ping(0.05, hz / bend, hz * bend, 6)), (at, 0.35, ping(0.03, 2 * hz / bend, 2 * hz * bend, 7)),
                  (at, 0.5, noise(0.012, PUFF, 1500, 6000, i))]
    return lay(*parts)


def _drone(pitch, slide):
    """A long steady note with a slow beat in it: two buzzing notes a little apart. It is long, so it drifts
    three quarters as far as the other calls slide."""
    lo, hi = _ends(pitch, slide, 0.75)
    throat = ((2 * pitch, 1.5 * pitch, 0.7), (4 * pitch, 2 * pitch, 0.25), (700, 400, 0.4))
    loud = ((0, 0), (0.2, 1), (0.8, 1), (1, 0))
    return lay(*((0, 1, sound.voice(1.8, ((0, lo + apart), (0.5, pitch + apart), (1, hi + apart)), loud, throat,
                                    breath=0.03, rough=0.004, seed=seed))
                 for apart, seed in ((0, 1), (2 + 0.002 * pitch, 2))))


def _croak(pitch, slide):
    """Two rough bursts that rattle, the second longer."""
    lo, hi = _ends(pitch, slide)
    throat = ((2.2 * pitch, 1.5 * pitch, 1.0), (1100, 500, 0.5))
    return lay(*((at, level, _rattle(sound.voice(seconds, ((0, a), (1, b)), SWELL, throat, breath=0.3, rough=0.12,
                                                 seed=seed), 31))
                 for at, level, seconds, a, b, seed in ((0, 0.8, 0.22, lo, pitch, 1), (0.3, 1, 0.34, pitch, hi, 2))))


# how each shape of call is made, and how loud it is at its loudest before its pitch is allowed for
# (a held note carries far more than a knock as loud at its loudest, so the hum is set lowest)
SHAPES = {"hum": (_hum, 0.22), "chirp": (_chirp, 0.3), "click": (_click, 0.4), "drone": (_drone, 0.26),
          "croak": (_croak, 0.4)}


def _number(value, lowest, highest, plain):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return plain
    return max(lowest, min(highest, v)) if math.isfinite(v) else plain


def _voice(voice):
    """A voice made safe to build a call from: a shape there is, a whole pitch, and a slide to two places."""
    v = voice if isinstance(voice, dict) else {}
    shape = v.get("shape")
    return (shape if isinstance(shape, str) and shape in SHAPES else lang.VOICES[0],
            round(_number(v.get("pitch"), *HZ)), round(_number(v.get("slide"), -1.0, 1.0, 0.0), 2) + 0.0)


def _loud(shape, pitch):
    """How loud a call is at its loudest: a low call is made louder than a high one, since a low note is harder to
    hear (a quarter louder at the lowest pitch, a fifth quieter at the highest)."""
    tilt = 1.25 - 0.45 * math.log(pitch / HZ[0]) / math.log(HZ[1] / HZ[0])
    return round(max(LOUD[0], min(LOUD[1], SHAPES[shape][1] * tilt)), 2)


def call_name(voice):
    """The name of the organism's call among the sounds, for the voice its mouth has ({"shape", "pitch", "slide"}).
    The first time a voice is named its call is put there; the same voice always has the same name."""
    shape, pitch, slide = _voice(voice)
    name = f"org-call-{shape}-{pitch}-{slide:g}"
    if name not in sound.SOUNDS:
        how = SHAPES[shape][0]
        sound.SOUNDS[name] = (lambda p: how(pitch, slide), _loud(shape, pitch))
    return name


def play(player, event, voice=None):
    """Play what an event sounds like: one of FIXED, or "call" in this voice. With no player, an event there is
    not, or a call with no voice, nothing is heard; nothing here can stop the game."""
    if player is None:
        return
    try:
        if event == "call":
            if not voice:
                return
            name = call_name(voice)
        elif event in HOW:
            register()
            name = f"org-{event}"
        else:
            return
        player.play(name)
    except Exception:                         # a sound is never worth a crash
        pass


if __name__ == "__main__":
    player = sound.Player()
    if player.why:
        sys.exit(f"No sound: {player.why}.")
    register()
    names = []
    for wanted in sys.argv[1:] or FIXED + tuple(SHAPES):
        if wanted in HOW:
            names.append(f"org-{wanted}")
        elif wanted in SHAPES:                # a shape is heard three ways: low and falling, plain, high and rising
            names += [call_name({"shape": wanted, "pitch": pitch, "slide": slide})
                      for pitch, slide in ((150, -0.6), (300, 0), (600, 0.6))]
        else:
            sys.exit(f"There is no {wanted}. There are: {', '.join(FIXED + tuple(SHAPES))}.")
    for name in names:
        print(name)
        player.play(name)
        time.sleep(len(sound.make(name)) / RATE + 0.6)
    player.close()
