# stdwoof

A Bernese mountain dog puppy that lives in your terminal, in pixel art. It walks around its room, eats, sleeps, plays fetch, goes for
walks, grows up, and learns tricks through a training plan. What it does is decided in code, by a
small dog brain of drives, triggers, boredom and what it has learned by reward. It understands only
the words it has learned, and the tone of your voice. It notices whether you are paying attention,
remembers what happened (and forgets, slowly), and greets you when you come back. Claude Haiku directs what it does with the
things in its room (a squeaky duck, a bone, a rope, a blanket, a cardboard box and more), and narrates: it puts the dog's state
into little thought bubbles, hears the tone of what you say to it, and describes who the dog has become. Now and
then the dog longs for something new that grows out of what it already knows, and teaches itself: a
new thing to do, or a new place to go. And how you live with it slowly changes what kind of dog it is.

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
| `t` | Train the trick in focus: give its cue, and the dog tries once. |
| `r` | Give a treat: a reward for the try just made, or for whatever it is doing. |
| `g` | Praise it ("good dog!"): a reward, worth about as much as a treat. |
| `←` `→` | Pick which open trick to train. |
| `1`–`9` | Ask for a trick it knows. |
| space | Pet it. So does a click on the dog. |
| return | Talk to it. Return again says it; esc lets it go. |
| `i` | Who your dog has become, in its mind's words, what it likes and dislikes, its bond with you, and the words it knows with how well. The room makes way for as many lines as that takes. So does a click on its name. |
| `l` | Show or hide the log on the right: its thoughts and what its mind did. |
| `m` | Turn the sound on or off. |
| `,` | Settings: the dog's name, the model, how often it thinks, how much it learns, the mind on or off, the sound. So does a click on the model at the top right. |
| `q` | Leave (so does ctrl-c). It saves, and time goes on while you are away. |

The buttons on the screen can be clicked too, and so can the tricks it knows. Treat and Praise
buttons appear next to Train while a try is waiting for its reward.

Every key and click, typing included, tells the dog you are there (see Your attention). Where the
terminal reports focus (Ghostty, kitty and most others do), switching to another window tells it you
have looked away.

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

Rarely, and at random, a little man with a big head scurries through the back of the room. That is Chippy. He is
never back within 8 minutes, and comes about every half hour on average. The dog does not see him, its mind is
not told, and he waits while you are in another window, out on a walk or in the settings. `./pet --chippy` brings
him a few seconds after the start.

## Sound

You hear the dog bark, whine, yawn, pant, and snore as it drops off; its tail thumping the floor when you
pet it; kibble going into the bowl and being eaten; the ball bouncing; and birds in the
park. You hear it with the things in the room too: the duck squeaking, teeth on the bone, water being
lapped, digging, the blanket and the box rustling, the lamp's click and a tossed toy landing. A puppy's voice is high and gets deeper as it grows. A sound it makes in something it taught itself
is heard when it is one it has (a howl, a growl, a bark).

`m` turns the sound off and on, with a bark when it comes on, and the choice is saved. It is quiet while you are in another window, where
the terminal reports focus, and over ssh. There are no sound files: [mypet/sound.py](mypet/sound.py) makes
each one with arithmetic and plays it with `afplay` on a Mac, or `paplay`, `pw-play` or `aplay` on Linux.
To hear them all:

```bash
.venv/bin/python -m mypet.sound
```

## The journal

Everything that happens is written down as it happens, one JSON object a line, in `~/.my-pet/log/`, a
file a day, kept for 14 days. It holds every question to Claude whole (system prompt, prompt, schema)
and everything the `claude` command gave back (the answer, timing, tokens and cost), every wish, dream
and thing learned (as Claude wrote it and as it was kept), every memory, what stirred the dog and why
it thought, what it decided and did, what you pressed, and its needs every half minute. It and the saves can be
read by your user account only.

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
| Mind | on | Off: no Claude. The dog lives and chooses just the same; its thoughts shrink to a few plain ones. Once it has made a call, it shows what this run's calls cost at list price, as `claude` reports it. |
| Side panel | on | The thoughts and log column on the right. |
| Sound | on | Its voice, its bowl, its toys and the park. |

