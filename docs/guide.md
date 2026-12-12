# Living with your dog

Every key in full, and what you see, hear and can change.

This page is about the dog, which you start with `./pet`. The organism, which you start with `./grow`, has its own
keys and options on [its own page](organism.md), and its own saves in `~/.my-organism`. Two of the options below work
for it too: `MY_PET_LOG` and `MY_PET_GRAPHICS`.

## Keys, clicks and focus

| Key | What it does |
|---|---|
| `f` | Feed. You fill the bowl, and the dog trots to it and eats. If it is not hungry it only sniffs the bowl. |
| `p` | Play fetch. |
| `w` | Go for a walk in the park. |
| `s` | Send it to bed. |
| `t` | Train the trick in focus: give its cue, and the dog tries once. |
| `r` | Give a treat: a reward for the try just made, or for whatever it is doing. |
| `g` | Praise it ("good dog!"): a reward, worth about as much as a treat. |
| `←` `→` | Pick which open trick to train. |
| `1`–`9` | Ask for a trick it knows. |
| space | Pet it. So does a click on the dog. |
| return | Talk to it, in up to 300 characters. Return again says it; esc lets it go. |
| `i` | Show or hide who your dog has become: in its mind's words, what it likes and dislikes, its traits, its bond with you, the words it knows with how well, and what it has taught itself. So does a click on its name. The room makes way for the lines that takes; in a low window the end is cut. |
| `l` | Show or hide the log on the right: its thoughts and what its mind did. |
| `m` | Turn the sound on or off. |
| `,` | Settings: the dog's name, the model, how often it thinks, how much it learns, the mind on or off, the side panel, the sound. So does a click on the model at the top right. |
| `q` | Leave (so do ctrl-c and ctrl-d). It saves, and time goes on while you are away. While you are typing, to the dog or in Settings, `q` is a letter and ctrl-c and ctrl-d do nothing: press esc first. In Settings, `q` only closes Settings. |

The buttons on the screen can be clicked too, and so can the tricks it knows. Treat and Praise
buttons appear next to Train while a try is waiting for its reward.

