"""Exercise the headless player with a fake USB device and no desktop session."""

from pathlib import Path
import tempfile, threading, sys, json, unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import lighting as lights


class LightingTests(unittest.TestCase):
    def setUp(self):
        self.board = Mock()
        self.scene = dict(
            mode=1,
            effect="tropfen",
            paint={"e": [255, 180, 4]},
            state=dict(farbe="lila", programm="ripple", helligkeit=87, tempo=7),
        )
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for obj, key, value in [
            (lights, "DEFAULT_FILE", Path(temp.name) / "default.json"),
            (lights, "ready", Mock()),
            (lights.effects.Impulse, "poll", Mock()),
        ]:
            context = patch.object(obj, key, value)
            context.start()
            self.addCleanup(context.stop)

    def test_roundtrip(self):
        for mode in range(3):
            self.scene["mode"] = mode
            lights.DEFAULT_FILE.write_text(json.dumps(self.scene))
            self.assertEqual(self.scene, lights.saved())

    def test_reject_invalid(self):
        for key, bad in [
            ("mode", 3),
            ("paint", {"e": [0, 0, 260]}),
            ("effect", "__init__"),
            ("state", {}),
            ("state", dict(self.scene["state"], tempo=0)),
        ]:
            lights.DEFAULT_FILE.write_text(json.dumps(self.scene | {key: bad}))
            self.assertIsNone(lights.saved())

    def test_preset_and_paint(self):
        player = lights.Player(self.board, threading.Event())
        player.play(self.scene | {"mode": 0})
        self.board.preset.assert_called_once_with(
            lights.effects.PROGRAMME["ripple"], 7, 87, lights.effects.FARBEN["lila"]
        )
        player.play(self.scene | {"mode": 2})
        self.board.layout_hochladen.assert_called_once_with(
            {lights.effects.KEYS["e"]: [255, 180, 4]}, helligkeit=87
        )

    def test_effects_without_input_access(self):
        with patch.object(
            lights.effects.GameInput, "enable", side_effect=AssertionError
        ):
            for effect in lights.NAMES:
                stop = threading.Event()
                self.board.layout_hochladen.side_effect = lambda *a, **kw: stop.set()
                try:
                    lights.Player(self.board, stop).play(
                        self.scene | {"effect": effect}
                    )
                except InterruptedError:
                    pass
                self.assertTrue(stop.is_set())
            self.assertEqual(lights.ready.call_count, len(lights.NAMES))


if __name__ == "__main__":
    unittest.main()