An environment variable (`MY_PET_MODEL`, `MY_PET_THOUGHTS_PER_HOUR`, `MY_PET_LEARN_PER_DAY`) wins over the
file for that run, and the screen shows the setting as set by it. `--no-mind` locks the mind off for one
run in the same way: Settings shows it as set by `--no-mind` and will not turn it on.

## Growing up

The dog grows with what you do together: each meal, walk, game of fetch, training session and visit
to a place it taught itself. It grows by at most 18 a day, however much you play, so a puppy becomes
a young dog (40) after two or three days and a grown dog (120) after about a week.

## Training

The plan is [mypet/plan.toml](mypet/plan.toml), worked top to bottom: Sit and Spin first, then the
tricks that build on them, and some only once the dog is a young dog or grown.

Training is trials. Each press of `t` says the trick's name and the dog tries. A new trick works about
one try in ten, by luck; after that it works about as often as the trick is strong. Reward a try that
worked, within a few seconds, with a treat (`r`) or praise (`g`), and the trick grows stronger. A try
you asked for that worked and got nothing weakens it a little (extinction; a show-off of its own
accord does not count), so a trick you keep asking for and never
reward slips; rewards bring it back faster than it was first learned. Rewarding a try that did not
quite work helps a little (shaping). Whether it fumbles, does it slowly or does it cleanly follows the
trick's strength. A typical dog finds praise worth nearly as much as a treat; a food-minded one less.
Offered both at once, your praise one way and the bowl the other (the maze test in Cook et al. 2016), a
typical dog goes to you a little under half the time. Treats and praise in training are good things
from you, so they also build the bond (see You and your dog).

Five tries make a session, and then it rests for 4 minutes. Sessions spread out learn more: a session
6 hours or more after the last one of that trick counts fully, one straight after about half (spaced
beats massed, Meyer & Ladewig 2008). The strength is shown as levels: at level 2 a trick shows up at the
bottom right and opens the tricks after it; at the top level it is mastered. A starving or worn-out dog
will not train. A trick's name becomes a word it knows once it has been rewarded after hearing it, and
then saying it (return, then "sit") asks for the trick.

In the plan, `sessions` now sets how hard a trick is: the more sessions listed, the slower it is
learned (about three rewarded tries for each, at full spacing, to master it). Change the plan freely:
add a trick, change the numbers or the rest time. A mistake in the file is explained in words when the
game starts. A `pet.json` from before trials keeps each trick at the same level.

## Learning by reward

[mypet/learn.py](mypet/learn.py) keeps a Rescorla–Wagner table (Rescorla & Wagner 1972), the standard
model of how animals learn what predicts what. A cue is anything the dog notices: a word, a key you
pressed (the bowl being filled, the lead), a fresh smell, the time of day, where it is in the room,
what it was doing.
An outcome is food (1.0), praise or touch (0.9), play (0.9), a walk (1.0), or being scolded (−0.6).
When an outcome comes, the cues of the last 15 seconds learn a share of the surprise, so cues heard
together share what they predict, and a cue nothing follows loses a little.

This is how it learns words, and what it anticipates. Say "walk" and then press `w`, a few times, and
"walk" alone makes it excited and sends it to the door to wait for you. Rewarding something it did of
its own accord makes it do that more. What it has learned is the learned value in how it chooses.

## Its nose

Smell is a dog's main sense, though about three-quarters of dog-cognition studies test what dogs see
(Horowitz & Franks 2020). [mypet/nose.py](mypet/nose.py) keeps a scent map along the room. Some spots
always smell faintly and familiarly: its bed of itself, your chair of you, the door of outside. On top
of that, things leave smells that fade over minutes to hours: a filled bowl smells of food (and still a
little once licked clean, half gone every 20 minutes), a pat leaves a little of you where it was petted
(30 minutes), a treat a few crumbs, the ball the spot it landed (15 minutes), and a walk or a visit
brings the park, or the place, home to the door on its fur (an hour).

