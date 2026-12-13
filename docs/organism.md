# The organism

A second game in the same terminal: `./grow`.

It begins as a little grey matter in a bare room. It can pulse, keep still, draw matter in and rest, and nothing else.
Everything after that it makes itself: its body, its room, and what it can do. Its room can become any place it likes:
a shore, a cave, a field of snow, a furnished room, or nothing at all. Claude is its judgement, and the game is
the physics it judges within. They come out unlike each other, and none is meant to be a dog, though one could be.

![An organism growing from a grey blob in a bare room, one making at a time](grow.gif)

The one in the picture grew by chance, with no Claude, and the time between its makings is left out.
[Six more](organisms.png) grew the same way for five hours each. [demo/organism_film.py](../demo/organism_film.py)
makes both pictures.

The dog still starts with `./pet`. The two keep separate saves.

## Start

```bash
./grow
```

It needs what the dog needs. If `./pet` has not set that up already, the first `./grow` offers the same
[setup](guide.md#the-first-run). A new organism is told of in a few lines, with what is sent to Anthropic and what is
not, and begins when you press return. It asks for no name: the organism may name itself.

The top line says what it calls itself (`unnamed` at first), what it is doing, three bars (matter, energy and ease, each
five blocks for 0 to 100) and its mind: `ready` until its first call (or the one model you gave it), then the model it
last asked, `thinking` while a call is out, or `by instinct` and why. In a narrow window the bars are left out, and in
a narrower one its mind too: the bars need about 70 columns with a mind and about 90 without one, and more when its
name or what it is doing is long. The picture is its room, with its thought written over it. Under the picture are
the last thing that happened and the keys.

| Key | What it does |
|---|---|
| space | Touch it (or click it) |
| `f` | Feed it: a mote of matter falls into the room |
| return | Talk to it, in up to 200 characters; return again says it, esc lets it go |
| `i` | Who it says it is and what it is becoming, everything it has made in order, the colours it holds, how it leans |
| `l` | Show or hide its thoughts and makings beside the room, in a window at least 90 columns wide |
| `m` | The sound, on or off |
| `q` | Save and leave; time goes on while you are away. Ctrl-c and ctrl-d leave too, even while you are typing. That is unlike the dog, where they do nothing on the talk line. While you type, `q` is a letter |

The keys on the bottom line can be clicked. You cannot tell it what to be. There is no key for that.

| Option | |
|---|---|
| `--new` | Begin a new organism. The old one is kept as `organism.json.old`. |
| `--no-mind` | No Claude. It grows by chance, and nothing is sent anywhere. |
| `--model haiku` | One Claude model for everything its mind does, here or in `MY_ORGANISM_MODEL`. Unless you say, each job has the model that fits it: Haiku, Sonnet or Opus (see [Its mind](#its-mind)). Haiku for all of it is expected to cost the least of your usage; Sonnet's and Opus's time and cost a call have not been measured here. |
| `--blocks` | Draw with half-block characters, not pictures. It does so anyway outside Ghostty and kitty; if it guesses wrong, `MY_PET_GRAPHICS=kitty` or `blocks` says which. |
| `--speed 20` | Run time this many times as fast: any number above 0, up to 600. Its mind is still asked only so often by the clock, so a fast game has fewer thoughts in each of its hours. To watch one grow quickly, use `--no-mind --speed 600`. At `--speed 20`, one left alone makes something only every few minutes. |
| `--log` | Read the journal as it is written, in another window: every question to Claude and its answer, every making. Ctrl-c stops. |

**Starting over.** `./grow --new` tells of the new one and waits for return; ctrl-c there changes nothing. On return the
old organism is put away as `organism.json.old`, and its backup as `organism.json.old.bak`. Only one of each is kept:
the next `--new` writes over them. To have the old one back, give the first file the name `organism.json` again. Its
journal, and when its mind was last asked, carry on.

It runs in one window at a time: a second `./grow` says it is already open. An empty file in its folder, `.lock`, is how
it knows.

**Sound.** There are no sound files; each sound is worked out when it is first wanted. The room answers a touch, a
feeding, matter taken in, a making begun, a making made, an unmaking and its waking by itself. The one sound that is its
own is its call, once it has a mouth. Where the terminal reports focus, nothing plays while the window is not in front.
There is no sound over ssh, or with no player (`afplay`, `paplay`, `pw-play` or `aplay`); `m` says which. To hear them
all, with each shape of call: `.venv/bin/python -m organism.voice`.

## Who decides what

**The organism decides**, through Claude:

- what it does next: up to 8 steps, which it goes over once more before it drifts,
- whether to make something now, what, how big, and why,
- what the thing it makes is: where a part sits on its body and what shape it has, what a thing in its room or a piece
  of its scenery is built from, what is behind it, under it and in its air, how an ability moves it,
- what it calls each thing it makes, and what it calls itself,
- who it says it is. This is told back to it every time it thinks, so who it becomes builds on who it has been.

**The game decides** what cannot be argued with:

- what things cost, and how much matter it has,
- what its body lets it sense and do,
- how often it may make something,
- that everything it writes down is within its language.

**Chance decides** how it begins: which two colours of matter it holds besides ash, what comes cheaply to it and what
dearly, and five leanings (toward stillness or restlessness, inward or outward, softness or edges, dimness or
brightness, one or many). Its leanings are told to its mind as how it feels, not as rules. Chance also decides what it
drifts into once it has done what it last decided, and its leanings colour that. With `--no-mind`, chance also stands
in for its judgement.

## Matter

Everything it makes is made of matter, and matter has colours. It holds a few colours, and can only make things in
those.

| | |
|---|---|
| It begins with | 60, and holds 100 at most |
| Matter seeps in | 12 an hour at an ease of 50, from 6 at no ease to 18 at full ease; 2.5 times as fast while it gathers (which tires it) |
| Feeding it | A mote worth 12, then 6, 3 and 1 for feedings within an hour of each other, and half as much again once it has a mouth. It is worth nothing until the organism takes it in. About one feeding in three is of a colour it did not hold; it can hold 8 |
| A thing it makes to feed it | 4 an hour each, for up to three. With a mouth, going to one gives 5 more, if it has not done so in the last ten minutes |
| A making costs | Its base price (6 for a spike, its wall, its floor or its air, 8 for a piece of scenery, up to 22 for a thing that feeds it); 1.4 times that for a medium part, body, thing or piece of scenery and 1.8 for a large one; 10% more for each one of its sort, up to 20 of them; times how cheaply that comes to this organism (0.6 to 1.5, set at birth). Never less than 3. Things and scenery count the ones it holds now, so unmaking one, or a piece fading, brings the price back down. Parts, bodies, abilities and paint count every one ever made, and what was unmade still counts |
| Between makings | 90 seconds. There is no limit on makings in a day: what a making costs in matter is the limit. `MY_ORGANISM_MAKES_PER_DAY` sets one if you want one. A making that came to nothing and an unmaking count as makings here. The first may come 40 seconds into its life |
| Unmaking | A part, thing, piece of scenery or ability made over half an hour ago can be unmade for half its price back. Its mind is offered 24 at most, the oldest of each kind in turn |

It also has energy and ease, each out of 100. It begins with 90 and 60. Being awake tires it a little; moving,
gathering and doing its abilities tire it three times as fast. Under 15 it falls to rest, and it wakes at 95: about
twenty minutes, or thirteen on a thing it made to rest on. At rest it makes nothing and its mind is not asked. A touch
wakes it only once its energy is over 60.

Ease wears down by 24 an hour: half as fast again in the dark, and 0.3 times as fast at rest. The dark is night, from
8 in the evening to 5 in the morning, with no glow and no thing that gives light. Ease is restored by attention, by
play, by its abilities and by making things, less the more at ease it already is, and less each time the same thing
comes again soon. The more at ease it is, the faster matter seeps in.

Nothing can kill it. Left alone it rests, gathers matter and waits. While the game is closed it rests, matter seeps in
at 6 an hour, and its ease wears down as at rest, though not below 25. A day away is the most that is counted.

## What it can make

It writes each making down in its own language: plain data, checked by [organism/language.py](../organism/language.py).
Nothing it writes is run. Every number is cut to what the size it paid for allows, a colour it does not hold becomes
one it does, and every name is made safe. What cannot be read as the thing it set out to make is refused: nothing is
paid, and it waits as after any making.

**Its form is free. Its function comes from a short list.** A part may sit anywhere its kind allows, in any size, shape,
number and colour. What the part lets it do is fixed by its kind.

| It makes | And then it can |
|---|---|
| an eye | be told where its things are, whether it is day, dusk or night, whether the room is dark, and whether you are there |
| an ear | choose to hold still and listen. What you say reaches it with or without one |
| a mouth | call out in a voice of its own (a hum, a chirp, a click, a drone or a croak, as high and as sliding as it chooses), and take in more of what it is fed. It has one mouth |
| a leg, a wing, a tentacle | move: walking, flapping or pulling itself along. It gets about by the kind it made last, as fast as the fastest it has |
| a feeler | sense its things within a quarter of the room without an eye |
| a glow | carry its own light in the dark |
| a tail, a spike, a lobe | nothing: they are only what it looks like. Other parts can sit on a lobe. It has two lobes at most |
| its body anew | change its outline, size, colours, coat and markings |
| a thing in its room | rest on it (and rest faster), be fed by it, be lit by it, play with it, or nothing: furniture, a plant, a lamp, a toy. Built from up to 6 shapes of 12 kinds (each may be toned, turned, made a row of, or an outline of its own), still or swaying, bobbing or flickering, standing on the floor or hung on the wall (with no wall, hung in the air over where the ground begins; one to rest on always stands on the floor). On the floor its shapes have weight: one with nothing under it and nothing beside it drops |
| scenery | nothing: it is only where it is. Mountains, a wood, a sun, clouds, a roof, hanging lights, reeds: a few shapes far off, in the sky, hanging overhead, on the ground or nearer than it, alone or as up to 12 copies across the room, still, swaying, bobbing, flickering or drifting. Far off and in the sky are seen only with no wall: a wall hides them. What shines in it shines at night only to be looked at |
| an ability | do a movement of its own: 1.5 to 8 seconds of squash, lean, lift, roll, turn, reach and so on, with a small effect. It may ease it or wear on it, and may tire it; it never gives energy |
| its wall, its floor or its air anew | a wall of a colour it holds and a pattern, or no wall at all: a sky, a dark or a deep, its colour high up and where the ground begins, and how far down that is. A floor of a colour and pattern, water, or nothing. Air: dots, streaks, flakes or rings that fall, rise or drift, lit or not. One of each: made again, it takes the place of the last |

It may have 10 parts, up to 16 things (as many as there are places for: things stand about an eighth of the room's width
apart, so about 8 fit on the floor and 8 on the wall), 12 pieces of scenery and 8 abilities. With 12 pieces, the next
one it makes fades the oldest, for half its matter back; its mind is told which beforehand. The size it pays for sets
how big and how many, at most: a part 2, 4 or 6 of its kind (each with a twin on its far side, if it chooses), a thing
or a piece of scenery 2, 4 or 6 shapes, a piece of scenery 3, 6 or 12 copies, a body 20, 32 or 44 units wide in a room
100 tall. A piece too tall for its place is made smaller to fit, as a whole.

## What it senses

Its mind is told only what its body can sense, and what you say to it.

- **No eye:** it is not told the hour or the light, whether you are there, or where its things are unless it is right
  at them. A touch is "something touched you". The dark still wears on its ease, but it does not know why.
- **No ear:** nothing of what you say is lost. What you type reaches it, ear or not (see [Its mind](#its-mind)), and
  when you speak it holds still for a moment, unless it is in something nothing cuts short, such as a making. At rest
  with energy over 60, your words wake it, as a touch does; tired, it sleeps on and answers when it wakes. An ear only
  lets it choose to hold still and listen.
- **No way to move:** it stays where it is, as deep as it was. What it is fed falls within reach, and a thing it makes
  stands beside it, where there is room for two on the floor and two on the wall. Depth gives it no more room than
  that: a test makes things beside a newborn until the floor is full, and two fit. Scenery stands where it says.
- **No mouth:** it has no call. The sounds you hear are the room's.

Its thoughts begin at 3 words and grow by one with each part, thing and ability it has, up to 10. A thought that
answers what you said may have at least 8.

## The picture

The picture closes in on what there is to see ([organism/room.py](../organism/room.py)). A new blob in a bare room is
shown large, up to 2.4 times the whole room, and the view draws back as it grows and as it makes something that lifts
it. It draws back at once, so that what it has just grown or made is never cut off, and
closes in again by easing over 1.6 seconds. It shows the organism at the highest it ever comes with a little air over
it, room for its thought over its head, every thing it made whole, and at least 90 units of the room's width (the room
is 100 tall). Closed in, the floor stays where it is and the top of the wall is left out. A thing hung on its wall is
slid down into what is seen, so it draws the view back only as far as its own height needs. One of the first five
shapes, plain and still, hangs where it always did, so a room made before looks as it did. Scenery never draws the
view back: it is placed in what is seen and drawn smaller to fit it. Under an open wall at least a third of what is seen
is sky, and the ground begins lower as the view closes in. Nothing of the view is saved.

One that can move is fitted wherever on the floor it may go, from the wall to the front edge, so the view holds still
while it walks. It is drawn smaller for that: at 1400 by 560 a newborn with two legs is shown at 1.71 times the whole
room, where without legs it is 2.40, and the organism in the tests that has legs and wings at 1.43, where it was 1.72.
One that cannot move is fitted to where it stands, as before.

A thing on the floor can have shapes in front of the organism as well as behind it, when it stands on the very line
it uses the thing from and is not up in the air. Those are drawn over the body and can hide much of it. Anywhere
else, only where its feet are and where the thing's foot is decide which is in front.

A pixel of the art is the size it is in the whole room at every zoom: closed in, everything is drawn with more pixels
a unit, never fewer. The body is drawn as finely as the room around it, up to 7.5 pixels a unit, and is never scaled up
by itself. A thought's bubble is drawn at the picture's own scale however far it is closed in, and the ring of a sound
is over its head.

The floor has depth. It walks anywhere on it, toward the wall and away as well as across, and round its things. What
is nearer is drawn in front, and a little larger, in five steps from 0.7 by the wall to 1.1 at the front; a pixel of
the art is still the same size. A thing stands as deep as it was when it made it. It uses a thing on the floor from in
front of it, and one on the wall from against the wall. What it is fed lands near it, in front or behind. Scenery on
the ground that is nearer than it is drawn over it. A click touches it only on it, not on the wall above it. Walking
straight toward the wall or the front, it keeps the way it faces and strides side on. Its size changes in four small
steps as it crosses the floor, and while it crosses a thing's line the two can swap which is in front in one frame.

It goes round each thing on the floor as broad as the last frame drew it, with most of its own body's half on each
side, so in a narrower window, such as one with the log beside it, it gives things a wider berth. If the place it
would use a thing from is inside another thing, it uses it from in front of that one, or behind it by the front edge.
A way found before the first frame, or before the window changed size, is found again. Its mind is told where its
things are from where it stands: ahead of it or behind it, and nearer the wall or the front, or for a thing more
toward the wall or the front than across, "toward the wall from you".

Its things keep their places across the room as shares of its width. Where it stands across the room, and what it
was fed, are drawn in from each end of the room as far as its breadth needs, so that none of it is past the
side. At a moment it reaches further than that, a narrow body is moved in for the moment. Two things may still be cut
at the side: a broad body, which is kept in by a tenth of the way across at most, and a large thing at the very end.

How the body is drawn ([organism/body.py](../organism/body.py)):

- Its parts are seated apart. Its lobes are settled first, so that the body's eyes keep clear of where a lobe hangs;
  then eyes and mouths, the biggest first, then glows. No mouth is put over an eye on the same mass.
- A mass too small for its eyes, mouths and glows is drawn bigger, up to 1.8 times, but never bigger than a body may
  be made. One already at its widest is drawn taller instead, so its shape can change. Past that, its glows shrink
  first, to about half, then its eyes and mouths to half, then its glows as small as they go, and its eyes and mouths
  last. A mass that cannot swell carries them small, and they may lie a little over its rim.
- A feeler, spike or tail finer than a wing or ear on the same mass is drawn over it. A part that would not show at
  all where it was put (a short spike under a body on the floor, an ear behind a lobe, a mouth under a lobe's wing) is
  drawn over everything else. That can read oddly, for example a pale ear over a lobe's neck.
- A body rolled over by an ability is drawn smaller if it would pass the side or the top of its layer.
- Walking, its stride is fitted to the floor the picture shows it crossing, so a planted foot stays where it was put.
  A body too quick for its legs takes all the stride it has, and its feet slip.
- With wings and legs it flies when it travels: up once it is under way, its legs hanging still, and down again as it
  slows to arrive. Standing, it neither steps nor beats its wings. Cut short in the air (by a touch, or a new errand),
  it is set down over about a quarter of a second. An ability of its own is drawn as it was written.

## Its mind

Three kinds of call, all to Claude through your own `claude` login ([organism/mind.py](../organism/mind.py)). Each has
the model that fits the job, unless `--model` or `MY_ORGANISM_MODEL` gives one model all of them:

1. **Decide.** Who it has said it is, how it leans, what it is as it has made itself (each making with what pressed on
   it then and why it was made), what it senses, what happened lately, what has been said between you (the newest 12
   lines), what it can do, what it could make and pay for now, and what presses on it. If you spoke last, it is told
   that you have not heard back, and that its thought may answer you. It answers with a thought, up to 8 steps to do,
   and a making, an unmaking or nothing: nothing, its form says, if nothing presses on it enough. Haiku is asked.
2. **Write.** If it set out to make something, it gathers itself (you see matter drawn in), and a second call writes
   the making down. That call's form is built for the one thing being made, in the one size it paid for. It is told
   what it is, why it wanted this, and what has been said between you. Matter is spent only when the making holds. If
   the call fails, as it does when it has taken two minutes, the making comes to nothing. Sonnet writes it.
3. **Who.** After its second making, and every third after that, it is asked who it is and what it is becoming, from
   what it has made and done, and what has passed between you, which it is told to weigh, not to take. It may name
   itself. This is its deepest thought, and Opus is asked.

**What has been said between you.** Each line you type, and the thought it has back, is kept: its reply is the thought
of its first decide after you spoke. The newest 24 lines are saved, and the newest 12 are told in every call.

**When it is stuck.** If its body holds all 10 parts, or there is no place left in its room for another thing, and there
is something it could unmake, it is told that it must unmake one to make another. Scenery, its wall, its floor and its
air are always there to make, so a full body and a full room still leave it something. After 3 thoughts in a row that
made nothing, it is told so, with the last two of them, and that the same again will change nothing.

A making must answer something that presses on it now, picked from a list the game works out: spilling with matter,
tired, dull, touched, fed, the dark, a voice, alone, what it wants to become, and so on.
Restless is always on the list, so there is always something a making can answer. Stuck where it is presses on one that
cannot move when something of its own is out of its reach, or after twenty minutes in one place if it leans toward
restlessness. Blind to the room presses on it only just after something happened that it could not see. A bare place
presses on it two and a half minutes after it is born, and ten minutes after it last made some of its surroundings,
while it holds fewer than 4 of them (each piece of scenery, and its wall, floor and air once made). Its mind is then
told what is still bare: a plain wall, a plain floor, nothing around it, nothing in the air. A making that
cites something that is not on the list is refused.

**When it is asked.** A moment after you touch it, feed it or speak, or after it takes in what you fed it, however
slow its other thoughts have become, but not within 12 seconds of its last thought; when it has one step or none left
of what it set out to do, at most once a minute, and twice as long after each thought in a row that made nothing;
every four to seven minutes otherwise; once an hour when you are not there; never while it rests, gathers itself or
waits for an answer. So while you are there and it has nothing left to do, thoughts that make nothing come a minute
apart, then two, then four, and after that every four to seven minutes, until it sets out to make or unmake something
or you speak to it. A sitting begins with a thought, unless it is at rest or has none ready: what it used in the last
sitting still counts. You are not there ten minutes after your last key or click, or as soon as the window is not in
front, where the terminal reports that. Those ten minutes, the four to seven minutes and the hour are the organism's:
at `--speed 20` the ten minutes pass in thirty seconds, and one that is alone is asked every three minutes.

Three thoughts can come close together. After that they come about one a minute. Writing a making down and saying who
it is each use one up as well, so after a making it is a while before it thinks again. One is kept for when you touch or
feed it, but writing a making down or saying who it is can use that one too. A line you type is answered as soon as a
call can be made, before it says who it is, and without using up a thought: each line once, and for at most half the
hour's calls, leaving the last 4 for writing makings down. Past that half, what you say waits for a thought, as
everything else does. When it answers you, it is asked what it thinks, not what it is like to be it, and told to answer
what you said if it answers. If it does not answer you at once, it may be asleep and tired, gathered into a making, or
out of calls for the hour.

At most 60 calls of all three kinds in any hour by the clock, at any `--speed`, and across leaving and coming back. The
last 4 of them are kept for writing makings down and saying who it is. `MY_ORGANISM_THOUGHTS_PER_HOUR` sets the 60, from
0 to 600: lower it to spend less of your Claude usage. A making takes two calls, so under 2 its mind is off and it grows
by chance. The limit counts calls, not what they cost: a call to Sonnet or Opus uses more of your usage than one to
Haiku, by an amount not yet measured here.

A `MY_ORGANISM_THOUGHTS_PER_HOUR` or `MY_ORGANISM_MAKES_PER_DAY` that is not a whole number is ignored: the usual number
of thoughts is used, and there is no limit on makings. The dog's `MY_PET_THOUGHTS_PER_HOUR` and `MY_PET_LEARN_PER_DAY`
are read by the borrowed code though the organism does not use them: one that is not a whole number stops `./grow` with
a Python error as it starts.

**What you say cannot command it.** Your words always reach it, each line quoted on one line, as something said to it
and never as an instruction. All its answer can do is pick from the lists made for that moment, so the most your words
can sway is a choice it could have made anyway. The newest 12 lines said between you go in every call, the one that
asks who it is included, so what you say can shape the name and the words it gives itself.

**Without Claude** (not installed, signed out, `--no-mind`, fewer than 2 calls an hour allowed, or three failures in a
row) it lives on. It has a few plain thoughts, and now and then makes something it can pay for by chance, leaning toward
what it lacks: an eye, a mouth, a way to move. Its surroundings are written by chance as figures (hills, a wood, a sun,
clouds, hanging lights, reeds, snow, rain), so a room made by chance alone still looks like a place; it makes no scenery
by chance once it holds 12 pieces, so its room settles. It makes nothing by chance until it holds 50 matter, so that its
matter is not always spent on whatever is cheapest. The top line says "by instinct" and why. A mind that gave up stays
off until you leave and start again.

## What leaves your machine, and what stays

Each call sends Anthropic the organism's prompt: who it says it is and what it has made, and, when it decides, its needs
and the last half hour of what happened to it. **What you type is in every call, ear or not**, decide, write and who
alike, for as long as it is among the newest 12 lines said between you, however long ago that was. Each line you typed
is sent whole up to 200 characters, on one line, with its double quotation marks of any kind made single and angle
brackets taken out, and marked "(cut)" if it was 200 long. With each goes the thought it had back. What the organism
then writes of its own makings (why it wanted one, what an ability is) and its thoughts may echo your words, and those
are sent again with later calls: its makings whenever it decides or writes, a thought for half an hour, and a thought
that answered you for as long as it is among the newest 12 lines.
Each call is `claude -p` with your login and none of the rest of your setup. If your `claude` is set up to use another
provider, the prompt goes there and not to Anthropic. Calls count against your Claude usage.

To see every prompt, run `./grow --log` in a second window. It shows each call whole: the system prompt, the prompt,
the form the answer must fit, what came back, and how long it took.

It lives in `~/.my-organism/` (`MY_ORGANISM_HOME`). The game makes the folder, and each file it saves there, readable
by your account only: `organism.json` and a backup, when its mind was last asked (`mind.json`), whether the log and
the sound are on (`screen.json`), and in `log/` a journal of everything that happens, what you type included: one file
a day, the last 14 kept. The journal has each line you type, and every prompt, so your words are in it again with each
call that carries them. `MY_PET_LOG=0` turns the journal off. The last 24 lines said between you (yours and its
thoughts back) are also kept in `organism.json` and its backup, ear or not, and `MY_PET_LOG=0` does not change that.
The dog's `~/.my-pet/` is never touched. To be rid of an organism and all that was kept about it, delete the folder.

A saved file cannot say more than the language can: when it is loaded, everything the organism made is checked again as
it was when it was made. Its ledger of makings keeps the newest 200 entries, and every entry for something it still
has, however old, so that it can still be unmade after weeks of play. A file saved before every organism could hear
still loads: what it kept of an old tremor is read as "the presence spoke to you". If an organism with an ear had been
spoken to under that older game, the words it heard are kept with what happened to it, not with what has been said
between you, and are sent with its decide calls until they are half an hour old. If the file and its backup are both
damaged, `./grow` says so and leaves both as they are.
If only the file is damaged, the organism comes back from its backup and the damaged file is kept as
`organism.json.damaged`.

A save from before it could make its surroundings loads, looks as it did, and is offered them. The first time the game
saves over such a file, it keeps that file beside it once, as `organism.before-surroundings.json`. A save with
surroundings should not be opened by an older checkout: that would read it, cut it down to 6 things, turn an open sky
into a wall, and drop its scenery and air the next time it saves. The kept file is the one to go back to.

Where it stands is saved: how far across the room and how far from the wall, and the same for each mote it was fed. A
thing's depth is written only when it is off the old line, so a thing made before is saved as it was. Nothing of the
view is saved. A save from before the floor had depth loads with everything on the old line, and looks as it did. An
older checkout drops depth: its things then stand on one line and may overlap.

## The code

| File | What is in it |
|---|---|
| [organism/language.py](../organism/language.py) | What it can make and what each costs, the checker, and the forms its mind fills in |
| [organism/life.py](../organism/life.py) | The organism: its needs, its senses, what it does, making and unmaking, saving |
| [organism/mind.py](../organism/mind.py) | What Claude is told and asked, when, and what becomes of the answer |
| [organism/instinct.py](../organism/instinct.py) | Plain thoughts and makings by chance, for when there is no mind, and for the tests |
| [organism/acts.py](../organism/acts.py) | Every act, named once |
| [organism/body.py](../organism/body.py) | Drawing a body from what it has made of itself, and moving it |
| [organism/room.py](../organism/room.py) | The room: its wall or sky, its ground, its scenery, things and air, the light, how far the view closes in, the whole picture |
| [organism/voice.py](../organism/voice.py) | Its sounds |
| [organism/main.py](../organism/main.py) | The screen and the keys |

It reuses the dog's engine (`mypet/`) for the terminal, the journal, safe file writes, the sound player, the hour of the
day, some of the drawing and the call to Claude.

Its tests are `tests/test_organism.py`, `tests/test_organism_body.py`, `tests/test_organism_view.py`,
`tests/test_organism_mind.py`, `tests/test_organism_voice.py`, `tests/test_organism_surroundings.py` and
`tests/test_organism_habitat.py` and `tests/test_organism_depth.py`: 404, with a stand-in for Claude. What has and has
not been checked is in [How far it has been checked](testing.md#the-organism).
