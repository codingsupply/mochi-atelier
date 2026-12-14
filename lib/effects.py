import colorsys
import math
import random
from pathlib import Path
from itertools import cycle
import os
import subprocess
import time
import threading

from gigabyte_kbd import GRID, KEYS, Tastatur as Tastatur

PROGRAMME = {
    "statisch": 0x01,
    "atmen": 0x02,
    "welle": 0x03,
    "tastendruck": 0x04,
    "marquee": 0x05,
    "ripple": 0x06,
    "blitz": 0x07,
    "neon": 0x08,
    "regenbogen": 0x09,
    "regentropfen": 0x0A,
    "kreis": 0x0B,
    "hecke": 0x0C,
    "drehen": 0x0D,
}
FARBEN = {
    "rot": 0x01,
    "gruen": 0x02,
    "gelb": 0x03,
    "blau": 0x04,
    "orange": 0x05,
    "lila": 0x06,
    "weiss": 0x07,
    "regenbogen": 0x08,
}
REIHE_HAUS = [
    "caps_lock",
    "a",
    "s",
    "d",
    "f",
    "g",
    "h",
    "j",
    "k",
    "l",
    "semi",
    "apostrophe",
    "enter",
]
REIHE_UNTEN = [
    "left_shift",
    "z",
    "x",
    "c",
    "v",
    "b",
    "n",
    "m",
    "comma",
    "full_stop",
    "slash",
    "right_shift",
]
REIHE_OBEN = ["tab", "q", "w", "e", "r", "t", "y", "u", "i", "o", "p"]

LAUF_FELD = [
    GRID[0][1:11],
    GRID[1][1:11],
    REIHE_OBEN[1:],
    REIHE_HAUS[1:11],
    REIHE_UNTEN[1:11],
]

LAUF_POSEN = [
    ((2, -1), (1, 1), (4, -1), (4, 1)),
    ((2, 1), (2, -1), (3, -1), (4, 0)),
    ((1, -1), (2, 1), (4, 1), (4, -1)),
    ((2, 1), (2, -1), (3, 1), (4, 0)),
]

FRAME = 0.095


REIHEN = [
    GRID[0] + ["pause", "delete"],
    GRID[1] + [None, "num_lock", "num_slash", "num_asterisk", "num_minus"],
    GRID[2][:-1] + [None, None, "num_7", "num_8", "num_9", "num_plus"],
    GRID[3][:-1] + ["sharp", "enter", None, "num_4", "num_5", "num_6"],
    [
        "left_shift",
        "backslash",
        *GRID[4][1:],
        "up",
        None,
        "num_1",
        "num_2",
        "num_3",
        "num_enter",
    ],
    [
        "left_ctrl",
        "fn",
        "super",
        "left_alt",
        None,
        None,
        "space",
        None,
        None,
        "right_alt",
        "app",
        "right_ctrl",
        "left",
        "down",
        "right",
        "num_0",
        None,
        "num_del",
    ],
]
PUNKTE = {
    (x, y): KEYS[name]
    for y, row in enumerate(REIHEN)
    for x, name in enumerate(row)
    if name
}
REAKTIV = {"tippfeuer", "genesis"}


