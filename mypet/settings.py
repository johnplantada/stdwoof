"""The game's settings: what the mind runs on and how much it may do, kept in settings.json beside pet.json.

The dog's name is not kept here: it is part of the dog, in pet.json. The settings screen shows it
alongside these so everything you can change is in one place.

An environment variable (MY_PET_MODEL, MY_PET_THOUGHTS_PER_HOUR, MY_PET_LEARN_PER_DAY) still wins over
the file, so a one-off run can try something without changing what is saved. The screen shows such a
setting as set by the variable and does not let you change it there. --no-mind locks the mind off the
same way, so a run started without it cannot turn it on and spend.
"""

import json
import os

from . import brain, learned, mind

MODELS = ("haiku", "sonnet", "opus")

# key, environment variable, default, (lowest, highest, step) for numbers
FIELDS = {
    "model": ("MY_PET_MODEL", "haiku", None),
    "thoughts_per_hour": ("MY_PET_THOUGHTS_PER_HOUR", 30, (0, 120, 5)),
    "learn_per_day": ("MY_PET_LEARN_PER_DAY", 3, (0, 20, 1)),
    "mind": (None, True, None),
    "panel": (None, True, None),          # the thoughts and log panel on the right
}


def path(where=None):
    return os.path.join(where or brain.home(), "settings.json")


class Settings:
    def __init__(self, where=None, env=None, forced=None):
        self.path = path(where)
        self.env = os.environ if env is None else env
        self.forced = dict(forced or {})   # key -> (value, what set it) for this run, like --no-mind
        self.saved = {}
        try:
            with open(self.path) as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.saved = {k: v for k, v in d.items() if k in FIELDS}
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass

    def locked(self, key):
        """What sets this for this run (a command line flag or an environment variable), or None."""
        if key in self.forced:
            return self.forced[key][1]
        var = FIELDS[key][0]
        return var if var and self.env.get(var) else None

    def get(self, key):
        if key in self.forced:
            return self.forced[key][0]
        var, default, rng = FIELDS[key]
        raw = self.env.get(var) if self.locked(key) else self.saved.get(key, default)
        if rng:
            try:
                return max(rng[0], min(rng[1], int(raw)))
            except (TypeError, ValueError):
                return default
        if isinstance(default, bool):
            return bool(raw)
        return clean_model(raw) or default

    def set(self, key, value):
        if self.locked(key):
            return False
        self.saved[key] = value
        self.save()
        apply(self)
        return True

    def nudge(self, key, step):
        """Move a setting one notch: a number up or down, the model to the next, the mind on or off."""
        _, _, rng = FIELDS[key]
        v = self.get(key)
        if rng:
            return self.set(key, max(rng[0], min(rng[1], v + step * rng[2])))
        if key == "model":
            i = MODELS.index(v) if v in MODELS else -1
            return self.set(key, MODELS[(i + step) % len(MODELS)])
        return self.set(key, not v)

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.saved, f, indent=1)
        os.replace(tmp, self.path)


def clean_model(text):
    """A model name as the claude command takes it: letters, digits, dots, dashes, brackets. Else ''."""
    text = str(text or "").strip()
    if not text or len(text) > 60 or not all(c.isalnum() or c in ".-_[]" for c in text):
        return ""
    return text


def apply(s):
    """Put the settings into the parts of the game that read them."""
    mind.MODEL = s.get("model")
    mind.PER_HOUR = s.get("thoughts_per_hour")
    learned.PER_DAY = s.get("learn_per_day")