What draws the nose is what is new. Sniffing goes to the newest, strongest smell in the room, and
wandering heads that way as often as the smell pulls. Each bout of sniffing takes in about half of
what is new about a smell, so a fresh one draws two or three visits and then is old news; after an
hour it is half new again, and a new smell laid on an old one is partly new. A smell that reaches its
nose is a cue it learns from, like a word, so a bowl that smells of food comes to promise dinner and a
hungry dog goes to it sooner. A smell it has sniffed out is something it has known, so a wish may grow
from it. Nothing is drawn for smells; you see them in what the dog does, and the thought may mention
one. The map is kept in `pet.json`; an older file starts with just the room's own smells.

## What you say

The dog understands only the words it has learned and its own name. A new puppy knows only its name.
Your sentence goes to Haiku once, to hear its tone: friendly, stern, excited, soothing or neutral,
and nothing about what it means (dogs take in intonation apart from the words, Andics et al. 2016).
What the dog does is decided in code from the known words and the tone: a walk word sends it to the
door, a food word to its bowl, a play word into a play bow, a trick's name into the trick, a stern
voice makes it shrink away, a warm one brings it to you wagging, and anything else gets a head tilt.
Then Haiku may put a thought to it, told only what the dog caught, such as `[friendly] … walk …
Bruno`, never your sentence. A stern voice teaches the words in it that they mean a scolding, and a
warm one is a small praise, so "no" and "good" come to mean something too. Your sentence itself is
written to the journal, as before.

How many words it can ever hold is one of its traits: most dogs a few dozen at most, a rare one
hundreds. Once full, a new word can only take the place of one it hardly knows. With no mind, the tone
is guessed from the punctuation alone (! is excited, ? is friendly), and the rest works the same.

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

The dog remembers what happened as records ([mypet/episodes.py](mypet/episodes.py)): what, where, who
with, what came of it (food, praise, play, a walk, a scolding, or nothing), and how strongly it was felt
(how stirred up it was, plus how good or bad the outcome). The dog makes these itself, in code; Haiku
no longer chooses what to remember.

- **Fading.** Each memory's strength halves over a half-life: about 2 hours for something hardly felt,
  up to about 22 hours for something felt fully. A passing smell is gone in a day; a walk is not. Dogs'
  memory of an event weakens with delay (Fugazza et al. 2016), and what is strongly felt sticks better
  (McGaugh 2004).
- **The same again.** The same thing again within 10 minutes (petting, say) strengthens the one memory
  rather than making many.
- **Sleep.** After 5 minutes or more of sleep, the memories made since the last sleep are firmed up
  once and fade half as fast after (Kis et al. 2017: dogs that slept after learning did better). The
  strongly felt ones that had an outcome are gone over again, which teaches the table of what predicts
  what a little more, the way the brain replays the day in sleep (Wilson & McNaughton 1994, in rats).
- **Words.** When a memory made in the last minute has no words yet, the next thought's prompt is told
  of it, and that thought becomes its caption, for the log and for the description of who the dog is. The caption changes nothing about the record.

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

## The mind

The dog's choices are made in code ([mypet/canine.py](mypet/canine.py)), not by Claude, but for one part
of its life: what it does with the things in the room (see below). Now and then
the game asks Claude Haiku to put what the dog is doing, and why, into a thought of at most 8 words.
When you talk to it, Haiku hears the tone, and words a thought from what the dog caught (see What you
say). While the dog sleeps, its mind looks at the dog's traits, its bond with you and its strongest
memories now (see What it remembers) and says who it has become. That description is shown to you (`i`) and never goes
back into any prompt, so it cannot steer the dog.

