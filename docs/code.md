# The code

Two games live here. The dog is the package `mypet/`, started with `./pet`. The organism is the package `organism/`,
started with `./grow`. The organism borrows from the dog's code. The dog uses nothing of the organism's.

For how the parts fit together, open [architecture.html](architecture.html) in a browser. Most of it is the dog. The
organism is its last section.
For where the dog's time goes, see the [performance report](performance-report.md).
For what the organism is and who decides what in it, see [The organism](organism.md).

## Starting

| File | What is in it |
|---|---|
| `pet` | Starts the dog (`python -m mypet`), after `setup` if `.venv` is not ready, as on the first run. |
| `grow` | Starts the organism (`python -m organism`), the same way. |
| `setup` | Looks for Python, Ghostty and Claude Code, installs what you agree to, and makes `.venv` with Pillow in it. `./setup --check` only looks. |

## The dog

| File | What is in it |
|---|---|
| `mypet/acts.py` | Every act (what the body is doing: `go-eat`, `sleep`) and behaviour (what it sets out to do: `nap`, `beg-food`) named once, with its words, speed and groups such as busy or out. |
| `mypet/brain.py` | Needs, what the dog does, what just happened (the timeline Claude is told), following Claude's plan, training, saving. Draws nothing. |
| `mypet/canine.py` | The lower brain: what pulls at it, what it does when Claude has no plan for it, its traits and how they drift, when to think, how stirred up it is, its feelings, its naps. |
| `mypet/learn.py` | Learning by reward: what predicts what, and so the words it knows. |
| `mypet/things.py` | The things in the room: what can be done with each, what Claude may ask for, where they are. |
| `mypet/nose.py` | The scent map: what the room smells of, where, how new it is to the dog. |
| `mypet/episodes.py` | What it remembers: records of what happened, fading, firmed up in sleep. |
| `mypet/mind.py` | The questions to Claude, Haiku unless you choose another model: what the dog does next, told what dogs are like and what just happened; what you said, its tone and what the dog does about it, in one call; who it has become; how to write down a new thing it wishes for. Also the `claude -p` call itself, and `memory.json`. |
| `mypet/journal.py` | The journal: everything that happens, every question and answer, in `~/.my-pet/log/`, one file a day with the newest 14 kept, and `./pet --log`. |
| `mypet/files.py` | Writing and reading the saved files so that a power cut cannot lose them. |
| `mypet/settings.py` | The settings file: model, limits, mind, side panel and sound on or off. |
| `mypet/learned.py` | The dog language: what Claude may write, the checker, and the store. |
| `mypet/dog.py` | The dog as a puppet: parts drawn once, turned at their joints for each pose; legs bend at the elbow and hock, and walk with planted feet that keep pace with the ground; a pose can aim its mouth at a point (the bowl, its paws). |
| `mypet/motion.py` | Weight between frames: a change of pose carried through on springs, ears and tail lagging, a lean into starts and stops. |
| `mypet/physics.py` | The ball: thrown, bouncing lower each time, rolling and stopping. |
| `mypet/scene.py` | The room, the park, the places it taught itself, and one finished picture per frame. |
| `mypet/chippy.py` | The little man who rarely scurries through the back of the room: when, how, and his picture. |
| `mypet/sound.py` | What you hear: each sound made from arithmetic, when the dog makes it, and playing it. |
| `mypet/main.py` | The terminal: frames, keys, clicks, the talk line, the side panel, the settings screen and the start-up options. |
| `mypet/__main__.py` | Starts the game: `python -m mypet`. |
| `mypet/plan.toml` | The training plan. |

## The organism

| File | What is in it |
|---|---|
| `organism/acts.py` | Every act of its body (`pulse`, `rest`, `make`) named once, with its words, what its body must grant for it, and groups: the acts it may choose, the moving ones, the ones nothing cuts short. |
| `organism/language.py` | The organism's language: everything it can make (a part, its body, a thing in its room, a piece of scenery, its wall, floor or air, an ability) as data. The checkers, the prices, what a body's parts grant, and the schemas Claude answers in. |
| `organism/life.py` | Matter, energy and ease, what it senses, what has been said between it and you (`talk`), what it does, where it is on the floor and how it finds its way round its things, making and unmaking and what they cost, time away, saving to `organism.json`. Draws nothing. |
| `organism/mind.py` | The questions to Claude, each with the model that fits it (`MODELS`: Haiku, Sonnet or Opus) unless you choose one for all: what it does next and whether to make something; the making, written down in its language; who it is. Each is told the newest 12 lines said between it and you. Also the hour's budget of calls, and when to think, slower after thoughts that made nothing. |
| `organism/instinct.py` | Chance, for when there is no mind: a making written by chance as raw data (things, scenery and paint as figures), a few plain thoughts, and a whole body from a seed for the tests and demos. |
| `organism/body.py` | The body as a picture: any body the language can say, drawn from the side in the dog's pixel art, as finely as the room around it; where its parts are seated, and how a mass swells to carry them; and the pose for each act, its stride fitted to the floor it is told. |
| `organism/room.py` | The room: its wall or open sky, its ground, the scenery, things and air it made, how far the view closes in (`aim`, `zoom`), where the organism is drawn across the room (`stands`), where the floor's depth is drawn (`feet`) and how large (`size`), what a click is on (`box`), and one finished picture per frame. |
| `organism/voice.py` | What you hear: seven fixed sounds made from arithmetic, and the call its mouth gives it. `.venv/bin/python -m organism.voice` plays them. |
| `organism/main.py` | The screen: the line that says how it is, the picture, keys, clicks, the talk line, who it is (`i`), the log (`l`) and the start-up options. |
| `organism/__main__.py` | Starts the game: `python -m organism`. |

