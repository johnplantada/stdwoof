"""Tests for what the organism sounds like. Run: .venv/bin/python -m unittest discover tests

Nothing here is played: sounds are made as samples and measured, and the player is a stand-in.
"""

import itertools
import time
import unittest
from unittest import mock

from mypet import sound
from organism import instinct, voice
from organism import language as lang

PITCHES = (80, 300, 900)
SLIDES = (-1, 0, 1)


def samples(name):
    """A sound as numbers from -1 to 1."""
    return [v / 32767 for v in sound.make(name)]


def call(shape, pitch=300, slide=0):
    return samples(voice.call_name({"shape": shape, "pitch": pitch, "slide": slide}))


def loud(s, window=0.01):
    """For each hundredth of a second of a sound, whether there is something to hear in it."""
    w = int(window * sound.RATE)
    most = [max(map(abs, s[i:i + w])) for i in range(0, len(s), w)]
    return [v >= 0.2 * max(most) for v in most]


def bursts(s):
    """How many times a sound starts up out of quiet."""
    heard = loud(s)
    return sum(1 for was, now in zip([False] + heard, heard) if now and not was)


def held(s):
    """How much of a sound's length there is something to hear."""
    heard = loud(s)
    return sum(heard) / len(heard)


def pitch(s, at, window=0.06):
    """The note heard about `at` seconds into a sound, in Hz: how often it repeats itself there. 0 if it does not."""
    mid, half = int(at * sound.RATE), int(window * sound.RATE / 2)
    x = s[max(0, mid - half):mid + half]
    power = sum(v * v for v in x) or 1.0
    best, gap = 0.3, 0
    for lag in range(sound.RATE // 1600, sound.RATE // 100):
        like = 2 * sum(x[i] * x[i + lag] for i in range(0, len(x) - lag, 2)) / power
        if like > best * 1.05:                # a longer gap must be clearly better: twice the gap repeats too
            best, gap = like, lag
    return sound.RATE / gap if gap else 0.0


# where in each shape of call to listen for its note, in seconds: for how long, and in its middle, near its start
# and near its end (a chirp, a click and a croak are in pieces, so those are in their middle, first and last piece)
LISTEN = {"hum": (0.06, 0.35, 0.2, 0.5), "chirp": (0.04, 0.2, 0.07, 0.33), "click": (0.045, 0.1, 0.025, 0.335),
          "drone": (0.06, 0.9, 0.45, 1.35), "croak": (0.04, 0.47, 0.11, 0.47)}


class Voice(unittest.TestCase):
    """The fixed sounds, the organism's call, and playing them through a stand-in player."""

    def setUp(self):
        patch = mock.patch.dict(sound.SOUNDS)          # the dog's sounds are left as they were found
        patch.start()
        self.addCleanup(patch.stop)

    def meets_the_contract(self, name):
        """What sound.py asks of every sound: as loud as it says and no louder, quiet at its end, and short."""
        peak = sound.SOUNDS[name][1]
        s = sound.make(name)
        self.assertGreaterEqual(peak, 0.2, name)
        self.assertLessEqual(peak, 0.5, name)
        self.assertAlmostEqual(max(map(abs, s)) / 32767, peak, places=2, msg=name)
        self.assertLess(max(map(abs, s[-5:])) / 32767, 0.05, name)     # no click at the end
        self.assertLess(len(s) / sound.RATE, 3.0, name)
        self.assertGreater(len(s) / sound.RATE, 0.1, name)
        return s

    def test_the_fixed_sounds_are_the_ones_agreed(self):
        self.assertEqual(voice.FIXED, ("touch", "mote", "absorb", "gather", "bloom", "unmake", "wake"))
        self.assertEqual(set(voice.HOW), set(voice.FIXED))
        self.assertEqual(set(voice.SHAPES), set(lang.VOICES))

    def test_register_puts_the_fixed_sounds_among_the_dogs_once(self):
        before = dict(sound.SOUNDS)
        voice.register()
        once = dict(sound.SOUNDS)
        voice.register()
        self.assertEqual(sound.SOUNDS, once)
        self.assertEqual(set(once) - set(before), {f"org-{n}" for n in voice.FIXED})
        self.assertEqual({k: once[k] for k in before}, before)          # none of the dog's was touched

    def test_every_fixed_sound_is_made_soft_and_ends_quietly(self):
        voice.register()
        made = [tuple(self.meets_the_contract(f"org-{n}")) for n in voice.FIXED]
        self.assertEqual(len(set(made)), len(voice.FIXED))               # no two are the same sound

    def test_a_fixed_sound_does_not_change_with_the_dogs_age(self):
        voice.register()
        self.assertEqual(sound.make("org-touch", 0), sound.make("org-touch", 2))

    def test_every_shape_of_call_at_every_pitch_and_slide_is_made_soft_and_ends_quietly(self):
        for shape, pitch, slide in itertools.product(lang.VOICES, PITCHES, SLIDES):
            name = voice.call_name({"shape": shape, "pitch": pitch, "slide": slide})
            self.assertEqual(name, f"org-call-{shape}-{pitch}-{slide}")
            self.meets_the_contract(name)

    def test_no_call_is_too_loud_or_too_quiet_at_any_pitch(self):
        for shape, pitch in itertools.product(lang.VOICES, range(80, 901, 20)):
            peak = sound.SOUNDS[voice.call_name({"shape": shape, "pitch": pitch, "slide": 0})][1]
            self.assertTrue(0.2 <= peak <= 0.5, (shape, pitch, peak))
        low, high = (sound.SOUNDS[voice.call_name({"shape": "croak", "pitch": p, "slide": 0})][1] for p in (80, 900))
        self.assertGreater(low, high)                                    # a low call is given more

    def test_a_call_has_one_name_and_each_voice_its_own(self):
        v = {"shape": "chirp", "pitch": 440, "slide": 0.25}
        name = voice.call_name(v)
        self.assertEqual(name, "org-call-chirp-440-0.25")
        how = sound.SOUNDS[name]
        size = len(sound.SOUNDS)
        self.assertEqual(voice.call_name(dict(v)), name)
        self.assertIs(sound.SOUNDS[name], how)                           # put there once
        self.assertEqual(len(sound.SOUNDS), size)
        others = [dict(v, shape="hum"), dict(v, pitch=441), dict(v, slide=0.26), dict(v, slide=-0.25)]
        names = {voice.call_name(o) for o in others} | {name}
        self.assertEqual(len(names), 5)
        self.assertTrue(all(n.startswith("org-call-") for n in names))
        self.assertEqual(len({tuple(sound.make(n)) for n in names}), 5)  # and each is a sound of its own

    def test_a_voice_that_makes_no_sense_still_has_a_call(self):
        plain = voice.call_name({"shape": "hum", "pitch": 300, "slide": 0})
        self.assertEqual(plain, "org-call-hum-300-0")
        for odd in (None, {}, "hum", {"shape": ["hum"], "pitch": "high", "slide": None},
                    {"shape": "bark", "pitch": float("nan"), "slide": float("inf")}, {"slide": -0.001}):
            self.assertEqual(voice.call_name(odd), plain, odd)
        self.assertEqual(voice.call_name({"shape": "drone", "pitch": 5000, "slide": -7}), "org-call-drone-900--1")
        self.assertEqual(voice.call_name({"shape": "click", "pitch": 3, "slide": 0.999}), "org-call-click-80-1")

    def test_every_voice_a_mouth_can_be_given_has_a_call(self):
        for seed in range(30):
            mouth = instinct.creature(seed, kinds=["mouth"])["parts"][0]
            v = lang.voice_of([mouth])
            name = voice.call_name(v)
            self.assertEqual(name, f"org-call-{v['shape']}-{v['pitch']}-{v['slide']:g}")
            self.assertIn(name, sound.SOUNDS)

    def test_the_five_shapes_are_plainly_different(self):
        made = {shape: call(shape) for shape in lang.VOICES}
        seconds = {shape: len(s) / sound.RATE for shape, s in made.items()}
        starts = {shape: bursts(s) for shape, s in made.items()}
        self.assertEqual((starts["hum"], starts["chirp"], starts["click"], starts["drone"]), (1, 3, 4, 1))
        self.assertGreaterEqual(starts["croak"], 8)                      # it rattles
        self.assertGreater(seconds["drone"], 2 * seconds["hum"])         # the drone goes on; the hum is one breath
        self.assertLess(max(seconds["chirp"], seconds["click"]), 0.6 * seconds["hum"])
        # a click is knocks with nothing held between them; a chirp's notes are sung, and a hum hardly stops
        self.assertLess(held(made["click"]), 0.3)
        self.assertGreater(held(made["chirp"]), 0.5)
        self.assertGreater(min(held(made["hum"]), held(made["drone"])), 0.75)

    def test_a_higher_pitch_is_heard(self):
        for shape in lang.VOICES:
            window, middle = LISTEN[shape][:2]
            low, mid, high = (pitch(call(shape, p), middle, window) for p in (150, 300, 600))
            for a, b in ((low, mid), (mid, high)):                       # an octave on the dial is an octave heard
                self.assertTrue(a and 1.7 < b / a < 2.3, (shape, low, mid, high))

    def test_a_slide_is_heard_rising_or_falling(self):
        for shape in lang.VOICES:
            for slide, rises in ((0.5, True), (1, True), (-0.5, False), (-1, False)):
                s = call(shape, 300, slide)
                window = LISTEN[shape][0]
                first, last = (pitch(s, at, window) for at in LISTEN[shape][2:])
                self.assertTrue(first and last, (shape, slide, first, last))
                moved = last / first if rises else first / last
                self.assertGreater(moved, 1.12, (shape, slide, first, last))     # by two semitones or more

    def test_play_with_no_player_does_nothing(self):
        before = dict(sound.SOUNDS)
        self.assertIsNone(voice.play(None, "bloom"))
        self.assertIsNone(voice.play(None, "call", {"shape": "hum", "pitch": 300, "slide": 0}))
        self.assertEqual(sound.SOUNDS, before)

    def test_play_asks_the_player_for_the_sound_by_name(self):
        player = mock.Mock()
        for event in voice.FIXED:
            voice.play(player, event)
        v = {"shape": "croak", "pitch": 120, "slide": -0.5}
        voice.play(player, "call", v)
        voice.play(player, "call", voice=v)
        asked = [c.args[0] for c in player.play.call_args_list]
        self.assertEqual(asked, [f"org-{e}" for e in voice.FIXED] + ["org-call-croak-120--0.5"] * 2)
        self.assertTrue(all(name in sound.SOUNDS for name in asked))     # the player can make every one

    def test_play_never_raises_and_plays_nothing_it_does_not_know(self):
        player = mock.Mock()
        for event, v in (("call", None), ("call", {}), ("bark", None), ("", None), (None, None), (["touch"], None),
                         (7, {"shape": "hum"})):
            voice.play(player, event, v)
        player.play.assert_not_called()
        broken = mock.Mock()
        broken.play.side_effect = OSError("no room")
        voice.play(broken, "touch")
        voice.play(broken, "call", {"shape": "click", "pitch": 500, "slide": 0})
        voice.play(object(), "touch")                                    # not a player at all
        self.assertEqual(broken.play.call_count, 2)

    def test_the_dogs_player_makes_and_plays_them(self):
        started = []

        def spawn(cmd, **_):
            with open(cmd[-1], "rb") as f:
                started.append((cmd[-1], f.read(4)))
            return mock.Mock(poll=lambda: 0)
        pl = sound.Player(env={}, find=lambda c: "/bin/" + c if c == "aplay" else None, spawn=spawn)
        voice.play(pl, "mote")
        voice.play(pl, "call", {"shape": "click", "pitch": 700, "slide": -0.4})
        end = time.time() + 5
        while len(started) < 2 and time.time() < end:
            time.sleep(0.01)
        pl.close()
        self.assertEqual([head for _, head in started], [b"RIFF"] * 2)
        self.assertTrue(started[0][0].endswith("org-mote-2.wav"))
        self.assertTrue(started[1][0].endswith("org-call-click-700--0.4-2.wav"))


if __name__ == "__main__":
    unittest.main()
