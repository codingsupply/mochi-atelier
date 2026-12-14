"""Login lighting worker. Only RGB output, no GTK or privileged input helper."""

import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import threading
import time

import device
import effects

DEFAULT_FILE = Path.home() / ".config/gigabyte-rgb/default.json"
UNIT = "mochi-lights.service"
NAMES = {
    "gaming": "Skyrim",
    "tropfen": "Raindrops",
    "laeufer": "Runner",
    "aquarium": "Aquarium",
    "tippfeuer": "Typing Fire",
    "genesis": "Genesis",
}


def validate(scene):
    mode = scene["mode"]
    state = scene["state"]
    if type(mode) is not int or mode not in (0, 1, 2) or scene["effect"] not in NAMES:
        raise ValueError("Invalid lighting mode")
    if (
        state["farbe"] not in effects.FARBEN
        or state["programm"] not in effects.PROGRAMME
    ):
        raise ValueError("Invalid firmware preset")
    for key, lo, hi in (("helligkeit", 0, 100), ("tempo", 1, 10)):
        if type(state[key]) is not int or not lo <= state[key] <= hi:
            raise ValueError("Invalid lighting setting")
    if not isinstance(scene["paint"], dict):
        raise ValueError("Invalid key map")
    for key, rgb in scene["paint"].items():
        if (
            key not in effects.KEYS
            or not isinstance(rgb, (list, tuple))
            or len(rgb) != 3
            or any(type(c) is not int or not 0 <= c <= 255 for c in rgb)
        ):
            raise ValueError("Invalid key color")
    return scene


def saved():
    try:
        return validate(json.loads(DEFAULT_FILE.read_text()))
    except (OSError, ValueError, TypeError, KeyError):
        return None


def service(*args):
    try:
        subprocess.run(
            ["/usr/bin/systemctl", "--user", *args, UNIT],
            check=True,
            timeout=10,
            capture_output=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(
            "Lighting service failed · Check systemctl --user status mochi-lights"
        ) from error


def ready():
    addr = os.environ.get("NOTIFY_SOCKET")
    if addr:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(b"READY=1", ("\0" + addr[1:]) if addr.startswith("@") else addr)


class Player(effects.Animator):
    def __init__(self, board, stop):
        self.board = board
        self.stop = stop
        self.first = True

    def zeige(self, frame, faktor=1):
        if self.stop.is_set():
            raise InterruptedError
        start = time.monotonic()
        if self.impulse:
            self.impulse.poll()
            self.impulse.uploading()
        self.board.layout_hochladen(frame, helligkeit=self.brightness)
        if self.first:
            ready()
            self.first = False
        if self.stop.wait(max(0, effects.FRAME * faktor - (time.monotonic() - start))):
            raise InterruptedError

    def play(self, scene):
        state = scene["state"]
        self.tempo = state["tempo"]
        self.brightness = state["helligkeit"]
        name = scene["effect"]
        if scene["mode"] == 0:
            self.board.preset(
                effects.PROGRAMME[state["programm"]],
                self.tempo,
                self.brightness,
                effects.FARBEN[state["farbe"]],
            )
        elif scene["mode"] == 2:
            self.board.layout_hochladen(
                {effects.KEYS[k]: v for k, v in scene["paint"].items()},
                helligkeit=self.brightness,
            )
        elif name == "gaming":
            # No input access in the background. Apply the calibrated white base once.
            self.board.layout_hochladen(
                effects.gaming_frame(effects.GameInput(), time.monotonic(), self.tempo),
                helligkeit=self.brightness,
            )
        else:
            if name in effects.REAKTIV:
                self.impulse = effects.Impulse()
            getattr(self, name)(1e9)
        ready()


def main():
    scene = saved()
    if not scene or not device.KNOWN:
        raise SystemExit(1)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    for attempt in range(8):
        try:
            board = effects.Tastatur()
            break
        except (RuntimeError, OSError):
            if attempt == 7:
                raise
            if stop.wait(0.35):
                return
    try:
        Player(board, stop).play(scene)
    except InterruptedError:
        pass
    finally:
        board.schliessen()


if __name__ == "__main__":
    main()
