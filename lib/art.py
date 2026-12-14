"""Scalable artwork for Mochi Atelier."""

import math
import cairo

PLUM = "#492641"
MINT = "#94e3c2"
PEACH = "#ffae91"
LILAC = "#aa80ef"


def color(s):
    return tuple(int(s[i : i + 2], 16) / 255 for i in (1, 3, 5))


def ink(c, s, a=1):
    c.set_source_rgba(*color(s), a)


def finish(c, fill=None, line=PLUM, width=2.6):
    if fill:
        ink(c, fill)
        c.fill_preserve()
    if line:
        ink(c, line)
        c.set_line_width(width)
        c.stroke()
    else:
        c.new_path()


def oval(c, x, y, rx, ry, fill, line=None, width=2.6):
    c.save()
    c.translate(x, y)
    c.scale(rx, ry)
    c.new_sub_path()
    c.arc(0, 0, 1, 0, math.tau)
    c.restore()
    finish(c, fill, line, width)


def path(c, p, fill=None, line=PLUM, width=2.6):
    c.move_to(*p[0])
    for segment in p[1:]:
        if len(segment) == 2:
            c.line_to(*segment)
        else:
            c.curve_to(*segment)
    if fill:
        c.close_path()
    finish(c, fill, line, width)


def pill(c, x, y, w, h, fill, line=None):
    c.new_sub_path()
    c.arc(x + w - h / 2, y + h / 2, h / 2, -math.pi / 2, math.pi / 2)
    c.arc(x + h / 2, y + h / 2, h / 2, math.pi / 2, 1.5 * math.pi)
    c.close_path()
    finish(c, fill, line, 1.5)


def text(c, x, y, s, size, col=PLUM):
    c.select_font_face("Ubuntu", 0, 1)
    c.set_font_size(size)
    ink(c, col)
    c.move_to(x - c.text_extents(s).x_advance / 2, y)
    c.show_text(s)


def star(c, x, y, r):
    c.save()
    c.translate(x, y)
    c.scale(r, r)
    path(
        c,
        [
            (0, -1),
            (0.12, -0.22, 0.19, -0.12, 1, 0),
            (0.19, 0.12, 0.12, 0.22, 0, 1),
            (-0.12, 0.22, -0.19, 0.12, -1, 0),
            (-0.19, -0.12, -0.12, -0.22, 0, -1),
        ],
        "#fffdf1",
        None,
    )
    c.restore()


def cat(c, x, y, scale, t=0, awake=False):
    c.save()
    c.translate(x, y)
    c.scale(scale, scale)
    c.set_line_cap(1)
    c.set_line_join(1)
    oval(c, 0, 42, 99, 10, "#c8afe9")
    path(
        c,
        [
            (58, 37),
            (110, 50, 113, 8, 105, -2),
            (92, -18, 85, -2, 91, 9),
            (96, 27, 84, 29, 69, 18),
        ],
        "#fffaf8",
    )
    path(
        c,
        [
            (-79, 39),
            (-104, 34, -101, 7, -90, -6),
            (-92, -48, -86, -50, -65, -29),
            (-53, -32, -39, -32, -27, -29),
            (-5, -52, -2, -45, -2, -25),
            (38, -37, 74, -26, 82, 9),
            (90, 37, 76, 43, 48, 42),
            (0, 42),
        ],
        "#fffdf9",
    )
    for s in (-1, 1):
        a = -46 + 32 * s
        path(c, [(a + 6 * s, -15), (a + 5 * s, -35), (a - 5 * s, -24)], "#ffcbd6", None)
        b = -46 + 20 * s
        oval(c, b + 8 * s, 14, 9, 5, "#ffb3c0")
        if awake and (t % 5) > 0.18:
            oval(c, b, 4, 3.8, 5.3, PLUM)
        else:
            path(c, [(b - 6, 5), (b - 3, -1, b + 3, -1, b + 6, 5)], None, PLUM, 3.3)
        for k in (-1, 1):
            path(
                c,
                [(-46 + s * 40, 13 + k * 3), (-46 + s * 57, 13 + k * 7)],
                None,
                PLUM,
                2,
            )
    path(c, [(-54, 10), (-55, 18, -47, 16, -46, 11), (-44, 17, -37, 17, -38, 10)])
    for a in (-72, -16, 62):
        oval(c, a, 38, 14, 8, "#fffdfa", PLUM, 2.4)
    path(c, [(28, 40), (24, 30, 43, 24, 49, 32)], None, "#eedce8", 3)
    c.save()
    c.translate(21 + math.sin(t) * 6, -57 + math.sin(1.7 * t) * 4)
    c.rotate(0.12 * math.sin(t))
    path(
        c,
        [(-15, 8), (-12, -10, 5, -11, 19, -9), (13, 8, 6, 13, -15, 8)],
        "#c0e790",
        "#567c43",
        2,
    )
    path(c, [(-25, 13), (-16, 6, -3, 1, 6, -3)], None, "#567c43", 2)
    c.restore()
    c.restore()


