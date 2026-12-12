# How far it has been checked

What has been tested, what has been measured, and what nobody has tried yet. Each entry is true as of
its date.

**In short:** 234 tests pass in about 20 seconds (12 December 2026). They use a stand-in for Claude and
simulated time. The mind, the things in the room and teaching itself have each also run with real Haiku. Nobody
has lived with the dog for a day yet, and how it moves has not been judged in a real window.

```bash
.venv/bin/python -m unittest discover tests
```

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
- **Sound on Linux.** The Linux players are untested. How good the sounds are has to be judged by ear.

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
| Sound | When each one is heard, muting, going quiet in another window, and real files going to `afplay` on a Mac. |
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
  "want to go for a walk?", "where's your duck?", petting and coming home after four hours, were each asked once per version
  of the prompt. Then a 13-minute visit with nine things said and done was run four times while it was being fixed. In
  the last run the dog's first step fitted all nine, in my judgement: "dinner soon" sent it sniffing, then to its bowl;
  "no! get off the bed!" made it sulk; "it's ok, come here" brought it back. Calls took 4 to 7 seconds and about $0.0012 each.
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
about every 2 minutes, and whenever you do something, up to the cap of 30 an hour. With nobody there it is as below.

Calls in a simulated hour with a stand-in narrator, five seeds each, measured again after the attention,
memory and greeting changes (7 December 2026; feed, pet, walk and play twice each, evenly spread). This was before
the rule that [nobody there means no call](mind.md#when-it-thinks).

| Dog | Left alone | You feed, pet, walk and play with it 8 times |
|---|---|---|
| Puppy | 16–20 calls | 25–29 calls |
| Grown | 9–13 calls | 14–19 calls |

With that rule, in a test of two hours left alone, calls dropped from 22 to 6, most of them in the first 10
minutes and then one an hour; with someone there, it made 25.

Before the lower brain, one real run made about 10 calls in 75 seconds, each answer setting off the next.

## What a call costs

Prices are list price, as the `claude` command reports it. Under a subscription login that is not a bill, but calls
count against your usage.

| Call | Time | Tokens | List price |
|---|---|---|---|
| Lean, haiku, a narration (one call, 7 December 2026) | 2.3 s | about 2,000 in, 111 out | $0.00045 |
| Lean, haiku, with the things in the room (25 calls, 10 December 2026) | 2–5 s | | about $0.0006 |
| Lean, haiku, deciding what the dog does (22 calls, 11 December 2026) | 5–7 s | | about $0.0011 |
| Lean, haiku, with the research and what just happened (13 calls, 11 December 2026) | 4–7 s | | about $0.0012 |
| Setup stripped out, haiku, earlier | 2.6–4.1 s | | |
| Full setup, haiku, the old "what next" prompt (one call) | about 9 s | about 48,000 of setup, mostly read from cache after the first | $0.0105 |
| Full setup, opus (median) | | about 35,000 | $0.18 |

Until 7 December 2026 each call carried your full Claude Code setup. Measured then with opus, the dog's own text was
1–2% of the tokens, and 97% of the cost was Claude Code's own context. Opus has not been measured
lean; the CLI's own price table puts a lean opus call at about $0.02–0.04.

## Behaviour against the research

The design document's checks (7 December 2026), all with simulated time and fixed seeds. Its thresholds
were chosen for the direction of each finding, not effect sizes from the papers. Cue learning,
extinction, spaced against massed tries and smell leading seeking are among the tests above.

| Check | Result |
|---|---|
| Praise against food, 2,000 choices each | 20 typical dogs went to you in 43–51% (average 46%); 10 food-minded dogs, 37% |
| Attention, over 30 dogs at a range of hunger | Begging was picked about 9 times as often while you attended (49% against 5%); sneaking was picked 18% of the time while you did not, and never while you did |
| Forgetting | A barely felt event is gone after a day; a walk is not |
| Vocabulary, 1,000 dogs, a simulated year each | 69% knew fewer than 30 words (median 20); 16 dogs knew over 100 |
| Sleep, three dogs left alone a whole day | Slept 41–43% of it, in 23–24 bouts |
| Seeking time on new smells after a walk, ten dogs | About 0.63 (other groups of ten, 0.57 to 0.62); the threshold is half |

- **Smell** passes, but not by much.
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
