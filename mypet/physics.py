"""The ball: thrown, it flies, bounces lower each time, rolls, slows and stops.

Across the room it goes in shares of the room's width, as everything in brain.py does; up and down in units
(a hundredth of the room's height, as scene.py draws), since how high it bounces has nothing to do with how
wide the window is. It spins as it rolls: roll is how far it has turned, in shares of the width, and the
scene turns that into an angle at whatever size the room is drawn.
"""

import math

GRAVITY = 170.0         # units a second, a second
BOUNCE = 0.55           # how much of its speed down a bounce gives back up
SCUFF = 0.85            # how much of its speed across a bounce keeps
ROLLING = 0.22          # how fast rolling slows it, in shares a second, a second
WALL = 0.6              # how much of its speed a wall gives back
STILL = 0.004           # slower than this across, on the floor, and it has stopped
STEP = 1 / 240


class Ball:
    def __init__(self, x, y=0.0, vx=0.0, vy=0.0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.roll = 0.0             # how far it has turned, as a distance rolled
        self.squash = 0.0           # 1 the moment it hits the floor hard, dying away
        self.bounces = 0

    @classmethod
    def thrown(cls, x, land, height=14.0, up=70.0):
        """A ball let go at x, height units up, going up at up units a second, so it first lands at land."""
        flight = (up + math.sqrt(up * up + 2 * GRAVITY * height)) / GRAVITY
        return cls(x, height, (land - x) / flight, up)

    def __getitem__(self, i):      # still readable as (x, height), as it was before it had physics
        return (self.x, self.y)[i]

    def landing(self):
        """Where it will next touch the floor, going as it is (its own x if it is on the floor)."""
        if self.on_floor():
            return self.x
        flight = (self.vy + math.sqrt(self.vy * self.vy + 2 * GRAVITY * max(0.0, self.y))) / GRAVITY
        return min(1.0, max(0.0, self.x + self.vx * flight))

    def on_floor(self):
        return self.y <= 0.0 and abs(self.vy) < 1e-6

    def resting(self):
        return self.on_floor() and abs(self.vx) < STILL

    def step(self, dt):
        """Move on dt seconds. Returns how hard it hit the floor, if it did (units a second down), else 0."""
        hit = 0.0
        n = max(1, math.ceil(dt / STEP))
        h = dt / n
        for _ in range(n):
            if not self.on_floor():
                self.vy -= GRAVITY * h
                self.y += self.vy * h
                if self.y <= 0.0:
                    self.y = 0.0
                    hit = max(hit, -self.vy)
                    self.bounces += 1
                    if -self.vy * BOUNCE > 12.0:
                        self.vy = -self.vy * BOUNCE
                    else:
                        self.vy = 0.0
                    self.vx *= SCUFF
            elif self.vx:
                slow = ROLLING * h
                self.vx = 0.0 if abs(self.vx) <= slow else self.vx - math.copysign(slow, self.vx)
            self.x += self.vx * h
            self.roll += self.vx * h
            if self.x < 0.0 or self.x > 1.0:
                self.x = min(1.0, max(0.0, self.x))
                self.vx = -self.vx * WALL
        if abs(self.vx) < STILL and self.on_floor():
            self.vx = 0.0
        self.squash = max(min(1.0, hit / 60.0), self.squash * math.exp(-dt * 25))
        return hit