### What the organism borrows from the dog

| From `mypet/` | What the organism uses |
|---|---|
| `journal.py` | The journal, kept in `~/.my-organism/log/` and read with `./grow --log`. Also `line` and `plain`, which make text safe for the screen and a prompt. |
| `files.py` | Safe writing and reading of `organism.json`, `screen.json` and `mind.json`. |
| `mind.py` | `ask`, the `claude -p` call, and `trouble`, which says why Claude cannot be asked. |
| `canine.py` | `per_hour`, which counts the calls of the last hour against a limit. |
| `things.py` | `phase`, which says whether an hour is day, dusk or night. |
| `main.py` | The terminal: the picture as a kitty image or half blocks, keys, clicks, the window's size, the colours of the text. |
| `scene.py` | The measures of a room (where the floor is, the margin), the size of a pixel, where a share of the room's width falls, and the shadow, the bubble, the Zs and the dithered pools of light. |
| `dog.py` | Three small helpers for easing a movement: `ease`, `env`, `lerp`. |
| `sound.py` | The `Player`, and the pieces its sounds are built from. |

It does not use the dog's settings (`mypet/settings.py`). Its models are `mind.MODELS`, one for each job, unless
`--model` or `MY_ORGANISM_MODEL` gives one for all. Its limits are `MY_ORGANISM_THOUGHTS_PER_HOUR` (`organism/mind.py`)
and `MY_ORGANISM_MAKES_PER_DAY` (`organism/life.py`), and its folder is `MY_ORGANISM_HOME` (`organism/life.py`). Two of
the dog's variables reach it through the borrowed code: `MY_PET_LOG=0` turns its journal off (`mypet/journal.py`), and
`MY_PET_GRAPHICS` chooses `kitty` or `blocks` for its picture (`mypet/main.py`).

## Tests and demos

Run these from the repository's folder. No test asks Claude anything. If Claude Code is installed, one test in
`tests/test_pet.py` runs `claude auth status`, the same look at your login the game takes when it starts.

```bash
.venv/bin/python -m unittest discover tests                             # both games
.venv/bin/python -m unittest tests.test_pet                             # the dog
.venv/bin/python -m unittest discover tests -p 'test_organism*.py'      # the organism
.venv/bin/python -m unittest tests.test_organism_body                   # one file
```

On 13 December 2026 all 601 tests passed in about 69 seconds.

| File | What it does |
|---|---|
| `tests/test_pet.py` | The dog: 235 tests. |
| `tests/test_organism.py` | The organism's language, life, mind, room and screen: 159 tests. |
| `tests/test_organism_mind.py` | What has been said between the organism and you, and how its mind gets unstuck, how soon it answers, and a bare place: 33 tests. |
| `tests/test_organism_body.py` | The organism's body, drawn in every act: 74 tests. |
| `tests/test_organism_view.py` | The organism's picture: how far it closes in, the ends of the room, clicks, the bubble and the sound ring: 23 tests. |
| `tests/test_organism_voice.py` | What the organism sounds like. Sounds are measured, not played: 16 tests. |
| `tests/test_organism_surroundings.py` | The organism's surroundings in its language and its picture: shapes, things that move, scenery, open walls, water, a void, air, and old rooms drawing as they did: 37 tests. |
| `tests/test_organism_habitat.py` | The organism's surroundings in its life and mind: what is offered and what it costs, the fade, saving and loading, what its mind is told, and making them by chance: 24 tests. |
| `demo/make_video.py` | Makes `demo/my-pet-demo.mp4` from the dog's own code, with replayed answers, so it spends nothing. Needs ffmpeg. |
| `demo/filmstrip.py` | Films the dog doing one thing at a time (fetch, eating, sneaking to its bowl, sleep, walking, the zoomies, a change of pose) as a GIF and a contact sheet in `demo/film/`, to judge how it moves. |
| `demo/organism_sheet.py` | Contact sheets of the organism's body in `demo/film/`, to judge how it looks: the bare blob and nine hand-written bodies, four of the ten through every act, 24 bodies made by chance, every style of every part, the blob pulsing, and the ten drawn small. Runs no game and calls no Claude. |
| `demo/organism_film.py` | Makes `grow.gif`, one organism growing from a blob, and `organisms.png`, six organisms after five hours each, in `demo/film/`. They grow by chance, with no Claude, in a temporary save folder. |

The pictures in `docs/` are copies of what these scripts make: `docs/fetch.gif` is `fetch.gif` from
`demo/filmstrip.py`, and `docs/grow.gif` and `docs/organisms.png` are from `demo/organism_film.py`. `demo/film/` is
not kept in git.
