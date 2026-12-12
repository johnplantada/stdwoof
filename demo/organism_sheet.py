"""Contact sheets of the organism's body, to judge how it looks: PNGs of many bodies, each on a plain room.

Nothing here runs the game or calls Claude: each picture is body.draw of a body written in the organism's own
language (language.py), in the plain pose (body.REST) or one from body.pose_for.

    .venv/bin/python demo/organism_sheet.py            every sheet, into demo/film/
    .venv/bin/python demo/organism_sheet.py DIR        somewhere else

creatures.png   the bare blob and nine hand-written bodies, chosen to be unlike each other
acts-*.png      one body through every act, four moments of each
random.png      24 bodies made by chance (instinct.creature)
styles.png      every style of every kind of part, on one plain body
pulse.png       the bare blob pulsing, ten moments of it
small.png       the ten bodies of creatures.png small, at 1.3 and 1 pixels a unit
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw  # noqa: E402

from organism import body, instinct, language as lang  # noqa: E402
from organism.acts import Do  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "film")
WALL, FLOOR = (158, 156, 152), (112, 110, 106)        # a mid-grey room
CROP = (8, 16, 120, 96)                               # the part of the layer a cell shows, in units
MEETS = body.ORIGIN_Y - 28                            # where the wall meets the floor, as in the room


def made(held, form, *parts):
    """A body written by hand, checked as the organism's own makings are."""
    out = []
    for i, (kind, raw) in enumerate(parts):
        part = lang.check_part(dict(raw, name=raw.get("name", kind)), kind, held, "large", lang.hosts_of(out))
        out.append(dict(part, id=f"p{i + 1}"))
    return {"body": lang.check_body(form, held), "parts": out}


BLOB = {"body": dict(lang.BODY0), "parts": []}

