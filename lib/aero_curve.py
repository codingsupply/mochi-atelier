"""Shared profile definitions for the GTK editor and Skyrim controller."""

import json
import os
import tempfile
from pathlib import Path

CONFIG = Path.home() / ".config/aero-steuerung/curves.json"
RUN = Path("/run/user") / str(os.getuid()) / "aero-curve.json"
TEMPS = (50, 55, 60, 65, 70, 75, 80)
FLOORS = (40, 40, 44, 50, 59, 75, 100)
DEFAULTS = {
    "Silent": [40, 40, 45, 51, 61, 77, 100],
    "Balanced": [40, 42, 50, 57, 70, 85, 100],
    "Gaming": [45, 50, 58, 68, 80, 92, 100],
    "Extreme": [55, 62, 72, 84, 94, 100, 100],
}


def validate(d):
    if d["name"] not in DEFAULTS:
        raise ValueError("Unknown profile")
    for k in DEFAULTS:
        v = d["profiles"][k]
        if (
            not isinstance(v, list)
            or len(v) != len(TEMPS)
            or not all(
                type(y) is int and floor <= y <= 100 for y, floor in zip(v, FLOORS)
            )
            or sorted(v) != v
        ):
            raise ValueError("Invalid curve")
    return d


def load():
    try:
        return validate(json.loads(CONFIG.read_text()))
    except FileNotFoundError:
        return {
            "name": "Balanced",
            "profiles": {k: v.copy() for k, v in DEFAULTS.items()},
        }


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        json.dump(data, f)
    os.replace(f.name, path)


def runtime():
    try:
        data = json.loads(RUN.read_text())
        if data["name"] in DEFAULTS:
            return data
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {}


def level(points, t):
    if t <= 50:
        return points[0]
    if t >= 80:
        return 100
    i = int((t - 50) // 5)
    return points[i] + (points[i + 1] - points[i]) * (t - TEMPS[i]) / 5


class Regulator:
    def __init__(self):
        self.target = None
        self.falling = 0

    def step(self, points, gpu, cpu):
        if not (1 <= gpu <= 110 and 1 <= cpu <= 115):
            raise ValueError("Missing temperature")
        t = max(gpu, cpu - 10)
        old = self.target
        desired = round(229 * level(points, t) / 100)
        if t >= 80:
            self.target = 229
        elif old is None:
            self.target = desired if t >= 50 else None
        elif desired > old + 3:
            self.target = min(desired, old + 34)
        elif desired < old - 6 or t <= 47:
            self.falling += 1
            if self.falling < 5:
                return old
            self.target = None if t <= 47 else max(desired, old - 9)
            return self.target
        self.falling = 0
        return self.target


# Name, CPU ceiling, Ubuntu energy profile and intended use.
LIMITS = {"Silent": 55, "Balanced": 70, "Gaming": 76, "Extreme": 100}
ENERGY = {
    "Silent": "power-saver",
    "Balanced": "balanced",
    "Gaming": "performance",
    "Extreme": "performance",
}
DETAILS = {
    "Silent": "Reading and light tasks",
    "Balanced": "Work and multitasking",
    "Gaming": "GPU-heavy games",
    "Extreme": "Rendering and CPU-intensive work",
}
