"""What makes the dog move like something with weight: it carries on from where it was.

A pose from dog.py is a pure function of what the dog is doing and the clock, so when what it does changes,
the pose jumps. Motion keeps what was drawn last and, at each change, takes the jump up as an offset that
dies away on a critically damped spring, carrying on at the speed each joint was moving (inertialization,
as in Gears of War's animation system). What the new pose does itself, a wag or a stride, comes through
untouched.

On top of that, the parts that hang off the dog lag behind it: the ears and the tail swing on looser springs
when the body speeds up, stops or bounces, and the body leans into a start and back from a stop
(follow-through and overlapping action, two of Disney's twelve principles).
"""

import math

# How long each joint takes to get halfway to a new pose, in seconds: legs are quick, the body slower,
# the soft parts slowest.
HALF = {"ff": 0.07, "nf": 0.07, "fr": 0.07, "nr": 0.07, "body": 0.13, "head": 0.11, "ear": 0.16, "tail": 0.16,
        "fdy": 0.1, "rdy": 0.1, "lift": 0.08, "roll": 0.14, "sx": 0.1, "rest": 0.1, "breath": 0.3, "aim": 0.18,
        "ax": 0.1, "ay": 0.1, "dx": 0.22, "ffl": 0.07, "nfl": 0.07, "frl": 0.07, "nrl": 0.07}
CARRY = 600.0           # the most speed a joint carries into a new pose, in its units a second
GAP = 0.5               # a gap between frames longer than this, in seconds, starts afresh


def _settle(x, v, half, dt):
    """A critically damped spring taking x (moving at v) toward 0 over dt: the new (x, v)."""
    w = 1.3862944 / max(1e-4, half)      # 2 ln 2 / half: half the way in half seconds
    j = v + x * w
    e = math.exp(-w * dt)
    return e * (x + j * dt), e * (v - j * w * dt)


class Spring:
    """A damped spring that something is hung from: push it, and it swings back to rest."""

    def __init__(self, hz, damping):
        self.w, self.z = 2 * math.pi * hz, damping
        self.x = self.v = 0.0

    def step(self, push, dt):
        steps = max(1, math.ceil(dt * 240))
        h = dt / steps
        for _ in range(steps):
            self.v += (push - self.w * self.w * self.x - 2 * self.z * self.w * self.v) * h
            self.x += self.v * h
        return self.x


class Motion:
    """One dog's motion between frames. apply() is given each new pose, what it is (so a change can be
    seen), the clock and how fast the dog is going forward (units a second), and returns the pose to draw."""

    def __init__(self):
        self.t = self.what = self.last = None
        self.vel, self.off, self.offv = {}, {}, {}
        self.speed = 0.0
        self.ear, self.tail, self.lean = Spring(2.2, 0.28), Spring(1.6, 0.3), Spring(1.2, 0.7)

    def apply(self, pose, what, t, speed=0.0):
        dt = None if self.t is None else t - self.t
        if dt is None or dt <= 0 or dt > GAP:
            self.__init__()
            self.t, self.what, self.last, self.speed = t, what, dict(pose), speed
            return pose
        if what != self.what:                         # a new pose: take up the jump, and carry on moving
            for k in HALF:
                if k in pose and k in self.last:
                    self.off[k] = self.last[k] - pose[k]
                    self.offv[k] = max(-CARRY, min(CARRY, self.vel.get(k, 0.0)))
            self.what = what
        out = dict(pose)
        for k in list(self.off):
            if k not in out:
                continue
            x, v = _settle(self.off[k], self.offv[k], HALF[k], dt)
            if abs(x) < 1e-3 and abs(v) < 1e-2:
                del self.off[k], self.offv[k]
                continue
            self.off[k], self.offv[k] = x, v
            out[k] += x
        self.vel = {k: (out[k] - self.last[k]) / dt for k in HALF if k in out and k in self.last}
        # the soft parts swing: pushed back by speeding up, forward by stopping, up and down by bounces
        accel = (speed - self.speed) / dt
        bounce = self.vel.get("lift", 0.0)
        self.t, self.last, self.speed = t, dict(out), speed
        ear = self.ear.step(-0.9 * accel + 0.5 * bounce, dt)
        tail = self.tail.step(0.6 * accel, dt)
        lean = self.lean.step(-0.04 * accel, dt)
        out["ear"] = out.get("ear", 0.0) + max(-25.0, min(25.0, ear))
        out["tail"] = out.get("tail", 0.0) + max(-25.0, min(25.0, tail))
        out["body"] = out.get("body", 0.0) + max(-6.0, min(6.0, lean))
        return out


class Stride:
    """Where a dog is in its steps, 0 to 1 a step, wound on at however many steps a second it is taking:
    kept between frames, so its legs speed up and slow down without jumping."""

    def __init__(self):
        self.t, self.cycle = None, 0.0

    def at(self, t, rate):
        if self.t is not None and 0 < t - self.t <= GAP:
            self.cycle = (self.cycle + rate * (t - self.t)) % 1.0
        self.t = t
        return self.cycle