The thoughts in English are the game's conceit, not dog science. A dog does not think in sentences;
the bubble is a narration of its state (what it chose, the drive behind it, what is around), written
by a language model. With the mind off, or `claude` missing, the whole dog still works: it chooses,
learns, smells, remembers, greets you and answers what you say. The worded thoughts go, replaced by
a few plain ones from a list, and it leaves the things in the room alone.

### The things in the room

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
The code ([mypet/things.py](mypet/things.py)) keeps a tight hold:

- **A fixed list.** Claude picks from the things and acts above. Any other step is dropped.
- **You come first.** Anything you do with the dog ends what it was sent to do, and it drops what it
  carries. While it is busy with you, a direction waits up to a minute, then is let go.
- **Needs come first.** Asleep, very hungry or worn out, it is not sent anywhere.
- **Boredom.** What it used in its last six steps is not offered again. Asked only to vary them, Haiku
  went back to the duck every time.

Praise or a treat within 15 seconds is a lesson, as for anything it does, and Claude is told what was rewarded.
It remembers what it did, and a wish may grow from a thing it has used. Each direction is in the journal
(`direct`, `direct.refused`).

### How it chooses

Each thing the dog can do of its own accord (nap, wander, sniff, sit, lie down, watch the window,
invite play, beg for food, sneak to the bowl, cuddle, show off, sulk, zoomies, wait at the door, and
anything it taught itself) competes
for the body. When the body is free, the one worth most wins:

```
value = (drive x trigger + learned value) x (1 - boredom)
```

- **Drive** comes from its needs and feelings: hunger pulls toward the bowl, tiredness toward bed,
  wanting its person toward a cuddle, energy and play toward zoomies.
- **Trigger** is what is there now: daylight at the window, its person having just done something,
  whether you are attending, a trick it knows, being stirred up, a new smell, a bowl that smells of food.
- **Boredom** rises while a behaviour runs and fades (half-life 3 minutes) once it stops, so it moves
  on. This is Blumberg's "level of interest" from his MIT dog Silas (1996). It dulls what has paid off
  before as well, but never a scolding: a negative learned value counts in full.
- **Learned value** comes from learning by reward: what doing this has been followed by before, and what
  the cues around it now (a word just heard, the time of day, the place it would go) predict about what
  it goes after. A dog scolded for something learns a negative value for it, and something it keeps doing
  that comes to nothing is worth a little less each time: a play bow you ignore, say, after which it
  sits and waits a few seconds before it does anything else. Waiting at the door is
  worth little until it has learned when walks come.

Hunger and tiredness pull harder and harder near the end of their range. Near starving or exhausted
they win even at full boredom, so a starving dog begs and an exhausted one naps with no special rule.
One fixed rule is kept: at night (10 pm to 6 am, by your clock) a dog with less than 70 energy goes to
bed, so its day follows yours.
Each choice and its reasons are written to the journal (`decide`).

