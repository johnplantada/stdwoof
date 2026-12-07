# my-pet

A Bernese mountain dog puppy that lives in your terminal, in pixel art. It walks around its room, eats, sleeps, plays fetch, goes for
walks, grows up, and learns tricks through a training plan. Its mind is Claude Haiku: it decides
what the dog wants to do, thinks out loud in little bubbles, remembers its days, grows a personality,
and takes in what you say to it the way a dog would. When it longs for something it cannot do yet, it
teaches itself: a new thing to do, or a new place to go. And how you live with it slowly changes what
kind of dog it is.

```bash
./pet
```

The first time, it sets up a Python environment with Pillow in `.venv` and asks what to call your
puppy. It is drawn as a real picture in Ghostty (or kitty), and in coloured half-blocks anywhere else.

It needs Python 3.11 or newer, a macOS or Linux terminal, and, for the mind, the `claude` command
signed in.

## Keys

| Key | What it does |
|---|---|
| `f` | Feed. The dog trots to the bowl and eats. |
| `p` | Play fetch. |
| `w` | Go for a walk in the park. |
| `s` | Send it to bed. |
| `t` | Train the trick in focus: one session. |
| `←` `→` | Pick which open trick to train. |
| `1`–`9` | Ask for a trick it knows. |
| space | Pet it. So does a click on the dog. |
| return | Talk to it. Return again says it; esc lets it go. |
| `i` | Who your dog has become, in its mind's words. So does a click on its name. |
| `l` | Show or hide the log on the right: its thoughts and what its mind did. |
| `,` | Settings: the dog's name, the model, how often it thinks, how much it learns, the mind on or off. So does a click on the model at the top right. |
| `q` | Leave (so does ctrl-c). It saves, and time goes on while you are away. |

The buttons on the screen can be clicked too, and so can the tricks it knows.

## The screen

One line at the top says who the dog is, and whether its mind is there. The room takes the rest, but for
two lines at the bottom: what just happened and the trick in training, then the buttons and the tricks
it knows. What the dog says or thinks appears in a bubble over its head, in the terminal's own letters.
How full, happy and rested it is shows as a bowl, a ball and a bolt in the room's top corner. In half
blocks, or a window too narrow for them, those are words on the top line instead.

In a window 90 columns or wider, a column on the right keeps a log, newest at the bottom: every
thought it has (`~`), what you said (`›`), what happened, and each call its mind makes (`·`): which
model it asked, what for, how long the answer took and what it decided, and any failure (`!`). Press
`l` to hide or show it; the choice is saved. The log lasts as long as the game is open.

## The journal

Everything that happens is written down as it happens, one JSON object a line, in `~/.my-pet/log/`, a
file a day, kept for 14 days. It holds every question to Claude whole (system prompt, prompt, schema)
and everything the `claude` command gave back (the answer, timing, tokens and cost), every wish, dream
and thing learned (as Claude wrote it and as it was kept), every memory, what stirred the dog and why
it thought, what it decided and did, what you pressed, and its needs every half minute.

```bash
./pet --log
```

reads it as it is written, in another window; ctrl-c stops. `MY_PET_LOG=0 ./pet` runs without it.
What you say to the dog is in there, so treat the folder as private.

## Settings

Press `,` (or click the model at the top right, or the Settings button). `↑` `↓` choose, `←` `→` change,
return types a new name or any model name the `claude` command takes, esc closes. A change takes effect
at once and is saved in `~/.my-pet/settings.json`; the name is saved with the dog in `pet.json`.

| Setting | Default | |
|---|---|---|
| Name | what you called it | |
| Model | `haiku` | `←` `→` go through haiku, sonnet and opus. A bigger model costs more a call. |
| Thoughts an hour | 30 | Most calls of its own an hour, 0 to 120. Your chat is always answered. |
| New things a day | 3 | Most it may teach itself in a day, 0 to 20. |
| Mind | on | Off: no Claude; the dog lives on its own simple habits. |
| Side panel | on | The thoughts and log column on the right. |

