# The code

For how the parts fit together, open [architecture.html](architecture.html) in a browser.
For where the time goes, see the [performance report](performance-report.md).

| File | What is in it |
|---|---|
| `pet` | Starts the game, after `setup` if this is the first time. |
| `setup` | Looks for Python, Ghostty and Claude Code, and installs what you agree to. |
| `mypet/acts.py` | Every act (what the body is doing: `go-eat`, `sleep`) and behaviour (what it sets out to do: `nap`, `beg-food`) named once, with its words, speed and groups such as busy or out. |
| `mypet/brain.py` | Needs, what the dog does, what just happened (the timeline Claude is told), following Claude's plan, training, saving. Draws nothing. |
| `mypet/canine.py` | The lower brain: what pulls at it, what it does when Claude has no plan for it, its traits and how they drift, when to think, how stirred up it is, its feelings, its naps. |
| `mypet/learn.py` | Learning by reward: what predicts what, and so the words it knows. |
| `mypet/things.py` | The things in the room: what can be done with each, what Claude may ask for, where they are. |
| `mypet/nose.py` | The scent map: what the room smells of, where, how new it is to the dog. |
| `mypet/episodes.py` | What it remembers: records of what happened, fading, firmed up in sleep. |
| `mypet/mind.py` | The questions to Haiku (what the dog does next, told what dogs are like and what just happened; what you said, its tone and what the dog does about it, in one call; who it has become), and `memory.json`. |
| `mypet/journal.py` | The journal: everything that happens, every question and answer, in `~/.my-pet/log/` for 14 days, and `./pet --log`. |
| `mypet/files.py` | Writing and reading the saved files so that a power cut cannot lose them. |
| `mypet/settings.py` | The settings file: model, limits, mind, side panel and sound on or off. |
| `mypet/learned.py` | The dog language: what Haiku may write, the checker, and the store. |
| `mypet/dog.py` | The dog as a puppet: parts drawn once, turned at their joints for each pose; legs bend at the elbow and hock, and walk with planted feet that keep pace with the ground; a pose can aim its mouth at a point (the bowl, its paws). |
| `mypet/motion.py` | Weight between frames: a change of pose carried through on springs, ears and tail lagging, a lean into starts and stops. |
| `mypet/physics.py` | The ball: thrown, bouncing lower each time, rolling and stopping. |
| `mypet/scene.py` | The room, the park, and one finished picture per frame. |
| `mypet/chippy.py` | The little man who rarely scurries through the back of the room: when, how, and his picture. |
| `mypet/sound.py` | What you hear: each sound made from arithmetic, when the dog makes it, and playing it. |
| `mypet/main.py` | The terminal: frames, keys, clicks, the talk line, the side panel, the settings screen and the start-up options. |
| `mypet/__main__.py` | Starts the game: `python -m mypet`. |
| `pet` | Sets up `.venv` on the first run, then starts the game. |
| `mypet/plan.toml` | The training plan. |

## Tests and demos

| File | What it does |
|---|---|
| `tests/` | `.venv/bin/python -m unittest discover tests` |
| `demo/make_video.py` | Makes `demo/my-pet-demo.mp4` from the game's own code, with replayed answers, so it spends nothing. Needs ffmpeg. |
| `demo/filmstrip.py` | Films one thing at a time (fetch, eating, sleep, walking, a change of pose) as a GIF and a contact sheet in `demo/film/`, to judge how it moves. |