### Its own traits, and who it becomes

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
  point in a week; minds being left creeps up, halving its distance in about five days. Each resting
  point is set from where this dog was born (0.2 below it for playful and boldness, 0.2 above for
  reactivity, 0.4 above for minds being left), so a dog left alone drifts to a duller version of
  itself, not to the same dog as every other. Sociability and food against praise move only a little
  at a time and do not fade: dog personality is fairly stable but not fixed (Fratkin et al. 2013).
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
0.35), the dog says so once ("Biscuit has become more playful than most."). A dog born that way is not
told it became so. `i` shows what it has become and all six traits from 0 to 100 ("playful 62 · bold
45 · easily stirred 46 · sociable 66 · minds being left 50 · food over praise 50"), and when its mind
describes who it has become, it is told the same. Narration is not: its thoughts never carry who it has
become. The traits are kept in `pet.json` under `traits` and written to the journal every half minute.

The traits and every rate are my choices, not measurements. In a simulation of a dog born at the
middle, with things done ten minutes apart: four weeks of ordinary days (two meals, a game, a walk,
three pettings and two lessons) left every trait within 0.1 of the middle, puppy or grown; four games
of fetch a day marked a puppy as playful on day 5; a puppy that was only fed was marked clingy on day 7.

An older `pet.json` loads: one with no traits gets the ones its seed gives (one from before separation
distress or playful keeps its other traits and gets those from its seed), and one saved with the
earlier four-trait drift (`nature`: playful, curious, steady, clingy) keeps how far each had moved from
the middle, on top of its seeded traits: curious as boldness, steady as reactivity the other way,
clingy as minds being left.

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
- **Feelings.** Seeking, play, being near you, loneliness and rest feed the drives it chooses from.
  These are after Panksepp's mammal emotion systems. As a Bernese, it leans toward being near you.
- **Naps.** Dogs sleep in bouts through the day. Left alone for 5 minutes after 25–45 minutes awake,
  it naps for 15–35 minutes. Asleep it has no thoughts of its own.
- **A hard cap.** It makes at most 30 calls of its own an hour (`MY_PET_THOUGHTS_PER_HOUR`). Your
  chat is always answered. A thought it lets go by changes nothing it does.
- **Nobody there, no call.** An idle thought 10 minutes after your last key, click or return to the
  window is a plain one from a list, because no one would read it. A window out of focus alone is not
  enough, since the dog may still be in sight beside the pane you type in. One such thought an hour
  still goes to the mind, so a dog left alone may still come to wish for something. In a test of two
  hours left alone, calls dropped from 22 to 6, most of them in the first 10 minutes and then one an
  hour; with someone there, it made 25.

Before that rule, in a simulated hour with a stand-in narrator, five seeds each, measured again after the attention,
memory and greeting changes (7 December 2026; feed, pet, walk and play twice each, evenly spread):

| Dog | Left alone | You feed, pet, walk and play with it 8 times |
|---|---|---|
| Puppy | 16–20 calls | 25–29 calls |
| Grown | 9–13 calls | 14–19 calls |

Before the lower brain, one real run made about 10 calls in 75 seconds, each answer setting off the next.

The research it leans on:
- Lucas et al. 1977 (PubMed 203958): pointer dogs' sleep, a cycle of about 83 minutes.
- Kis et al. 2017 and Iotchev & Kis 2017: sleep after learning helps dogs remember.
- Meyer & Ladewig 2008: spaced training.
- Rescorla & Wagner 1972: learning what predicts what. Bouton 2004: extinction is not forgetting.
- Andics et al. 2016: dogs take in words and intonation apart.
- Cook et al. 2016: the caudate responds to praise much as to food.
- Blumberg 1996 (MIT): action selection from drives, triggers and a level of interest.
- Jones & Gosling 2005, Fratkin et al. 2013: dog personality traits, fairly stable but not fixed.
- Scott & Fuller 1965: puppies are shaped most in their early weeks.
- Fugazza et al. 2021: a rare few dogs learn hundreds of words. Fugazza et al. 2016: dogs' memory of
  an event fades with delay. McGaugh 2004: what is strongly felt is remembered better.
- Call et al. 2003, Huber & Lonardo 2023: dogs track whether you can see them, not what you believe.
- Topal et al. 1998: the person as a secure base. Rehn & Keeling 2011: greetings after time apart.
- Wilson & McNaughton 1994: the day replayed in sleep (rats).
- Horowitz & Franks 2020: smell is the dog's main sense, and most studies test sight instead.
- Thompson & Spencer 1966: habituation wears off with time.
- Hecht et al. 2019 and MacLean et al. 2019: brains and behaviour differ by breed.

The numbers are my choices, not measurements. The Bernese temperament comes from breed descriptions,
not studies. The docstrings in `canine.py`, `brain.py` and `episodes.py` say which idea came from where.
The Topal, Rehn & Keeling, Call, McGaugh and Wilson & McNaughton citations are from memory, not from
papers read while building this.

It goes through the `claude` command and the login you already have, and nothing else of your
setup. Each call runs `claude -p --safe-mode --tools "" --strict-mcp-config --disable-slash-commands`
with the dog's instructions as the whole system prompt (`--system-prompt`). So your CLAUDE.md, skills,
plugins, hooks, MCP servers and Claude Code's own tools and system prompt are left out. As a guard,
a call is cut off once it has cost $0.25 (`--max-budget-usd`); that call is still paid for and its
answer is lost, so the cap sits well above a normal call. What is sent is the dog's own prompt: its
name, what it is doing and why, and, for the tone call only, what you typed. All of it goes to
Anthropic.

Until 7 December 2026 each call carried your full setup instead. Measured then with opus, that was
about 35,000 tokens a call, of which the dog's own text was 1–2%. A call cost a median $0.18 at list
price, and 97% of that was Claude Code's own context. One real lean call (7 December 2026, haiku, a
narration) answered in 2.3 seconds with about 2,000 input tokens and 111 output tokens, for $0.00045
at list price. With the full setup, haiku had measured $0.0105 a call. That is one call, not an
average, and opus has not been measured lean; the CLI's own price table puts a lean opus call at
about $0.02–0.04.

