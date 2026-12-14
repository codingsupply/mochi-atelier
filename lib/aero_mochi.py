"""Keyboard lighting for the Aero 15 XD."""

import colorsys
import json
import math
import os
import runpy
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk

import device, art, lighting

BIN = Path(__file__).resolve().parent
CONFIG = Path.home() / ".config/gigabyte-rgb"
STATE = CONFIG / "state.json"
PROFILES = CONFIG / "profiles.json"
effects = runpy.run_path(str(BIN / "effects.py"))
presets = effects
program_names = dict(
    zip(
        presets["PROGRAMME"],
        (
            "Static",
            "Breathing",
            "Wave",
            "Keypress",
            "Marquee",
            "Ripple",
            "Flash",
            "Neon",
            "Rainbow",
            "Raindrops",
            "Circle",
            "Hedge",
            "Spin",
        ),
    )
)
color_names = dict(
    zip(
        presets["FARBEN"],
        ("Red", "Green", "Yellow", "Blue", "Orange", "Purple", "White", "Rainbow"),
    )
)
KEYS = effects["KEYS"]
GRID = effects["GRID"]
Tastatur = effects["Tastatur"]
MODES = ["Presets", "Animations", "Paint keys"]
ANIMATIONS = lighting.NAMES
COLORS = {
    "rot": "ff455f",
    "orange": "ff873e",
    "gelb": "ffda57",
    "gruen": "44e397",
    "blau": "479bff",
    "lila": "ae71ff",
    "weiss": "f4f7ff",
    "regenbogen": "ffffff",
}
DEFAULT = {"farbe": "lila", "programm": "statisch", "helligkeit": 75, "tempo": 5}
CSS = ""


def read_json(path, fallback):
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else fallback
    except (OSError, ValueError):
        return fallback