CREATURES = {
    "the bare blob": BLOB,
    "a quadruped": made(
        ["umber", "bone", "soot", "rust"],
        {"form": "bean", "w": 30, "h": 15, "skin": "umber", "belly": "bone", "accent": "soot", "coat": "fuzzy"},
        ("lobe", {"style": "ball", "at": 28, "wide": 14, "long": 12, "neck": 3, "colour": "umber"}),
        ("leg", {"style": "stub", "at": 270, "count": 2, "fan": 104, "pair": True, "long": 10, "wide": 4,
                "colour": "umber"}),
        ("ear", {"style": "flop", "on": "lobe", "at": 112, "long": 9, "wide": 5, "colour": "soot", "sway": "twitches"}),
        ("eye", {"style": "dot", "on": "lobe", "at": 25, "wide": 3.4, "colour": "soot", "sway": "still"}),
        ("mouth", {"style": "smile", "on": "lobe", "at": 325, "wide": 5, "colour": "rust"}),
        ("tail", {"style": "whip", "at": 165, "long": 13, "wide": 3, "colour": "umber"})),
    "a jellyfish": made(
        ["orchid", "pearl", "ice", "dusk"],
        {"form": "dome", "w": 28, "h": 17, "skin": "orchid", "belly": "pearl", "accent": "dusk", "coat": "slick"},
        ("tentacle", {"style": "ribbon", "at": 270, "count": 5, "fan": 112, "long": 24, "wide": 2.4, "colour": "pearl",
                      "sway": "trails"}),
        ("glow", {"style": "spots", "at": 90, "count": 3, "fan": 84, "wide": 5, "colour": "ice", "sway": "pulses"})),
    "a lamp on stilts": made(
        ["slate", "straw", "soot", "ember"],
        {"form": "block", "w": 12, "h": 8, "skin": "slate", "belly": "slate", "accent": "soot"},
        ("leg", {"style": "stilt", "at": 270, "count": 3, "fan": 70, "long": 20, "wide": 2, "colour": "soot"}),
        ("lobe", {"style": "dome", "at": 90, "wide": 24, "long": 12, "neck": 14, "colour": "straw", "sway": "still"}),
        ("eye", {"style": "round", "on": "lobe", "at": 20, "wide": 7, "colour": "ember"}),
        ("glow", {"style": "orb", "on": "lobe", "at": 270, "wide": 5, "colour": "straw", "sway": "pulses"})),
    "a mossy ball": made(
        ["moss", "fern", "lichen", "umber"],
        {"form": "ball", "w": 25, "h": 22, "skin": "moss", "belly": "lichen", "accent": "fern", "coat": "fuzzy",
         "pattern": "speckle", "lumps": 0.14},
        ("feeler", {"style": "club", "at": 62, "count": 2, "fan": 36, "long": 13, "wide": 2.2, "colour": "lichen"}),
        ("spike", {"style": "sprig", "at": 110, "count": 5, "fan": 110, "long": 7, "wide": 2.6, "colour": "fern"}),
        ("eye", {"style": "dot", "at": 18, "wide": 4, "pair": True, "colour": "umber", "sway": "still"})),
    "a winged bean": made(
        ["sky", "milk", "ink", "rose"],
        {"form": "bean", "w": 25, "h": 13, "skin": "sky", "belly": "milk", "accent": "ink", "pattern": "bands"},
        ("wing", {"style": "feather", "at": 112, "long": 23, "wide": 11, "pair": True, "colour": "milk"}),
        ("eye", {"style": "round", "at": 28, "wide": 4.6, "colour": "ink"}),
        ("mouth", {"style": "beak", "at": 352, "wide": 4.5, "colour": "rose"}),
        ("tail", {"style": "fan", "at": 180, "long": 9, "wide": 5, "colour": "rose"})),
    "an ogre drop": made(
        ["blood", "bone", "soot", "ochre"],
        {"form": "drop", "w": 23, "h": 30, "skin": "blood", "belly": "ochre", "accent": "soot", "pattern": "spots"},
        ("leg", {"style": "stub", "at": 270, "count": 2, "fan": 76, "pair": True, "long": 5, "wide": 5,
                "colour": "blood"}),
        ("tail", {"style": "brush", "at": 205, "long": 13, "wide": 4.5, "colour": "soot"}),
        ("spike", {"style": "horn", "at": 92, "count": 2, "fan": 56, "long": 8, "wide": 3.6, "colour": "bone"}),
        ("eye", {"style": "slit", "at": 42, "wide": 5.4, "pair": True, "colour": "ochre"}),
        ("mouth", {"style": "maw", "at": 355, "wide": 9, "colour": "soot"})),
    "a many-legs": made(
        ["ochre", "soot", "teal", "milk"],
        {"form": "block", "w": 42, "h": 9, "skin": "ochre", "belly": "milk", "accent": "soot", "pattern": "bands"},
        ("leg", {"style": "jointed", "at": 270, "count": 6, "fan": 120, "pair": True, "long": 9, "wide": 2,
                "colour": "soot"}),
        ("spike", {"style": "spine", "at": 90, "count": 6, "fan": 112, "long": 4.5, "wide": 1.8, "colour": "teal"}),
        ("feeler", {"style": "plume", "at": 38, "count": 2, "fan": 30, "long": 12, "wide": 1.6, "colour": "teal"}),
        ("eye", {"style": "dot", "at": 8, "wide": 3.2, "pair": True, "colour": "soot"})),
    "two heads on stalks": made(
        ["teal", "pearl", "plum", "straw"],
        {"form": "ball", "w": 17, "h": 12, "skin": "teal", "belly": "pearl", "accent": "plum", "coat": "slick"},
        ("lobe", {"style": "ball", "at": 62, "wide": 9, "long": 9, "neck": 13, "colour": "teal"}),
        ("lobe", {"style": "drop", "at": 124, "wide": 7, "long": 9, "neck": 9, "colour": "teal", "sway": "pulses"}),
        ("eye", {"style": "round", "on": "lobe", "at": 0, "wide": 6.4, "colour": "straw"}),
        ("eye", {"style": "slit", "on": "lobe2", "at": 0, "wide": 5, "colour": "plum"}),
        ("tentacle", {"style": "curl", "at": 270, "count": 4, "fan": 110, "long": 15, "wide": 3, "colour": "plum"}),
        ("glow", {"style": "ring", "at": 350, "wide": 4.4, "colour": "straw", "sway": "pulses"})),
    "a night moth": made(
        ["soot", "dusk", "ember", "pearl"],
        {"form": "ball", "w": 14, "h": 13, "skin": "soot", "belly": "dusk", "accent": "pearl", "coat": "fuzzy"},
        ("wing", {"style": "bat", "at": 118, "long": 25, "wide": 13, "pair": True, "colour": "dusk"}),
        ("ear", {"style": "round", "at": 62, "long": 5, "wide": 5, "pair": True, "colour": "soot"}),
        ("feeler", {"style": "thread", "at": 48, "count": 2, "fan": 22, "long": 9, "wide": 1, "colour": "pearl"}),
        ("eye", {"style": "round", "at": 16, "wide": 5.2, "pair": True, "colour": "ember"}),
        ("tentacle", {"style": "bead", "at": 262, "count": 2, "fan": 40, "long": 9, "wide": 2, "colour": "ember"})),
}

# One part of each kind, as it is tried in every style: where it sits and how big it is.
TRIALS = {
    "eye": {"at": 25, "wide": 5.5}, "ear": {"at": 70, "long": 8, "wide": 5, "pair": True},
    "mouth": {"at": 325, "wide": 6}, "leg": {"at": 270, "count": 2, "fan": 80, "pair": True, "long": 10, "wide": 3.4},
    "wing": {"at": 115, "long": 18, "wide": 10, "pair": True},
    "tentacle": {"at": 270, "count": 3, "fan": 90, "long": 16, "wide": 2.6},
    "feeler": {"at": 60, "count": 2, "fan": 30, "long": 11, "wide": 2},
    "glow": {"at": 120, "count": 2, "fan": 60, "wide": 5}, "tail": {"at": 175, "long": 14, "wide": 4.5},
    "spike": {"at": 100, "count": 4, "fan": 90, "long": 7, "wide": 3}, "lobe": {"at": 40, "long": 10, "wide": 11,
            "neck": 4},
}