With the full setup and haiku, one call with the old "what next" prompt measured about 9 seconds and
$0.0105 at list price (about 48,000 tokens of setup, mostly read from cache after the first). Either
way, calls count against your Claude usage; under a subscription login the list price is not a bill.

The code, not the model, decides what the dog does, but for the things in the room. Haiku's thought cannot change it, and the tone it
hears is one of five labels; anything else counts as neutral. Training follows the plan and your
rewards. If `claude` is missing or fails three times in a row, the dog goes on choosing and living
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
its own ([mypet/learned.py](mypet/learned.py)):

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

## Files

Your dog lives in `~/.my-pet/` (`MY_PET_HOME` moves it): `pet.json` for its body, training, traits,
its bond with you, what it has learned by reward (the words it knows among it), what the room
smells of and where the things in it are; `memory.json` for its memories as records and who it is; `learned.json` for what it has
taught itself; `settings.json` for the settings. A `memory.json` from before records keeps each old
line as a record with those words, starting to fade from the day it is opened; a `pet.json` with no
bond gets one grown from the meals, games and walks it has had.
Each save is put safely on the disk before it takes the old file's place, and the last good one is kept
beside it as `.bak`. If a power cut leaves a file damaged, the dog comes back from its `.bak`.
`./pet --new` adopts a new puppy and keeps the old files as `.old`. Only one window can have your pet
open at a time.

| File | What is in it |
|---|---|
| `mypet/brain.py` | Needs, what the dog does, training, saving. Draws nothing. |
| `mypet/canine.py` | The lower brain: what it does next, its traits and how they drift, when to think, how stirred up it is, its feelings, its naps. |
| `mypet/learn.py` | Learning by reward: what predicts what, and so the words it knows. |
| `mypet/things.py` | The things in the room: what can be done with each, what Claude may ask for, where they are. |
| `mypet/nose.py` | The scent map: what the room smells of, where, how new it is to the dog. |
| `mypet/episodes.py` | What it remembers: records of what happened, fading, firmed up in sleep. |
| `mypet/mind.py` | The questions to Haiku (narration, the tone of what you say, who it has become), and `memory.json`. |
| `mypet/files.py` | Writing and reading the saved files so that a power cut cannot lose them. |
| `mypet/settings.py` | The settings file: model, limits, mind, side panel and sound on or off. |
| `mypet/learned.py` | The dog language: what Haiku may write, the checker, and the store. |
| `mypet/dog.py` | The dog as a puppet: parts drawn once, turned at their joints for each pose; legs bend at the elbow and hock, and walk with planted feet that keep pace with the ground; a pose can aim its mouth at a point (the bowl, its paws). |
| `mypet/motion.py` | Weight between frames: a change of pose carried through on springs, ears and tail lagging, a lean into starts and stops. |
| `mypet/physics.py` | The ball: thrown, bouncing lower each time, rolling, spinning and stopping. |
| `mypet/scene.py` | The room, the park, and one finished picture per frame. |
| `mypet/chippy.py` | The little man who rarely scurries through the back of the room: when, how, and his picture. |
| `mypet/sound.py` | What you hear: each sound made from arithmetic, when the dog makes it, and playing it. |
| `mypet/main.py` | The terminal: frames, keys, clicks, the talk line. |
| `tests/` | `.venv/bin/python -m unittest discover tests` |
| `demo/make_video.py` | Makes `demo/my-pet-demo.mp4` from the game's own code, with replayed answers, so it spends nothing. Needs ffmpeg. |
| `demo/filmstrip.py` | Films one thing at a time (fetch, eating, sleep, walking, a change of pose) as a GIF and a contact sheet in `demo/film/`, to judge how it moves. |

