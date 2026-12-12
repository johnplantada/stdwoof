# How the dog works

Everything here is worked out in code and goes on with or without Claude, except where Claude or Haiku is named.
Claude decides what the dog does next, from the pulls described in [How it chooses](#how-it-chooses); how is in
[The mind](mind.md#what-it-decides). The studies cited are listed in [Research](research.md). The numbers are
design choices, not measurements.

## Growing up

The dog grows with what you do together: each meal, walk, game of fetch, training try and visit
to a place it taught itself. It grows by at most 18 a day, however much you play, so a puppy becomes
a young dog (40) on its third day at the soonest, and a grown dog (120) on its seventh.

## Training

The plan is [mypet/plan.toml](../mypet/plan.toml), worked top to bottom: Sit and Spin first, then the
tricks that build on them, and some only once the dog is a young dog or grown.

Training is trials. Each press of `t` says the trick's name and the dog tries. A new trick works about
one try in ten, by luck; after that it works about as often as the trick is strong. Reward a try that
worked, no later than 6 seconds after the trick ends, with a treat (`r`) or praise (`g`), and the trick
grows stronger. A try you asked for that worked and got nothing weakens it a little (extinction; a
show-off of its own accord does not count), so a trick you keep asking for and never reward slips;
rewards bring it back faster than it was first learned. Rewarding a try that did not quite work helps a
little (shaping). Whether it fumbles, does it slowly or does it cleanly follows the trick's strength. A
typical dog finds praise worth nearly as much as a treat; a food-minded one less. The game has no maze,
but these weights are checked against the maze test in Cook et al. 2016, your praise one way and the bowl
the other: a typical dog goes to you a little under half the time (see
[Testing](testing.md#behaviour-against-the-research)). Treats and praise in training are good things from
you, so they also build the bond (see [You and your dog](#you-and-your-dog)).

Five tries make a session, or fewer if 90 seconds pass with no try, and then it rests until 4 minutes
after the last try. Sessions spread out learn more: a session 6 hours or more after the last one of that
trick counts fully, one straight after about half (spaced beats massed, Meyer & Ladewig 2008). The
strength is shown as levels, one for each number in the trick's `sessions` in the plan: at level 2 a trick
shows up at the bottom right and opens the tricks after it; at the top level it is mastered. A dog that is
too hungry (over 80) or too tired (energy under 20) will not train; both limits are in the plan.

Each try says the trick's name, so the name is a cue like any other (see
[Learning by reward](#learning-by-reward)). A reward after the try teaches it, and it shares that lesson
with the `t` key, the smell of the treat and the place. A try that gets nothing takes a little from it, a
show-off of its own accord included. While the name is a word the dog knows, saying it (return, then
"sit") asks for the trick. A new dog's first trick name can be a known word after one reward. A later
trick's name learns far more slowly and may never be one: by then the `t` key and the treat's smell
already promise the reward, and cues share what they predict, so little is left for a new word. A name it
knew can slip away again. Only a first name is covered by a test.

In the plan, `sessions` sets how hard a trick is: the bigger the sum of its numbers, the slower the trick
is learned (about three rewarded tries for each session, at full spacing, to master it). Change the plan
freely: add a trick, change the numbers or the rest time. A mistake the game checks for (a missing or
repeated name, an unknown move or stage, bad `sessions`, an `after` that is not a trick above it, no
tricks at all) stops the game at the start and says what is wrong. A misspelt `stage`, `after` or
`[rest]` key is not caught: it is ignored and the default is used. A `pet.json` from before trials keeps
each trick at the same level.

## Learning by reward

[mypet/learn.py](../mypet/learn.py) keeps a Rescorla–Wagner table (Rescorla & Wagner 1972), the standard
model of how animals learn what predicts what. A cue is anything the dog notices: a word, a key you
pressed (the bowl being filled, the lead), a fresh smell, the time of day, where it is in the room, what
it was doing. An outcome is food (1.0), praise or touch (0.9), play (0.9), a walk (1.0), or being scolded
(−0.6). When an outcome comes, the cues of the last 15 seconds learn a share of the surprise, so cues
heard together share what they predict, and a cue nothing follows loses a little. What the time of day
and the place predict halves every hour the game is open.

This is how it learns words, and what it anticipates. Say "walk" and then press `w`, a few times, and
"walk" comes to promise a walk. With no mind, or no plan from it, "walk" alone then makes it excited and
sends it to the door to wait for you. With the mind on, waiting at the door pulls harder and Haiku
decides. Rewarding something it did of its own accord makes it do that more. What it has learned is the
learned value in how it chooses.

## Its nose

Smell is a dog's main sense, though about three-quarters of dog-cognition studies test what dogs see
(Horowitz & Franks 2020). [mypet/nose.py](../mypet/nose.py) keeps a scent map along the room. Some spots
always smell faintly and familiarly: its bed of itself, your chair of you, the door of outside. On top
of that, things leave smells that fade over minutes to hours: a filled bowl smells of food (and still a
little once licked clean, half gone every 20 minutes), a treat leaves a little food smell where the dog
stood, a pat a little of you where it was petted (30 minutes), the ball the spot it landed (15 minutes),
and a walk or a visit brings the park, or the place, home to the door on its fur (an hour).

What draws the nose is what is new. Sniffing goes to the newest, strongest smell in the room, and
wandering heads that way as often as the smell pulls. Each bout of sniffing takes in a little over half of
what is new about a smell, so a fresh one draws two or three visits and then is old news; after an
hour it is half new again, and a new smell laid on an old one is partly new. A smell that reaches its
nose is a cue it learns from, like a word, so a bowl that smells of food comes to promise dinner and a
hungry dog goes to it sooner. A smell it has sniffed out is something it has known, so a wish may grow
from it. Nothing is drawn for smells; you see them in what the dog does, and the thought may mention
one. The map is kept in `pet.json`; an older file starts with just the room's own smells.

## What you say

In code, the dog catches only the words it has learned and its own name. A new puppy knows only its name.
Your sentence goes to Haiku with what else just happened, what research says about dogs, and the words this dog
knows. In one call Haiku hears the tone (friendly, stern, excited, soothing or neutral), decides what the dog does
about it, and gives it a thought. It goes by the gist, as a dog that knows you well might, so "come here" can bring it
to you before it has learned the word. It did in [one run](testing.md#what-has-run-for-real); Haiku will not answer the
same way every time. That is more than a real new puppy would manage, and is the game's choice.

Learning stays in code. A stern voice teaches the words in it that they mean a scolding, and a warm one is a small praise,
so "no" and "good" come to mean something (dogs take in intonation apart from the words, Andics et al. 2016). A trick's
name sets the trick off, before anything Haiku planned, once the name is a word the dog knows and the trick has been
rewarded at least once, unless the voice is heard as stern: then it is a scolding, and the name learns that too. With
the mind on, that is when the answer comes, not the moment you say it.

With no mind, when a call fails, or when the answer has no step the dog can take, what it does is worked out in code from
the known words and the tone. A stern voice makes it shrink away. A trick's name sets off the trick, and the name of
something it taught itself sets off that. Words that have come to mean a walk, food or play send it to the door, the bowl
or a play bow; words that mean praise bring it to you, and words that mean a scolding make it shrink away. Otherwise an
excited voice makes it bow to play, a warm one or its own name brings it to you wagging, and anything else gets a head
tilt.

With no mind, or when a call fails, the tone is guessed from the punctuation alone: ! or shouting in capitals is excited,
? is friendly, and anything else is neutral. Nothing is heard as stern then, so your voice teaches no new scolding.

Your sentence is written to the journal. It is kept in `pet.json` while it is among the last 14 things that happened,
and in `memory.json` while it is among the last 8 lines of talk: your sentences and the thoughts it had in answer.

How many words it can ever hold is one of its traits (see [Its own traits](#its-own-traits-and-who-it-becomes)). Once
full, a new word can only take the place of one it hardly knows.

## Your attention

Dogs go by whether you can see them, not by what you think: they take forbidden food more when their
person is not looking, and there is no good evidence they reason about what a person believes (Call et
al. 2003; Huber & Lonardo 2023 review). The dog here knows one thing about you: whether you are
attending. You are, for a minute after any key or word, unless the terminal says the window has lost
focus. Begging and showing off pull about four times as hard while you attend; sneaking to the bowl
pulls about four times as hard while you don't. A sneak is quiet: it creeps to the bowl, tail low, and
licks it. If the bowl still smells of food, there are scraps, a small meal, and it learns that sneaking
pays. Nothing in the game stands for what you think or believe.

## What it remembers

The dog remembers what happened as records ([mypet/episodes.py](../mypet/episodes.py)): what, where, who
with, what came of it (food, praise, play, a walk, a scolding, or nothing), and how strongly it was felt
(how stirred up it was, plus how good or bad the outcome). The dog makes these itself, in code; Haiku
does not choose what to remember.

- **Fading.** Each memory's strength halves over a half-life: about 2 hours for something hardly felt,
  up to about 22 hours for something felt fully. A passing smell is gone in a day; a walk is not. Dogs'
  memory of an event weakens with delay (Fugazza et al. 2016), and what is strongly felt sticks better
  (McGaugh 2004).
- **The same again.** The same thing again within 10 minutes (petting, say) strengthens the one memory
  rather than making many.
- **Sleep.** After 5 minutes or more of sleep, the memories made since the last sleep are firmed up
  once and fade half as fast after (Kis et al. 2017: dogs that slept after learning did better). An
  hour or more with the game closed counts as such a sleep. The strongly felt ones that had an outcome
  are gone over again, which teaches the table of what predicts what a little more, the way the brain
  replays the day in sleep (Wilson & McNaughton 1994, in rats).
- **Words.** When the newest memory was made in the last minute and has no words yet, the next thought's
  prompt is told of it, and that thought becomes its caption, for the log and for the description of who
  the dog is. The caption changes nothing about the record.

At most 200 records are kept, and anything fainter than 0.03 is forgotten.

## You and your dog

The dog has a bond with you, from 0 to 1, that starts at 0.3 for a puppy. Each good thing that comes
from you (a meal, a treat, praise, a pat, a game, a walk, a warm voice) moves it a little toward 1, and
a scolding a little toward 0. Scraps it sneaks from the bowl do not count: they did not come from you.
A closer bond makes it want to be near you a little more.

When you come back after 10 minutes or more (the first key after a while, focus back on the window, or
opening the game), it greets you: it runs to you, wags, jumps up, whines and leans in, as strongly as the
time apart and the bond say. The greeting grows with time apart and levels off after about two hours:
dogs greeted their person more after 2 hours apart than after 30 minutes, but not more after 4 than
after 2 (Rehn & Keeling 2011). Dogs treat their person as a secure base (Topal et al. 1998).

How much it minds being left (separation distress) is one of its traits; a Bernese, moderately. A dog
high in it feels lonely sooner when nobody is about, loses more spirit while you are away, and greets
you harder.

## How it chooses

Each thing the dog can do of its own accord (nap, wander, sniff, sit, lie down, watch the window,
invite play, beg for food, sneak to the bowl, cuddle, show off, sulk, zoomies, wait at the door, and
anything it taught itself) competes for the body. What pulls at it, and how hard, is what Claude is told
when it [plans what the dog does next](mind.md#what-it-decides). With no plan to follow, the one worth
most wins when the body is free:

```
value = (drive x trigger + learned value) x (1 - boredom)
```

(A negative learned value is not dulled by boredom: see below.)

- **Drive** comes from its needs and feelings: hunger pulls toward the bowl, tiredness toward bed,
  wanting its person toward a cuddle, energy and play toward zoomies.
- **Trigger** is what is there now: daylight at the window, its person having just done something,
  whether you are attending, a trick it knows, being stirred up, a new smell, a bowl that smells of food.
- **Boredom** rises while a behaviour runs, to 0.8 at most, and fades (half-life 3 minutes) once it
  stops, so it moves on. This is Blumberg's "level of interest" from his MIT dog Silas (1996). It dulls
  what has paid off before as well, but a negative learned value counts in full.
- **Learned value** comes from learning by reward: what doing this has been followed by before, and what
  the cues around it now (a word just heard, the time of day, the place it would go) predict about what
  it goes after. A scolding does not lower the value of what the dog was doing: a stern voice teaches
  only the words in it, the time of day, the place and any fresh smell there. Something it keeps doing
  that comes to nothing is worth a little less each time: a play bow you ignore, say, after which it
  sits and waits a few seconds before it does anything else. Waiting at the door is worth little until
  it has learned when walks come.

Hunger and tiredness pull harder and harder near the end of their range. From about 91 hunger (about 84
while you attend) or under about 18 energy they are worth more than any other drive can be, even at full
boredom, so a starving dog begs and an exhausted one naps with no special rule. The screen says starving
above 80, and between there and about 90 a dog bored of begging with nobody attending may do something
else first. The test for this is at hunger 95, with you attending. Two rules about sleep come before the
choice. At night (10 pm to 6 am, by your clock) a dog with less than 70 energy goes to bed, so its day
follows yours. By day a calm dog left alone naps when it is drowsy (see
[When it thinks](mind.md#when-it-thinks)). Each choice is written to the journal (`decide`): who made it
and, for one made here, its reasons.

## Its own traits, and who it becomes

Each dog draws its own traits from its seed, on top of the Bernese temperament: reactivity,
sociability, boldness, food against praise, how much it minds being left, how playful it is, and how
many words it could ever learn. A Bernese leans sociable. The vocabulary is long-tailed: most dogs
could learn a few dozen words at most, and about one in a few hundred over 150 (after Fugazza et al.
2021); it never changes. The traits change the drives (a sociable dog cuddles more, a food-minded one
begs sooner, a reactive one is stirred more and settles more slowly, a playful one wants to play more,
a bold one sniffs about and explores more, one that minds being left wants you more and is lonelier
when you are away).

The breed and the seed are where a dog starts, not who it ends up. How you live with it moves its
traits, with or without its mind:

| Trait | Goes up with | Goes down with | When high | When low |
|---|---|---|---|---|
| Playful | fetch | time without play | more playful than most | not much for games |
| Boldness (curious) | walks, each new thing it teaches itself, a little with play | time without them | nosy and keen to explore | a homebody |
| Reactivity | time without training or petting | training and petting (it grows steady) | easily worked up | steady and hard to rattle |
| Minds being left | time going by | everything you do with it | clingy, never far from their person | happy in their own company |
| Sociability | petting, play and talk, slowly | | | |
| Food against praise | food (up), petting and training (down), slowly | | | |

- Playful, boldness and reactivity fade when nothing feeds them, halving their distance to a resting
  point in a week for a puppy (about 11 days for a young dog, 17.5 grown); minds being left creeps up,
  halving its distance in five days for a puppy (about 8 and 12.5). Each resting point is set from
  where this dog was born (0.2 below it for playful and boldness, 0.2 above for reactivity, 0.4 above
  for minds being left), so a dog left alone drifts to a duller version of itself, not to the same dog
  as every other. Sociability and food against praise move only a little at a time and do not fade:
  dog personality is fairly stable but not fixed (Fratkin et al. 2013).
- A puppy changes fastest, a young dog at 0.65 of that and a grown dog at 0.4, so its early days count
  most (after the socialisation period in Scott & Fuller 1965).
- The same thing again within a minute counts half as much each time, so mashing a key does little.
- Time away counts in full, however long: its needs stop moving after 18 hours, but a month away
  changes the dog more than a day does.
- Every trait stays between 0.05 and 0.95. Playful, boldness and minds being left scale a feeling by at
  most 1.5 times either way; reactivity makes the dog 0.75 to 1.25 times as stirred, and as slow to
  settle. The gap between thoughts and the hourly cap do not move, so drift cannot raise the cost past
  the cap. It makes no calls of its own.

When playful, boldness, reactivity or minds being left goes well past the middle (above 0.65 or below
0.35), the game says so ("Biscuit has become more playful than most."), and not again unless the trait
comes back by 0.05 and crosses once more. A dog born that way is not said to have become so. `i` shows
what it has become, what it was born ("Born a homebody") and all six traits from 0 to 100 ("playful 62 ·
bold 45 · easily stirred 46 · sociable 66 · minds being left 50 · food over praise 50"). When its mind
describes who it has become, it is told the traits and what the dog has turned out. The prompt for its
thoughts and plans is not: only the pulls carry its traits there. The traits are kept in `pet.json`
under `traits` and written to the journal every half minute. How far ordinary days move them is in
[Testing](testing.md#drift-in-a-simulation).

An older `pet.json` loads: one with no traits gets the ones its seed gives (one from before separation
distress or playful keeps its other traits and gets those from its seed), and one saved with the
earlier four-trait drift (`nature`: playful, curious, steady, clingy) keeps how far each had moved from
the middle, on top of its seeded traits: curious as boldness, steady as reactivity the other way,
clingy as minds being left.