An environment variable (`MY_PET_MODEL`, `MY_PET_THOUGHTS_PER_HOUR`, `MY_PET_LEARN_PER_DAY`) wins over the
file for that run, and the screen shows the setting as set by it. `--no-mind` turns the mind off for one
run; turning it on in Settings brings it back.

## Growing up

The dog grows with what you do together: each meal, walk, game of fetch, training session and visit
to a place it taught itself. It grows by at most 18 a day, however much you play, so a puppy becomes
a young dog (40) after two or three days and a grown dog (120) after about a week.

## Training

The plan is [mypet/plan.toml](mypet/plan.toml), worked top to bottom: Sit and Spin first, then the
tricks that build on them, and some only once the dog is a young dog or grown. Each press of `t` is
one session: the dog plays the trick as well as it can at its level (a fumble at first, then slowly,
then cleanly), and then it rests for 4 minutes before the next one. A level takes a set number of
sessions. At level 2 a trick shows up at the bottom right and opens the tricks after it; at the top level
it is mastered. A starving or worn-out dog will not train.

Change the plan freely: add a trick, change the numbers or the rest time. A mistake in the file is
explained in words when the game starts.

## The mind

Now and then the game asks Claude Haiku what the dog wants next and what it is thinking. When you
talk to it, Haiku decides what a dog would make of it: a sound, a thought, maybe the trick you asked
for or the walk you offered. While the dog sleeps, its mind goes over what it remembers and says who
it has become.

### When it thinks

Haiku is the dog's cortex, the part that puts things into words. A lower brain
([mypet/canine.py](mypet/canine.py)) decides when to ask it, loosely modelled on research on dogs:

- **Stirred up, then settling.** Feeding, playing, a walk, petting, training or talking stir it up.
  The stir fades with a 45-second half-life. Only what you do counts. Its own doings (zoomies,
  learned tricks, coming back from a place) never stir it, so it can't talk itself into a loop.
- **Used to it.** The same thing again within a minute stirs it half as much each time.
- **A cooldown.** A grown dog has at least 40 seconds between its own thoughts. Left alone, it thinks
  every 2.5 to 5 minutes. A puppy is stirred 1.6 times as much and thinks 1.6 times as often. It
  settles down as it grows, the way Berners do.
- **Feelings.** Its strongest urge is passed to Haiku and leads what it does alone: seeking, play,
  being near you, loneliness or rest. These are after Panksepp's mammal emotion systems. As a
  Bernese, it leans toward being near you.
- **Naps.** Dogs sleep in bouts through the day. Left alone for 5 minutes after 25–45 minutes awake,
  it naps for 15–35 minutes. Asleep it has no thoughts of its own.
- **A hard cap.** It makes at most 30 calls of its own an hour (`MY_PET_THOUGHTS_PER_HOUR`). Your
  chat is always answered.

In a simulated hour with a stand-in that always answered "zoomies", the old worst case:

| Dog | Left alone | You feed, pet, walk and play with it 8 times |
|---|---|---|
| Puppy | 17 calls | 26 calls |
| Grown | 10 calls | 16 calls |

Before this, one real run made about 10 calls in 75 seconds, each answer setting off the next.

The research it leans on:
- Lucas et al. 1977 (PubMed 203958): pointer dogs' sleep, a cycle of about 83 minutes.
- Kis et al. 2017 and Iotchev & Kis 2017: sleep after learning helps dogs remember.
- Meyer & Ladewig 2008: spaced training.
- Cook et al. 2016: the caudate responds to praise much as to food.
- Hecht et al. 2019 and MacLean et al. 2019: brains and behaviour differ by breed.

The numbers are my choices, not measurements. The Bernese temperament comes from breed descriptions,
not studies. The docstring in `canine.py` says which idea came from where.

It goes through the `claude` command and the login you already have. Each call is an ordinary
`claude -p` run with your full setup: your settings, CLAUDE.md, hooks, tools and MCP servers load as
they would for any other, and the dog's instructions are appended to Claude Code's system prompt. On
top of that setup it sends the dog's own prompt: its name, needs, tricks, the last few memories, and
what you typed. All of it goes to Anthropic.

