# The mind

Claude Haiku decides what the dog does. Each time it is asked, it plans the dog's next couple of minutes and gives it
a thought of at most 8 words (see [What it decides](#what-it-decides)). The lower brain, in code
([mypet/canine.py](../mypet/canine.py)), tells it what pulls at the dog, and chooses when there is no plan.
When you talk to it, the same call hears your tone and decides what the dog does about it (see [What you
say](dog.md#what-you-say)). While the dog sleeps, its mind looks at the dog's traits, its bond with you and its strongest
memories now (see [What it remembers](dog.md#what-it-remembers)) and says who it has become. That description is shown to you (`i`) and never goes
back into any prompt, so it cannot steer the dog.

The thoughts in English are the game's conceit, not dog science. A dog does not think in sentences, or plan two
minutes ahead. With the mind off, or `claude` missing, the whole dog still works: it chooses by its lower brain,
learns, smells, remembers, greets you and answers what you say from the words it knows. The worded thoughts go, replaced by
a few plain ones from a list, and it leaves the things in the room alone.

## What it decides

A plan is up to 12 steps, each a behaviour of the dog's own (sniff, lie down, go to you, bow to play, an ability it
taught itself) or something to do with [a thing in the room](#the-things-in-the-room). It is asked for a couple of
minutes at a time because the dog starts something new every 10 to 15 seconds: a call for each would be hundreds an
hour, and the dog would stand waiting 5 seconds for every one.

**What it is told.**

- **What dogs are like.** A dozen findings from [the research](research.md) in plain words: they live in the moment,
  learn what predicts what, hear tone apart from words, and so on. They are there to reason from. No rule says "if
  scolded, sulk"; that is left to Haiku. They are `HOW_DOGS_ARE` in [mypet/mind.py](../mypet/mind.py), the place to
  change how the dog thinks.
- **What just happened.** Up to 14 entries from the last half hour, oldest first, each with how long ago: what you said,
  word for word, and in what voice; what you did; what the dog did, and its thought when it answered you. The last thing you said or did is picked
  out when it is under two minutes old, and the plan is to start from it. The game's own news, such as a trick going up
  a level, is left out: the dog would not notice it, and Haiku took it for the last thing that happened.
- **How the dog is.** Its hunger, energy and spirits, what is in the room, and everything it can do, with how hard each
  pulls at it and why, what was rewarded, and what it is bored of. The pulls carry the dog's traits, its bond with you and
  what it has learned (see [How it chooses](dog.md#how-it-chooses)). They are for when nothing that happened outweighs them.

**What code keeps hold of.**

- **The list.** Only what the dog can do is offered: no showing off before it knows a trick, and nothing a scolding has
  taught it not to do. Any other step is dropped. A behaviour may come twice at most, never twice running, and the
  same thing done the same way once.
- **You come first.** Anything you do with the dog ends the plan, and Haiku is asked again. An answer that was on its way
  when you did it is thrown away.
- **Learning.** What your words come to mean, and how strong a trick is, come only from practice. A trick whose name it
  has learned is done at once when you say it, and Haiku's plan follows.
- **The body comes first.** Asleep, very hungry (over 80) or worn out (energy under 15), it follows no plan. Nor does a
  plan keep it up when it is drowsy, or at night when it is tired (energy under 70).

**When there is no plan**, the lower brain chooses: at the start, after you have done something with it, while an
answer is on its way, when a plan runs out early, when the hour's calls are used up, and when nobody is there. With you
there, Haiku made about 8 in 10 of the choices in [a test](testing.md#what-has-run-for-real). The journal says who made each (`decide`, with
`by`: `its mind` or `itself`).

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

A toy can be carried to the bed, the box, the food bowl, the window or you, and stays where it is left, in
`pet.json` too. Only Claude sends the dog to these. The code ([mypet/things.py](../mypet/things.py)) keeps the list of
what can be done with each. What the dog used in its last six steps with them is not offered again: asked only to
vary them, Haiku went back to the duck every time. While the dog is busy with you, a plan waits up to a minute, then
is let go.

Praise or a treat within 15 seconds is a lesson, as for anything it does, and Claude is told what was rewarded.
It remembers what it did, and a wish may grow from a thing it has used. Each direction is in the journal
(`direct`, `direct.refused`).

## When it thinks

- **You did something.** Haiku is asked about 1.5 seconds later, if the last thought was at least 10 seconds ago. The
  same thing again within a minute waits out the usual cooldown instead. Your words are sent at once.

For the rest, a lower brain ([mypet/canine.py](../mypet/canine.py)) decides when to ask, loosely modelled on
[research on dogs](research.md). The steady pace for a new plan is the game's own.

- **A plan running out.** With you there, the next plan is asked for when the last is on its final step, but no
  sooner than an even share of the hour after the last thought: every 2 minutes at 30 calls an hour. So the calls
  do not run out early in the hour. Allow more calls and it asks sooner.
- **Stirred up, then settling.** Feeding, playing, a walk, petting, training or talking stir it up.
  The stir fades with a 45-second half-life. Only what you do counts. Its own doings (zoomies,
  learned tricks, coming back from a place) never stir it, so it can't talk itself into a loop.
- **Used to it.** The same thing again within a minute stirs it half as much each time.
- **A cooldown.** A grown dog has at least 40 seconds between its own thoughts. Left alone, it thinks
  every 2.5 to 5 minutes. A puppy is stirred 1.6 times as much and thinks 1.6 times as often. It
  settles down as it grows, the way Berners do.
- **Feelings.** Seeking, play, being near you, loneliness and rest feed the drives it chooses from.
  These are after Panksepp's mammal emotion systems. As a Bernese, it leans toward being near you.
- **Naps.** Dogs sleep in bouts through the day. Left alone for 5 minutes after 25–45 minutes awake,
  it naps for 15–35 minutes. Asleep it has no thoughts of its own.
- **A hard cap.** It makes at most 30 calls an hour (`MY_PET_THOUGHTS_PER_HOUR`). What you say
  counts toward them, but is always answered. With the calls used up, the lower brain chooses. A lively hour of doing things with it can
  reach the cap; `,` (settings) allows up to 120.
- **Nobody there, no call.** An idle thought 10 minutes after your last key, click or return to the
  window is a plain one from a list, and no plan is asked for, because no one would see it. A window out of focus alone is not
  enough, since the dog may still be in sight beside the pane you type in. One such thought an hour
  still goes to the mind, so a dog left alone may still come to wish for something.
  ([How many calls that makes](testing.md#how-often-it-thinks).)

## What a call sends

It goes through the `claude` command and the login you already have, and nothing else of your
setup. Each call runs `claude -p --safe-mode --tools "" --strict-mcp-config --disable-slash-commands
--no-session-persistence`, at low effort, with a JSON schema for the answer, and the dog's instructions as the whole system prompt (`--system-prompt`). So your CLAUDE.md, skills,
plugins, hooks, MCP servers and Claude Code's own tools and system prompt are left out. As a guard,
a call is cut off once it has cost $0.25 (`--max-budget-usd`); that call is still paid for and its
answer is lost, so the cap sits well above a normal call. What is sent is the dog's own prompt: its
name, its state, what it is doing and why, what it may do next, and what happened in the last half hour, what you typed
included. So a sentence may be sent again with later calls for up to half an hour. All of it goes to Anthropic.

Calls count against your Claude usage; under a subscription login the list price is not a bill. What calls have
cost and how long they took is in [Testing](testing.md#what-a-call-costs).

Haiku decides only by picking from the list, and nothing it writes is run. The tone it
hears is one of five labels; for anything else the game guesses from the punctuation. Training follows the plan and your
rewards. If `claude` is missing, signed out or fails three times in a row, the dog goes on choosing and living
just the same; its thoughts shrink to a few plain ones, it leaves the things in the room alone, and the top right of the screen says why.
`./pet --no-mind` turns the mind off.

## Teaching itself

This is the game's playful side, not dog science. Now and then (about one thought in ten may carry
one) the narrator may name something the dog longs for that is on none of its lists: to dig at the rug,
to chase its tail, to go to the beach. The wish is kept only if it grows out of something the dog has
known for itself, such as a behaviour it has done, the park it has been walked in, a smell it has
sniffed out, or a thing it taught itself before. The code checks two things: that what it names as the
root is really among its experiences, and that the wish has a word of that root in it (a bigger park
from the park, digging for a bone from the smell of a bone). That is a crude link, not understanding,
but it means a dog walked only in the park cannot wish for a beach it has never smelt.
Chat cannot start a wish. Then it asks Haiku to write the new thing down in a small dog language of
its own ([mypet/learned.py](../mypet/learned.py)):

- **An ability** is two to eight key poses over a few seconds (stand, sit, down, bow, beg or belly-up,
  each tilted, turned, lifted or rolled, with the head, tail and legs set), a tail wag, a sound, where in
  the room to go first, and a small effect: dirt, hearts, sparkles, notes, a splash, Zs or leaves.
- **A place** is a sky, a ground and a path, something far off (hills, mountains, waves, dunes, a city),
  something near (trees, pines, rocks, flowers, shells, cactus, lampposts, reeds), and up to four extras
  (sun, moon, clouds, stars, birds, snow, rain, bubbles). The dog visits it on the lead like the park.

What Haiku writes is never run as code. The game checks it, keeps only what the language allows, clamps
every number, strips anything that is not plain text, and refuses what it cannot read.

The dog doesn't learn the moment it wishes: it sleeps on it. Soon after, it takes a short nap, and
the new thing is worked out during that nap, one per nap. When it wakes, it does it. From then on an
ability competes with its other behaviours, and you can ask for an ability by name once the dog knows
the word (say it, then reward it).

It learns at most 3 new things a day (`MY_PET_LEARN_PER_DAY` changes that), and a try that fails still
counts, so the cost stays bounded: at most a few extra calls a day. Press `i` to see what it has taught
itself.