class Impulse:
    """Estimate activity from aggregate USB transfers without reading keystrokes."""

    def __init__(self):
        self.counter = None
        self.last = None
        self.when = -10
        self.level = 0
        self.serial = 0
        for device in Path("/sys/bus/usb/devices").glob("*-*"):
            try:
                if (device / "idVendor").read_text().strip() == "1044" and (
                    device / "idProduct"
                ).read_text().strip() == "7a3b":
                    self.counter = device / "urbnum"
                    break
            except OSError:
                continue

    def trigger(self, strength=1):
        now = time.monotonic()
        remaining = self.level * math.exp(-(now - self.when) / 1.15)
        self.level = min(1, remaining + 0.24 * strength)
        self.when = now
        self.serial += 1

    def poll(self):
        if self.counter is None:
            return
        try:
            count = int(self.counter.read_text())
        except (OSError, ValueError):
            self.last = None
            return
        if self.last is not None and count > self.last:
            if time.monotonic() - self.when > 0.095:
                self.trigger(min(3, (count - self.last + 1) // 2))
        self.last = count

    def uploading(self):
        if self.last is not None:
            self.last += 3


def dim(rgb, gain):
    return tuple(min(255, max(0, round(c * gain))) for c in rgb)


def spot(frame, x, y, color, radius=1.15):
    for (px, py), key in PUNKTE.items():
        weight = 1 - math.hypot(px - x, py - y) / radius
        if weight > 0:
            previous = frame.get(key, (0, 0, 0))
            frame[key] = tuple(
                min(255, old + round(c * weight)) for old, c in zip(previous, color)
            )


def spektrum(farbton):
    return dim(colorsys.hsv_to_rgb(farbton % 1, 0.8, 1), 255)


GAME_KEYS = (
    "w",
    "a",
    "s",
    "d",
    "left_shift",
    "left_alt",
    "space",
    "left_ctrl",
    "r",
    "z",
    "e",
    "q",
    "tab",
    "f",
    "i",
    "p",
    "m",
    "j",
    "t",
    "escape",
    "f5",
    "f9",
    "d1",
    "d2",
    "d3",
    "d4",
    "d5",
    "d6",
    "d7",
    "d8",
    "c",
    "caps_lock",
    "slash",
    "mouse1",
    "mouse3",
)
DIRECTIONS = {"w": (0, -1), "s": (0, 1), "a": (-1, 0), "d": (1, 0)}


class GameInput:
    def __init__(self):
        self.held = {}
        self.pulses = {}
        self.process = None
        self.ready = False
        self.mouse = False

    def enable(self):
        self.held.clear()
        from device import HELPERS

        helper = HELPERS / "game-input"
        self.process = subprocess.Popen(
            ["/usr/bin/pkexec", "--disable-internal-agent", str(helper)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
        )
        os.set_blocking(self.process.stdout.fileno(), False)

    def close(self):
        if self.process:
            process = self.process
            self.process = None
            process.stdin.close()
            process.stdout.close()
            threading.Thread(target=process.wait, daemon=True).start()
        self.ready = False
        self.held.clear()
        self.pulses.clear()

    def update(self, key, down):
        if key not in GAME_KEYS:
            return
        if down and key not in self.held:
            self.held[key] = self.pulses[key] = time.monotonic()
        elif not down:
            self.held.pop(key, None)

    def poll(self):
        if not self.process:
            return
        while True:
            data = self.process.stdout.read(8)
            if data is None:
                return
            if data and len(data) != 8:
                self.close()
                raise RuntimeError("Skyrim input helper returned an invalid packet")
            if not data:
                self.close()
                raise RuntimeError("Game access ended · Window preview active")
            self.ready = True
            mask = int.from_bytes(data, "little")
            self.mouse = bool(mask & (1 << 63))
            for bit, key in enumerate(GAME_KEYS):
                self.update(key, mask & (1 << bit))


SLOTS = (
    (255, 62, 33),
    (255, 140, 16),
    (254, 226, 29),
    (45, 237, 96),
    (16, 221, 231),
    (55, 107, 255),
    (166, 68, 255),
    (255, 74, 173),
)
MENU_COLORS = {
    "i": (255, 155, 32),
    "j": (255, 193, 91),
    "m": (36, 233, 141),
    "p": (181, 56, 255),
    "t": (93, 88, 245),
    "tab": (45, 183, 255),
    "escape": (179, 100, 146),
    "f": (75, 228, 213),
}

# LED white point calibrated on the AERO 15 XD.
SKYRIM_WHITE = (39, 255, 102)


ACTION_COLORS = {
    **MENU_COLORS,
    **{f"d{i}": c for i, c in enumerate(SLOTS, 1)},
    **dict.fromkeys(DIRECTIONS, (0, 115, 255)),
    "left_alt": (0, 255, 80),
    "left_shift": (0, 212, 255),
    "left_ctrl": (118, 0, 255),
    "space": (255, 100, 0),
    "z": (0, 210, 255),
    "e": (255, 245, 0),
    "q": (255, 0, 144),
    "r": (255, 15, 0),
    "f5": (0, 255, 128),
    "f9": (155, 0, 255),
    "c": (0, 175, 255),
    "caps_lock": (0, 212, 255),
    "slash": (255, 60, 0),
}


def vivid(background, tint, amount):

    if amount <= 0:
        return background
    low = min(tint)
    span = max(tint) - low
    if not span:
        return background
    gain = 255 * (0.38 + 0.62 * min(1, amount) ** 0.65) / span
    color = tuple(round((c - low) * gain) for c in tint)
    if amount >= 0.16:
        return color
    return tuple(
        round(old + (new - old) * amount / 0.16) for old, new in zip(background, color)
    )


def accent(frame, key, color, amount):
    index = KEYS[key]
    frame[index] = vivid(frame[index], color, amount)


def skyrim_accents(frame, pulses, now, speed):

    age = (now - pulses.get("q", -10)) * speed
    if 0 <= age < 1.4:
        for i, color in enumerate(SLOTS, 1):
            strength = 1 - abs(age - i * 0.085) / 0.4
            accent(frame, f"d{i}", color, strength)
            accent(frame, f"num_{i}", color, strength)
    for i, color in enumerate(SLOTS, 1):
        age = (now - pulses.get(f"d{i}", -10)) * speed
        if 0 <= age < 1:
            for key in (f"d{i}", f"num_{i}"):
                accent(frame, key, color, min(1, (1 - age) * 2))

    age = now - pulses.get("e", -10)
    if 0 <= age < 0.64:
        for key in ("w", "r", "d3", "d4", "s", "d"):
            strength = min(1, 0.52 + age * 5, (0.64 - age) * 2.65)
            accent(frame, key, (255, round(229 - 121 * age), 5), strength)
        accent(frame, "e", ACTION_COLORS["e"], min(1, (0.64 - age) * 3))


def gaming_frame(game, now, tempo):
    held = game.held.copy()
    pulses = game.pulses.copy()
    speed = 1.55 / (1 + tempo * 0.11)
    sprint = "left_alt" in held
    base = SKYRIM_WHITE
    if sprint:
        base = vivid(
            base, ACTION_COLORS["left_alt"], 0.48 - 0.46 * math.cos(now * 8 * speed)
        )
    walking = "left_shift" in held
    movement = [key for key in DIRECTIONS if key in held]
    dx = sum(DIRECTIONS[key][0] for key in movement)
    dy = sum(DIRECTIONS[key][1] for key in movement)
    motion = math.hypot(dx, dy)
    frame = {}
    for (x, y), index in PUNKTE.items():
        best = 0
        color = None

        def add(tint, amount):
            nonlocal best, color
            if amount > best:
                best, color = amount, tint

        if motion and x < 15:
            direction = ((x - 7) * dx + (y - 2.5) * dy) / motion
            span = (14 * abs(dx) + 5 * abs(dy)) / motion
            rate = 1.6 if sprint else 0.55 if walking else 1
            phase = ((now - max(held[k] for k in movement)) * speed * rate) % 1.15
            front = phase * (span + 4) / 1.15 - span / 2 - 2
            add(
                (0, 245, 235) if sprint else (0, 115, 255),
                1 - abs(direction - front) / (1.6 + abs(dx)),
            )
        for key, start in pulses.items():
            age = max(0, now - start) * speed
            if age > 1.35:
                continue
            if key in DIRECTIONS and not movement and x < 15:
                vx, vy = DIRECTIONS[key]
                span = 15 if vx else 6
                distance = (x - 7) * vx + (y - 2.5) * vy
                add(
                    (0, 115, 255), 1 - abs(distance - (age * (span + 4) - span / 2)) / 2
                )
            elif key == "space" and age < 1 and x < 15:
                arc = 5 - 4.9 * math.sin(math.pi * age) + 0.075 * (x - 6) ** 2
                add((255, 147, 32), 1 - abs(y - arc) / 1.45)
                add((241, 36, 95), 0.65 - abs(y - arc - 1.1) / 1.7)
            elif key in ("mouse1", "mouse3") and x >= 15:
                tint = (255, 82, 18) if key == "mouse1" else (51, 151, 255)
                distance = 18 - x - age * 8
                add(tint, 1 - abs(distance) / 1.65)
                trail = (222, 8, 62) if key == "mouse1" else (5, 245, 220)
                add(trail, 0.72 - abs(distance + 1.65) / 1.9)
            elif key == "z":
                radius = math.hypot(x - 2, (y - 4) * 1.45)
                edge = radius - age * 15
                add((153, 229, 255), 1 - abs(edge) / 1.8)
                add((138, 30, 237), 1 - abs(edge + 2.6) / 2.5)
            elif key == "r":
                edge = abs(7 - x) - age * 11
                add((255, 98, 15), 1 - abs(edge) / 1.7)
                add((190, 21, 32), 0.7 - abs(edge + 1.6) / 2)
            elif key == "left_ctrl":
                add((47, 27, 105), 1 - abs(y - 6 * age) / 2)
            elif key in MENU_COLORS:
                if key == "p":
                    radius = math.hypot(x - 10, (y - 2) * 1.5)
                    add(MENU_COLORS[key], 1 - abs(radius - age * 9) / 1.6)
                    add((193, 42, 133), 0.7 - abs(radius - age * 9 + 2.5) / 1.6)
                elif y == 0 or y == 5:
                    add(MENU_COLORS[key], 1 - abs(x - 7) / (2 + age * 14) - age * 0.7)
            elif key in ("f5", "f9") and y == 0:
                add(
                    (49, 229, 149) if key == "f5" else (176, 82, 255),
                    1 - abs(x - 14 * age) / 2,
                )
        frame[index] = vivid(base, color, best) if color else base

    for key, tint in ACTION_COLORS.items():
        if key in KEYS and (key in held or now - pulses.get(key, -10) < 0.18):
            accent(frame, key, tint, 1)
    skyrim_accents(frame, pulses, now, speed)
    return frame


class Animator:
    impulse = None

    def tropfen(self, dauer):
        links = ("f3", "d3", "e", "f", "v")
        rechts = ("f9", "d9", "i", "j", "n")
        mitte = ("f6", "d6", "y", "h", "b")
        hauptwellen = (
            ("v", "n", "left_alt", "right_alt"),
            ("c", "m", "super", "app"),
            ("x", "comma", "left_ctrl", "right_ctrl"),
            ("z", "full_stop", "left", "down"),
            ("left_shift", "slash", "right_shift", "right"),
        )
        numpad_wellen = (
            ("num_1", "num_2", "num_3", "num_enter"),
            ("num_4", "num_5", "num_6", "num_plus"),
            ("num_7", "num_8", "num_9"),
            ("num_lock", "num_slash", "num_asterisk", "num_minus"),
        )
        numpad_mitte = ("num_slash", "num_8", "num_5", "num_2")
        numpad_rechts = ("num_asterisk", "num_9", "num_6", "num_3")
        hauptfeld = ("space", ("v", "n"), hauptwellen)
        folgen = (
            ((links,), hauptfeld),
            ((rechts,), hauptfeld),
            ((numpad_mitte,), ("num_0", ("num_1", "num_del"), numpad_wellen)),
            ((mitte,), hauptfeld),
            ((links, rechts), hauptfeld),
            ((numpad_rechts,), ("num_del", ("num_0", "num_enter"), numpad_wellen)),
        )
        wellenfarben = ((71, 199, 255), (22, 94, 210), (7, 28, 93))

        ende_zeit = time.monotonic() + dauer
        tempo = 1.0 + (self.tempo - 1) * 0.1
        for tropfen, (ziel, spritzer, wellenringe) in cycle(folgen):
            bilder = []
            for zeile, tasten in enumerate(zip(*tropfen, strict=True)):
                farben = {}
                if zeile:
                    farben.update(
                        (KEYS[pfad[zeile - 1]], (15, 65, 140)) for pfad in tropfen
                    )
                farben.update((KEYS[taste], (116, 236, 255)) for taste in tasten)
                bilder.append((farben, 1.0))

            aufprall = {KEYS[taste]: (38, 155, 255) for taste in spritzer}
            aufprall[KEYS[ziel]] = (255, 255, 255)
            aufprall.update((KEYS[pfad[-1]], (117, 204, 255)) for pfad in tropfen)
            bilder.append((aufprall, 1.35))
            for stufe in range(len(wellenringe) + len(wellenfarben) - 1):
                farben = {}
                for nachlauf, rgb in enumerate(wellenfarben):
                    ring = stufe - nachlauf
                    if 0 <= ring < len(wellenringe):
                        farben.update((KEYS[taste], rgb) for taste in wellenringe[ring])
                if stufe < len(wellenfarben):
                    farben[KEYS[ziel]] = wellenfarben[stufe]
                bilder.append((farben, 1.0))
            bilder.append(({}, 2.8))
            for farben, faktor in bilder:
                if time.monotonic() >= ende_zeit:
                    return
                self.zeige(farben, faktor * tempo)

    def laeufer(self, dauer):
        breite = len(LAUF_FELD[0])
        ende_zeit = time.monotonic() + dauer
        bild = 0
        bildfaktor = 1.0 + (self.tempo - 1) * 0.11
        gliedfarben = ((87, 107, 230), (94, 247, 235), (120, 45, 217), (213, 91, 255))
        while time.monotonic() < ende_zeit:
            mitte = bild // 2 - 2
            pose = LAUF_POSEN[bild % len(LAUF_POSEN)]
            körper = [
                (0, 0, (255, 202, 112)),
                (1, 0, (85, 228, 255)),
                (2, 0, (36, 152, 255)),
                (3, 0, (123, 71, 240)),
            ]
            körper.extend(
                (zeile, versatz, farbe)
                for (zeile, versatz), farbe in zip(pose, gliedfarben)
            )
            farben = {KEYS[taste]: (5, 6, 18) for taste in GRID[-1]}

            if mitte in (3, 4, 5) and bild % 2 == 0:
                farben[KEYS["space"]] = (36, 87, 155)
            for zeile, versatz, farbe in körper:
                spalte = mitte + versatz
                if 0 <= spalte < breite:
                    farben[KEYS[LAUF_FELD[zeile][spalte]]] = farbe
            self.zeige(farben, bildfaktor)
            bild = (bild + 1) % (2 * (breite + 4))

    def gaming(self, dauer):
        end = time.monotonic() + dauer
        while time.monotonic() < end:
            if self.game.process and hasattr(self, "kbd"):
                self.game.poll()
            self.zeige(gaming_frame(self.game, time.monotonic(), self.tempo))

    def aquarium(self, dauer):
        start = time.monotonic()
        fische = (
            (1, 1, 3.1, 5, (255, 100, 21)),
            (-1, 3, 2.45, 10, (247, 62, 151)),
            (1, 4, 1.85, 16, (52, 247, 189)),
        )
        while time.monotonic() - start < dauer:
            t = (time.monotonic() - start) * 1.55 / (1 + self.tempo * 0.11)
            bild = {}
            for (x, y), key in PUNKTE.items():
                licht = (
                    0.6
                    + 0.2 * math.sin(1.2 * x + t)
                    + 0.2 * math.sin(0.6 * x - 1.6 * t + y)
                )
                bild[key] = dim((2, 45, 108), licht * (1 - 0.13 * y))
            for x, höhe in ((15, 3), (16, 2), (17, 4)):
                for h in range(höhe):
                    drift = round(0.65 * math.sin(t * 1.6 + x + h * 0.5)) if h else 0
                    key = PUNKTE.get((x + drift, 4 - h))
                    if key:
                        bild[key] = (5, 65 + 37 * h, 54 + 17 * h)
            for x in (4, 10, 16):
                y = 5 - (t * 1.65 + x * 1.71) % 7
                spot(bild, x + 0.43 * math.sin(t * 3 + x), y, (108, 206, 255))
            for richtung, reihe, tempo, versatz, farbe in fische:
                pos = (t * tempo + versatz) % 20 - 3
                x = pos if richtung > 0 else 14 - pos
                y = reihe + 0.53 * math.sin(t * 1.65 + versatz)
                flosse = 0.73 * math.sin(t * 6 + versatz)
                spot(bild, x - 2 * richtung, y + flosse, dim(farbe, 0.78))
                spot(bild, x - richtung, y, farbe, 1.25)
                spot(bild, x, y, tuple(min(255, c + 70) for c in farbe))
            self.zeige(bild)

    def tippfeuer(self, dauer):
        start = time.monotonic()
        hitze = [0.0] * 19
        zuletzt = 0
        while time.monotonic() - start < dauer:
            jetzt = time.monotonic()
            t = (jetzt - start) * 1.6 / (1 + self.tempo * 0.12)
            kraft = self.impulse.level * math.exp(-(jetzt - self.impulse.when) / 1.25)
            if zuletzt != self.impulse.serial:
                zuletzt = self.impulse.serial
                zentrum = random.choice((2, 5, 6, 9, 12, 15, 17))
                for x in range(19):
                    funke = max(0, 1 - abs(x - zentrum) / (2.4 + kraft * 6))
                    hitze[x] = max(hitze[x], funke * (0.55 + 0.45 * kraft), kraft**2)
            bild = {}
            for (x, y), key in PUNKTE.items():
                flackern = (
                    0.8 + 0.16 * math.sin(x * 2.7 + t * 9) + 0.09 * math.sin(x + t * 5)
                )
                höhe = hitze[x] * 7 * flackern
                glut = max(0, min(1, (höhe - (5 - y)) * 0.64))
                rot = int(246 * glut**0.52)
                grün = int(175 * glut**2.5 * (0.6 + 0.4 * flackern))
                bild[key] = (rot, grün, int(53 * glut**5))
            hitze = [
                wert * math.exp(-FRAME / (0.95 + self.tempo * 0.07)) for wert in hitze
            ]
            self.zeige(bild)

    def genesis(self, dauer):
        start = time.monotonic()
        runde = -1
        zuletzt = 0
        meteore = []
        while time.monotonic() - start < dauer:
            jetzt = time.monotonic()
            zeit = (jetzt - start) * 1.5 / (1 + self.tempo * 0.1)
            t = zeit % 90
            if int(zeit / 90) != runde:
                runde = int(zeit / 90)
                farbton = random.random()
                sterne = [
                    (x, y, random.random() * 6)
                    for x, y in random.sample(list(PUNKTE), 24)
                ]
                drehsinn = random.choice((-1, 1))
            bild = {}
            if t < 7:
                self.phase = "Birth"
                puls = (0.5 - 0.48 * math.cos(3 * t)) * (0.25 + 0.75 * t / 7)
                spot(bild, 7, 3, dim((255, 235, 255), puls), 1.05 + t * 0.12)
            elif t < 13:
                self.phase = "Big Bang"
                for (x, y), key in PUNKTE.items():
                    radius = math.hypot(x - 7, 1.5 * (y - 3))
                    abstand = (t - 7) * 2.5 - radius
                    bild[key] = dim(
                        spektrum(farbton + radius * 0.04),
                        math.exp(-abs(abstand) * 0.72),
                    )
            elif t < 86:
                self.phase = (
                    "Galaxy" if t < 36 else "Solar system" if t < 62 else "Black hole"
                )
                sog = max(0, (t - 62) / 24)
                nebel = min(1, (t - 13) / 3) * (1 - sog)
                for (x, y), key in PUNKTE.items():
                    wolke = (
                        0.5
                        + 0.26 * math.sin(x * 0.52 + y * 0.9 + t * 0.52)
                        + 0.23 * math.cos(x * 0.71 - t * 0.41)
                    )
                    bild[key] = dim(
                        spektrum(farbton + 0.025 * x + 0.045 * y + 0.02 * t),
                        0.32 * wolke * nebel,
                    )
                for x, y, phase in sterne:
                    funkeln = (0.5 + 0.5 * math.sin(phase + t * 1.8)) ** 5
                    spot(
                        bild,
                        x + (16 - x) * sog**2,
                        y + (3 - y) * sog,
                        dim((188, 219, 255), funkeln * nebel),
                    )
                if 36 <= t < 62:
                    spot(bild, 7, 3, (255, 151, 12), 2.1 + 0.2 * math.sin(t * 3))
                    for i, radius in enumerate((2.3, 4.7, 8.5)):
                        winkel = drehsinn * (t - 36) * 2.4 / (i + 1) + i * 2
                        spot(
                            bild,
                            7 + radius * math.cos(winkel),
                            2.6 + (1.2 + i * 0.6) * math.sin(winkel),
                            spektrum(farbton + i * 0.27),
                            1.45,
                        )
                if sog > 0:
                    for i in range(8):
                        winkel = drehsinn * t * (1.3 + sog) + i * math.pi / 4
                        radius = (2.1 + 0.5 * math.sin(i + t)) * (1 - sog**8)
                        spot(
                            bild,
                            16 + radius * math.cos(winkel),
                            3 + radius * math.sin(winkel),
                            dim((166, 48, 255), (1 - i / 9) * (1 - sog**9)),
                        )
                    bild[KEYS["num_5"]] = (0, 0, 0)
            else:
                self.phase = "Silence"
            if self.impulse.serial != zuletzt:
                zuletzt = self.impulse.serial
                for i in range(4 if self.impulse.level > 0.65 else 1):
                    meteore.append((jetzt + i * 0.14, random.randint(0, 18)))
            meteore = [(geburt, x) for geburt, x in meteore if jetzt - geburt < 1.25]
            for geburt, x in meteore:
                for i in range(4):
                    y = (jetzt - geburt) * 6 - i * 0.65
                    if 0 <= y <= 5.5:
                        spot(
                            bild,
                            x + y * (1.5 if x < 9 else -1.5),
                            y,
                            dim((255, 210, 134), 0.56**i),
                        )
            self.zeige(bild)
