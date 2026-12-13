"""What the organism's body can be doing, named once.

An act is what the body is doing this moment. life.Organism.start begins one and Organism.tick runs it; body.pose_for
poses it and body.draw draws it; mind tells the mind of it in words. What the organism chooses among (its repertoire)
is the acts in CHOSEN that its body allows, and the abilities it has made.
"""

from dataclasses import dataclass
from enum import StrEnum


class Do(StrEnum):
    PULSE = "pulse"        # swells and settles, where it is: what it starts as, and falls back to
    STILL = "still"        # does nothing at all
    GATHER = "gather"      # draws matter in faster, and tires for it
    REST = "rest"          # asleep where it is (asleep on a thing to rest on is USE)
    WANDER = "wander"      # moves about the room with nowhere to be
    GO = "go"              # on its way to a thing (to use it, or to do an ability there) or to matter it was fed
    USE = "use"            # at a thing, using it (data: thing)
    WATCH = "watch"        # looks out at the presence
    LISTEN = "listen"      # holds still and listens
    CALL = "call"          # calls out in its voice
    FEEL = "feel"          # feels about with its feelers
    SHINE = "shine"        # brightens its glow
    DO = "do"              # an ability it made (data: ability)
    MAKE = "make"          # gathers itself to make something, until its mind has written it down
    BLOOM = "bloom"        # the moment a making appears
    TOUCHED = "touched"    # the presence touched it
    EAT = "eat"            # takes in a mote of matter it was fed
    WAKE = "wake"          # comes out of rest


@dataclass(frozen=True)
class Act:
    """An act in words, for its mind: as it is done now and as it was done; what it is, where it is one the
    organism may choose; and what its body must grant for it ("" for nothing, "speed" to be able to move)."""
    doing: str
    done: str = ""
    means: str = ""
    needs: str = ""


ACTS = {
    Do.PULSE: Act("pulsing", "pulsed", "swell and settle, where you are"),
    Do.STILL: Act("still", "kept still", "do nothing at all"),
    Do.GATHER: Act("gathering matter", "gathered matter", "draw matter in faster; it tires you"),
    Do.REST: Act("at rest", "rested", "rest until you are restored; at a thing to rest on if you choose one"),
    Do.WANDER: Act("moving about", "moved about", "move about the room with nowhere to be", "speed"),
    Do.USE: Act("using something", "used something", "go to a thing of yours and use it"),
    Do.WATCH: Act("watching the presence", "watched the presence", "look out at the presence", "see"),
    Do.LISTEN: Act("listening", "listened", "hold still and listen", "listen"),
    Do.CALL: Act("calling out", "called out", "call out in your voice", "voice"),
    Do.FEEL: Act("feeling about", "felt about", "feel about you with your feelers", "feel"),
    Do.SHINE: Act("shining", "shone", "brighten your glow", "light"),
    Do.GO: Act("on its way to something"),
    Do.DO: Act("doing something of its own"),
    Do.MAKE: Act("gathering itself to make something"),
    Do.BLOOM: Act("newly changed"),
    Do.TOUCHED: Act("being touched"),
    Do.EAT: Act("taking in matter"),
    Do.WAKE: Act("coming out of rest"),
}
# What the organism may choose to do, in the order its mind is told of them.
CHOSEN = (Do.PULSE, Do.STILL, Do.GATHER, Do.REST, Do.WANDER, Do.USE, Do.WATCH, Do.LISTEN, Do.CALL, Do.FEEL, Do.SHINE)
MOVING = frozenset({Do.WANDER, Do.GO})
# Acts nothing its mind plans may cut short: they end by themselves.
HELD = frozenset({Do.MAKE, Do.BLOOM, Do.EAT, Do.WAKE, Do.TOUCHED})
