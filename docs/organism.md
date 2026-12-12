# The organism

A second game in the same terminal, on the `organism` branch: `./grow`.

It begins as a little grey matter in a bare room. It can pulse, and nothing else. Everything after that it makes
itself: its body, its room, and what it can do. Claude is its judgement, and the game is the physics it judges within.
No two come out alike, and none is meant to be a dog, though one could be.

The dog game is untouched and still starts with `./pet`. The two keep separate saves.

## Start

```bash
./grow
```

| Key | What it does |
|---|---|
| space | Touch it (or click it) |
| `f` | Feed it: a mote of matter falls into the room |
| return | Talk to it; return again says it, esc lets it go |
| `i` | Who it says it is, and everything it has made, in order |
| `l` `m` | Its thoughts and makings, and the sound |
| `q` | Save and leave; time goes on while you are away |

You cannot tell it what to be. There is no key for that.

| Option | |
|---|---|
| `--new` | Begin a new organism. The old one is kept as `organism.json.old`. |
| `--no-mind` | No Claude. It grows by chance, and nothing is sent anywhere. |
| `--model sonnet` | Which Claude is its mind. Haiku unless you say. |
| `--blocks` | Draw with half-block characters, not pictures. |
| `--speed 20` | Run time faster, up to 600 times. Its mind is still asked only so often by the clock, so a fast game has fewer thoughts in each of its hours. To watch one grow quickly, add `--no-mind`. |
| `--log` | Read the journal as it is written: every question to Claude and its answer. |

## Who decides what

**The organism decides**, through Claude:

- what it does next: up to 8 steps, which it goes over once more before it drifts,
- whether to make something now, what, how big, and why,
- what the thing it makes is: where a part sits on its body and what shape it has, what a thing in its room is built
  from, how an ability moves it,
- what it calls each thing it makes, and what it calls itself,
- who it says it is. This is told back to it every time it thinks, so who it becomes builds on who it has been.

**The game decides** what cannot be argued with:

- what things cost, and how much matter it has,
- what its body lets it sense and do,
- how often it may make something,
- that everything it writes down is within its language.

**Chance decides** how it begins, and what it drifts into once it has done what it last decided: which two colours of matter it holds besides ash, what comes cheaply to it and
what dearly, and five leanings (toward softness or edges, stillness or restlessness, one or many, and so on). These are told to its mind as how
it feels, not as rules, and they colour what it drifts into. With `--no-mind`, chance also stands in for its judgement.

## Matter

Everything it makes is made of matter, and matter has colours. It holds a few colours, and can only make things in
those.

| | |
|---|---|
| Matter seeps in | About 12 an hour, more when it is at ease, 2.5 times as fast while it gathers (which tires it) |
| Feeding it | 12, then 6, 3 and 1 within the hour. About one feeding in three brings a colour it did not hold, up to 8 |
| A thing it makes to feed it | 4 an hour each, for up to three |
| A making costs | Its base price, more for bigger, 10% more for each part it has already made (or each thing, or each ability), up to 20 of them, times how cheaply that comes to this organism (0.6 to 1.5, set at birth) |
| Between makings | 90 seconds, and a minute more for each making that day. At most 12 a day |
| Unmaking | Something made over half an hour ago can be unmade for half its price back |

It also has energy and ease. Doing things tires it, and a full rest takes about twenty minutes; tired, it sleeps
through a touch. Ease wears down and is restored by attention, by play, by its abilities and by making things, less
the more at ease it already is. The more at ease it is, the faster matter seeps in.

Nothing can kill it. Left alone it rests, gathers matter and waits.

## What it can make

It writes each making down in its own language: plain data, checked by [organism/language.py](../organism/language.py).
Nothing it writes is run. Every number is cut to what the size it paid for allows, every colour must be one it holds,
and every name is made safe.

**Its form is free. Its function comes from a short list.** A part may sit anywhere its kind allows, in any size, shape,
number and colour. What the part lets it do is fixed by its kind.

| It makes | And then it can |
|---|---|
| an eye | be told what is in the room, the light, and whether you are there |
| an ear | be told the words you say |
| a mouth | make a sound of its own (it chooses the voice), and take in more of what it is fed |
| a leg, a wing, a tentacle | move: walking, flapping or pulling itself along. It gets about by the kind it made last, as fast as the fastest it has |
| a feeler | sense its things nearby without an eye |
| a glow | carry its own light in the dark |
| a tail, a spike, a lobe | nothing: they are only what it looks like. Other parts can sit on a lobe |
| its body anew | change its outline, size, colours and coat |
| a thing in its room | rest on it, be fed by it, be lit by it, play with it, or nothing. Built from up to 6 plain shapes |
| an ability | do a movement of its own: a few moments of squash, lean, lift, roll, turn, reach and so on, with a small effect. It may ease it and may tire it; it never gives energy |
| its wall or its floor anew | a colour it holds, and a pattern |

