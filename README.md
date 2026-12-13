# stdwoof

A Bernese mountain dog puppy that lives in your terminal, in pixel art.

![The puppy chasing a ball across its room](docs/fetch.gif)

It eats, sleeps, plays fetch, goes for walks, learns tricks and grows up. It learns words one at a time from what
follows them, hears the tone of your voice, and comes to expect what tends to come next. With Claude on, it may also go
by the gist of what you say. It remembers what happened, forgets slowly, and greets you when you come back. How you
live with it slowly changes what kind of dog it is.

A second game lives beside it: [the organism](#the-organism), a grey blob in a bare room that makes itself.

## Start

```bash
git clone https://github.com/johnplantada/stdwoof.git && cd stdwoof && ./pet
```

The first time, `./pet` looks for what it needs and offers to install what is missing. It shows each command, and
runs it only if you say yes. It then makes its own Python environment in `.venv` and fetches Pillow into it, without
asking. Then it asks what to call your puppy.

| It looks for | |
|---|---|
| Python 3.11 or newer | Required. The one that comes with a Mac is too old. |
| [Ghostty](https://ghostty.org) | The best way to see it: there the dog is a real picture, as above. It is free, for macOS and Linux. kitty works too; other terminals draw it in coloured half-blocks. |
| [Claude Code](https://claude.com/claude-code), signed in | Optional. It decides what the dog does and puts its thoughts into words. Without it, or with `./pet --no-mind`, the dog still lives and learns, and chooses by a brain written in code. |

`./setup --check` only looks. `./setup` asks again about anything you said no to.

It needs a Unix terminal. So far it has run on a Mac only: not yet on Linux, and it cannot run on Windows itself. The
installs that setup offers have been tried with pretend programs, not for real.
[Testing](docs/testing.md#not-checked-yet) lists what nobody has tried yet.

## Keys

| Key | What it does |
|---|---|
| `f` | Feed it |
| `p` | Play fetch |
| `w` | Go for a walk |
| `s` | Send it to bed |
| space | Pet it |
| return | Talk to it; return again says it, esc lets it go |
| `t` | Train the trick in focus; `←` `→` pick another |
| `r` `g` | Reward it with a treat, or with praise |
| `1`–`9` | Ask for a trick it knows |
| `i` | Who your dog has become, and the words it knows |
| `l` `m` `,` | The log, the sound, the settings |
| `q` | Save and leave; time goes on while you are away |

The buttons, the tricks and the dog itself can be clicked too.

To teach a trick, press `t`, and when the try works, press `r` or `g` within a few seconds.

## How it works

Claude decides what the dog does. Claude Haiku is told what [research says dogs are like](docs/research.md), what just
happened (what you said and did, and what the dog did), how the dog feels and what it can do, and works out what a dog
would do next: wait at the door, bring you the duck, slink off after a scolding. It is asked as soon as you do or say
something, and otherwise about every two minutes while you are there. It also gives the dog its thoughts. Now and then
the dog longs for something new, and Haiku helps it teach itself. The thoughts in English are the game's conceit, not
dog science.

A small dog brain, written in code, does the rest. It works out how hard each behaviour pulls at the dog, from its
needs, what is around it, boredom, and what has been rewarded before. Sleep, strong hunger and what you do come before
any plan. It also chooses by itself whenever there is no plan: without Claude, while an answer is on its way, or when
nobody has been there for 10 minutes. It leans on the same research, but the numbers are design choices.

**What leaves your machine.** Each call sends Anthropic the dog's own prompt. Most calls include the last half hour of
what happened, so what you type is sent when you say it and again with later calls for up to 30 minutes. After that,
the words in it that the dog knows may still be sent, in the list of words it knows and in its memories. Calls count
against your Claude usage. Of its own accord the dog makes at most 30 an hour (a setting). Your chat counts toward
them but is always answered, so an hour with much talk can pass 30.

**What stays.** Your dog lives in `~/.my-pet/`, with a journal of everything that happens, what you say included. The
journal keeps its 14 newest daily files, and older ones are removed when the game starts. Only your user account can
read it. The last things you said are also kept in its save files, `pet.json` and `memory.json`.

## The organism

A second game, with its own save. It begins as a little grey matter in a bare room, with no eye, no ear, no mouth and
no way to move. Everything after that it makes itself: its body, its room and what it can do. You can touch it, feed it
and talk to it. You cannot tell it what to be.

![An organism growing from a grey blob in a bare room, one making at a time](docs/grow.gif)

The one in the picture grew by chance, with no Claude, and the time between its makings is left out.
[Six more](docs/organisms.png) grew the same way for five hours each.
[demo/organism_film.py](demo/organism_film.py) makes both pictures.

```bash
./grow
```

It needs what the dog needs. If `./pet` has not set that up already, the first `./grow` offers the same setup. It asks
for no name: the organism may name itself. `./grow --no-mind` runs it without Claude. Then it grows by chance, and
nothing is sent.

It is slow on purpose. Nothing is made in its first 40 seconds, and a minute and a half passes between makings. There
is no limit on how many it makes in a day: a making costs matter, and matter is what it must wait for.
`./grow --no-mind --speed 600` shows one grow quickly, by chance; at `--speed 20`, one left alone still makes
something only every few minutes. The organism is new:
[Testing](docs/testing.md#the-organism) says how far it has been checked.

| Key | What it does |
|---|---|
| space | Touch it; a click on it does the same |
| `f` | Feed it |
| return | Talk to it; return again says it, esc lets it go |
| `i` | Who it says it is, and everything it has made |
| `l` `m` | The log, the sound |
| `q` | Save and leave; it rests and gathers matter while you are away |

Claude is its judgement. Claude is told what the organism is as it has made itself, what it senses, what just happened,
what has been said between you, and what it could make and pay for now. It decides what the organism does next and
whether it makes something, and then writes the making down. The model fits the job: Haiku decides what to do and
whether to make something, Sonnet writes a making down, Opus says who it is and what it wants to become. `--model`
gives one model all of it. The game decides what cannot be argued with: what things cost, what its body lets it sense
and do, and how often it may make. Chance decides how each one begins: which colours of matter it holds, what comes
cheaply to it, and how it leans. What it writes down is plain data, checked by code and never run.

It senses only through what it has made. With no eye, it is not told whether you are there. What you type always
reaches it, ear or not: an ear only lets it choose to hold still and listen.

**What leaves your machine.** Each call sends Anthropic the organism's own prompt: what it has made and, when it
decides what to do next, how it is and the last half hour of what happened to it. **What you type is in every call**
(deciding, writing a making down, and saying who it is), ear or not, while it is among the newest 12 lines said
between you: your lines, up to 200 characters each, and the thoughts it had back, however long ago they were said.
What the organism then writes about its own makings may echo your words, and that is sent again with later calls.
Calls count against your Claude usage. It makes at most 60 an hour; `MY_ORGANISM_THOUGHTS_PER_HOUR` sets that number.
The limit counts calls, not their cost: a call to Sonnet or Opus uses more of your usage than one to Haiku, by an
amount not yet measured here.

**What stays.** The organism lives in `~/.my-organism/`, apart from the dog, with its own journal of everything that
happens. The journal keeps its 14 newest daily files, and older ones are removed when the game starts. What you type
is in that journal, and again in every prompt it logs while it is among the newest 12 lines. The last 24 lines said
between you are also kept in its save file and its backup. Only your user account can read them.

## Read more

- [Living with your dog](docs/guide.md): the screen, sound, settings, options, saves and the journal
- [How the dog works](docs/dog.md): training, smell, words, memory, the bond, choices and traits
- [The dog's mind](docs/mind.md): what Claude does, when it is asked, what is sent, and how the dog teaches itself
- [The organism](docs/organism.md): its options, who decides what, matter, what it can make and sense, its mind, and
  what is sent
- [Research](docs/research.md): the studies the dog leans on
- [Testing](docs/testing.md): what has been checked, what has not, and what calls cost
- [The code](docs/code.md): what is in each file, and how to run the tests

## License

[MIT](LICENSE)