def trial(kind, style):
    """A plain body with one part of a kind in a style (and an eye, so that it has a front)."""
    held = ["slate", "ember", "bone", "soot"]
    parts = [(kind, dict(TRIALS[kind], style=style, colour="slate" if kind == "lobe" else "ember"))]
    if kind != "eye":
        parts.append(("eye", {"style": "dot", "at": 30, "wide": 3.2, "colour": "soot", "sway": "still",
                              "on": "lobe" if kind == "lobe" else "body"}))
    return made(held, {"form": "ball", "w": 18, "h": 14, "skin": "slate", "belly": "bone", "accent": "soot"}, *parts)


TIMED = {Do.BLOOM: 1.5, Do.TOUCHED: 1.2, Do.EAT: 1.5, Do.WAKE: 1.5}        # the acts that end by themselves


def cell(spec, pose, ppu, label="", crop=CROP):
    """One body in one pose on the mid-grey room, with its shadow, cropped to crop."""
    k = ppu
    im = Image.new("RGB", (round(body.LAYER_W * k), round(body.LAYER_H * k)), WALL)
    d = ImageDraw.Draw(im)
    d.rectangle([0, MEETS * k, im.width, im.height], fill=FLOOR)
    layer, anchors = body.draw(spec, pose, ppu, against=(WALL, FLOOR))
    far = max(0.4, 1 - anchors["lift"] / 30)
    cx, cy, rx = body.ORIGIN_X * k, (body.ORIGIN_Y + 0.3) * k, anchors["half_w"] * k * far
    d.ellipse([cx - rx, cy - 1.3 * k, cx + rx, cy + 1.3 * k], fill=tuple(round(v * 0.82) for v in FLOOR))
    im.paste(layer, (0, 0), layer)
    im = im.crop(tuple(round(v * k) for v in crop))
    if label:
        ImageDraw.Draw(im).text((4, 2), label, fill=(30, 28, 34))
    return im


def sheet(cells, columns, path):
    """Cells laid out in rows on one picture."""
    w, h = cells[0].size
    rows = -(-len(cells) // columns)
    out = Image.new("RGB", (columns * (w + 2) + 2, rows * (h + 2) + 2), (40, 38, 44))
    for i, c in enumerate(cells):
        out.paste(c, (2 + (i % columns) * (w + 2), 2 + (i // columns) * (h + 2)))
    out.save(path)
    print(path)


def moments(spec, act):
    """Four poses through an act: spread over a timed act, or a few seconds of one that goes on."""
    data = {"thing": {"use": "play"}} if act == Do.USE else {}
    if act == Do.DO:
        key = dict({n: v[2] for n, v in lang.KEY.items()})
        data = {"ability": {"seconds": 3.0, "keys": [dict(key, at=0.0), dict(key, at=0.4, lift=12, squash=-0.2,
                spread=1),
                                                     dict(key, at=0.7, lift=4, roll=180, wiggle=1),
                                                     dict(key, at=1.0, roll=360)]}}
    if act in TIMED:
        ages = [TIMED[act] * u for u in (0.12, 0.38, 0.64, 0.9)]
    elif act == Do.MAKE:
        ages = [0.8, 8.0, 20.3, 61.1]
    elif act == Do.DO:
        ages = [0.5, 1.2, 2.0, 2.7]
    else:
        ages = [1.6 + 0.72 * i for i in range(4)]
    return [body.pose_for(spec, act, age, 10 + age, moving=act in (Do.WANDER, Do.GO), pace=1.0,
            data=data) for age in ages]


def main(out):
    os.makedirs(out, exist_ok=True)
    plain = dict(body.REST, t=3.0)
    sheet([cell(spec, plain, 2.0, name) for name, spec in CREATURES.items()], 5, os.path.join(out, "creatures.png"))
    for name in ("the bare blob", "a quadruped", "a jellyfish", "a winged bean"):
        spec = CREATURES[name]
        cells = [cell(spec, pose, 1.6, str(act) if i == 0 else "")
                 for act in Do for i, pose in enumerate(moments(spec, act))]
        sheet(cells, 8, os.path.join(out, f"acts-{name.split()[-1]}.png"))
    sheet([cell(instinct.creature(seed, parts=6), plain, 2.0, f"seed {seed}") for seed in range(24)], 6,
          os.path.join(out, "random.png"))
    styles = [cell(trial(kind, style), plain, 2.0, f"{kind}: {style}", (24, 40, 104, 96)) if style else
              Image.new("RGB", (160, 112), (40, 38, 44))
              for kind, k in lang.KINDS.items() for style in (k.styles + ("",))[:4]]
    sheet(styles, 8, os.path.join(out, "styles.png"))
    pulse = [cell(BLOB, body.pose_for(BLOB, Do.PULSE, i * 0.36, i * 0.36), 2.0, f"{i * 0.36:.1f}s") for i in range(10)]
    small = [cell(spec, plain, ppu, f"{name} x{ppu}") for ppu in (1.3, 1.0) for name, spec in CREATURES.items()]
    sheet(pulse, 10, os.path.join(out, "pulse.png"))
    sheet(small, 10, os.path.join(out, "small.png"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else OUT)
