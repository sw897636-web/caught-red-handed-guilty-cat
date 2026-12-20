"""Caught Red-Handed: The Guilty Cat.

A pure-standard-library cartoon renderer. The scene is drawn with
scanline span fills on a 2x supersampled canvas, box-downsampled to
1024x1024, and encoded as PNG by hand (zlib + struct only), so it
runs on a bare Python with no Pillow or numpy.
"""

import math
import os
import struct
import zlib

W = 1024
S = 2                      # supersampling factor
CW = W * S                 # canvas width / height in device pixels

# Palette
INK = (43, 30, 24)         # warm near-black outline
WALL_TOP = (22, 34, 46)
WALL_BOT = (44, 66, 86)
TABLE_TOP = (138, 90, 52)
TABLE_BOT = (94, 58, 34)
CREAM = (255, 243, 214)
CAT = (245, 155, 60)
CAT_DARK = (214, 116, 36)
CAT_LIGHT = (255, 205, 140)
PINK = (244, 140, 150)
RED = (205, 52, 48)
RED_DARK = (158, 34, 34)
COFFEE = (92, 52, 28)
COFFEE_DARK = (64, 34, 18)
COFFEE_LIGHT = (150, 96, 54)
SWEAT = (140, 205, 245)
GREY = (150, 155, 165)
GREY_DARK = (105, 110, 122)
YELLOW = (255, 205, 66)
WHITE = (255, 255, 255)
BLACK = (24, 18, 16)

canvas = [bytearray(CW * 3) for _ in range(CW)]


def _span(y, x0, x1, color, alpha=255):
    """Fill one horizontal span on device row y."""
    if y < 0 or y >= CW:
        return
    if x0 < 0:
        x0 = 0
    if x1 > CW - 1:
        x1 = CW - 1
    if x1 < x0:
        return
    row = canvas[y]
    if alpha >= 255:
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
    else:
        r, g, b = color
        ia = 255 - alpha
        for x in range(x0, x1 + 1):
            i = x * 3
            row[i] = (r * alpha + row[i] * ia) // 255
            row[i + 1] = (g * alpha + row[i + 1] * ia) // 255
            row[i + 2] = (b * alpha + row[i + 2] * ia) // 255