def fan(c, x, y, angle, rpm, warm):
    c.save()
    c.translate(x, y)
    hue = PEACH if warm else MINT
    pale = "#ffe1d0" if warm else "#d5f8e6"
    dark = "#d97862" if warm else "#53a888"
    oval(c, 0, 4, 92, 92, "#c8afe9")
    oval(c, 0, 0, 92, 92, pale, "#fffaf8", 3)
    oval(c, 0, 0, 86, 86, pale, dark, 1.2)
    c.save()
    c.rotate(angle)
    for _ in range(9):
        c.rotate(math.tau / 9)
        c.move_to(-13, -20)
        c.curve_to(-29, -54, -6, -84, 14, -82)
        c.curve_to(25, -81, 38, -75, 46, -69)
        c.curve_to(11, -68, 12, -32, 7, -18)
        c.close_path()
        grad = cairo.LinearGradient(-11, -20, 32, -82)
        grad.add_color_stop_rgba(0, *color(dark), 0.85)
        grad.add_color_stop_rgba(0.75, *color(hue), 0.94)
        grad.add_color_stop_rgba(1, *color("#ffffff"), 0.62)
        c.set_source(grad)
        c.fill()
    c.restore()
    oval(c, 0, 0, 39, 39, "#fffaf4", hue, 3)
    text(c, 0, 2, rpm, 21)
    text(c, 0, 18, "RPM", 11)
    c.restore()


def hero(c, w, h, data, angles, t):
    c.save()
    c.translate(w / 2, h / 2)
    c.scale(min(w / 865, h / 214), min(w / 865, h / 214))
    c.set_line_cap(1)
    for s in (-1, 1):
        c.save()
        c.scale(s, 1)
        for k in range(3):
            y = 16 * k - 15
            path(
                c,
                [(202, y), (176, y + 18, 158, y - 4, 120 + k * 9, y + 8)],
                None,
                "#fffafa",
                3,
            )
        for x, y, r in [(407, -61, 13), (395, 45, 7), (190, 60, 8), (152, -32, 6)]:
            star(c, x, y, r)
        c.restore()
        warm = s == 1
        raw = data.get("fan2" if warm else "fan1")
        fan(
            c,
            302 * s,
            0,
            angles[1 if warm else 0] * s,
            f"{int(raw):,}" if str(raw).isdigit() else "–",
            warm,
        )
        raw = data.get("gpu" if warm else "cpu")
        v = str(round(int(raw) / (1 if warm else 1000))) if str(raw).isdigit() else "–"
        pill(
            c,
            90 * s - 81,
            -94,
            162,
            43,
            "#ffe2d4" if warm else "#d9f9e9",
            "#e99583" if warm else "#71b9a2",
        )
        text(c, 90 * s, -65, ("GPU  " if warm else "CPU  ") + v + " °C", 22)
    cat(c, -6, 38, 1.14, t, data.get("game") or str(data.get("swthermal")) == "Active")
    c.restore()


def icon(w, c, name):
    size = min(w.get_allocated_width(), w.get_allocated_height())
    c.save()
    c.translate(w.get_allocated_width() / 2, w.get_allocated_height() / 2)
    c.scale(size / 48, size / 48)
    c.set_line_cap(1)
    c.set_line_join(1)
    if name == "Balanced":
        path(
            c,
            [(-15, 14), (-23, -10, 1, -13, 19, -17), (18, 9, 11, 21, -15, 14)],
            "#9be1bb",
            "#33745b",
        )
        path(c, [(-19, 20), (6, -4)], None, "#33745b")
    elif name == "Gaming":
        path(
            c,
            [
                (-20, 11),
                (-20, -8, -14, -13, -8, -12),
                (8, -12),
                (16, -13, 21, 0, 20, 11),
                (18, 21, 10, 10, 6, 6),
                (-6, 6),
                (-10, 10, -18, 21, -20, 11),
            ],
            "#d3bbff",
            "#61388b",
        )
        for p in [[(-14, -3), (-5, -3)], [(-9, -7), (-9, 2)]]:
            path(c, p, None, "#61388b")
        for x, y in [(8, 0), (13, -5)]:
            oval(c, x, y, 1.9, 1.9, "#61388b")
    elif name == "Extreme":
        path(
            c,
            [(5, -21), (-16, 3), (-3, 3), (-5, 21), (16, -4), (3, -4)],
            "#ffcd78",
            "#a35218",
        )
    elif name == "Silent":
        path(
            c,
            [
                (5, -18),
                (-10, -19, -22, -9, -18, 5),
                (-13, 24, 12, 22, 18, 4),
                (1, 13, -9, -7, 5, -18),
            ],
            "#ffea9c",
            "#6a4786",
        )
    else:
        cat(c, 0, 3, 0.21)
    c.restore()
