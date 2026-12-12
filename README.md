# stdwoof

A Bernese mountain dog puppy that lives in your terminal, in pixel art.

![The puppy chasing a ball across its room](docs/fetch.gif)

It eats, sleeps, plays fetch, goes for walks, learns tricks and grows up. It understands only the words it
has learned, the tone of your voice, and what tends to come next. It remembers what happened, forgets slowly, and greets you when you
come back. How you live with it slowly changes what kind of dog it is.

## Start

```bash
git clone https://github.com/johnplantada/stdwoof.git && cd stdwoof && ./pet
```

The first time, `./pet` looks for what it needs and offers to install what is missing. It shows each command, and
runs it only if you say yes. Then it asks what to call your puppy.

| It looks for | |
|---|---|
| Python 3.11 or newer | Required. The one that comes with a Mac is too old. |
| [Ghostty](https://ghostty.org) | The best way to see it: there the dog is a real picture, as above. It is free, for macOS and Linux. kitty works too; other terminals draw it in coloured half-blocks. |
| [Claude Code](https://claude.com/claude-code), signed in | Optional. It decides what the dog does and puts its thoughts into words. Without it, or with `./pet --no-mind`, the dog still lives and learns, and chooses by a brain written in code. |

`./setup --check` only looks. `./setup` asks again about anything you said no to.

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
something, and otherwise about every two minutes while you are there. It also gives the dog its thoughts. Now and then the dog longs for
something new, and Haiku helps it teach itself. The thoughts in English are the game's conceit, not dog science.

A small dog brain, written in code, does the rest. It works out how hard each behaviour pulls at the dog, from its
needs, what is around it, boredom, and what has been rewarded before. Sleep, strong hunger and what you do come before any plan. It also chooses by
itself whenever there is no plan: without Claude, while an answer is on its way, or when nobody has been there for 10
minutes. It leans on the same research, but the numbers are design choices.

**What leaves your machine.** Each call sends Anthropic the dog's own prompt. That includes the last half hour of what
happened, so what you type is sent when you say it and again with later calls for up to 30 minutes. Calls count against
your Claude usage. The dog makes at most 30 an hour (a setting); your chat counts toward them but is always answered.

**What stays.** Your dog lives in `~/.my-pet/`, with a journal of everything that happens, what you say included,
kept for 14 days. Only your user account can read it.

## The organism

This branch has a second game: `./grow`. A little grey matter in a bare room makes itself: its body, its room and what
it can do. Claude is its judgement, and the game is the physics it judges within, so no two come out alike. It may
become something like a dog, or something nobody has a word for. See [The organism](docs/organism.md).

## Read more

- [Living with your dog](docs/guide.md): the screen, sound, settings, options, saves and the journal
- [How the dog works](docs/dog.md): training, smell, words, memory, the bond, choices and traits
- [The mind](docs/mind.md): what Claude does, when it is asked, what is sent, and how the dog teaches itself
- [Research](docs/research.md): the studies behind it
- [Testing](docs/testing.md): what has been checked, what has not, and what calls cost
- [The code](docs/code.md): what is in each file, and how to run the tests

## License

[MIT](LICENSE)