def rect(x0, y0, x1, y1, color, alpha=255):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        _span(y, int(x0 * S), int(x1 * S), color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, rot=0.0):
    """Filled ellipse, optionally rotated (rot in radians)."""
    if rot == 0.0:
        y_lo = int((cy - ry) * S)
        y_hi = int((cy + ry) * S)
        for dy in range(y_lo, y_hi + 1):
            t = (dy / S - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            _span(dy, int((cx - dx) * S), int((cx + dx) * S), color, alpha)
        return
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    reach = math.hypot(rx, ry)
    y_lo = int((cy - reach) * S)
    y_hi = int((cy + reach) * S)
    a = (cos_r / rx) ** 2 + (sin_r / ry) ** 2
    for dy in range(y_lo, y_hi + 1):
        v = dy / S - cy
        b = 2.0 * v * cos_r * sin_r * (1.0 / rx ** 2 - 1.0 / ry ** 2)
        c = v * v * ((sin_r / rx) ** 2 + (cos_r / ry) ** 2) - 1.0
        disc = b * b - 4.0 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        u0 = (-b - root) / (2.0 * a)
        u1 = (-b + root) / (2.0 * a)
        _span(dy, int((cx + u0) * S), int((cx + u1) * S), color, alpha)


def polygon(points, color, alpha=255):
    """Filled polygon via scanline edge intersections."""
    ys = [p[1] for p in points]
    y_lo = int(min(ys) * S)
    y_hi = int(max(ys) * S)
    n = len(points)
    for dy in range(y_lo, y_hi + 1):
        y = dy / S
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                xs.append(x0 + (y - yy0) * (x1 - x0) / (yy1 - yy0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(dy, int(xs[i] * S), int(xs[i + 1] * S), color, alpha)


def disc(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def thick_line(p0, p1, width, color, alpha=255):
    """A line with round caps: offset polygon plus end discs."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
    polygon([(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny),
             (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)],
            color, alpha)
    disc(p0[0], p0[1], width / 2.0, color, alpha)
    disc(p1[0], p1[1], width / 2.0, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        thick_line(points[i], points[i + 1], width, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=255, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u ** 3 * p0[0] + 3 * u * u * t * p1[0]
             + 3 * u * t * t * p2[0] + t ** 3 * p3[0])
        y = (u ** 3 * p0[1] + 3 * u * u * t * p1[1]
             + 3 * u * t * t * p2[1] + t ** 3 * p3[1])
        pts.append((x, y))
    polyline(pts, width, color, alpha)


def outlined_ellipse(cx, cy, rx, ry, fill, line=9, rot=0.0):
    ellipse(cx, cy, rx + line, ry + line, INK, rot=rot)
    ellipse(cx, cy, rx, ry, fill, rot=rot)


def gradient(y0, y1, top, bottom):
    for y in range(int(y0), int(y1) + 1):
        t = (y - y0) / max(1.0, y1 - y0)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                      for i in range(3))
        rect(0, y, W - 1, y, color)


# ---------------------------------------------------------------- scene

def draw_room():
    gradient(0, 700, WALL_TOP, WALL_BOT)
    gradient(700, W - 1, TABLE_TOP, TABLE_BOT)
    # table planks
    for y in (760, 845, 935):
        rect(0, y, W - 1, y + 4, (70, 42, 24), alpha=120)
    rect(0, 696, W - 1, 704, INK)
    # interrogation spotlight cone from a hanging lamp
    polygon([(438, 66), (586, 66), (968, 880), (56, 880)], (255, 224, 160),
             alpha=78)
    polygon([(470, 66), (554, 66), (860, 880), (164, 880)], (255, 232, 182),
             alpha=54)
    ellipse(512, 880, 430, 96, CREAM, alpha=52)
    # lamp
    thick_line((512, 0), (512, 44), 7, INK)
    polygon([(452, 96), (572, 96), (540, 40), (484, 40)], INK)
    polygon([(462, 90), (562, 90), (536, 48), (488, 48)], (58, 74, 88))
    disc(512, 100, 17, YELLOW)
    disc(512, 100, 34, YELLOW, alpha=70)
    # faint window with moon, top left, outside the cone
    rect(52, 92, 196, 268, (30, 48, 66))
    rect(52, 92, 196, 100, INK)
    rect(52, 260, 196, 268, INK)
    rect(52, 92, 60, 268, INK)
    rect(188, 92, 196, 268, INK)
    rect(120, 92, 128, 268, INK)
    disc(158, 140, 22, (232, 238, 245))
    disc(148, 132, 19, (30, 48, 66))


def draw_puddle_and_prints():
    # soft shadow under the whole crime scene
    ellipse(540, 918, 430, 66, BLACK, alpha=70)
    # coffee puddle, still spreading
    ellipse(712, 892, 252, 54, COFFEE_DARK)
    ellipse(712, 886, 238, 48, COFFEE)
    ellipse(660, 878, 130, 30, COFFEE_LIGHT, alpha=150)
    ellipse(830, 902, 92, 24, COFFEE)
    ellipse(560, 908, 74, 20, COFFEE)
    ellipse(700, 884, 66, 13, (196, 140, 88), alpha=170)
    # satellite droplets
    for cx, cy, r in ((468, 876, 13), (508, 928, 10), (905, 852, 12),
                      (940, 912, 9), (622, 950, 11), (806, 952, 8),
                      (448, 922, 8), (880, 812, 8)):
        ellipse(cx, cy, r, r * 0.55, COFFEE)
    # wet paw prints trailing from the puddle straight to the cat
    prints = [(596, 872, -0.5), (548, 902, -0.4), (596, 932, -0.5),
              (540, 958, -0.35)]
    for cx, cy, rot in prints:
        ellipse(cx, cy, 17, 12, COFFEE_DARK, alpha=215, rot=rot)
        for ox, oy in ((-16, -13), (-5, -18), (7, -18), (17, -12)):
            ellipse(cx + ox, cy + oy, 6, 8, COFFEE_DARK, alpha=215, rot=rot)


def draw_mouse():
    """The toy mouse, framed: flat on its back in front of the cat."""
    cx, cy = 452, 962
    bezier((cx + 52, cy + 6), (cx + 110, cy - 6), (cx + 128, cy + 30),
           (cx + 96, cy + 40), 7, PINK)
    outlined_ellipse(cx, cy, 58, 34, GREY, line=7, rot=-0.12)
    ellipse(cx - 6, cy + 8, 36, 20, (205, 210, 218), rot=-0.12)
    # ears and feet in the air
    outlined_ellipse(cx - 46, cy - 30, 17, 17, GREY, line=6)
    ellipse(cx - 46, cy - 30, 9, 9, PINK)
    outlined_ellipse(cx - 14, cy - 40, 15, 15, GREY, line=6)
    ellipse(cx - 14, cy - 40, 8, 8, PINK)
    for fx, fy in ((cx + 30, cy - 34), (cx + 52, cy - 20)):
        thick_line((fx - 8, fy + 16), (fx, fy), 11, GREY_DARK)
        disc(fx, fy, 9, PINK)
    # dizzy X eye and open mouth
    thick_line((cx - 52, cy - 8), (cx - 38, cy + 6), 5, INK)
    thick_line((cx - 52, cy + 6), (cx - 38, cy - 8), 5, INK)
    ellipse(cx - 62, cy + 12, 9, 7, INK)


def draw_cat_body():
    # tail curling round the front, tip twitching
    bezier((272, 820), (150, 860), (170, 962), (330, 958), 62, INK)
    bezier((272, 820), (150, 860), (170, 962), (330, 958), 46, CAT)
    for p0, p1 in (((196, 884), (222, 922)), ((252, 918), (268, 956))):
        thick_line(p0, p1, 15, CAT_DARK)
    # body
    outlined_ellipse(452, 726, 212, 198, CAT, line=10)
    ellipse(452, 772, 128, 140, CREAM)
    # body stripes
    for p0, p1 in (((268, 660), (318, 682)), ((262, 728), (314, 740)),
                   ((640, 660), (592, 684)), ((646, 730), (594, 742))):
        thick_line(p0, p1, 17, CAT_DARK)
    # feet
    outlined_ellipse(332, 908, 76, 36, CAT, line=9)
    outlined_ellipse(572, 908, 76, 36, CAT, line=9)
    for fx in (306, 336, 546, 576):
        thick_line((fx, 884), (fx, 908), 6, INK)


def draw_raised_paw():
    """Left paw up in the universal 'wasn't me' gesture, clear of the head."""
    thick_line((316, 680), (196, 548), 88, INK)
    thick_line((316, 680), (196, 548), 70, CAT)
    outlined_ellipse(176, 508, 58, 66, CAT, line=9, rot=0.3)
    # toe beans facing the viewer
    ellipse(176, 536, 25, 20, PINK, rot=0.3)
    for tx, ty in ((138, 486), (166, 466), (198, 470), (222, 494)):
        ellipse(tx, ty, 12, 15, PINK)


def draw_head():
    # ears drooping down alongside the head: maximum guilt
    polygon([(292, 252), (150, 330), (196, 512), (300, 452)], INK)
    polygon([(288, 274), (176, 342), (212, 486), (292, 436)], CAT)
    polygon([(272, 312), (206, 358), (228, 452), (278, 420)], PINK)
    polygon([(618, 252), (760, 330), (714, 512), (610, 452)], INK)
    polygon([(622, 274), (734, 342), (698, 486), (618, 436)], CAT)
    polygon([(638, 312), (704, 358), (682, 452), (632, 420)], PINK)
    # head
    outlined_ellipse(455, 402, 262, 224, CAT, line=11)
    # forehead stripes
    for p0, p1 in (((400, 196), (406, 258)), ((455, 186), (455, 252)),
                   ((510, 196), (504, 258))):
        thick_line(p0, p1, 19, CAT_DARK)
    # cheek stripes
    for p0, p1 in (((212, 440), (282, 456)), ((222, 500), (288, 502)),
                   ((698, 440), (628, 456)), ((688, 500), (622, 502))):
        thick_line(p0, p1, 15, CAT_DARK)
    # cream muzzle
    ellipse(455, 512, 152, 96, CREAM)
    # blush of shame
    ellipse(292, 508, 44, 26, PINK, alpha=120)
    ellipse(618, 508, 44, 26, PINK, alpha=120)


def draw_face():
    # huge eyes, pupils slid sideways toward the mug
    for cx in (362, 548):
        outlined_ellipse(cx, 404, 64, 80, WHITE, line=8)
        ellipse(cx + 26, 412, 35, 48, BLACK)
        disc(cx + 38, 388, 13, WHITE)
        disc(cx + 16, 434, 7, WHITE)
    # worried brows, inner ends raised
    thick_line((292, 330), (424, 292), 17, INK)
    thick_line((618, 330), (486, 292), 17, INK)
    # nose and small trembling open mouth
    polygon([(428, 478), (482, 478), (455, 506)], INK)
    polygon([(434, 482), (476, 482), (455, 501)], PINK)
    ellipse(455, 548, 30, 24, INK)
    ellipse(455, 560, 19, 12, PINK)
    polyline([(398, 534), (416, 524), (432, 534)], 7, INK)
    polyline([(478, 534), (494, 524), (512, 534)], 7, INK)
    # whiskers, drooping
    for p0, p1 in (((330, 500), (196, 478)), ((332, 528), (204, 540)),
                   ((580, 500), (714, 478)), ((578, 528), (706, 540))):
        thick_line(p0, p1, 6, (120, 84, 52))
    # sweat drops flying off, clear of the drooping ears
    for cx, cy, r in ((128, 268, 20), (788, 258, 22), (196, 176, 15),
                      (722, 168, 16)):
        polygon([(cx, cy - r * 1.7), (cx - r * 0.75, cy + r * 0.4),
                 (cx + r * 0.75, cy + r * 0.4)], SWEAT)
        disc(cx, cy + r * 0.35, r * 0.78, SWEAT)
        disc(cx - r * 0.3, cy + r * 0.15, r * 0.28, WHITE)


def draw_mug_and_paw():
    # steam curls still rising: it only just happened
    for x0 in (742, 812):
        bezier((x0, 560), (x0 - 34, 512), (x0 + 34, 478), (x0 - 6, 424),
               13, WHITE, alpha=150)
    # handle, up in the air on the far side
    ellipse(918, 648, 52, 66, INK, rot=0.35)
    ellipse(918, 648, 52, 66, RED_DARK, rot=0.35)
    ellipse(920, 650, 30, 44, (104, 84, 62), rot=0.35)
    # tipped mug body: a fat cylinder lying on its side, rounded base
    ellipse(868, 687, 34, 80, INK, rot=0.28)
    ellipse(868, 687, 27, 72, RED_DARK, rot=0.28)
    polygon([(726, 566), (884, 610), (866, 764), (706, 716)], INK)
    polygon([(734, 580), (872, 620), (856, 748), (718, 704)], RED)
    polygon([(770, 596), (820, 608), (806, 736), (756, 724)],
             (232, 96, 84))
    # paw print stamped on the mug in cream
    ellipse(800, 688, 20, 15, CREAM, rot=0.3)
    for ox, oy in ((-24, -16), (-8, -24), (10, -24), (25, -14)):
        ellipse(800 + ox, 688 + oy, 8, 10, CREAM, rot=0.3)
    # open rim facing the cat, coffee still inside it
    ellipse(720, 646, 50, 86, INK, rot=0.28)
    ellipse(720, 646, 42, 78, (255, 226, 196), rot=0.28)
    ellipse(724, 652, 32, 65, COFFEE, rot=0.28)
    ellipse(718, 612, 12, 26, COFFEE_LIGHT, rot=0.28)
    # the guilty arm: paw still hooked over the top of the rim, rim showing
    thick_line((598, 668), (692, 612), 84, INK)
    thick_line((598, 668), (692, 612), 66, CAT)
    outlined_ellipse(700, 602, 52, 42, CAT, line=9, rot=0.3)
    for tx, ty in ((676, 572), (706, 564), (734, 574)):
        ellipse(tx, ty, 15, 19, CAT)
        ellipse(tx, ty - 4, 7, 9, PINK)
    thick_line((660, 612), (696, 598), 6, INK)
    thick_line((668, 636), (702, 624), 6, INK)
    # coffee arc, caught mid-pour, plus flying droplets
    bezier((706, 700), (648, 748), (636, 812), (664, 872), 30, COFFEE)
    bezier((706, 700), (648, 748), (636, 812), (664, 872), 13,
           COFFEE_LIGHT)
    for cx, cy, r in ((618, 724, 12), (596, 782, 9), (706, 770, 10),
                      (742, 824, 8), (624, 844, 8), (770, 716, 7)):
        disc(cx, cy, r, COFFEE)
        disc(cx - r * 0.3, cy - r * 0.3, r * 0.32, COFFEE_LIGHT)
    # splash crown where the stream lands
    for p0, p1 in (((664, 876), (632, 838)), ((676, 874), (676, 830)),
                   ((690, 876), (722, 842))):
        thick_line(p0, p1, 11, COFFEE)
    # one startled exclamation spark above the paw
    thick_line((648, 540), (630, 496), 13, YELLOW)
    disc(624, 478, 9, YELLOW)


LETTERS = {
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "O": [[(0.15, 0), (0.85, 0), (1, 0.25), (1, 0.75), (0.85, 1),
           (0.15, 1), (0, 0.75), (0, 0.25), (0.15, 0)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "M": [[(0, 1), (0, 0), (0.5, 0.55), (1, 0), (1, 1)]],
    "E": [[(1, 0), (0, 0), (0, 1), (1, 1)], [(0, 0.5), (0.75, 0.5)]],
    " ": [],
}


def draw_sign():
    """A propped-up little sign: the whole defence, in two words."""
    polygon([(66, 762), (302, 742), (316, 884), (80, 904)], INK)
    polygon([(76, 770), (294, 751), (307, 876), (89, 895)], CREAM)
    disc(104, 782, 8, RED)
    disc(280, 764, 8, RED)
    text = "NOT ME"
    cell_w, cell_h = 25, 50
    x = 94
    y = 798
    for ch in text:
        for stroke in LETTERS[ch]:
            pts = [(x + px * cell_w, y + py * cell_h) for px, py in stroke]
            if len(pts) > 1:
                polyline(pts, 9, INK)
        x += cell_w + 6


def render():
    draw_room()
    draw_puddle_and_prints()
    draw_cat_body()
    draw_mouse()
    draw_head()
    draw_face()
    draw_raised_paw()
    draw_mug_and_paw()
    draw_sign()


def downsample():
    """Box-average the 2x canvas down to 1024x1024 RGB rows."""
    rows = []
    for y in range(W):
        top = canvas[2 * y]
        bot = canvas[2 * y + 1]
        row = bytearray(W * 3)
        for x in range(W):
            i = x * 6
            j = x * 3
            row[j] = (top[i] + top[i + 3] + bot[i] + bot[i + 3]) >> 2
            row[j + 1] = (top[i + 1] + top[i + 4]
                          + bot[i + 1] + bot[i + 4]) >> 2
            row[j + 2] = (top[i + 2] + top[i + 5]
                          + bot[i + 2] + bot[i + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    render()
    rows = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"), rows)
    print("wrote entry.png", W, "x", W, size, "bytes")


if __name__ == "__main__":
    main()