It may have 10 parts, 6 things and 8 abilities.

## What it senses

Its mind is told only what its body can sense.

- **No eye:** it is not told what is in the room, what the light is, or whether you are there. A touch is "something
  touched you". The dark still wears on its ease, but it does not know why.
- **No ear:** what you type reaches it as "a tremor in the air", told by length and punctuation alone. **No word you
  type is sent to Anthropic until it has made an ear.**
- **No way to move:** it stays where it is. What it is fed falls within reach, and a thing it makes stands beside it,
  where there is room for only a few.
- **No mouth:** it makes no sound.

Its thoughts begin at 3 words and grow by one with each part, thing and ability it has, up to 10.

## Its mind

Three kinds of call, all to Claude Haiku through your own `claude` login
([organism/mind.py](../organism/mind.py)):

1. **Decide.** What it is as it has made itself (each making with why it was made), what it senses, what happened
   lately, what it can do, what it could make and pay for now, and what presses on it. It answers with a thought, up to
   8 steps to do, and a making or nothing.
2. **Write.** If it set out to make something, it gathers itself (you see matter drawn in), and a second call writes
   the making down. That call's form is built for the one thing being made, in the one size it paid for.
3. **Who.** After its second making, and every third after that, it is asked who it is, from what it has made and
   done. It may name itself.

A making must answer something that presses on it now, picked from a list the game works out: tired, dull, touched, fed,
the dark, a tremor it cannot hold, a voice, alone, and so on. Stuck where it is presses on it when something of its own
is out of its reach, or after twenty minutes in one place if it leans toward restlessness. Blind to the room presses on
it only just after something happened that it could not see. A making that cites something that is not so is refused.

**When it is asked.** A moment after you touch it, feed it or speak; when it has nearly finished what it set out to do;
every four to seven minutes otherwise; once an hour when you have not been there for ten minutes; never while it rests
or gathers itself. Three thoughts can come close together. After that they come about one a minute, and a
making uses up one or two. At most 60 calls in any hour by the clock, at any `--speed`, and across leaving and coming
back. `MY_ORGANISM_THOUGHTS_PER_HOUR` sets that number: lower it to spend less of your Claude usage. A making
takes two calls, so under 2 its mind is off and it grows by chance.

**What you say cannot command it.** With an ear, your words are told to it as something that happened in the room. All
its answer can do is pick from the lists made for that moment, so the most your words can sway is a choice it could
have made anyway. What you say is not put in the call that asks who it is: the most that can reach that call is a
name the organism chose for something it made (one to three words of plain letters).

**Without Claude** (not installed, signed out, `--no-mind`, or three failures in a row) it lives on. It has a few plain
thoughts, and now and then makes something it can pay for by chance, leaning toward what it lacks. The top line says
"by instinct".

## What leaves your machine, and what stays

Each call sends Anthropic the organism's prompt: what it has made, its needs, and the last half hour of what happened
to it. What you type is in that only once it has an ear. Calls count against your Claude usage.

It lives in `~/.my-organism/` (`MY_ORGANISM_HOME`), readable by your account only: `organism.json`, a backup, when its mind
was last asked (`mind.json`), and a journal of everything that happens, what you type included, kept for 14 days. The dog's `~/.my-pet/` is never touched.

A saved file cannot say more than the language can: when it is loaded, everything the organism made is checked again as
it was when it was made.

## The code

| File | What is in it |
|---|---|
| [organism/language.py](../organism/language.py) | What it can make and what each costs, the checker, and the forms its mind fills in |
| [organism/life.py](../organism/life.py) | The organism: its needs, its senses, what it does, making and unmaking, saving |
| [organism/mind.py](../organism/mind.py) | What Claude is told and asked, when, and what becomes of the answer |
| [organism/instinct.py](../organism/instinct.py) | Makings by chance, for when there is no mind, and for the tests |
| [organism/acts.py](../organism/acts.py) | Every act, named once |
| [organism/body.py](../organism/body.py) | Drawing a body from what it has made of itself, and moving it |
| [organism/room.py](../organism/room.py) | The room, its things, the light, the whole picture |
| [organism/voice.py](../organism/voice.py) | Its sounds |
| [organism/main.py](../organism/main.py) | The screen and the keys |

It reuses the dog's engine for the terminal, the journal, safe file writes, the sound player and the call to Claude
(`mypet/`), and changes none of it.
