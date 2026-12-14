"""Simulate sensor changes and test the helper without elevated privileges."""

import copy, sys, runpy, socket, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import aero_curve as curve, device, gigabyte_kbd as rgb, effects


class Checks(unittest.TestCase):
    def test_curves(self):
        for points in curve.DEFAULTS.values():
            reg = curve.Regulator()
            self.assertEqual(reg.step(points, 80, 60), 229)
            self.assertEqual(reg.step(points, 45, 90), 229)
            for _ in range(5):
                reg.step(points, 42, 45)
            self.assertIsNone(reg.target)
            with self.assertRaises(ValueError):
                reg.step(points, 0, 45)

    def test_storage(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(curve, "CONFIG", Path(tmp) / "curves.json"),
        ):
            cfg = copy.deepcopy(curve.load())
            cfg["name"] = "Gaming"
            curve.save(curve.CONFIG, curve.validate(cfg))
            self.assertEqual(curve.load(), cfg)
            cfg["profiles"]["Gaming"][-1] = 90
            with self.assertRaises(ValueError):
                curve.validate(cfg)

    def test_cpu_restore(self):
        helper = runpy.run_path(str(ROOT / "helpers/cpu-limit"))
        with tempfile.TemporaryDirectory() as tmp:
            ac = Path(tmp) / "online"
            cap = Path(tmp) / "cap"
            ac.write_text("1")
            cap.write_text("85")
            fn = helper["follow"]
            a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            with a, b, patch.dict(fn.__globals__, AC=ac, CAP=cap):
                for name in curve.LIMITS:
                    b.sendall(name.encode())
                b.shutdown(socket.SHUT_WR)
                fn(a)
                self.assertEqual(
                    [int(b.recv(32)) for _ in curve.LIMITS], [55, 70, 76, 85]
                )
                self.assertEqual(int(cap.read_text()), 85)
                self.assertEqual(
                    helper["LIMITS"], {k.encode(): v for k, v in curve.LIMITS.items()}
                )

    def test_preview(self):
        with patch.object(device, "KNOWN", False):
            self.assertFalse(any(device.capabilities().values()))
            with self.assertRaises(PermissionError):
                rgb.Tastatur()

    def test_rgb(self):
        self.assertEqual(rgb.IFACE, 3)
        board = object.__new__(rgb.Tastatur)
        calls = []
        board._ctrl = calls.append
        board._interrupt_out = lambda payload: (
            calls.append(payload) or (0, len(payload))
        )
        board.layout_hochladen({rgb.KEYS["e"]: (12, 33, 45)})
        self.assertEqual(list(map(len, calls)), [8, 512, 8])
        self.assertEqual(
            calls[1][4 * rgb.KEYS["e"] - 3 : 4 * rgb.KEYS["e"]], bytes([12, 33, 45])
        )
        self.assertEqual(sum(calls[0]) % 256, 255)

    def test_skyrim(self):
        game = effects.GameInput()
        game.update("e", True)
        frame = effects.gaming_frame(game, game.pulses["e"] + 0.02, 5)
        self.assertNotEqual(frame[rgb.KEYS["e"]], effects.SKYRIM_WHITE)
        self.assertEqual(frame[rgb.KEYS["escape"]], effects.SKYRIM_WHITE)


if __name__ == "__main__":
    unittest.main()