Every key and click, typing included, tells the dog you are there (see [Your attention](dog.md#your-attention)). Where the
terminal reports focus (Ghostty, kitty and most others do), switching to another window tells it you
have looked away.

## The first run

The first time, `./pet` runs [setup](../setup), which looks for Python, Ghostty and Claude Code and offers to install
what is missing: with Homebrew where it is there (for Ghostty and Claude Code, on a Mac only), and otherwise with uv
for Python, Claude Code's own installer, and Ghostty's download page. If Claude Code is there but signed out, it offers
to run `claude auth login`. With `--blocks` it does not look for Ghostty, and with `--no-mind` not for Claude Code.
With nobody to ask it installs nothing and says what to run. It makes the Python environment in `.venv`, and if that
breaks off, the next `./pet` does it again. `./setup --check` only looks.

Before you name your puppy, the game says whether Claude can be asked, and what is sent to Anthropic if so. It
finds out with `claude auth status`, which makes no call to a model. In a terminal that cannot show pictures
it also points you to [Ghostty](https://ghostty.org), though not inside tmux, where it cannot tell which terminal is
outside. Return alone at the name calls it Biscuit. Ctrl-c there leaves
without adopting; with `--new`, your old dog stays.

## The screen

One line at the top says who the dog is, and whether its mind is there. If you are signed out of Claude, Mind in
Settings says how to sign in, and turning it on looks again. The room takes the rest, but for
two lines at the bottom: what just happened (for the first 40 seconds, a reminder of the keys) and the trick in
training, then the buttons and the tricks it knows. What the dog says or thinks appears in a bubble over its head, in
the terminal's own letters. How full, happy and rested it is shows as a bowl, a ball and a bolt in the room's top
corner. In half blocks, or a window too narrow for them, those are words on the top line instead.

In a window 90 columns or wider, a column on the right keeps a log, newest at the bottom: every
thought it has (`~`), what you said (`›`), what happened, and each call its mind makes (`·`): which
model it asked, what for, how long the answer took and what it decided, and any failure (`!`). Press
`l` to hide or show it; the choice is saved. The log holds its newest 200 lines, and lasts as long as the game is
open.

Rarely, and at random, a little man with a big head scurries through the back of the room. That is Chippy. He is
never back within 8 minutes, and comes about every half hour on average. The dog does not see him, its mind is
not told, and he waits while you are in another window or in the settings, or the dog is out on a walk or at a place
it taught itself. `./pet --chippy` brings him a few seconds after the start.

## Sound

You hear the dog bark, whine, yawn, pant, and snore as it drops off; its tail thumping the floor when you
pet it; kibble going into the bowl and being eaten; the ball bouncing; and birds in the
park. You hear it with the things in the room too: the duck squeaking, teeth on the bone, water being
lapped, digging, the blanket and the box rustling, the lamp's click and a tossed toy landing. A puppy's voice is high
and gets deeper as it grows. A sound it makes in something it taught itself is heard when it is one it has (a howl, a
growl, a bark).

`m` turns the sound off and on, with a bark when it comes on, and the choice is saved. It is quiet while you are in
another window, where the terminal reports focus. There are no sound files: [mypet/sound.py](../mypet/sound.py) makes
each one with arithmetic and plays it with `afplay` on a Mac, or `paplay`, `pw-play` or `aplay` on Linux. Over ssh, or
with none of those players, there is no sound, and Sound in Settings says why.
To hear them all:

```bash
.venv/bin/python -m mypet.sound
```

## Settings

Press `,` (or click the model at the top right, or the Settings button). `↑` `↓` choose, `←` `→` change,
return types a new name or any model name the `claude` command takes, esc closes. A change takes effect
at once and is saved in `~/.my-pet/settings.json`; the name is saved with the dog in `pet.json`.

| Setting | Default | |
|---|---|---|
| Name | what you called it | Up to 20 characters. |
| Model | `haiku` | `←` `→` go through haiku, sonnet and opus. A bigger model costs more a call. |
| Thoughts an hour | 30 | Most calls of its own an hour, 0 to 120 in fives. With more, Claude plans what it does more often. Your chat counts toward them but is always answered. |
| New things a day | 3 | Most it may teach itself in a day, 0 to 20. |
| Mind | on | Off: no Claude. The dog lives on and chooses by its brain in code; its thoughts shrink to a few plain ones. Once it has made a call, it shows what this run's calls cost at list price, as `claude` reports it. |
| Side panel | on | The thoughts and log column on the right. |
| Sound | on | Its voice, its bowl, its toys and the park. |

An environment variable (`MY_PET_MODEL`, `MY_PET_THOUGHTS_PER_HOUR`, `MY_PET_LEARN_PER_DAY`) wins over the
file for that run, and the screen shows the setting as set by it and will not change it. The two numbers must be whole
numbers: with anything else the game stops with a Python error as it starts. `--no-mind` locks the mind
off for one run in the same way: Settings shows it as set by `--no-mind` and will not turn it on.

## Options

| Option | What it does |
|---|---|
| `--new` | Adopt a new puppy; the old files are kept with `.old` on the end. |
| `--speed 20` | Run time 20 times faster, for trying things out. The hour in Thoughts an hour is the game's hour, so with Claude on, calls can come up to 20 times as often by the clock. Add `--no-mind` for none. |
| `--blocks` | Draw in half-blocks even in Ghostty or kitty. |
| `--no-mind` | No Claude for this run, and Settings cannot turn it on: the dog lives on and chooses by its brain in code, with plain thoughts. |
| `--chippy` | Bring Chippy a few seconds after the start, to see him (see [The screen](#the-screen)). |
| `--plan FILE` | Use another training plan than [mypet/plan.toml](../mypet/plan.toml). |
| `--log` | Read the journal as it is written (see [The journal](#the-journal)). |
| `MY_PET_HOME` | Where the dog's files live (default `~/.my-pet`). |
| `MY_PET_MODEL` | Which model the mind asks (default `haiku`). |
| `MY_PET_LEARN_PER_DAY` | How many new things it may teach itself a day (default 3). |
| `MY_PET_THOUGHTS_PER_HOUR` | Most calls of its own an hour (default 30); your chat counts toward them but is always answered. |
| `MY_PET_LOG` | `0` runs without the journal. |
| `MY_PET_GRAPHICS` | `kitty` or `blocks`, when the terminal is guessed wrong. |

## Saves

Your dog lives in `~/.my-pet/` (`MY_PET_HOME` moves it): `pet.json` for its body, training, traits,
its bond with you, what it has learned by reward (the words it knows among it), what the room
smells of and where the things in it are; `memory.json` for its memories as records and who it is; `learned.json` for
what it has taught itself; `settings.json` for the settings. A `memory.json` from before records keeps each old
line as a record with those words, starting to fade from the day it is opened; a `pet.json` with no
bond gets one grown from the meals, games and walks it has had.

The dog is saved every half minute, after each try at a trick, and when you leave.
Each save is put safely on the disk before it takes the old file's place, and the last good one is kept
beside it as `.bak`. If a power cut leaves a file damaged, the dog comes back from its `.bak`. If `pet.json` is damaged
and its `.bak` cannot be read either, the game says so and stops. If that happens to `memory.json`, `learned.json` or
`settings.json`, the game starts without what was in it and does not say so on the screen; the journal has a `damaged`
line. A damaged file is kept beside the next save as `.damaged`.
`./pet --new` adopts a new puppy and keeps the old dog's files as `.old`, in place of any `.old` from before. The old
backup is kept too, as `.old.bak`. Only one window can have your pet open at a time: the game holds a lock on an empty
file there, `.lock`.

## The journal

Everything that happens is written down as it happens, one JSON object a line, in `~/.my-pet/log/`, a
file a day. The newest 14 files are kept; older ones are removed when the game starts. It holds every question to
Claude whole (system prompt, prompt, schema) and everything the `claude` command gave back (the answer, timing, tokens
and cost), every wish, dream and thing learned (as Claude wrote it and as it was kept), every memory, what stirred the
dog and why it thought, what it decided and did, what you pressed, and its needs every half minute. It and the saves
can be read by your user account only.

```bash
./pet --log
```

reads it as it is written, in another window; ctrl-c stops. `MY_PET_LOG=0 ./pet` runs without it.
What you say to the dog is in there, so treat the folder as private.
