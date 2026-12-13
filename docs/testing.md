# How far it has been checked

What has been tested, what has been measured, and what nobody has tried yet. Each entry is true as of
its date.

**In short:** 639 tests pass in about 92 seconds (13 December 2026): 235 are the dog's and 404 are
[the organism's](#the-organism). They use a stand-in for Claude and simulated time. One of the dog's tests does run
`claude auth status`, if you have the `claude` command, to ask whether you are signed in. The dog's mind, the things in
its room and teaching itself have each also run with real Haiku. The organism has run with real Haiku once, for about
ten minutes. Nobody has lived with the dog for a day yet, or with an organism for a session in a real window, and how
the dog moves has not been judged in a real window.

```bash
.venv/bin/python -m unittest discover tests
```

Everything from here down to [The organism](#the-organism) is about the dog.

## Not checked yet

- **A real day.** Nobody has lived with the dog for a day. The rest time, session counts and how fast
  needs change are first guesses.
- **Movement in a real window.** How it moves, how it acts with the things in the room, and how Chippy
  looks have been judged only from filmstrips and still pictures.
- **Sprinting.** The feet still slide at a sprint.
- **Drift in a real dog.** It has run only in tests and a simulation of days. The rates are first
  guesses. The two trait systems (each dog's seeded traits, and the four that drifted with how it was
  lived with) were merged into one on 7 December 2026, and the merged rates have run only there too.
- **Learning by reward, trials and the word filter** (7 December 2026): stand-ins only, not real Haiku or
  a real window.
- **Attention, memory, the bond and greeting** (7 December 2026): stand-ins and simulated time only, not
  real Haiku or a real window. That includes the focus reports, which depend on the terminal.
- **The nose** (7 December 2026): simulated time only.
- **When it thinks** (6 December 2026): the lower brain had not run with real Haiku; the rates
  [below](#how-often-it-thinks) are from a simulation.
- **Real installs.** Setup's commands have been checked to exist, but it has not yet installed anything for real,
  nor run on Linux.
- **Sound on Linux.** No Linux player has been run. A test checks only that a sound file is handed to `aplay` when
  that is the player found. How good the sounds are has to be judged by ear.

Every half-life, threshold, learning rate, reward weight and vocabulary number, and the 15-second window
for learning, is a design choice, not a measurement.

## What the tests cover

| Area | What is tested |
|---|---|
| Daily life | The training plan, the dog's day, keys and clicks, every pose drawn at every stage, and growing up taking days however much it plays. |
| The first run | What is said about Claude when it is there, missing, signed out or off, Ghostty suggested only where it would help, and ctrl-c at the name keeping the old dog. |
| Setup | With pretend programs in place of the real installers: yes, no, nobody there to ask, only looking, with and without Homebrew, signed out, and a setup that broke off. |
| The screen | Where the bubble goes, the meters, clicks, and the stars and sea cycling their colours. |
| Choosing | The value formula, boredom, needs winning without a special rule, moving between behaviours when left alone, and living without a mind. |
| Claude deciding | With a stand-in: a plan done in order and then the lower brain, every behaviour, only what it can do offered or done, being told what just happened in order, asking again when you overtake an answer, no repeats, a new plan after the last, rewards as lessons, you and sleep ending a plan, most choices within the hourly budget, nobody there, and a mind that fails. |
| When it thinks | No chain of thoughts from its own doings, the cooldown, habituation, a puppy against a grown dog, the hourly cap, napping, and going over memories asleep. |
| Teaching itself | The checker, the daily limit, learning in a nap and doing an ability, visiting a place, drawing every kind, wishes that must be grounded, and chat that cannot pick a want. |
| Traits | Seeding, the long-tailed vocabulary, slow drift, saving and old files. |
| Drift over simulated days | A puppy played with growing playful and one left alone growing clingy, a grown dog changing more slowly, petting over and over counting for little, fading toward where the dog was born, traits scaling feelings and stirring within bounds, saying so once and keeping it in `pet.json`, and a file from the earlier four-trait drift loading. |
| Learning | Cues sharing what they predict and fading, "walk" sending it to the door after pairings, extinction and faster relearning, spaced against massed tries, praise close to food, rewarding what it chose, the reward buttons, and old save files. |
| Words | A new puppy knowing only its name, one call hearing the tone and deciding, a learned trick coming first, a stern "no" learned, the vocabulary cap, and chat with no mind. |
| The nose | Smells fading over a familiar background, sniffing wearing off newness, the bowl and petting leaving smells, sniffing going to the newest smell, smell as a trigger and a cue, more than half of seeking time going to new smells after a walk, saving and old files, and working with no mind. |
| Attention | Following keys and focus, a sneak finding scraps, and the focus report from the terminal. |
| Memory | Records, the same thing again, sleep firming up and going over strong memories, a nap doing it in the game, old memory files, Haiku's caption leaving the record alone, and remembering with no mind. |
| Bond and greeting | Stronger with time apart (levelling off) and with the bond, the greeting on a key and on opening the game, the bond growing from good things and falling with a scolding, saving and old files, separation distress, and the new acts drawn. |
| Movement | The ball bouncing lower each time and coming to rest, the dog running to where the ball comes down, speeding up and stopping without overshooting, a change of pose flowing, a sleeping dog's belly staying put while its chest breathes, the mouth reaching into the bowl at every stage with the front feet staying under it, legs bending back at their joints, and planted feet not sliding at a walk or a trot. |
| Things in the room | With a stand-in for Claude: only listed steps kept, steps done in order with toys staying where they are put, you, needs and sleep first, a direction let go after a wait, a tossed toy flying, the lamp, praise told to the mind, nothing touched with no mind, drawing, and old files. |
| Settings, the journal and saves | The settings screen and `--no-mind`, the journal kept private and what it records, a chat written down whole, no escape codes from Claude reaching the screen, saves that survive damage, what a call carries, and who the dog has become never reaching a prompt. |
| Sound | When each one is heard, muting, going quiet in another window, and a real sound file handed to a pretend `aplay`. |
| Names | Every act and behaviour named once, in `acts.py`: each act run, drawn and told, and each behaviour with its words and a drive. |
| Chippy | How rare he is, staying behind the dog, and leaving the dog's life as it was. |

## What has run for real

- **The whole game** ran in a pretend terminal, as Ghostty and as a plain terminal, before the attention,
  memory and greeting changes of 7 December 2026. Chippy has run in the whole game there too.
- **The screen** (bubble, meters, two bottom lines) was seen working in a real Ghostty 1.4 window on
  6 December 2026.
- **The mind** has answered through `claude -p`, and the lean call it makes now has run
  with the structured answer intact. [What a call costs](#what-a-call-costs) has the timings.
- **The things in the room** (10 December 2026) ran with real Haiku: 25 calls, 2 to 5 seconds and about
  $0.0006 each at list price. In the last seven, with the rules as they are now, it directed the dog six
  times, to seven of the eight things. The whole game also ran for 75 seconds in a pretend terminal with
  real Haiku, which sent the dog to bring its duck and squeak it.
- **Claude deciding what the dog does** (11 December 2026) ran with real Haiku in simulated time, with someone there
  throughout and answers taken to arrive after 4 seconds: a puppy for 22 minutes and a grown dog for 18, 22 calls.
  Haiku made 77% and 81% of the choices, the lower brain and you the rest. Calls took 5 to 7 seconds and about $0.0011
  each at list price, so an hour at the cap of 30 is about $0.03. The whole game also ran for nearly 3 minutes in a
  pretend terminal. Whether the dog feels more alive for it has not been judged by anyone.
- **Reacting to what just happened** (11 December 2026) ran with real Haiku in simulated time. Thirteen moments, such as
  "want to go for a walk?", "where's your duck?", petting and coming home after four hours, were each asked once per
  version of the prompt. Then a 13-minute visit with nine things said and done was run four times while it was being
  fixed. In the last run the dog's first step fitted all nine, in my judgement: "dinner soon" sent it sniffing, then to
  its bowl; "no! get off the bed!" made it sulk; "it's ok, come here" brought it back. Calls took 4 to 7 seconds and
  about $0.0012 each.
  It has not been compared with what real dogs do, and Haiku will not answer the same way every time.
- **Teaching itself** ran once through `claude -p` (6 December 2026). Both answers it wrote passed the checker
  unchanged. One run each, so these are not averages:

| Haiku was asked for | Time | List price |
|---|---|---|
| A dig: nose down, rump up, paws scraping back and forth, dirt flying | 12.6 s | $0.0112 |
| A beach: waves, shells, sun, clouds, birds | 8.2 s | $0.0053 |
| A chat about the mountains | 6.6 s | $0.0102 |

## How often it thinks

**Out of date since 11 December 2026**, when Claude began to decide what the dog does: with someone there it now asks
about every 2 minutes, and whenever you do something, up to the cap of 30 an hour. With nobody there it now asks far
less than the table says. The paragraph under the table has today's figures.

Calls in a simulated hour with a stand-in narrator, five seeds each, measured again after the attention,
memory and greeting changes (7 December 2026; feed, pet, walk and play twice each, evenly spread). This was before
the rule that [nobody there means no call](mind.md#when-it-thinks).

| Dog | Left alone | You feed, pet, walk and play with it 8 times |
|---|---|---|
| Puppy | 16 to 20 calls | 25 to 29 calls |
| Grown | 9 to 13 calls | 14 to 19 calls |

With that rule, in a test of two hours left alone, calls dropped from 22 to 6, most of them in the first 10
minutes and then one an hour; with someone there, it made 25. On 12 December 2026 the same test makes 7 calls left
alone, six of them in the first 13 minutes, and 40 with someone there.

Before the lower brain, one real run made about 10 calls in 75 seconds, each answer setting off the next.

## What a call costs

Prices are list price, as the `claude` command reports it. Under a subscription login that is not a bill, but calls
count against your usage.

| Call | Time | Tokens | List price |
|---|---|---|---|
| Lean, haiku, a narration (one call, 7 December 2026) | 2.3 s | about 2,000 in, 111 out | $0.00045 |
| Lean, haiku, with the things in the room (25 calls, 10 December 2026) | 2 to 5 s | | about $0.0006 |
| Lean, haiku, deciding what the dog does (22 calls, 11 December 2026) | 5 to 7 s | | about $0.0011 |
| Lean, haiku, with the research and what just happened (13 calls, 11 December 2026) | 4 to 7 s | | about $0.0012 |
| Setup stripped out, haiku, earlier | 2.6 to 4.1 s | | |
| Full setup, haiku, the old "what next" prompt (one call) | about 9 s | about 48,000 of setup, mostly read from cache after the first | $0.0105 |
| Full setup, opus (median) | | about 35,000 | $0.18 |

Until 7 December 2026 each call carried your full Claude Code setup. Measured then with opus, the dog's own text was
1 to 2% of the tokens, and 97% of the cost was Claude Code's own context. Opus has not been measured
lean; the CLI's own price table puts a lean opus call at about $0.02 to 0.04.

## Behaviour against the research

The design document's checks (7 December 2026), all with simulated time and fixed seeds. Its thresholds
were chosen for the direction of each finding, not effect sizes from the papers. Cue learning,
extinction, spaced against massed tries and smell leading seeking are among the tests above. The results are what the
code gives on 12 December 2026.

| Check | Result |
|---|---|
| Praise against food, 2,000 choices each | 20 typical dogs went to you in 43 to 51% (average 46%); 10 food-minded dogs, 37% |
| Attention, over 30 dogs at a range of hunger | Begging was picked about 11 times as often while you attended (49% against 4.5%); sneaking was picked 17% of the time while you did not, and never while you did |
| Forgetting | A barely felt event is gone after a day; a walk is not |
| Vocabulary, 1,000 dogs, a simulated year each | 69% knew fewer than 30 words (median 20); 16 dogs knew over 100 |
| Sleep, three dogs left alone a whole day | Slept 37 to 44% of it, in 23 to 24 bouts |
| Seeking time on new smells after a walk, ten dogs | About 0.64 (three other groups of ten, 0.66 to 0.74); the threshold is half |

- **Smell** passes in all four groups of ten. The lowest is about 0.64.
- **Vocabulary** uses a stand-in person of mine (4 words a day from 500, common ones far more often, praise
  after 6 in 10), so it mostly shows the capacity trait. Another person would give other numbers.
- **Praise against food** is a function the game itself never uses (there is no maze in the room). It checks
  the reward weights against the study.

## Drift in a simulation

A dog born at the middle, with things done ten minutes apart:

- Four weeks of ordinary days (two meals, a game, a walk, three pettings and two lessons) left every trait
  within 0.1 of the middle, puppy or grown.
- Four games of fetch a day marked a puppy as playful on day 5.
- A puppy that was only fed was marked clingy on day 7.

## Speed

Where the time goes, frame by frame, is in the [performance report](performance-report.md).

## The organism

[The organism](organism.md) is the second game. Each entry here is true as of its date.

**In short:** 404 tests of its own pass in about 72 seconds when run on their own (13 December 2026). They use a
stand-in for Claude and simulated time. It has been grown by chance in simulations with no Claude, and it has run with
real Haiku once, for about ten minutes. No call to Claude has been made since then, so the way it now hears, the
conversation, a model for each job, the way it gets unstuck, making its surroundings and the floor's depth have run
only with a stand-in. Nobody has lived with one for a session in a real window.

```bash
.venv/bin/python -m unittest discover tests -p 'test_organism*.py'
```

### Not checked yet

- **A real session.** Nobody has lived with one for a session in a real window.
- **Kitty graphics in Ghostty.** It has been seen only in half-blocks in a test terminal and as still pictures.
- **Its sounds** have not been judged by ear.
- **The question that asks who it is.** It was reworded after the one real session, and reworded again to weigh what
  has passed between you. It goes to Opus by default, and has not run with real Opus.
- **60 calls an hour.** The default was raised from 30 after the one real session, and has not run with real Claude.
- **A model for each job.** Haiku decides what to do and whether to make something, Sonnet writes a making down, Opus
  says who it is. The one real session was all Haiku. No call has been made with Sonnet or Opus, so their time and
  cost a call are not measured.
- **Hearing without an ear, and the conversation.** Since the one real session every organism hears what you type, and
  the newest 12 lines said between you go in every call. Only a stand-in for Claude has been told them. Whether a real
  model answers you in its thought, or takes your words as orders, has not been seen.
- **Getting unstuck.** Being told that a full body or room can be freed by unmaking, or that its last thoughts made
  nothing, and the slower thoughts after those, have run only with a stand-in, in simulated time.
- **The closer view and the finer body.** The view, the ends of the room, the set-down in the air and the stride fitted
  to the floor have been checked by tests and by looking at still pictures and the film, not in a real window.
- **Answering at once, and a bare place, with real Claude** (13 December 2026). In the first real session after
  surroundings could be made, Haiku made an ear and a bowl and no scenery in six minutes, and lines typed after a
  making waited up to two and a half minutes for an answer. Since then a typed line is answered as soon as a call can
  be made, in up to 8 words, and a bare place presses on it from two and a half minutes after it is born. A replay of
  that session's typed lines with a stand-in mind had every line answered 2 seconds after it was typed (48 to 152
  seconds before the change). A separate agent then attacked it: a line typed every 15 seconds for 20 minutes left
  the organism silent for the rest of the hour, and a short talk left it without thoughts of its own for 6 minutes.
  Answers now use up no thought, each line is answered so once, and such answers are held to half the hour's calls.
  The same scripts then had lines at 30 and 45 minutes answered in half a second, and its thoughts full after a talk.
  Whether Haiku answers what is said, and makes scenery when a bare place presses, has not been seen.
- **The floor's depth** (13 December 2026). It walks toward the wall and away, round its things, drawn a little
  larger nearer the front. This has been checked by tests, by still pictures drawn side by side with the code before,
  by the film and by films of the game's own loop, with no Claude. Its middle was never inside a thing's box in 40
  minutes of wandering in a room of five things, in 3 hours with the stand-in mind and 16 things, or in 940 legs in
  60 rooms of up to 16 things for each of three body widths. Those boxes are as broad as the last frame drew the
  things; that they match what is seen was judged by eye on stills. It has not been watched in a real window, through
  kitty or half-blocks. Whether Claude places things at depth well is not asked: a thing stands as deep as it was when
  it made it.
- **Its surroundings with real Claude.** Scenery, an open wall, water, a void, air, and things of the new shapes have
  been written only by a stand-in and by chance. Whether Sonnet fills the larger forms well, and whether Haiku sets out
  to make surroundings at all when told that making nothing is most often right, has not been seen. If the forms
  waver, the plan is to drop the outline of its own first, then the row, then the turn.
- **Motion** (swaying, bobbing, flickering, drifting, the air) has been judged from tests and still pictures, not
  watched in a window, and not through kitty or half-blocks.
- **`--speed` with real Claude** has not been checked.
- **Running over ssh** has not been checked.
- **The third review's fixes** have not been reviewed again by a separate agent, and nor have the fixes made after the
  two reviews of its surroundings.
- **While the view eases,** scenery steps in size a quarter of a unit's pixels at a time. This has been measured, not
  watched.

Known and left as it is:

- An esc byte with nothing more read by the end of its frame is taken as the esc key, however short the pause. So
  over a slow link, a paste whose first byte arrives alone can still be read as keys.
- In a fuzz of 2,209 extreme turned-over poses, 39 draw a little below the floor line.
- One extreme body in 150 is clipped at the top of its layer while it blooms.
- Those two figures come from runs made before the body was changed on 12 December 2026 (how its parts are seated and
  how a mass swells). The runs have not been repeated since, so the figures may no longer hold.
- A thing on the floor can have shapes in front of the organism, and those can hide much of its body.
- Crossing the floor, its size changes in four small steps, and while it crosses a thing's line the two can swap which
  is in front in one frame. Walking straight toward the wall or the front it strides side on.
- Under an open wall the floor behind the old line is drawn shorter, as little as 4 units deep where a wall's is 24.
  Its stride is fitted to that, but the boxes it goes round still take the floor to be 32 units deep, so there it
  keeps the wrong distance from its things in depth and can step over the foot of a thing as drawn.
- Where it stands is a share of its own way across, and a broad body is drawn kept in from the ends. Its boxes allow
  for that, but where it stands to use a thing is still the thing's own share, so a broad body near an end uses a thing
  from a little to one side of it, as on the old line before.
- The plain floor is darker for its first ten units down from the wall, as it always was. Now that it walks there,
  stepping onto the lighter part can look like stepping onto a rug. It is left so that old rooms draw the same bytes.
- In a crowded room, or a narrow window, a broad body may find no way to the front or back of a thing, and goes as
  near as it can.
- A body that can move is shown smaller than before, since the view fits the whole floor: at 1400 by 560 a newborn
  with two legs went from 2.40 to 1.71, and one with legs and wings from 1.72 to 1.43.
- A part that would not show at all where it was put is drawn over the rest, which can read oddly: a pale ear over a
  lobe's neck, for example.
- A broad body, or a large thing at the very end of the room, can still be cut at the side of the picture.
- Overlapping copies of one far piece are the same tone, so where they cross only their edges show.
- A sea or field made of copies of a piece of scenery shows a seam where the copies meet. The floor's water pattern has
  none.
- A tall thin thing that sways steps by one pixel partway up.
- With no mind, the things it hangs under an open wall float in the sky.
- The planks floor, closed in, can read as a wall.
- Two sittings at `--speed` overlap in its time, since each starts its clock from the real time.
- With 12 full lines said between you, the decide prompt of the fullest organism the bounds allow is about 11,300
  characters; with none it is about 7,400.

### What its tests cover

| File | Tests | What is tested |
|---|---|---|
| [tests/test_organism.py](../tests/test_organism.py) | 159 | Its life, language, mind and screen: the checker, living with no mind and waiting for matter before a making by chance, touching, feeding and speaking, making and paying for it, saving and loading, the ledger keeping what it still has, tampered files, what its mind is told and asked with a stand-in, the models, the hourly limit, the room's picture, keys and clicks, pasted text, and what the reviews found. |
| [tests/test_organism_mind.py](../tests/test_organism_mind.py) | 33 | What has been said between you: what is typed reaching it with no ear, the newest 24 kept and 12 told in every call, its thought as its answer, nothing typed starting a line of a prompt, the journal, and old saves. Getting unstuck: a full body or room, thoughts that made nothing told back and coming slower, and speaking or making starting the count again. Answering: a typed line thought about at once when its thoughts are spent, using none of them, each line once, held to half the hour and leaving the last 4 calls, carried to the next sitting, answered at once when the game is opened, answered before it says who it is, asked for as an answer in up to 8 words, and speaking waking it from rest unless it is tired. A bare place: pressing soon after birth and a while after it last made some of where it is, told what is still bare, counted by what it holds, not by its body or things. |
| [tests/test_organism_body.py](../tests/test_organism_body.py) | 74 | The drawn body: every act drawn for the bare blob and for forty bodies made by chance, moving over time, where the eye and mouth are, parts seated apart, how a mass swells and what shrinks past that, every part seen, fine limbs over broad ones, standing on the floor line, keeping inside its layer, a stride fitted to the floor, flying with legs, and how long drawing takes. |
| [tests/test_organism_view.py](../tests/test_organism_view.py) | 23 | The picture: how far it closes in and how it eases, a pixel the same size at every zoom, the ends of the room, a moment's move in, the set-down in the air, the bubble and the ring of a sound, clicks on it closed in, and the clock stepping back. |
| [tests/test_organism_surroundings.py](../tests/test_organism_surroundings.py) | 37 | Its surroundings in the language and the picture: shapes of every kind checked and brought inside every bound, weight, things that move, scenery cut to its size and made smaller to fit its place, open walls, water, a void and air, old things, walls and floors checking and drawing to the same bytes as before, scenery fitted into what is seen and never drawing the view back, a wall hiding the distance, the shine at night, a piece as deep whether it moves or not, scenery kept while the view eases, pools of light the same pixels as ever, halos for smaller copies, things hung under an open wall, a blob on its foot, far pieces whole at every zoom, and what chance writes. |
| [tests/test_organism_habitat.py](../tests/test_organism_habitat.py) | 24 | Its surroundings in its life and mind: what is offered and its price by what it holds, the oldest piece fading at 12 and told beforehand, a second air, a seed born as before, unmaking round each kind, sixteen names, feeding and play with many things, colours from its own feeding, saving and loading inside the bounds, the old file kept once, what its mind is told of its room and the forms by its wall, the fullest prompt, 300 lives of 30 makings by chance, the three example rooms written one making at a time, a piece that cannot be named fading nothing, a thing saved as air keeping its name, and with no mind no wall made over far or sky pieces. |
| [tests/test_organism_depth.py](../tests/test_organism_depth.py) | 38 | The floor's depth: where depth is drawn and how large, saves with and without it, a thing on the old line saved and drawn as before, the walk along the old line the same to the tick, arriving exactly, facing, and the stride under a wall and an open sky. Finding a way: round one post, to a place inside a thing, to a place between a thing and the wall, out of a narrow gap between two things, to a thing on the wall behind a thing on the floor, and to a thing beside a wide one with a broad body, never inside a box on the way; boxes as broad as the last frame drew the things, a broad body kept in, and a way found again after a frame draws them broader; 40 minutes of wandering in a room of five things, and 2,400 places fed or wandered to in crowded rooms, none in a thing. What is nearer drawn over what is behind; a thing's front drawn over it only on its line and not in the air; motes at depth and in reach; the view holding the whole floor for one that moves and only where it stands for one that cannot; the head and clicks at depth; a thing made as deep as it was; words for near and far and for straight toward the wall; a copy of scenery pasted again without working out every copy; and how long a frame of the fullest open sky and a way take. Each test was checked to fail with the piece it guards undone. |
| [tests/test_organism_voice.py](../tests/test_organism_voice.py) | 16 | Its voice: every fixed sound, and each of the five shapes of call at three pitches and three slides, made as samples and measured, a stand-in for the player, and the dog's own player handed a pretend `aplay`. Nothing is played. |

### What has been checked

The scripts for the first three runs below are not in the repository. The tests keep smaller versions of the first
two: `test_by_chance_it_grows_with_no_mind_at_all`, and `test_a_tampered_file_never_breaks_it`, which damages 400
files. The first three runs were made before the changes of 12 December 2026 to the body, to the save (what has been
said between you, and how the ledger is trimmed), to the mind, and to growing by chance, which now waits for 50 matter.
They have not been repeated since.

- **Lives grown by chance**, with no Claude: 40 lives of 3 hours each, saved and loaded along the way. None stuck or
  crashed.
- **Damaged saves**, with no Claude: 3,000 save files damaged on purpose. About 440 were refused as damaged, the rest
  loaded and lived on, and none crashed.
- **Simulated days**: three 8-hour days with a stand-in mind and someone present. Each had 12 makings, which was
  the day's limit then (there is none now), and 52 to 53 calls an hour against the limit of 60.
- **One real session with Claude Haiku**, about ten minutes (12 December 2026). It made 6 calls: 3 to decide, 2 to
  write a making down and 1 to say who it is. Every answer fit its schema. It made tails it named "stir" and an eye it
  named "sel". It had no ear, and nothing that was typed appeared in any prompt. (At the time, typed words reached only
  an organism with an ear; they now reach every one, in every call.) Asked who it is, it answered with a list of its
  parts, which is why that question was reworded afterwards. The session ran at the earlier limit of 30 calls an hour.
  A script drove it and mistimed its keys, so the touching and feeding were poorly stood in for.
- **The pictures** (12 December 2026). `docs/grow.gif` and `docs/organisms.png` were made again with
  `demo/organism_film.py` after the organism could make its surroundings. Six of the film's 309 frames were looked at,
  with the six. The film, from seed 23 with no Claude, makes a glow, a thing to rest on, a thing hung on its wall, a
  tentacle, another thing, a mouth, a piece of scenery (stones along the bottom) and a lobe in 4 hours 39 minutes of its
  time. Looking is a judgement, not a measurement.
- **The floor's depth** (13 December 2026), with no Claude. The same frames as the code before were drawn byte for byte
  on the old line: a bare newborn fed and not, at noon and night, two sizes; a thing all in front of it; and a copy of
  one real organism's save at noon and night, two moments, three sizes, with the view it had then. The walk from 0.3
  to 0.9 is the same in every one of its 74 ticks. Still pictures were drawn side by side with the code before, in that
  save, a grown room of six things, an open sky with bushes, and with the log, and were looked at. Each new test was
  run alone with the piece it guards undone, 38 times, and failed each time but one: dropping the case for the old
  line in `feet`, which gives the same number without it. Frame times at 1400 by 560 and 2800 by 1200, walking to the
  wall and back, were a median of 1.8 to 4.8 ms after the first frame and at most 5.6 ms, against 2.0 to 6.3 ms and
  7.1 ms before; a first frame took up to 28 ms in both. Finding a way past 16 things took 6 ms.
  `docs/grow.gif` (298 frames) and `docs/organisms.png` were made again. Both now differ from before: its life by
  chance changes once it wanders in depth, and the creatures are drawn smaller. Looking is a judgement, not a
  measurement. Those frame times leave out the fullest open sky, which a review then found slower: see the next
  entry.
- **The floor's depth, mended after review** (13 December 2026), with no Claude. Two reviews, one attacking the code and
  one looking at films of the game's own loop, found these, each reproduced before it was mended:
  - It walked through a thing on the floor to use a thing on the wall behind it (29 times in 3 hours with the stand-in
    mind), or to use a thing whose place was inside a wide one. A place inside a thing is now moved in front of it, and
    a way never ends inside a thing or goes through one to reach a place it cannot see.
  - Its boxes took the room to be 200 units wide. With the log beside it the floor is drawn about 71 units a share, so a
    broad body walked through furniture. Boxes are now as broad as the last frame drew the things, at their size, with
    a broad body kept in as it is drawn, and a way is found again when that changes.
  - Pasting a copy of ground scenery again worked out every copy of the piece each time. In the fullest open sky at
    night (10 swaying pieces of 12 copies, 2 in front, 10 or 16 things, 6 motes) a frame took a median of 16 to 19 ms.
    At e0c05f6, with the 6 things on the floor and 4 on the wall that fit on its one line, it took 6.3 and 8.1 ms. Each
    copy is now worked out once a frame. The same script now gives a median of 7.0 to 7.6 ms at 1400 by 560 and 8.5 to
    9.2 ms at 2800 by 1200, at most 10.1 ms: about 1 ms over e0c05f6. A first frame takes up to 57 ms, against 54.
    The five rooms above now give a median of 1.8 to 4.4 ms and at most 5.0 ms. A way past 16 things takes about 6 ms.
  - Walking past a thing, its front was drawn over the body within about 5 units of its line, and the pillow of a bed
    over a body flying above it. That front is now drawn over it only on the very line it uses the thing from, and not
    when it is more than 2 units off the floor. The 12 pinned frames of the old line still draw the same bytes.
  - Its stride toward the wall under an open sky was fitted to a wall's floor, 2.7 times too long. It is now fitted to
    the floor drawn where it is.
  - A thing straight toward the wall was told as "behind you". It is now "toward the wall from you".
  - Once the boxes were broader, 73 of 8,000 places to wander to and 88 of 8,000 motes in crowded rooms landed in a
    thing. A place is now moved out of things up to 12 times, not 4, and none did.
  Each fix has a test, and each test was run alone with its fix undone, 18 times, and failed every time. Films of the
  game's loop at 150 by 40 with and without the log had its middle inside a box in no frame. The review's fuzz of 940
  legs for each of three body widths found it inside a box on no leg (10 and 89 legs for the two broader bodies
  before). `docs/grow.gif` and `docs/organisms.png` were made again, since wandering round broader boxes changes its
  life by chance, and looked at.
- **Its surroundings, played** (12 December 2026), with no Claude. With a stand-in mind that writes figures, an
  organism lived 6 hours of its time, fed every 20 minutes: 26 makings (4 pieces of scenery, an open wall, a floor of
  water), none refused. With a stand-in that fills every form at random within its stated bounds, another lived 6 hours:
  25 makings (10 pieces of scenery), none refused. Three lived 5 hours each by chance: 7 to 9 makings each, none
  refused, among them an open red sky with air, and pieces on the ground and along the bottom. Their rooms were looked
  at, by day and at night. A copy of one real organism's save (10 parts, 6 things, bare wall and floor) loads, draws the
  same bytes as before in 12 of 12 frames (noon, dusk and night, four sizes), and is offered scenery, air, things on its
  floor and wall, and its wall and floor. Before, it could make only an ability, its body, its wall or its floor.
- **Review.** Three rounds of adversarial review of the code by separate AI agents were run, and their findings
  fixed. The fixes of the third round were run again against the reviewers' own scripts and given regression tests,
  but not reviewed again by a separate agent.
- **Its surroundings, reviewed** (12 December 2026). Two more agents checked them: one tried to break the code, one
  drew furnished rooms, a garden, mountains, a shore, a cave and twelve lives by chance and looked at each. Of their
  findings, 15 were fixed, each with a test that fails when its fix is undone. The rest are under known and left. After
  the fixes, rooms made before draw the same bytes as before in 336 of 336 frames, those with things hung on the wall
  included. In the fullest room the bounds allow, at night while the view eases in, a frame took a median of 19 ms and
  at worst 40 to 52 ms, against the 66 ms of a frame at 15 a second; before the fixes it was 58 and 75.

### What its calls cost

The price is the cost reported for the session. As [for the dog](#what-a-call-costs), under a subscription login that
is not a bill, but calls count against your usage.

| Calls | Time | Reported cost |
|---|---|---|
| 6 calls, haiku, the one real session (12 December 2026) | 3.5 to 5.1 s each | $0.0055 in all |
