# my-pet

A Bernese mountain dog puppy that lives in your terminal, in pixel art. It walks around its room, eats, sleeps, plays fetch, goes for
walks, grows up, and learns tricks through a training plan. Its mind is Claude Haiku: it decides
what the dog wants to do, thinks out loud in little bubbles, remembers its days, grows a personality,
and takes in what you say to it the way a dog would. When it longs for something it cannot do yet, it
teaches itself: a new thing to do, or a new place to go.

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
| `i` | Who your dog has become, in its mind's words. |
| `q` | Leave (so does ctrl-c). It saves, and time goes on while you are away. |

The buttons on the screen can be clicked too.

## Training

The plan is [mypet/plan.toml](mypet/plan.toml), worked top to bottom: Sit and Spin first, then the
tricks that build on them, and some only once the dog is a young dog or grown. Each press of `t` is
one session: the dog plays the trick as well as it can at its level (a fumble at first, then slowly,
then cleanly), and then it rests for 4 minutes before the next one. A level takes a set number of
sessions. At level 2 a trick goes on the "Knows" line and opens the tricks after it; at the top level
it is mastered. A starving or worn-out dog will not train.

Change the plan freely: add a trick, change the numbers or the rest time. A mistake in the file is
explained in words when the game starts.

## The mind

Every couple of minutes, and a moment after anything happens, the game asks Claude Haiku what the dog
wants next and what it is thinking. When you talk to it, Haiku decides what a dog would make of it: a
sound, a thought, maybe the trick you asked for or the walk you offered. Every so often it reads back
the dog's memories and says who it has become.

It goes through the `claude` command and the login you already have. Each call is an ordinary
`claude -p` run with your full setup: your settings, CLAUDE.md, hooks, tools and MCP servers load as
they would for any other, and the dog's instructions are appended to Claude Code's system prompt. On
top of that setup it sends the dog's own prompt: its name, needs, tricks, the last few memories, and
what you typed. All of it goes to Anthropic.

Measured once with this setup: about 9 seconds and $0.0105 at list price a call (about 48,000 tokens
of setup, mostly read from cache after the first). At a thought every couple of minutes plus chat,
a day with the window open is roughly $2.50 at list price, counted against your Claude usage.

The code, not the model, has the last word: a starving dog begs for food whatever its mind says, and
anything the model names that the dog cannot do is made into something it can. Training follows the
plan exactly. If `claude` is missing or fails three times in a row, the dog lives on its own simple
habits and the bottom right of the screen says why. `./pet --no-mind` turns the mind off.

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
every number, strips anything that is not plain text, and refuses what it cannot read. Then the dog
does it straight away, and from then on its mind can choose it again, or you can ask for it by name.

It learns at most 3 new things a day (`MY_PET_LEARN_PER_DAY` changes that), and a try that fails still
counts, so the cost stays bounded: at most a few extra calls a day. Press `i` to see what it has taught
itself.

## Files

Your dog lives in `~/.my-pet/` (`MY_PET_HOME` moves it): `pet.json` for its body and training,
`memory.json` for what it remembers and who it is, `learned.json` for what it has taught itself.
`./pet --new` adopts a new puppy and keeps the old files as `.old`. Only one window can have your pet
open at a time.

| File | What is in it |
|---|---|
| `mypet/brain.py` | Needs, what the dog does, training, saving. Draws nothing. |
| `mypet/mind.py` | The questions to Haiku, and the memory. |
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
| `MY_PET_GRAPHICS` | `kitty` or `blocks`, when the terminal is guessed wrong. |

## How far it has been checked

- Tested: the training plan, the dog's day, the mind with a stand-in for Claude, every pose drawn at
  every stage, keys and clicks, and teaching itself with a stand-in for Claude: the checker, the daily
  limit, learning and doing an ability, visiting a place, and drawing every kind (29 tests). The whole game has run in a pretend terminal, both as
  Ghostty and as a plain terminal, and quit cleanly.
- The mind has answered for real through `claude -p`. Those timings (2.6 to 4.1 seconds) were with
  the setup stripped out; with your full setup one call took 8.9 seconds.
- Teaching itself has run once for real through `claude -p` (6 December 2026): Haiku wrote a dig (nose
  down, rump up, paws scraping back and forth, dirt flying) in 12.6 seconds for $0.0112, and a beach
  (waves, shells, sun, clouds, birds) in 8.2 seconds for $0.0053; a chat about the mountains took 6.6
  seconds and $0.0102. Both passed the checker unchanged. One run each, so these are not averages.
- Not yet seen in a real Ghostty window, and nobody has lived with the dog for a day yet. The rest
  time, session counts and how fast needs change are first guesses.
