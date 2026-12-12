                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                Zb w3r5er54dfgrt5eww````````````````````2qw311eqqè11ded`3c  az                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                cvdef                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       vdfecwvvvvvfv     vfed2dce3evv2ffffff   /  """What the dog can do, named once: its acts (Do) and the behaviours it chooses among (Want).

An act is what the body is doing this moment: going to the bowl, eating, asleep. brain.Pet.start begins one, and
brain.Pet.tick runs its handler, Pet._ plus the act's name (Pet._go_eat for Do.GO_EAT), or Pet._plain, which waits for
it to end. dog.pose_for draws it, sound.WHILE gives some a sound, and mind.doing tells the mind of it.

A behaviour is what the dog sets out to do, chosen by its mind or its lower brain (canine.py): to nap, to beg. Pet.want
turns one into acts. Its words, what it means and a plain thought for it are here, for the prompt and the log.

Both are str enums, so they are saved, logged and compared as the plain strings they always were ("go-eat"), but a
misspelt name fails at once instead of quietly doing nothing. tests/test_pet.py checks that every act has a handler
or is a still one, and that every behaviour has a row.
"""

from dataclasses import dataclass
from enum import StrEnum


class Do(StrEnum):
    """The dog's acts."""
    IDLE = "idle"
    WANDER = "wander"
    SIT = "sit"
    LIE = "lie"
    SNIFF = "sniff"
    HAPPY = "happy"
    SAD = "sad"
    LISTEN = "listen"
    STRETCH = "stretch"
    SULK = "sulk"
    INVITE = "invite"
    GO_WATCH = "go-watch"
    WATCH = "watch"
    GO_BEG = "go-beg"
    CUDDLE = "cuddle"
    ZOOMIES = "zoomies"
    GO_DOOR = "go-door"
    GO_SNIFF = "go-sniff"
    GO_SNEAK = "go-sneak"
    SNEAK = "sneak"
    GO_GREET = "go-greet"
    GREET = "greet"
    GO_EAT = "go-eat"
    EAT = "eat"
    SNIFF_BOWL = "sniff-bowl"
    FETCH = "fetch"
    WALK = "walk"
    VISIT = "visit"
    GO_BED = "go-bed"
    SLEEP = "sleep"
    TRICK = "trick"
    GO_DO = "go-do"
    DO = "do"                          # something it taught itself (learned.py)
    GO_THING = "go-thing"
    PICK = "pick"
    USE = "use"
    GO_PUT = "go-put"


@dataclass(frozen=True)
class Act:
    """How an act is told to its mind, and how fast the dog goes while doing it (shares of the room a second; 0 is
    standing). {thing}, {kind} and {place} in words are filled from what the act was started with."""
    words: str = "standing about"
    speed: float = 0.0


ACTS = {
    Do.IDLE: Act(), Do.SIT: Act("sitting"), Do.LIE: Act("lying down"), Do.SNIFF: Act("sniffing around"),
    Do.HAPPY: Act("wagging"), Do.SAD: Act(), Do.LISTEN: Act(), Do.STRETCH: Act(), Do.SULK: Act("sulking"),
    Do.INVITE: Act(), Do.WATCH: Act("watching the window"), Do.SNEAK: Act("licking its bowl"),
    Do.GREET: Act("greeting its person"), Do.EAT: Act("eating"), Do.WALK: Act("out on a walk"),
    Do.VISIT: Act("at the {place}"), Do.SLEEP: Act("asleep"), Do.TRICK: Act("doing a trick"),
    Do.DO: Act("doing their own thing ({thing})"), Do.PICK: Act("picking up a toy"),
    Do.USE: Act("busy with something in the room"),
    # moving
    Do.WANDER: Act("wandering about", 0.07), Do.GO_WATCH: Act(speed=0.1), Do.GO_BEG: Act(speed=0.18),
    Do.CUDDLE: Act(speed=0.2), Do.ZOOMIES: Act(speed=0.6), Do.GO_DOOR: Act("trotting to the door", 0.25),
    Do.GO_SNIFF: Act("following its nose to a smell of {kind}", 0.15), Do.GO_SNEAK: Act("creeping to its bowl", 0.12),
    Do.GO_GREET: Act("running to its person", 0.5), Do.GO_EAT: Act(speed=0.2), Do.SNIFF_BOWL: Act(speed=0.2),
    Do.FETCH: Act("playing fetch", 0.40), Do.GO_BED: Act(speed=0.15),
    Do.GO_DO: Act("trotting off to do their own thing", 0.2),
    Do.GO_THING: Act("trotting to something in the room", 0.2), Do.GO_PUT: Act("carrying a toy in its mouth", 0.16),
}
SPEED = {d: a.speed for d, a in ACTS.items() if a.speed}
MOVING = frozenset(SPEED)              # acts it walks or runs through to get somewhere

OUT = frozenset({Do.WALK, Do.VISIT})   # away from the room: out for a walk, or at a place it taught itself
BED = frozenset({Do.GO_BED, Do.SLEEP})
# What the dog is doing when it is busy with something its person started: anything else waits.
BUSY = frozenset({Do.TRICK, Do.EAT, Do.GO_EAT, Do.FETCH, Do.GO_BED, Do.STRETCH, Do.SNIFF_BOWL, Do.SLEEP, Do.DO,
                  Do.GO_DO}) | OUT
# Too taken up to try a trick when cued, or to train.
ABSORBED = frozenset({Do.TRICK, Do.FETCH, Do.EAT, Do.GO_EAT, Do.DO, Do.GO_DO}) | OUT
# Doing nothing much: a treat, praise or a pat makes it wag instead.
CALM = frozenset({Do.IDLE, Do.WANDER, Do.SIT, Do.LIE, Do.SNIFF, Do.HAPPY, Do.SAD, Do.LISTEN})
# With the things in the room, at its mind's direction (things.py): what is in its mouth stays there through these.
HOLDING = frozenset({Do.GO_THING, Do.PICK, Do.USE, Do.GO_PUT})
# Acts that simply run their time out and then it chooses again (brain.Pet._plain).
STILL = frozenset({Do.IDLE, Do.SIT, Do.LIE, Do.HAPPY, Do.SAD, Do.LISTEN, Do.STRETCH, Do.SULK, Do.WATCH,
                   Do.GREET})


class Want(StrEnum):
    """The behaviours it chooses among, by its mind or its lower brain."""
    NAP = "nap"
    WANDER = "wander"
    SNIFF = "sniff"
    SIT = "sit"
    LIE_DOWN = "lie-down"
    WATCH_WINDOW = "watch-window"
    INVITE_PLAY = "invite-play"
    BEG_FOOD = "beg-food"
    CUDDLE = "cuddle"
    SHOW_OFF = "show-off"
    SULK = "sulk"
    ZOOMIES = "zoomies"
    WAIT_DOOR = "wait-door"
    SNEAK_FOOD = "sneak-food"


@dataclass(frozen=True)
class Behaviour:
    """A behaviour in words: as it is done and as it was done (for the timeline and the log), what it is (for its
    mind, which guessed wrong from the bare names), and a plain thought for it when there is no mind."""
    doing: str
    done: str
    means: str
    plain: str


BEHAVIOURS = {
    Want.NAP: Behaviour("goes for a nap", "went for a nap", "goes to its bed for a long sleep", "so sleepy"),
    Want.WANDER: Behaviour("wanders about", "wandered about", "strolls about with nowhere to be", "what's over there"),
    Want.SNIFF: Behaviour("sniffs about", "sniffed about", "follows its nose to a smell", "sniff sniff"),
    Want.SIT: Behaviour("sits", "sat", "sits where it is", "…"),
    Want.LIE_DOWN: Behaviour("lies down", "lay down", "lies down to rest, awake", "comfy"),
    Want.WATCH_WINDOW: Behaviour("watches the window", "watched the window", "looks out of the window",
                                 "something out there?"),
    Want.INVITE_PLAY: Behaviour("bows to play", "bowed to play", "bows to its person, asking for a game", "play? play?"),
    Want.BEG_FOOD: Behaviour("begs by its bowl", "begged by its bowl", "goes to its bowl and whines for food", "food?"),
    Want.CUDDLE: Behaviour("goes to its person", "went to its person", "goes straight to its person and leans on them",
                           "my person"),
    Want.SHOW_OFF: Behaviour("shows off a trick", "showed off a trick", "does a trick it knows", "look at me"),
    Want.SULK: Behaviour("sulks", "sulked", "shrinks away, ears back, and keeps apart", "all alone"),
    Want.ZOOMIES: Behaviour("gets the zoomies", "got the zoomies", "tears about the room", "zoom!"),
    Want.WAIT_DOOR: Behaviour("waits at the door", "waited at the door", "goes to the door and waits to be let out",
                              "walk? walk?"),
    Want.SNEAK_FOOD: Behaviour("sneaks to its bowl", "sneaked to its bowl", "creeps to its bowl, hoping no one sees",
                               "bowl… quiet…"),
}
WANTS = tuple(Want)
