"""Run in a graphical session. Exercise all pages without hardware writes."""

import os, sys, runpy, tempfile, time, math, threading, random
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
home = tempfile.TemporaryDirectory()
os.environ["HOME"] = home.name
errors = []
sys.excepthook = lambda *exc: (errors.append(exc), sys.__excepthook__(*exc))
threading.excepthook = lambda e: sys.excepthook(
    e.exc_type, e.exc_value, e.exc_traceback
)
m = runpy.run_path(str(root / "bin/aero-steuerung"), run_name="atelier")
Gtk = m["Gtk"]
m["theme"]()
w = Gtk.OffscreenWindow()
w.set_default_size(1100, 800)
panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
panel.get_style_context().add_class("root")
panel.pack_start(m["header"](), False, False, 0)
w.add(panel)


def pump(t=0.26):
    end = time.monotonic() + t
    while time.monotonic() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.005)


def shot(name):
    pump()
    img = w.get_pixbuf()
    print(name, img.get_width(), img.get_height(), flush=True)
    if "--screenshots" in sys.argv or (
        "--lights-shot" in sys.argv and name == "lights"
    ):
        img.savev(str(root / "docs" / f"{name}.png"), "png", [], [])


def sample(i):
    return dict(
        time=2 * i,
        boost=str(i // 60 % 4),
        mode="5",
        gpu=str(round(67 + 3 * math.sin(i / 5))),
        watts=str(round(67 + (i // 60) * 2 + math.sin(i) * 1.8, 1)),
        limit="80",
        mhz=str(1410 + 15 * (i // 60)),
        load=str(round(90 + 9 * math.sin(i / 10))),
        vram="5614",
        cap="Not Active",
        thermal="Active" if 80 < i < 91 else "Not Active",
        swthermal="Active" if 80 < i < 91 else "Not Active",
        cpu=str(round(74 + 5 * math.sin(i / 3) + math.cos(i * 2)) * 1000),
        fan1="4280",
        fan2="4510",
        game=0,
        speed="183",
        charge="1",
        target="80",
        cycles="45",
        battery="80",
        ac="1",
        profile="performance",
        skyrim_cooling=True,
        cpu_limit="76",
        curve_name="Gaming",
        session=dict(confirmed=76),
    )


random.seed(4)
with (
    patch.object(m["Control"], "poll", lambda self: True),
    patch.object(
        m["device"],
        "capabilities",
        lambda: dict.fromkeys(("fans", "boost", "cpu", "battery", "game", "rgb"), True),
    ),
):
    ui = m["Control"]()
panel.pack_start(ui.root, True, True, 0)
w.show_all()
ui.stack.set_transition_duration(0)
for i in range(239):
    ui.rows.append(sample(i))
ui.update(sample(239))
ui.message("Sensors connected")
ui.curves["name"] = "Gaming"
ui.speed.set_value(183)
ui.limit.set_value(80)
ui.select_curve("Gaming", True)
ui.sync_curve(ui.data)
for idx, name in enumerate(
    ("cockpit", "boost", "controls", "profiles", "lights", "device")
):
    ui.nav[idx].clicked()
    assert ui.stack.get_visible_child_name() == str(idx)
    if idx == 4:
        s = ui.studio
        for key, b in s.effects.items():
            b.clicked()
            pump(0.25)
            assert s.effect == key and s.preview
        s.effects["tropfen"].clicked()
        pump(1.2)
        import lighting

        with (
            patch.object(m["device"], "keyboard", return_value=True),
            patch.object(lighting, "service") as ctl,
        ):
            s.set_default(True)
            s.pending.result(timeout=3)
            pump(0.08)
            assert lighting.saved()["effect"] == "tropfen"
            ctl.assert_called_with("restart")
    shot(name)
    if idx == 4:
        with (
            patch.object(m["device"], "keyboard", return_value=True),
            patch.object(lighting, "service") as ctl,
            patch.object(s, "output"),
        ):
            s.set_default(False)
            s.pending.result(timeout=3)
            pump(0.08)
            ctl.assert_called_with("disable", "--now")
            assert lighting.saved() is None
        for i, b in enumerate(s.tabs):
            b.clicked()
            pump(0.1)
            assert s.mode == i
        s.fill("wasd")
        assert len(s.painting) == 4
        s.clear()
        assert not s.painting
        s.undo()
        assert len(s.painting) == 4
        s.update_profiles(
            {"Demo": dict(state=s.state, mode=2, effect=s.effect, paint=s.painting)},
            "Demo",
        )
        assert s.profile.get_active_id() == "Demo" and len(s.painting) == 4
        for name in s.swatches:
            s.choose(name)
        for key in s.program.get_model():
            s.program.set_active_id(key[1])
ui.nav[0].clicked()
for i, b in enumerate(ui.tabs):
    b.clicked()
    assert ui.metric == i
ui.toggle_mini()
ui.update_mini()
pump(0.08)
ui.toggle_mini()
ui.motion.clicked()
assert ui.paused
ui.export()
assert list(Path(home.name).glob("*.csv"))
ui.adjust(1, 1)
assert ui.edit[1] >= ui.edit[0]
with patch.object(ui, "start_profile") as start:
    ui.commit_curve()
    start.assert_called_once()
    assert m["curve"].load()["name"] == "Gaming"
w.destroy()
assert not errors
with (
    patch.object(m["device"], "KNOWN", False),
    patch.object(m["Control"], "poll", lambda self: True),
):
    preview = m["Control"]()
    win = Gtk.OffscreenWindow()
    win.set_default_size(1024, 720)
    scroller = Gtk.ScrolledWindow()
    scroller.add(preview.root)
    win.add(scroller)
    win.show_all()
    preview.stack.set_transition_duration(0)
    d = sample(1)
    d.update(cpu="", gpu="", curve_name="", skyrim_cooling=False, session={})
    preview.update(d)
    for i in [5, 0, 1, 2, 3, 4]:
        preview.nav[i].clicked()
        pump(0.08)
        assert preview.tab == i
    assert not any(
        b.is_sensitive()
        for b in [
            *preview.stock.values(),
            *preview.profiles.values(),
            *preview.boosts,
            preview.save_curve_button,
            preview.studio.action,
            preview.studio.game_button,
            preview.limit_game,
            preview.fan_card,
            preview.battery_card,
        ]
    )
    print(
        "Preview at 1024 × 720, scrollable content",
        preview.root.get_allocated_width(),
        preview.root.get_allocated_height(),
    )
    win.destroy()
assert not errors
