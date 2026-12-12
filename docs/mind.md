# The mind

Claude Haiku decides what the dog does. Each time it is asked, it plans the dog's next couple of minutes and gives it
a thought, which it is asked to keep to 8 words (see [What it decides](#what-it-decides)). The lower brain, in code
([mypet/canine.py](../mypet/canine.py)), tells it what pulls at the dog, and chooses when there is no plan.
When you talk to it, the same call hears your tone and decides what the dog does about it (see [What you
say](dog.md#what-you-say)). While the dog sleeps, once it has 8 new memories, its mind looks at the dog's traits, its
bond with you and its 12 strongest memories now (see [What it remembers](dog.md#what-it-remembers)) and says who it has
become. That description is shown to you (`i`) and never goes back into any prompt, so it cannot steer the dog.

The thoughts in English are the game's conceit, not dog science. A dog does not think in sentences, or plan two
minutes ahead. With the mind off, or `claude` missing, the whole dog still works: it chooses by its lower brain,
learns, smells, remembers, greets you and answers what you say from the words it knows. The worded thoughts go,
replaced by a few plain ones from a list, and it leaves the things in the room alone.

This page is about the dog. The organism's mind works differently: see [Its mind](organism.md#its-mind).

## What it decides

A plan is up to 12 steps (Haiku is asked for 10 to 12), each a behaviour of the dog's own (sniff, lie down, go to you,
bow to play, an ability it taught itself) or something to do with [a thing in the room](#the-things-in-the-room). It is
asked for a couple of minutes at a time because the dog starts something new about every 10 seconds: a call for each
would be hundreds an hour, and the dog would stand waiting several seconds for every one
([how long a call takes](testing.md#what-a-call-costs)).

**What it is told.**

- **What dogs are like.** A dozen findings from [the research](research.md) in plain words: they live in the moment,
  learn what predicts what, hear tone apart from words, and so on. They are there to reason from. No rule says "if
  scolded, sulk"; that is left to Haiku. They are `HOW_DOGS_ARE` in [mypet/mind.py](../mypet/mind.py), the place to
  change how the dog thinks.
- **What just happened.** Up to 14 entries from the last half hour, oldest first, each with how long ago: what you said,
  word for word up to 300 characters, and in what voice; what you did; what the dog did, and its thought when it
  answered you. The last thing you said or did is picked out when it is under two minutes old, and the plan is to start
  from it. The game's own news, such as a trick going up a level, is left out: the dog would not notice it, and Haiku
  took it for the last thing that happened.
- **How the dog is.** Its hunger, energy and spirits, what is in the room, and everything it can do, with how hard each
  pulls at it and why, what was rewarded, and what it is bored of. The pulls carry the dog's traits, its bond with you
  and what it has learned (see [How it chooses](dog.md#how-it-chooses)). They are for when nothing that happened
  outweighs them.

**What code keeps hold of.**

- **The list.** Only what the dog can do is offered: no showing off before it knows a trick, and nothing a scolding has
  come to outweigh. Any other step is dropped. A behaviour may come twice at most, never twice running, and the same
  thing done the same way once.
- **You come first.** Feeding, playing, a walk, petting, a treat, praise, a training try or talking ends the plan, and
  Haiku is asked again. An answer that was on its way when you did it is thrown away. A trick asked for by its number
  does not end the plan: the dog does the trick and goes on with it.
- **Learning.** What your words come to mean, and how strong a trick is, come only from practice. A trick whose name it
  has learned is done in code as soon as the call has heard your tone, and Haiku's plan follows. With the mind off it is
  done at once.
- **The body comes first.** Asleep, very hungry (over 80) or worn out (energy under 15), it follows no plan. Too hungry
  or worn out, Haiku is asked for a thought alone. Nor does a plan keep it up when it is drowsy, or at night (10 in the
  evening to 6 in the morning) when it is tired (energy under 70).

**When there is no plan**, the lower brain chooses: at the start, after you have done something with it, while an answer
is on its way, when a plan runs out early, when the hour's calls are used up, and when nobody is there. With you there,
Haiku made about 8 in 10 of the choices in [a test](testing.md#what-has-run-for-real). The journal says who made each
(`decide`, with `by`: `its mind` or `itself`).

## The things in the room

| Thing | What the dog can do with it |
|---|---|
| Rope | shake, toss, carry |
| Squeaky duck | squeak, toss, carry |
| Bone | chew, carry |
| Blanket | snuggle into, carry |
| Cardboard box | hide in it; toys can be put in it |
| Water bowl | drink |
| Lamp | tug its cord, which turns it on or off until the next part of the day |
| Plant | dig in its pot |

A toy can be carried to the bed, the box (all but the blanket, which is too big for it), the food bowl, the window or
you, and stays where it is left, in `pet.json` too. Only Claude sends the dog to these. The code
([mypet/things.py](../mypet/things.py)) keeps the list of what can be done with each. What the dog used in its last six
steps with them is not offered again: asked only to vary them, Haiku went back to the duck every time. While the dog is
busy with you, a plan waits up to a minute, then is let go.

Praise or a treat within 15 seconds is a lesson, as for anything it does, and Claude is told what was rewarded. It
remembers what it did, and a wish may grow from a thing it has used. Each direction is in the journal (`direct`,
`direct.refused`).

## When it thinks

- **You did something.** Haiku is asked about 1.5 seconds later, or once the last thought is 10 seconds old if that is
  later. The same thing again within a minute waits out the usual cooldown instead. Your words are sent at once. A
  sentence typed while the last one is still being heard is answered in code, from the words the dog knows and your
  punctuation.

For the rest, a lower brain ([mypet/canine.py](../mypet/canine.py)) decides when to ask, loosely modelled on
[research on dogs](research.md). The steady pace for a new plan is the game's own.

- **A plan running out.** With you there, the next plan is asked for when the last has one step left to do or none, but
  no sooner than an even share of the hour after the last thought: every 2 minutes at 30 calls an hour. So the calls do
  not run out early in the hour. Allow more calls and it asks sooner.
- **Stirred up, then settling.** Feeding, playing, a walk, petting, training or talking stir it up. The stir fades with
  a half-life of about 45 seconds: 35 for the steadiest dog, 55 for the most easily stirred. Only what you do counts.
  Its own doings (zoomies, learned tricks, coming back from a place) never stir it, so it can't talk itself into a loop.
- **Used to it.** The same thing again within a minute stirs it half as much each time.
- **A cooldown.** A grown dog has at least 40 seconds between its own thoughts. Left alone, it thinks every 2.5 to 5
  minutes. A puppy is stirred 1.6 times as much and thinks 1.6 times as often. It settles down as it grows, the way
  Berners do.
- **Feelings.** Seeking, play, being near you, loneliness and rest feed the drives it chooses from. These are after
  Panksepp's mammal emotion systems. As a Bernese, it leans toward being near you.
- **Naps.** Dogs sleep in bouts through the day. Left alone for 5 minutes after 25 to 45 minutes awake, it naps for 15
  to 35 minutes. Asleep it has no thoughts of its own.
- **A cap.** Of its own accord it makes at most 30 calls in any hour (`MY_PET_THOUGHTS_PER_HOUR`), the calls it
  makes asleep included. What you say counts toward them, but is sent even when they are used up, so an hour with much
  talk can pass 30. With the calls used up, the lower brain chooses. A lively hour of doing things with it can reach the
  cap; `,` (settings) allows 0 to 120. The count is kept only while the game runs: start the game again and it starts
  again.
- **Nobody there, no call.** An idle thought 10 minutes after your last key, click or return to the window is a plain
  one from a list, and no plan is asked for, because no one would see it. A window out of focus alone is not enough,
  since the dog may still be in sight beside the pane you type in. One such thought an hour still goes to the mind, so a
  dog left alone may still come to wish for something. ([How many calls that makes](testing.md#how-often-it-thinks).)

## What a call sends

It goes through the `claude` command and the login you already have, and nothing else of your setup. Each call runs
`claude -p --safe-mode --tools "" --strict-mcp-config --disable-slash-commands --no-session-persistence`, at low effort,
with a JSON schema for the answer, and the dog's instructions as the whole system prompt (`--system-prompt`). So your
CLAUDE.md, skills, plugins, hooks, MCP servers and Claude Code's own tools and system prompt are left out. The model is
`haiku` unless you choose another in settings (`,`) or with `MY_PET_MODEL`; this page says Haiku for whichever it is. As
a guard, a call is cut off once it has cost $0.25 (`--max-budget-usd`); that call is still paid for and its answer is
lost, so the cap sits well above a normal call. A call that takes over 120 seconds is given up. What is sent is the
dog's own prompt: its name, its state, what it is doing and why, what it may do next, and what happened in the last half
hour, what you typed included. So a sentence may be sent again with later calls for up to half an hour. After that, the
dog's memory of it may still be sent, when it is asked who it has become. A memory is told with only the words of yours
that the dog knows, or as the thought Haiku had at the time. All of it goes to Anthropic, or to the provider your
`claude` is set up to use if that is another.

On your own disk, your sentences are kept in three places: [the journal](guide.md#the-journal), which holds every call
whole and keeps its 14 newest daily files (`MY_PET_LOG=0` runs without it); the last 8 lines said, in `memory.json`; and
the last 14 things that happened, in `pet.json`. Beside each of those two files is the save before it, as `.bak`, with
the sentences it held then. Single words from them stay longer, in what the dog has learned and remembers.

Calls count against your Claude usage; under a subscription login the list price is not a bill. What calls have cost and
how long they took is in [Testing](testing.md#what-a-call-costs).

Haiku decides only by picking from the list, and nothing it writes is run. The tone it hears is one of five labels; for
anything else the game guesses from the punctuation. Training follows the training plan (`mypet/plan.toml`) and your
rewards. If `claude` is missing, signed out or fails three times in a row, the dog goes on choosing and living just the
same; its thoughts shrink to a few plain ones, it leaves the things in the room alone, and the top right of the screen
says why. The mind then stays off until you turn it on again in settings (`,`) or start the game again.
`./pet --no-mind` turns the mind off.

## Teaching itself

This is the game's playful side, not dog science. Now and then (about one thought in ten may carry one) Haiku may name
something the dog longs for that is on none of its lists: to dig at the rug, to chase its tail, to go to the beach. The
wish is kept only if it grows out of something the dog has known for itself, such as a behaviour it has done, the park
it has been walked in, a smell it has sniffed out, or a thing it taught itself before. The code checks two things: that
what it names as the root is really among its experiences, and that the wish has a word of that root in it (a bigger
park from the park, digging for a bone from the smell of a bone). That is a crude link, not understanding, but it means
a dog walked only in the park cannot wish for a beach it has never smelt. Chat cannot start a wish. Then it asks Haiku
to write the new thing down in a small dog language of its own ([mypet/learned.py](../mypet/learned.py)):

- **An ability** is two to eight key poses over a few seconds (stand, sit, down, bow, beg or belly-up, each tilted,
  turned, lifted or rolled, with the head, tail and legs set), a tail wag, a sound, where in the room to go first, and a
  small effect: dirt, hearts, sparkles, notes, a splash, Zs or leaves.
- **A place** is a sky, a ground and a path, something far off (hills, mountains, waves, dunes, a city), something near
  (trees, pines, rocks, flowers, shells, cactus, lampposts, reeds), and up to four extras (sun, moon, clouds, stars,
  birds, snow, rain, bubbles). The dog visits it on the lead like the park.

What Haiku writes is never run as code. The game checks it, keeps only what the language allows, clamps every number,
strips anything that is not plain text, and refuses what it cannot read.

The dog doesn't learn the moment it wishes: it sleeps on it. Once it is calm, it takes a short nap, 3 minutes at most,
and the new thing is worked out during that nap, one per nap. It wakes from the nap within 15 seconds of the answer, and
does it. From then on an ability competes with its other behaviours, and you can ask for an ability by name once the dog
knows the word (say it, then reward it).

It learns at most 3 new things a day (settings or `MY_PET_LEARN_PER_DAY` change that), and a try that fails still
counts, so the cost stays bounded: at most a few extra calls a day. It keeps the 40 newest in `learned.json`; an older
one is forgotten. Press `i` to see what it has taught itself.