Measured once with this setup: about 9 seconds and $0.0105 at list price a call (about 48,000 tokens
of setup, mostly read from cache after the first). At the simulated 10–26 calls an hour, that is about
$0.10–0.27 an hour with the window open, and no more than about $0.32 at the hourly cap, plus chat.
It counts against your Claude usage. That is one measured call times a simulation, not a real bill.

The code, not the model, has the last word: a starving dog begs for food whatever its mind says, and
anything the model names that the dog cannot do is made into something it can. Training follows the
plan exactly. If `claude` is missing or fails three times in a row, the dog lives on its own simple
habits and the top right of the screen says why. `./pet --no-mind` turns the mind off.

## Teaching itself

Sometimes the dog's mind longs for something that is not on any of its lists: to dig at the rug, to
chase its tail, to go to the beach. You can offer it too ("want to go to the mountains?"). Then it asks
Haiku to write the new thing down in a small dog language of its own ([mypet/learned.py](mypet/learned.py)):

- **An ability** is two to eight key poses over a few seconds (stand, sit, down, bow, beg or belly-up,
  each tilted, turned, lifted or rolled, with the head, tail and legs set), a tail wag, a sound, where in
  the room to go first, and a small effect: dirt, hearts, sparkles, notes, a splash, Zs or leaves.
- **A place** is a sky, a ground and a path, something far off (hills, mountains, waves, dunes, a city),
  something near (trees, pines, rocks, flowers, shells, cactus, lampposts, reeds), and up to four extras
  (sun, moon, clouds, stars, birds, snow, rain, bubbles). The dog visits it on the lead like the park.

What Haiku writes is never run as code. The game checks it, keeps only what the language allows, clamps
every number, strips anything that is not plain text, and refuses what it cannot read.

The dog doesn't learn the moment it wishes: it sleeps on it. Soon after, it takes a short nap, and
the new thing is worked out during that nap, one per nap. When it wakes, it does it. From then on its
mind can choose it again, or you can ask for it by name.

It learns at most 3 new things a day (`MY_PET_LEARN_PER_DAY` changes that), and a try that fails still
counts, so the cost stays bounded: at most a few extra calls a day. Press `i` to see what it has taught
itself.

## Who it becomes

Every puppy starts as the same Bernese. How you live with it slowly moves four traits, and they change
what it does, with or without its mind:

| Trait | Goes up with | When high | When low |
|---|---|---|---|
| Playful | fetch | wants to play more, and asks you to | not much for games |
| Curious | walks, and each new thing it teaches itself | sniffs about and explores more | a homebody |
| Steady | training and petting | harder to stir up, quicker to settle | easily worked up |
| Clingy | time going by; everything you do with it brings it down | wants to be near you, lonelier when you are away | happy in its own company |

- Playful, curious and steady fade when nothing feeds them, halving their distance to a low resting
  point in a week. Clingy creeps up over about five days and each thing you do together pulls it down.
- A puppy changes fastest, a young dog at 0.65 of that and a grown dog at 0.4, so its early days count
  most (after the socialisation period in Scott & Fuller 1965).
- The same thing again within a minute counts half as much each time, so mashing a key does little.
- Time away counts in full, however long: its needs stop moving after 18 hours, but a month away
  changes the dog more than a day does.
- A trait scales its feeling by at most 1.5 times either way, and how easily the dog is stirred by at
  most 1.35 times. The gap between thoughts and the hourly cap do not move, so drift cannot raise the
  cost past the cap. It makes no calls of its own.