## Options

| Option | What it does |
|---|---|
| `--new` | Adopt a new puppy; the old files are kept with `.old` on the end. |
| `--speed 20` | Run time 20 times faster, for trying things out. |
| `--blocks` | Draw in half-blocks even in Ghostty or kitty. |
| `--no-mind` | No Claude for this run, and Settings cannot turn it on: the dog lives and chooses just the same, with plain thoughts. |
| `--chippy` | Bring Chippy a few seconds after the start, to see him (see The screen). |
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
  grown dog, the hourly cap, napping, and going over memories asleep; and the screen: where the bubble goes, the meters, and clicks; and choosing in code: the value formula, boredom, needs winning
  without a special rule, moving between behaviours when left alone, living without a mind, wishes
  that must be grounded, chat that cannot pick a want; and traits: seeded, long-tailed vocabulary,
  slow drift, saving and old files; and drift over simulated days: a puppy played with growing playful
  and one left alone growing clingy, a grown dog changing more slowly, petting over and over counting
  for little, fading toward where the dog was born, traits scaling feelings and stirring within bounds,
  saying so once and keeping it in `pet.json`, and a file from the earlier four-trait drift loading;
  and growing up taking days however much it plays; and the stars and sea cycling their colours; and learning: cues sharing what they predict and fading, "walk" sending it
  to the door after pairings, a new puppy knowing only its name, the sentence reaching only the tone
  call, a stern "no" learned, the vocabulary cap, chat with no mind, extinction and faster relearning,
  spaced against massed tries, praise close to food, rewarding what it chose, old save files, and the
  reward buttons; and the nose: smells fading over a familiar background, sniffing wearing off
  newness, the bowl and petting leaving smells, sniffing going to the newest smell, smell as a trigger
  and a cue, more than half of seeking time going to new smells after a walk, saving and old files,
  and the nose working with no mind; and attention: following keys and focus, a sneak finding scraps,
  the focus report from the terminal; memory: records, the same thing again, sleep firming up and going
  over strong memories, a nap doing it in the game, old memory files, Haiku's caption leaving the
  record alone, remembering with no mind; the bond and greeting: stronger with time apart (levelling
  off) and with the bond, the greeting on a key and on opening the game, the bond growing from good
  things and falling with a scolding, saving and old files, separation distress; and the new acts drawn;
  and movement: the ball bouncing lower each time and coming to rest, the dog running to where the ball
  comes down, speeding up and stopping without overshooting, a change of pose flowing, a sleeping dog's
  belly staying put while its chest breathes, the mouth reaching into the bowl at every stage with the
  front feet staying under it, legs bending back at their joints, and planted feet not sliding at a walk
  or a trot (193 tests in all, about 18 seconds; at a sprint the feet still slide). How it moves has been judged only from filmstrips, not yet in a
  real window. The whole game ran in a pretend terminal, as Ghostty and as a
  plain terminal, before the attention, memory and greeting changes; it has not been run again since.