def store(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as file:
        try:
            json.dump(data, file, ensure_ascii=False)
            file.close()
            os.replace(file.name, path)
        finally:
            Path(file.name).unlink(missing_ok=True)


def box(parent, vertical=False, expand=False, gap=10):
    orientation = Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
    child = Gtk.Box(orientation=orientation, spacing=gap)
    parent.pack_start(child, expand, expand, 0)
    return child


def label(parent, title, style="", expand=False):
    item = Gtk.Label(label=title, xalign=0)
    if style:
        item.get_style_context().add_class(style)
    parent.pack_start(item, expand, expand, 0)
    return item


def button(parent, title, handler, expand=False):
    item = Gtk.Button(label=title)
    item.connect("clicked", lambda _: handler())
    parent.pack_start(item, expand, expand, 0)
    return item


class Preview(effects["Animator"]):
    """Render the same animation frames for preview and USB output."""

    def __init__(self, tempo):
        self.tempo = tempo
        self.frame = {}
        self.stop = threading.Event()

    def zeige(self, farben, faktor=1):
        self.frame = farben
        if self.stop.wait(effects["FRAME"] * faktor):
            raise InterruptedError

    def play(self, name):
        try:
            getattr(self, name)(1e9)
        except InterruptedError:
            pass


def key_layout():
    rows = [
        GRID[0] + ["pause", "delete"],
        GRID[1],
        GRID[2][:-1],
        GRID[3][:-1] + ["sharp", "enter"],
        ["left_shift", "backslash"] + GRID[4][1:] + ["up"],
        [
            "left_ctrl",
            "fn",
            "super",
            "left_alt",
            "space",
            "right_alt",
            "app",
            "right_ctrl",
            "left",
            "down",
            "right",
        ],
    ]
    widths = {
        "backspace": 2,
        "tab": 1.5,
        "caps_lock": 1.7,
        "enter": 1.6,
        "left_shift": 1.3,
        "right_shift": 1.6,
        "space": 5.5,
    }
    for y, row in enumerate(rows):
        unit = 15 / sum(widths.get(k, 1) for k in row)
        x = 0
        for key in row:
            width = unit * widths.get(key, 1)
            yield key, x, y, width, 1
            x += width
    for y, row in enumerate(
        [
            ["lock", "slash", "asterisk", "minus"],
            ["7", "8", "9", "plus"],
            ["4", "5", "6"],
            ["1", "2", "3", "enter"],
            ["0", None, "del"],
        ],
        1,
    ):
        for x, key in enumerate(row):
            if key:
                yield (
                    "num_" + key,
                    15.4 + x,
                    y,
                    2 if key == "0" else 1,
                    2 if key in ("plus", "enter") else 1,
                )


LEGENDS = {
    "escape": "Esc",
    "pause": "Pause",
    "delete": "Del",
    "backspace": "←",
    "tilde": "^",
    "left_shift": "⇧",
    "right_shift": "⇧",
    "caps_lock": "⇪",
    "tab": "Tab",
    "enter": "↵",
    "left_ctrl": "Ctrl",
    "right_ctrl": "Ctrl",
    "super": "◆",
    "left_alt": "Alt",
    "right_alt": "AltGr",
    "left": "←",
    "right": "→",
    "down": "↓",
    "up": "↑",
    "space": "—",
    "app": "☰",
    "backslash": "<",
    "semi": "Ö",
    "apostrophe": "Ä",
    "sharp": "#",
    "left_square_bracket": "Ü",
    "right_square_bracket": "+",
    "hyphen": "ß",
    "equals": "´",
    "comma": ",",
    "full_stop": ".",
    "slash": "-",
    "y": "Z",
    "z": "Y",
    "num_lock": "Num",
    "num_slash": "÷",
    "num_asterisk": "×",
    "num_minus": "−",
    "num_plus": "+",
    "num_enter": "↵",
    "num_del": ",",
}


class Keyboard(Gtk.DrawingArea):
    def __init__(self, paint):
        super().__init__()
        self.paint = paint
        self.frame = {}
        self.keys = list(key_layout())
        self.hover = None
        self.set_size_request(680, 202)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
        )
        self.connect("draw", self.render)
        self.connect("button-press-event", self.pointer)
        self.connect("motion-notify-event", self.pointer)
        self.connect("leave-notify-event", self.leave)

    def leave(self, *_):
        self.hover = None
        self.queue_draw()

    def pointer(self, _, event):
        px = event.x * 19.4 / self.get_allocated_width()
        py = event.y * 6 / self.get_allocated_height()
        key = next(
            (k for k, x, y, w, h in self.keys if x <= px < x + w and y <= py < y + h),
            None,
        )
        pressed = event.type == Gdk.EventType.BUTTON_PRESS
        if (
            key
            and (pressed or key != self.hover)
            and (
                pressed
                or event.state
                & (Gdk.ModifierType.BUTTON1_MASK | Gdk.ModifierType.BUTTON3_MASK)
            )
        ):
            erase = (
                event.button == 3
                if pressed
                else bool(event.state & Gdk.ModifierType.BUTTON3_MASK)
            )
            self.paint(key, erase)
        self.hover = key
        self.queue_draw()

    def render(self, _, cr):
        dx = self.get_allocated_width() / 19.4
        dy = self.get_allocated_height() / 6
        cr.select_font_face("DejaVu Sans", 0, 1)
        # Little face in the gap above the number pad.
        cr.set_font_size(17)
        cr.set_source_rgb(0.95, 0.74, 0.91)
        face = "✦   ( =^.^= )   ✦"
        cr.move_to(17.4 * dx - cr.text_extents(face)[2] / 2, dy * 0.62)
        cr.show_text(face)
        for key, x, y, w, h in self.keys:
            rgb = self.frame.get(KEYS[key], (0, 0, 0))
            color = [v / 255 for v in rgb]
            cr.save()
            cr.translate(x * dx + 3, y * dy + 3)
            width, height = w * dx - 6, h * dy - 6
            if any(rgb):
                radius = min(width, height)
                halo = cairo.RadialGradient(
                    width / 2, height / 2, 0, width / 2, height / 2, radius
                )
                halo.add_color_stop_rgba(0, *color, 0.43)
                halo.add_color_stop_rgba(1, *color, 0)
                cr.set_source(halo)
                cr.rectangle(-6, -6, width + 12, height + 12)
                cr.fill()
            cr.new_sub_path()
            for i, (cx, cy) in enumerate(
                ((width - 6, 6), (width - 6, height - 6), (6, height - 6), (6, 6))
            ):
                cr.arc(cx, cy, 6, (i - 1) * math.pi / 2, i * math.pi / 2)
            cr.close_path()
            cr.set_source_rgb(
                *(base + v * 0.54 for base, v in zip((0.18, 0.14, 0.27), color))
            )
            cr.fill_preserve()
            cr.set_line_width(2 if key == self.hover else 1)
            border = [1, 1, 1] if key == self.hover else [0.2 + 0.76 * v for v in color]
            cr.set_source_rgb(*border)
            cr.stroke()
            title = LEGENDS.get(key, key.removeprefix("num_").upper())
            if key.startswith("d") and key[1:].isdigit():
                title = key[1:]
            cr.set_font_size(min(13, width / max(1, len(title)) * 1.25))
            bx, by, tw, th, *_ = cr.text_extents(title)
            cr.move_to((width - tw) / 2 - bx, (height - th) / 2 - by)
            cr.set_source_rgb(
                *([0.72 + 0.28 * v for v in color] if any(rgb) else [0.82, 0.76, 0.91])
            )
            cr.show_text(title)
            cr.restore()


