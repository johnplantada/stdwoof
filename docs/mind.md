# The mind

The dog's choices are made in code ([mypet/canine.py](../mypet/canine.py)), not by Claude, but for one part
of its life: what it does with the things in the room (see [The things in the room](#the-things-in-the-room)). Now and then
the game asks Claude Haiku to put what the dog is doing, and why, into a thought of at most 8 words.
When you talk to it, Haiku hears the tone, and words a thought from what the dog caught (see [What you
say](dog.md#what-you-say)). While the dog sleeps, its mind looks at the dog's traits, its bond with you and its strongest
memories now (see [What it remembers](dog.md#what-it-remembers)) and says who it has become. That description is shown to you (`i`) and never goes
back into any prompt, so it cannot steer the dog.

The thoughts in English are the game's conceit, not dog science. A dog does not think in sentences;
the bubble is a narration of its state (what it chose, the drive behind it, what is around), written
by a language model. With the mind off, or `claude` missing, the whole dog still works: it chooses,
learns, smells, remembers, greets you and answers what you say. The worded thoughts go, replaced by
a few plain ones from a list, and it leaves the things in the room alone.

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
`pet.json` too. Claude directs this: with a thought it may send up to three steps, such as carrying the
bone to bed and then chewing it there. They ride on the thought call, so they make no calls of their own.
The code ([mypet/things.py](../mypet/things.py)) keeps a tight hold:

- **A fixed list.** Claude picks from the things and acts above. Any other step is dropped.
- **You come first.** Anything you do with the dog ends what it was sent to do, and it drops what it
  carries. While it is busy with you, a direction waits up to a minute, then is let go.
- **Needs come first.** Asleep, very hungry or worn out, it is not sent anywhere.
- **Boredom.** What it used in its last six steps is not offered again. Asked only to vary them, Haiku
  went back to the duck every time.

Praise or a treat within 15 seconds is a lesson, as for anything it does, and Claude is told what was rewarded.
It remembers what it did, and a wish may grow from a thing it has used. Each direction is in the journal
(`direct`, `direct.refused`).

## When it thinks

Haiku is the dog's cortex, the part that puts things into words. A lower brain
([mypet/canine.py](../mypet/canine.py)) decides when to ask it, loosely modelled on [research on dogs](research.md):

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
- **A hard cap.** It makes at most 30 calls of its own an hour (`MY_PET_THOUGHTS_PER_HOUR`). Your
  chat is always answered. A thought it lets go by changes nothing it does.
- **Nobody there, no call.** An idle thought 10 minutes after your last key, click or return to the
  window is a plain one from a list, because no one would read it. A window out of focus alone is not
  enough, since the dog may still be in sight beside the pane you type in. One such thought an hour
  still goes to the mind, so a dog left alone may still come to wish for something.
  ([How many calls that makes](testing.md#how-often-it-thinks).)

## What a call sends

It goes through the `claude` command and the login you already have, and nothing else of your
setup. Each call runs `claude -p --safe-mode --tools "" --strict-mcp-config --disable-slash-commands`
with the dog's instructions as the whole system prompt (`--system-prompt`). So your CLAUDE.md, skills,
plugins, hooks, MCP servers and Claude Code's own tools and system prompt are left out. As a guard,
a call is cut off once it has cost $0.25 (`--max-budget-usd`); that call is still paid for and its
answer is lost, so the cap sits well above a normal call. What is sent is the dog's own prompt: its
name, what it is doing and why, and, for the tone call only, what you typed. All of it goes to
Anthropic.

Calls count against your Claude usage; under a subscription login the list price is not a bill. What calls have
cost and how long they took is in [Testing](testing.md#what-a-call-costs).

The code, not the model, decides what the dog does, but for the things in the room. Haiku's thought cannot change it, and the tone it
hears is one of five labels; anything else counts as neutral. Training follows the plan and your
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