- The things in the room (10 December 2026) are tested with a stand-in, and have run with real Haiku: 25
  calls, 2 to 5 seconds and about $0.0006 each at list price. In the last seven, with the rules as they are
  now, it directed the dog six times, to seven of the eight things. The whole game also ran for 75 seconds in a
  pretend terminal with real Haiku, which sent the dog to bring its duck and squeak it. How the acts look
  has been judged from still pictures, not yet in a real window.
- Chippy is tested for how rare he is, for staying behind the dog, and for leaving the dog's life as it was. He
  has run in the whole game in a pretend terminal; how he looks has been judged from still pictures.
- Tested: the sound: when each one is heard, muting, going quiet in another window, and real files going
  to `afplay` on a Mac. Not tested: the Linux players. How good the sounds are has to be judged by ear.
- The mind has answered for real through `claude -p`. Those timings (2.6 to 4.1 seconds) were with
  the setup stripped out; with your full setup one call took 8.9 seconds. The lean call it makes now
  (`--safe-mode --tools ""`) has run for real once: 2.3 seconds, with the structured answer intact.
- Teaching itself has run once for real through `claude -p` (6 December 2026): Haiku wrote a dig (nose
  down, rump up, paws scraping back and forth, dirt flying) in 12.6 seconds for $0.0112, and a beach
  (waves, shells, sun, clouds, birds) in 8.2 seconds for $0.0053; a chat about the mountains took 6.6
  seconds and $0.0102. Both passed the checker unchanged. One run each, so these are not averages.
- Drift has only run in tests and a simulation of days. No real dog has drifted yet, and the rates are
  first guesses. The two trait systems (each dog's seeded traits, and the four that drifted with how it
  was lived with) were merged into one on 7 December 2026; the merged rates have run only in tests and
  that simulation.
- The lower brain has not run with real Haiku yet; the rates above are from a simulation.
- The new screen (bubble, meters, two bottom lines) was seen working in a real Ghostty 1.4 window on 6 December 2026. Nobody has lived with the dog for a day yet. The rest
  time, session counts and how fast needs change are first guesses.
- Learning by reward, trials and the word filter (7 December 2026) are tested with stand-ins only; they
  have not run with real Haiku or in a real window yet. The reward weights, learning rates, the 15-second
  window and the vocabulary numbers are design choices, not measurements. Talking now makes two calls
  (the tone, then a thought) where it made one; neither has been timed.
- The nose (7 December 2026) is tested with simulated time only. The half-lives, how much each thing
  leaves, and how fast sniffing wears off newness are design choices, not measurements. The "more than
  half of seeking time after a walk" check is the design document's threshold; with these numbers the ten
  simulated dogs in the test came to about 0.63 (other groups of ten, 0.57 to 0.62), so it passes, but
  not by much.
- The design document's behaviour checks (7 December 2026), all with simulated time and fixed seeds:
  cue learning, extinction, spaced beats massed and smell leading seeking (the tests above); praise
  against food: 20 typical dogs went to you in 43–51% of 2,000 choices each (average 46%), 10
  food-minded dogs 37%; attention: over 30 dogs at a range of hunger, begging was picked about 9 times (49% against 5%)
  as often while you attended, and sneaking (18% while you did not) was never picked while you did; forgetting: a barely felt
  event is gone after a day and a walk is not; vocabulary: 1,000 dogs, a simulated year each, 69% knew
  fewer than 30 words (median 20) and 16 knew over 100; sleep: three dogs left alone a whole day slept 41–43% of it
  in 23–24 bouts. The thresholds are the design document's, chosen for the direction of each finding,
  not effect sizes from the papers. The vocabulary check uses a stand-in person of mine (4 words a day
  from 500, common ones far more often, praise after 6 in 10), so it mostly shows the capacity trait;
  another person would give other numbers. The praise and food choice is a function the game itself
  never uses (there is no maze in the room); it checks the reward weights against the study.
- Attention, memory, the bond and greeting (7 December 2026) are tested with stand-ins and simulated
  time only. Nothing here has run with real Haiku or in a real window yet, including the focus
  reports, which depend on the terminal. Every half-life, threshold and rate is a design choice.