When a trait goes well past the middle the dog says so once ("Biscuit has become more playful than
most."), and its mind is told. `i` shows all four at any time, from 0 to 100 with 50 the breed as it comes
("playful 62 · curious 45 · steady 46 · clingy 50"), before what its mind says of it. The same numbers
are in `pet.json` under `nature` and in the journal every half minute. The traits and every rate are my choices, not measurements: in a
simulation, an ordinary day (two meals, a game, a walk, some petting and training) keeps a dog near
the middle; four games of fetch a day mark a puppy as playful in about a week; a puppy that is only
fed is marked clingy in about a week. A dog saved before this starts at the middle.

## Files

Your dog lives in `~/.my-pet/` (`MY_PET_HOME` moves it): `pet.json` for its body, training and nature,
`memory.json` for what it remembers and who it is, `learned.json` for what it has taught itself,
`settings.json` for the settings.
`./pet --new` adopts a new puppy and keeps the old files as `.old`. Only one window can have your pet
open at a time.

| File | What is in it |
|---|---|
| `mypet/brain.py` | Needs, what the dog does, training, saving. Draws nothing. |
| `mypet/canine.py` | The lower brain: when to think, how stirred up it is, its feelings, its naps, and how it drifts. |
| `mypet/mind.py` | The questions to Haiku, and the memory. |
| `mypet/settings.py` | The settings file: model, limits, mind on or off. |
| `mypet/learned.py` | The dog language: what Haiku may write, the checker, and the store. |
| `mypet/dog.py` | The dog as a puppet: parts drawn once, turned at their joints for each pose. |
| `mypet/scene.py` | The room, the park, and one finished picture per frame. |
| `mypet/main.py` | The terminal: frames, keys, clicks, the talk line. |
| `tests/` | `.venv/bin/python -m unittest discover tests` |
| `demo/make_video.py` | Makes `demo/my-pet-demo.mp4` from the game's own code, with replayed answers, so it spends nothing. Needs ffmpeg. |

## Options

| Option | What it does |
|---|---|
| `--new` | Adopt a new puppy; the old files are kept with `.old` on the end. |
| `--speed 20` | Run time 20 times faster, for trying things out. |
| `--blocks` | Draw in half-blocks even in Ghostty or kitty. |
| `--no-mind` | No Claude: the dog lives on its own simple habits. |
| `--plan FILE` | Use another training plan. |
| `MY_PET_HOME` | Where the dog's files live (default `~/.my-pet`). |
| `MY_PET_MODEL` | Which model the mind asks (default `haiku`). |
| `MY_PET_LEARN_PER_DAY` | How many new things it may teach itself a day (default 3). |
| `MY_PET_THOUGHTS_PER_HOUR` | Most calls of its own an hour (default 30); your chat is always answered. |
| `MY_PET_GRAPHICS` | `kitty` or `blocks`, when the terminal is guessed wrong. |

## How far it has been checked

- Tested: the training plan, the dog's day, the mind with a stand-in for Claude, every pose drawn at
  every stage, keys and clicks, and teaching itself with a stand-in for Claude: the checker, the daily
  limit, learning in a nap and doing an ability, visiting a place, and drawing every kind; and the
  lower brain: no chain of thoughts from its own doings, the cooldown, habituation, a puppy against a
  grown dog, the hourly cap, napping, and going over memories asleep; and the screen: where the bubble goes, the meters, and clicks; and drift, over simulated days (59 tests in all). The whole game has run in a pretend terminal, both as
  Ghostty and as a plain terminal, and quit cleanly.
- The mind has answered for real through `claude -p`. Those timings (2.6 to 4.1 seconds) were with
  the setup stripped out; with your full setup one call took 8.9 seconds.
- Teaching itself has run once for real through `claude -p` (6 December 2026): Haiku wrote a dig (nose
  down, rump up, paws scraping back and forth, dirt flying) in 12.6 seconds for $0.0112, and a beach
  (waves, shells, sun, clouds, birds) in 8.2 seconds for $0.0053; a chat about the mountains took 6.6
  seconds and $0.0102. Both passed the checker unchanged. One run each, so these are not averages.
- Drift has only run in tests and a simulation of days. No real dog has drifted yet, and the rates are
  first guesses.
- The lower brain has not run with real Haiku yet; the rates above are from a simulation.
- The new screen (bubble, meters, two bottom lines) was seen working in a real Ghostty 1.4 window on 6 December 2026. Nobody has lived with the dog for a day yet. The rest
  time, session counts and how fast needs change are first guesses.