def mascot(_, cr):
    art.cat(cr, 28, 30, 0.25)


SKYRIM_CODES = {
    17: "w",
    30: "a",
    31: "s",
    32: "d",
    42: "left_shift",
    56: "left_alt",
    57: "space",
    29: "left_ctrl",
    19: "r",
    44: "z",
    18: "e",
    16: "q",
    15: "tab",
    33: "f",
    23: "i",
    25: "p",
    50: "m",
    36: "j",
    20: "t",
    1: "escape",
    63: "f5",
    67: "f9",
    2: "d1",
    3: "d2",
    4: "d3",
    5: "d4",
    6: "d5",
    7: "d6",
    8: "d7",
    9: "d8",
    46: "c",
    58: "caps_lock",
    53: "slash",
    79: "d1",
    80: "d2",
    81: "d3",
    75: "d4",
    76: "d5",
    77: "d6",
    71: "d7",
    72: "d8",
}


class Studio(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.window = window
        self.get_style_context().add_class("mochi")
        self.provider = Gtk.CssProvider()
        self.provider.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), self.provider, 801)
        self.visible_page = True
        self.paused = False
        self.state = DEFAULT | read_json(STATE, {})
        self.profiles = read_json(PROFILES, {})
        self.preview = None
        self.painting = {}
        self.history = []
        self.live = False
        self.background_paused = False
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.last = None
        self.loading = True
        self.mode = 0
        self.device = None
        self.game = effects["GameInput"]()
        self.signals = []

        def forward(callback):
            def call(w, event):
                if not self.visible_page:
                    return False
                return callback(w, event)

            return call

        for signal, callback in (
            ("key-press-event", self.trigger),
            ("key-press-event", self.game_key),
            ("key-release-event", self.game_key),
            ("focus-out-event", self.game_blur),
            ("button-press-event", self.game_click),
            ("button-release-event", self.game_click),
        ):
            self.signals.append(window.connect(signal, forward(callback)))
        brand = Gtk.Box(spacing=12)
        cat = Gtk.DrawingArea()
        cat.set_size_request(56, 52)
        cat.connect("draw", mascot)
        brand.pack_start(cat, False, False, 0)
        label(brand, "Mochi Lights", "brand")
        self.pack_start(brand, False, False, 0)
        label(brand, "", expand=True)
        if not device.keyboard():
            label(brand, "Preview · QWERTZ", "tag")
        root = self
        top = box(root)
        self.tabs = []
        for i, name in enumerate(MODES):
            tab = Gtk.ToggleButton(label=name)
            tab.connect("clicked", self.switch_tab, i)
            top.pack_start(tab, False, False, 0)
            self.tabs.append(tab)
        label(top, "", expand=True)
        self.profile = Gtk.ComboBoxText()
        self.profile.set_size_request(150, -1)
        self.refresh_profiles()
        self.profile.connect("changed", self.load_profile)
        top.pack_start(self.profile, False, False, 0)
        button(top, "＋ Save", self.save_profile)
        self.remove = button(top, "−", self.delete_profile)
        self.remove.set_tooltip_text("Delete selected profile")
        self.remove.set_sensitive(False)
        board = box(root, True, True, 6)
        board.get_style_context().add_class("board")
        row = box(board)
        self.caption = label(row, "Color preview", expand=True)
        self.hint = label(row, "")
        self.keyboard = Keyboard(self.paint)
        board.pack_start(self.keyboard, True, True, 0)
        panel = box(root, True)
        panel.get_style_context().add_class("panel")
        self.stack = Gtk.Stack()
        panel.pack_start(self.stack, False, False, 0)
        programs = Gtk.Box(spacing=10)
        self.program = Gtk.ComboBoxText()
        for name in presets["PROGRAMME"]:
            self.program.append(name, program_names[name])
        self.program.set_active_id(self.state["programm"])
        self.program.connect("changed", self.change)
        programs.pack_start(self.program, True, True, 0)
        self.swatches = {}
        for name, value in COLORS.items():
            swatch = button(programs, "", lambda n=name: self.choose(n))
            swatch.set_tooltip_text(color_names[name])
            swatch.set_size_request(39, 39)
            bg = (
                "linear-gradient(130deg,#ff759c,#ffec74,#73eddd,#ae75ff)"
                if name == "regenbogen"
                else "#" + value
            )
            style = Gtk.CssProvider()
            style.load_from_data(
                (
                    "button {background:"
                    + bg
                    + "; border-radius:22px; padding:0; border:3px solid #ede7f6;} button.selected {border-color:#422565;}"
                ).encode()
            )
            swatch.get_style_context().add_provider(style, 810)
            self.swatches[name] = swatch
        self.stack.add_named(programs, "0")
        animations = Gtk.Box(spacing=6)
        self.effects = {}
        self.effect = "gaming"
        for name, title in ANIMATIONS.items():
            tab = Gtk.ToggleButton(label=title)
            tab.connect("clicked", self.select_effect, name)
            animations.pack_start(tab, True, True, 0)
            self.effects[name] = tab
        self.stack.add_named(animations, "1")
        paints = Gtk.Box(spacing=10)
        self.brush = Gtk.ColorButton()
        color = Gdk.RGBA()
        color.parse("#ff80b6")
        self.brush.set_rgba(color)
        paints.pack_start(self.brush, False, False, 0)
        button(paints, "All", lambda: self.fill(KEYS))
        button(paints, "WASD", lambda: self.fill("wasd"))
        button(
            paints,
            "Numpad",
            lambda: self.fill([k for k in KEYS if k.startswith("num_")]),
        )
        button(paints, "Undo", self.undo)
        button(paints, "Clear", self.clear)
        label(paints, "Drag to paint · Right-click to erase", "muted")
        self.stack.add_named(paints, "2")
        controls = box(panel, gap=22)
        self.brightness = self.slider(
            controls, "Brightness", 0, 100, self.state["helligkeit"]
        )
        self.speed = self.slider(controls, "Speed", 1, 10, 11 - self.state["tempo"])
        defaults = box(brand)
        defaults.set_valign(Gtk.Align.CENTER)
        self.default_label = label(defaults, "", "tag")
        self.clear_default = button(
            defaults, "Remove default", lambda: self.set_default(False)
        )
        self.save_default = button(
            defaults, "Set as default", lambda: self.set_default(True)
        )
        self.save_default.set_sensitive(device.keyboard())
        self.save_default.set_tooltip_text(
            "Apply now and restore at desktop login. Game input always requires approval."
        )
        self.clear_default.set_tooltip_text(
            "Disable login lighting and return to your last firmware preset."
        )
        footer = box(root)
        self.status = label(footer, "Preview", "muted", True)
        self.status.set_ellipsize(3)
        self.status.set_max_width_chars(55)
        self.game_button = button(footer, "Enable in game", self.game_toggle)
        self.game_button.set_tooltip_text(
            "Authorize system-wide Skyrim controls until stopped"
        )
        button(footer, "Lights off", self.off).set_sensitive(device.keyboard())
        self.action = button(footer, "Start live", self.toggle_live)
        self.action.get_style_context().add_class("primary")
        self.action.set_sensitive(device.keyboard())
        self.action.set_tooltip_text(
            "Send the preview to the keyboard"
            if device.keyboard()
            else "Preview only · See Device Check"
        )
        self.game_button.set_sensitive(
            device.keyboard() and device.helper("game-input")
        )
        if not self.game_button.get_sensitive():
            self.game_button.set_tooltip_text(
                "Install the optional game helper on a supported laptop. See Device Check."
            )
        self.loading = False
        self.show_all()
        scene = self.show_default()
        if scene:
            self.apply_scene(scene)
        else:
            self.set_mode(1)
        self.timer = GLib.timeout_add(40, self.tick)

    def snapshot(self):
        return dict(
            state=self.state.copy(),
            mode=self.mode,
            effect=self.effect,
            paint=self.painting.copy(),
        )

    def show_default(self):
        scene = lighting.saved()
        self.clear_default.set_sensitive(
            device.keyboard() and lighting.DEFAULT_FILE.exists()
        )
        title = "Login default · Off"
        if scene:
            state = scene["state"]
            name = [
                program_names[state["programm"]] + " · " + color_names[state["farbe"]],
                ANIMATIONS[scene["effect"]],
                "Painted keys",
            ][scene["mode"]]
            title = f"Login default · {name} · {state['helligkeit']}%"
        self.default_label.set_text(title)
        return scene

    def set_default(self, enable):
        if not device.keyboard():
            return
        scene = lighting.validate(self.snapshot()) if enable else None
        self.stop_game()
        self.live = False
        self.action.set_label("Start live")
        self.set_sensitive(False)
        self.status.set_text("Updating login lighting…")
        self.pending = self.pool.submit(self.configure, scene)
        self.pending.add_done_callback(
            lambda future: GLib.idle_add(self.configured, future)
        )

    def configured(self, future):
        if self.timer:
            self.set_sensitive(True)
            if not future.exception():
                self.status.set_text("Login lighting updated")
            self.show_default()
        return False

    def configure(self, scene):
        self.release()
        old = lighting.saved()
        if scene:
            store(lighting.DEFAULT_FILE, scene)
            try:
                lighting.service("enable")
                lighting.service("restart")
            except (RuntimeError, OSError):
                if old:
                    store(lighting.DEFAULT_FILE, old)
                    lighting.service("restart")
                else:
                    lighting.DEFAULT_FILE.unlink(missing_ok=True)
                    lighting.service("disable", "--now")
                raise
        else:
            lighting.service("disable", "--now")
            lighting.DEFAULT_FILE.unlink(missing_ok=True)
            self.restore()
        self.background_paused = False

    def slider(self, parent, title, low, high, value):
        row = box(parent, expand=True)
        label(row, title)
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, 1)
        scale.set_value(value)
        scale.set_draw_value(False)
        row.pack_start(scale, True, True, 0)
        number = label(row, "")
        number.set_width_chars(5)

        def update(widget):
            number.set_text(str(int(widget.get_value())) + (" %" if low == 0 else ""))
            self.change(widget)

        update(scale)
        scale.connect("value-changed", update)
        return scale

    def switch_tab(self, _, index):
        if not self.loading:
            self.set_mode(index)

    def select_effect(self, _, name):
        if not self.loading:
            self.effect = name
            self.set_mode(1)

    def set_mode(self, index):
        self.loading = True
        self.mode = index
        self.stack.set_visible_child_name(str(index))
        for i, tab in enumerate(self.tabs):
            tab.set_active(i == index)
        for name, tab in self.effects.items():
            tab.set_active(name == self.effect)
        self.speed.set_sensitive(index != 2)
        self.loading = False
        self.change()

    def choose(self, name):
        self.state["farbe"] = name
        self.change()

    def game_key(self, _, event):
        if not self.is_game() or self.game.ready:
            return False
        # GTK hardware codes use evdev + 8 on Ubuntu.
        key = SKYRIM_CODES.get(event.hardware_keycode - 8)
        if key is None:
            return False
        self.game.update(key, event.type == Gdk.EventType.KEY_PRESS)
        return key in ("space", "tab") and not isinstance(
            self.window.get_focus(), Gtk.Entry
        )

    def is_game(self):
        return self.mode == 1 and self.effect == "gaming"

    def game_click(self, _, event):
        if self.is_game() and not self.game.ready and event.button in (1, 3):
            self.game.update(
                "mouse" + str(event.button), event.type == Gdk.EventType.BUTTON_PRESS
            )
        return False

    def game_blur(self, *_):
        if not self.game.ready:
            self.game.held.clear()
        return False

    def game_toggle(self):
        if not device.keyboard() or not device.helper("game-input"):
            return
        if self.game.process:
            self.game.close()
            self.game_button.set_label("Enable in game")
            self.status.set_text("Skyrim · Window only")
            return
        if not self.live:
            self.toggle_live()
        try:
            self.game.enable()
            self.game_button.set_label("Stop sharing")
            self.status.set_text("Waiting for Ubuntu authorization…")
        except OSError as error:
            self.status.set_text(str(error))

    def stop_game(self):
        self.game.close()
        self.game_button.set_label("Enable in game")

    def trigger(self, *_):
        if self.preview and self.preview.impulse:
            self.preview.impulse.trigger()
        return False

    def paint(self, key, erase):
        if self.is_game():
            if not self.game.ready:
                if key.startswith("num_") and key[-1] in "12345678":
                    key = "d" + key[-1]
                self.game.update(key, True)
                self.game.update(key, False)
            return
        if self.preview and self.preview.impulse:
            self.trigger()
            return
        if self.mode != 2:
            self.set_mode(2)
        if erase:
            self.remember()
            self.painting.pop(key, None)
        else:
            self.fill([key])

    def remember(self):
        self.history = self.history[-49:] + [self.painting.copy()]

    def undo(self):
        if self.history:
            self.painting = self.history.pop()

    def fill(self, keys):
        self.remember()
        color = self.brush.get_rgba()
        rgb = tuple(round(v * 255) for v in (color.red, color.green, color.blue))
        self.painting.update((key, rgb) for key in keys)

    def clear(self):
        self.remember()
        self.painting.clear()

    def change(self, *_):
        if self.loading:
            return
        self.state.update(
            programm=self.program.get_active_id(),
            helligkeit=int(self.brightness.get_value()),
            tempo=11 - int(self.speed.get_value()),
        )
        for name, swatch in self.swatches.items():
            context = swatch.get_style_context()
            if name == self.state["farbe"]:
                context.add_class("selected")
            else:
                context.remove_class("selected")
        if self.preview:
            self.preview.stop.set()
            self.preview = None
        if self.mode == 1:
            self.preview = Preview(self.state["tempo"])
            self.preview.game = self.game
            if self.effect in effects["REAKTIV"]:
                self.preview.impulse = effects["Impulse"]()
            threading.Thread(
                target=self.preview.play, args=(self.effect,), daemon=True
            ).start()
        self.caption.set_text(
            [
                "Color preview · " + self.program.get_active_text(),
                ANIMATIONS[self.effect],
                "Your keyboard",
            ][self.mode]
        )
        self.hint.set_text(
            ["Click a key to paint", "Animated preview", "Brush active"][self.mode]
        )
        self.game_button.set_visible(self.is_game())
        if self.is_game():
            self.hint.set_text(
                "Alt Sprint · Shift Walk · Ctrl Sneak · Y Shout · Q Favorites"
            )
        elif self.game.process or self.game.held or self.game.pulses:
            self.stop_game()
            self.status.set_text("●  Live on keyboard" if self.live else "Preview")
        if self.preview and self.preview.impulse:
            self.hint.set_text("Type or click the preview")
        self.last = None

    def frame(self):
        if self.mode == 1:
            return self.preview.frame
        if self.mode == 2:
            return {KEYS[k]: v for k, v in self.painting.items()}
        color = self.state["farbe"]
        if color == "regenbogen" or self.state["programm"] == "regenbogen":
            return {
                KEYS[k]: tuple(
                    round(255 * c) for c in colorsys.hsv_to_rgb(x / 19.4, 0.75, 1)
                )
                for k, x, *_ in self.keyboard.keys
            }
        return dict.fromkeys(KEYS.values(), tuple(bytes.fromhex(COLORS[color])))

    def set_page_active(self, active):
        self.visible_page = active
        if not active:
            self.game_blur()
            if not self.live and self.preview:
                self.preview.stop.set()
                self.paused = True
        elif self.paused:
            self.paused = False
            self.change()

    def tick(self):
        if not self.visible_page and not self.live and not self.pending:
            return True
        if self.game.process:
            was_ready = self.game.ready
            try:
                self.game.poll()
                if self.game.ready and not was_ready:
                    self.status.set_text(
                        "●  Skyrim · Keyboard and mouse"
                        if self.game.mouse
                        else "●  Skyrim · Keyboard"
                    )
            except RuntimeError as error:
                self.stop_game()
                self.status.set_text(str(error))
        if self.mode == 1 and self.effect == "genesis":
            self.caption.set_text(
                "Genesis · " + getattr(self.preview, "phase", "Birth")
            )
        frame = self.frame()
        brightness = self.state["helligkeit"]
        shown = {
            k: tuple(round(c * brightness / 100) for c in rgb)
            for k, rgb in frame.items()
        }
        if self.is_game():
            # Apply the white balance to LEDs only.
            neutral = (round(84 * brightness / 100),) * 3
            for key, rgb in frame.items():
                if rgb == effects["SKYRIM_WHITE"]:
                    shown[key] = neutral
        if shown != self.keyboard.frame:
            self.keyboard.frame = shown
            self.keyboard.queue_draw()
        if self.pending:
            if not self.pending.done():
                return True
            try:
                self.pending.result()
            except Exception as error:  # noqa: BLE001 - handle worker and USB backend failures
                self.pool.submit(
                    self.restore if self.live and lighting.saved() else self.release
                )
                self.stop_game()
                self.live = False
                self.action.set_label("Start live")
                self.status.set_text(str(error))
            self.pending = None
        impulse = self.preview.impulse if self.preview else None
        if impulse:
            impulse.poll()
        if self.live:
            request = (self.mode, self.state.copy(), frame)
            if request != self.last:
                self.last = request
                if impulse:
                    impulse.uploading()
                self.pending = self.pool.submit(self.output, *request)
        return True

    def release(self):
        if self.device:
            self.device.schliessen()
            self.device = None

    def output(self, mode, state, frame):
        # All USB operations run on the same worker, including shutdown.
        if not self.background_paused and lighting.DEFAULT_FILE.exists():
            lighting.service("stop")
            self.background_paused = True
        if self.device is None and not device.keyboard():
            raise PermissionError("Unsupported keyboard")
        if self.device is None:
            self.device = Tastatur()
        try:
            if mode == 0:
                self.device.preset(
                    presets["PROGRAMME"][state["programm"]],
                    state["tempo"],
                    state["helligkeit"],
                    presets["FARBEN"][state["farbe"]],
                )
                store(STATE, state)
            elif mode == -1:
                self.device.abschalten()
            else:
                self.device.layout_hochladen(frame, helligkeit=state["helligkeit"])
        finally:
            if mode <= 0:
                self.release()

    def toggle_live(self):
        if self.preview and self.preview.impulse:
            self.preview.impulse.last = None
        self.live = not self.live
        self.action.set_label("Stop live" if self.live else "Start live")
        self.status.set_text("●  Live on keyboard" if self.live else "Preview")
        self.last = None
        if not self.live:
            self.stop_game()
            self.pending = self.pool.submit(self.restore)

    def restore(self):
        self.release()
        if lighting.saved():
            lighting.service("restart")
            self.background_paused = False
            return
        self.output(0, DEFAULT | read_json(STATE, {}), {})

    def off(self):
        self.stop_game()
        self.live = False
        self.action.set_label("Start live")
        self.pending = self.pool.submit(self.output, -1, {}, {})
        self.status.set_text("Lights off · Preview")

    def close_studio(self, *_):
        if not self.timer:
            return False
        for sid in self.signals:
            if self.window.handler_is_connected(sid):
                self.window.disconnect(sid)
        Gtk.StyleContext.remove_provider_for_screen(self.get_screen(), self.provider)
        self.stop_game()
        GLib.source_remove(self.timer)
        self.timer = None
        if self.preview:
            self.preview.stop.set()
        if self.live and (self.mode != 0 or lighting.saved()):
            self.pool.submit(self.restore)
        self.pool.submit(self.release)
        self.pool.shutdown(wait=True)
        return False

    def refresh_profiles(self):
        self.profile.remove_all()
        self.profile.append("", "My presets")
        for name in sorted(self.profiles):
            self.profile.append(name, name)
        self.profile.set_active(0)

    def save_profile(self):
        dialog = Gtk.Dialog(title="Save preset", transient_for=self.window, modal=True)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Save", Gtk.ResponseType.OK)
        entry = Gtk.Entry(placeholder_text="Preset name", max_length=32)
        entry.set_margin_top(16)
        entry.set_margin_bottom(16)
        dialog.get_content_area().add(entry)
        dialog.set_default_response(Gtk.ResponseType.OK)
        entry.set_activates_default(True)
        dialog.show_all()
        response = dialog.run()
        name = entry.get_text().strip()
        dialog.destroy()
        if response == Gtk.ResponseType.OK and name:
            if name in self.profiles and not self.confirm(f"Overwrite “{name}”?"):
                return
            data = self.snapshot()
            self.update_profiles(self.profiles | {name: data}, name)

    def confirm(self, title):
        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            modal=True,
            text=title,
            buttons=Gtk.ButtonsType.YES_NO,
        )
        result = dialog.run()
        dialog.destroy()
        return result == Gtk.ResponseType.YES

    def delete_profile(self):
        name = self.profile.get_active_id()
        if name and self.confirm(f"Delete “{name}”?"):
            self.update_profiles(
                {k: v for k, v in self.profiles.items() if k != name}, ""
            )

    def update_profiles(self, data, name):
        try:
            store(PROFILES, data)
        except OSError as error:
            self.status.set_text(str(error))
            return
        self.profiles = data
        self.refresh_profiles()
        self.profile.set_active_id(name)

    def load_profile(self, combo):
        name = combo.get_active_id()
        self.remove.set_sensitive(bool(name))
        if not name:
            return
        profile = self.profiles[name]
        try:
            self.apply_scene(lighting.validate(profile))
        except (ValueError, TypeError, KeyError):
            self.status.set_text(
                "This preset is invalid or from an unsupported version."
            )

    def apply_scene(self, profile):
        self.loading = True
        self.state = profile["state"].copy()
        self.remember()
        self.painting = profile["paint"].copy()
        effect = profile.get("effect")
        self.effect = effect if effect in ANIMATIONS else "gaming"
        self.program.set_active_id(self.state["programm"])
        self.brightness.set_value(self.state["helligkeit"])
        self.speed.set_value(11 - self.state["tempo"])
        self.set_mode(profile["mode"])
