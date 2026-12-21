"""A snowman queues for hot coffee. Pure-stdlib shaded rasterizer.

Draws one 1024x1024 scene with gradients, soft shadows, chalk and
snow texture, then writes entry.png into the output directory.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
PIX = bytearray(W * H * 3)
RNG = random.Random(20261221)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def put(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H and alpha > 0:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            PIX[i] = clamp(color[0])
            PIX[i + 1] = clamp(color[1])
            PIX[i + 2] = clamp(color[2])
        else:
            keep = 1.0 - alpha
            PIX[i] = clamp(PIX[i] * keep + color[0] * alpha)
            PIX[i + 1] = clamp(PIX[i + 1] * keep + color[1] * alpha)
            PIX[i + 2] = clamp(PIX[i + 2] * keep + color[2] * alpha)


def span(y, x0, x1, color, alpha=1.0):
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0 or not 0 <= y < H:
        return
    if alpha >= 1.0:
        row = bytes((clamp(color[0]), clamp(color[1]), clamp(color[2])))
        start = (y * W + x0) * 3
        PIX[start:start + (x1 - x0 + 1) * 3] = row * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            put(x, y, color, alpha)


def rect(x0, y0, x1, y1, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    height = max(1, y1 - y0)
    for y in range(max(0, y0), min(H, y1 + 1)):
        span(y, x0, x1, mix(top, bottom, (y - y0) / height), alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, shade=0.0, glow=0.0):
    x_lo = int(cx - rx - 2)
    x_hi = int(cx + rx + 2)
    y_lo = int(cy - ry - 2)
    y_hi = int(cy + ry + 2)
    for y in range(max(0, y_lo), min(H, y_hi + 1)):
        ny = (y - cy) / ry
        for x in range(max(0, x_lo), min(W, x_hi + 1)):
            nx = (x - cx) / rx
            d = nx * nx + ny * ny
            if d >= 1.0:
                continue
            edge = min(1.0, (1.0 - math.sqrt(d)) * min(rx, ry) * 0.9)
            c = color
            if shade:
                light = 0.5 - 0.62 * nx - 0.55 * ny
                factor = 1.0 + shade * (light - 0.5)
                warm = (255, 244, 224)
                cool = (168, 196, 232)
                base = mix(cool, warm, max(0.0, min(1.0, light)))
                c = tuple(min(255, (color[i] * factor + base[i] * 0.22)) for i in range(3))
            a = alpha * edge
            if glow:
                a *= (1.0 - d) ** glow
            put(x, y, c, a)


def circle(cx, cy, r, color, alpha=1.0, shade=0.0, glow=0.0):
    ellipse(cx, cy, r, r, color, alpha, shade, glow)


def thick_line(x0, y0, x1, y1, width, color, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 1.6))
    for s in range(steps + 1):
        t = s / steps
        r = width * (1.0 - 0.35 * t)
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, alpha)


def arc(cx, cy, rx, ry, start, end, width, color, alpha=1.0):
    steps = 90
    prev = None
    for s in range(steps + 1):
        ang = start + (end - start) * s / steps
        point = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
        if prev is not None:
            thick_line(prev[0], prev[1], point[0], point[1], width, color, alpha)
        prev = point


def polygon(points, top, bottom=None, alpha=1.0):
    if bottom is None:
        bottom = top
    ys = [p[1] for p in points]
    y_lo = max(0, int(min(ys)))
    y_hi = min(H - 1, int(max(ys)))
    height = max(1.0, max(ys) - min(ys))
    for y in range(y_lo, y_hi + 1):
        hits = []
        for i in range(len(points)):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % len(points)]
            if (y_a <= y < y_b) or (y_b <= y < y_a):
                hits.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
        hits.sort()
        color = mix(top, bottom, (y - min(ys)) / height)
        for i in range(0, len(hits) - 1, 2):
            span(y, int(math.ceil(hits[i])), int(math.floor(hits[i + 1])), color, alpha)


def speckle(x0, y0, x1, y1, count, color, alpha, size=1):
    for _ in range(count):
        x = RNG.randint(x0, x1)
        y = RNG.randint(y0, y1)
        for dy in range(size):
            for dx in range(size):
                put(x + dx, y + dy, color, alpha * RNG.uniform(0.35, 1.0))


FONT = {
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
}


def text(x, y, word, scale, color, alpha=0.92):
    cursor = x
    for ch in word:
        glyph = FONT.get(ch)
        if glyph is not None:
            for row, line in enumerate(glyph):
                for col, bit in enumerate(line):
                    if bit == "1":
                        jitter = RNG.randint(-1, 1)
                        rect(cursor + col * scale, y + row * scale + jitter,
                             cursor + (col + 1) * scale - 2,
                             y + (row + 1) * scale - 2, color, color, alpha)
        cursor += 6 * scale
    return cursor


def steam(cx, cy, height, color=(255, 252, 246)):
    for s in range(46):
        t = s / 45
        x = cx + math.sin(t * 5.2) * 9
        y = cy - t * height
        circle(x, y, 4.5 + 3 * t, color, 0.34 * (1 - t * 0.55))


def cup(cx, cy, scale, body=(250, 246, 238), band=(176, 64, 48)):
    w = 30 * scale
    h = 42 * scale
    polygon([(cx - w, cy - h), (cx + w, cy - h),
             (cx + w * 0.78, cy + h), (cx - w * 0.78, cy + h)],
            body, mix(body, (190, 170, 150), 0.55))
    rect(int(cx - w), int(cy - h), int(cx + w), int(cy - h + 11 * scale),
         mix(band, (255, 190, 150), 0.25), band)
    ellipse(cx, cy - h, w, 7 * scale, (96, 54, 32))
    ellipse(cx, cy - h, w * 0.82, 5 * scale, (128, 76, 42))
    arc(cx + w + 9 * scale, cy, 13 * scale, 17 * scale,
        -1.25, 1.25, 4.2 * scale, body)
    steam(cx - 10 * scale, cy - h - 12 * scale, 52 * scale)
    steam(cx + 11 * scale, cy - h - 10 * scale, 44 * scale)


def heart(cx, cy, size, color):
    for y in range(int(cy - size), int(cy + size) + 1):
        for x in range(int(cx - size), int(cx + size) + 1):
            nx = (x - cx) / size
            ny = (cy - y) / size
            value = (nx * nx + ny * ny - 0.62) ** 3 - nx * nx * ny ** 3
            if value <= 0:
                light = 0.72 - 0.35 * nx + 0.3 * ny
                put(x, y, tuple(min(255, c * light + 42) for c in color))


def room():
    rect(0, 0, W - 1, 716, (238, 214, 178), (214, 178, 138))
    speckle(0, 0, W - 1, 700, 2600, (255, 240, 214), 0.10)
    speckle(0, 0, W - 1, 700, 1800, (176, 138, 98), 0.08)
    rect(0, 700, W - 1, 724, (146, 96, 58), (116, 72, 42))
    rect(0, 724, W - 1, H - 1, (150, 102, 62), (104, 66, 38))
    for row in range(6):
        y = 724 + row * 50
        span(y, 0, W - 1, (84, 52, 30), 0.75)
        span(y + 2, 0, W - 1, (196, 146, 96), 0.35)
        offset = (row % 2) * 170
        for x in range(offset, W, 340):
            rect(x, y, x + 3, y + 49, (84, 52, 30), (84, 52, 30), 0.55)
    for _ in range(130):
        y = RNG.randint(730, 1016)
        x = RNG.randint(0, 900)
        span(y, x, x + RNG.randint(30, 110), (122, 80, 46), 0.20)
    ellipse(512, 928, 486, 82, (158, 44, 42), 0.96)
    ellipse(512, 922, 452, 70, (184, 58, 52), 0.95)
    ellipse(512, 918, 392, 56, (166, 48, 46), 0.9)
    speckle(70, 866, 954, 982, 1500, (226, 120, 104), 0.13)


def window():
    rect(42, 78, 356, 452, (92, 58, 36), (64, 38, 24))
    rect(60, 96, 338, 434, (24, 38, 78), (52, 74, 122))
    circle(292, 150, 30, (246, 232, 188), 0.95, glow=0.4)
    circle(278, 140, 27, (30, 46, 88), 0.96)
    for _ in range(240):
        x = RNG.randint(64, 334)
        y = RNG.randint(100, 430)
        r = RNG.uniform(1.2, 3.6)
        circle(x, y, r, (240, 248, 255), RNG.uniform(0.45, 0.95))
    ellipse(138, 430, 76, 21, (226, 238, 252), 0.95)
    ellipse(282, 434, 52, 17, (210, 228, 248), 0.95)
    rect(190, 96, 206, 434, (92, 58, 36), (64, 38, 24))
    rect(60, 254, 338, 270, (92, 58, 36), (64, 38, 24))
    rect(42, 78, 60, 452, (92, 58, 36), (64, 38, 24))
    rect(338, 78, 356, 452, (92, 58, 36), (64, 38, 24))
    rect(42, 434, 356, 452, (92, 58, 36), (64, 38, 24))
    rect(42, 78, 356, 94, (122, 80, 48), (92, 58, 36))
    polygon([(60, 434), (180, 96), (238, 96), (118, 434)],
            (255, 255, 255), (255, 255, 255), alpha=0.07)


def chalkboard():
    rect(596, 92, 992, 330, (84, 54, 34), (58, 36, 22))
    rect(614, 110, 974, 312, (34, 72, 62), (24, 54, 48))
    speckle(618, 114, 970, 308, 2400, (220, 238, 226), 0.07)
    speckle(618, 114, 970, 308, 900, (10, 30, 26), 0.12)
    chalk = (246, 232, 196)
    text(648, 128, "HOT", 11, chalk)
    text(642, 212, "COFFEE", 9, chalk)
    text(646, 284, "$2", 3, (250, 196, 130))
    cup(918, 196, 0.72)


def string_lights():
    bulbs = []
    for strand, base_y, sag in ((0, 26, 58), (1, 74, 52)):
        prev = None
        for s in range(121):
            t = s / 120
            x = -10 + t * 1044
            phase = (t * 4 + strand * 0.5) % 1.0
            y = base_y + sag * 4 * phase * (1 - phase)
            if prev is not None:
                thick_line(prev[0], prev[1], x, y, 1.7, (74, 52, 40), 0.9)
            prev = (x, y)
            if s % 8 == 4:
                bulbs.append((x, y + 10))
    palette = [(255, 176, 92), (255, 214, 140), (255, 138, 104), (255, 232, 168)]
    for i, (x, y) in enumerate(bulbs):
        color = palette[i % len(palette)]
        circle(x, y, 30, color, 0.30, glow=1.6)
        circle(x, y, 9, color, 0.95, shade=0.35)
        circle(x - 3, y - 3, 3, (255, 252, 240), 0.95)


def person_back(cx, coat, hat, scarf, skin):
    ellipse(cx, 918, 76, 16, (60, 34, 26), 0.30)
    polygon([(cx - 52, 918), (cx - 44, 650), (cx + 44, 650), (cx + 54, 918)],
             mix(coat, (255, 255, 255), 0.13), mix(coat, (0, 0, 0), 0.28))
    speckle(cx - 46, 660, cx + 46, 910, 500, (255, 255, 255), 0.06)
    thick_line(cx - 46, 690, cx - 66, 812, 17, mix(coat, (0, 0, 0), 0.12))
    thick_line(cx + 46, 690, cx + 68, 812, 17, mix(coat, (0, 0, 0), 0.18))
    circle(cx - 67, 822, 13, skin, 1.0, shade=0.3)
    circle(cx + 69, 822, 13, skin, 1.0, shade=0.3)
    rect(cx - 40, 612, cx + 40, 652, mix(scarf, (255, 255, 255), 0.16),
         mix(scarf, (0, 0, 0), 0.2))
    for x in range(cx - 36, cx + 38, 12):
        rect(x, 614, x + 4, 650, mix(scarf, (0, 0, 0), 0.24),
             mix(scarf, (0, 0, 0), 0.3), 0.55)
    ellipse(cx, 584, 42, 40, skin, 1.0, shade=0.32)
    ellipse(cx, 552, 52, 30, hat, 1.0, shade=0.38)
    rect(cx - 52, 550, cx + 52, 566, mix(hat, (0, 0, 0), 0.16),
         mix(hat, (0, 0, 0), 0.3))
    circle(cx, 522, 13, (250, 248, 244), 1.0, shade=0.4)
    speckle(cx - 48, 530, cx + 48, 562, 160, (255, 255, 255), 0.14)


def counter_and_barista():
    ellipse(826, 922, 196, 20, (60, 34, 26), 0.32)
    ellipse(866, 438, 62, 58, (244, 196, 160), 1.0, shade=0.3)
    ellipse(866, 398, 66, 34, (84, 50, 34), 1.0, shade=0.34)
    circle(844, 442, 5, (44, 32, 28))
    circle(888, 442, 5, (44, 32, 28))
    arc(866, 452, 22, 15, 0.25, 2.9, 3.4, (150, 82, 62))
    circle(826, 462, 11, (244, 150, 132), 0.45)
    circle(906, 462, 11, (244, 150, 132), 0.45)
    polygon([(800, 612), (812, 492), (922, 492), (934, 612)],
             (52, 112, 98), (34, 78, 68))
    polygon([(838, 612), (844, 512), (892, 512), (898, 612)],
             (246, 240, 226), (214, 202, 182))
    thick_line(812, 526, 742, 574, 19, (44, 98, 86))
    circle(736, 578, 14, (244, 196, 160), 1.0, shade=0.3)
    cup(716, 548, 0.78)
    for i in range(3):
        polygon([(806, 612 - i * 17), (852, 612 - i * 17),
                 (846, 596 - i * 17), (812, 596 - i * 17)],
                (250, 248, 242), (214, 208, 196))
    rect(648, 600, 1010, 640, (176, 116, 70), (128, 80, 46))
    rect(648, 600, 1010, 610, (214, 156, 102), (190, 130, 82))
    rect(664, 640, 1010, 918, (142, 90, 54), (104, 62, 36))
    for x in range(696, 990, 72):
        rect(x, 668, x + 44, 886, (112, 68, 40), (88, 52, 30))
        rect(x, 668, x + 44, 678, (150, 98, 58), (130, 82, 48))
    speckle(656, 606, 1004, 914, 1100, (70, 42, 24), 0.10)
    rect(920, 500, 1006, 600, (96, 104, 116), (66, 72, 84))
    rect(938, 522, 988, 562, (42, 48, 60), (30, 36, 46))
    circle(974, 512, 7, (214, 70, 58), 1.0, shade=0.3)


def thought_bubble():
    for cx, cy, r in ((404, 318, 17), (438, 272, 30), (492, 216, 58),
                      (556, 196, 66), (612, 228, 48), (540, 262, 52),
                      (472, 258, 44)):
        circle(cx + 5, cy + 7, r, (120, 92, 70), 0.20)
    for cx, cy, r in ((404, 318, 17), (438, 272, 30), (492, 216, 58),
                      (556, 196, 66), (612, 228, 48), (540, 262, 52),
                      (472, 258, 44)):
        circle(cx, cy, r, (252, 250, 246), 0.97, shade=0.18)
    heart(480, 198, 31, (224, 62, 72))
    cup(570, 246, 0.8)


def snowman():
    ellipse(262, 930, 218, 30, (70, 44, 34), 0.34)
    ellipse(262, 934, 206, 34, (196, 226, 248), 0.92)
    ellipse(238, 928, 158, 25, (226, 244, 255), 0.95)
    for x, y, r in ((92, 940, 22), (430, 946, 18), (356, 956, 13)):
        ellipse(x, y, r * 1.7, r * 0.55, (206, 232, 252), 0.9)
    body = (246, 251, 255)
    ellipse(262, 742, 176, 178, body, 1.0, shade=0.62)
    ellipse(262, 536, 128, 124, body, 1.0, shade=0.62)
    ellipse(262, 366, 96, 92, body, 1.0, shade=0.66)
    speckle(120, 300, 410, 900, 2200, (255, 255, 255), 0.5, size=2)
    speckle(120, 300, 410, 900, 900, (168, 202, 238), 0.20)
    for cx, cy in ((262, 512), (262, 574), (262, 690), (262, 764), (262, 838)):
        circle(cx, cy, 12, (34, 38, 48), 1.0, shade=0.5)
        circle(cx - 4, cy - 4, 3.4, (210, 224, 240), 0.9)
    thick_line(150, 560, 44, 652, 8, (96, 62, 38))
    thick_line(92, 612, 52, 584, 5, (96, 62, 38))
    thick_line(372, 548, 502, 452, 8, (96, 62, 38))
    thick_line(452, 488, 502, 500, 5, (96, 62, 38))
    circle(40, 668, 19, (250, 196, 74), 1.0, shade=0.45)
    circle(40, 668, 14, (255, 220, 118), 1.0, shade=0.3)
    text(33, 657, "$", 3, (168, 112, 28), alpha=0.95)
    polygon([(150, 470), (374, 452), (382, 512), (158, 532)],
             (214, 52, 52), (164, 34, 40))
    for x in range(168, 378, 26):
        thick_line(x, 466 - (x - 168) * 0.05, x + 8, 520 - (x - 168) * 0.05,
                   5, (238, 104, 92), 0.55)
    polygon([(176, 500), (226, 496), (214, 646), (156, 636)],
             (204, 44, 48), (150, 30, 38))
    for x in range(162, 212, 11):
        thick_line(x, 638, x - 3, 668, 4, (178, 38, 44))
    arc(262, 356, 104, 98, math.pi * 1.08, math.pi * 1.92, 9, (62, 104, 158))
    circle(166, 378, 34, (76, 128, 186), 1.0, shade=0.5)
    circle(358, 378, 34, (76, 128, 186), 1.0, shade=0.5)
    circle(166, 378, 21, (104, 156, 210), 1.0, shade=0.45)
    circle(358, 378, 21, (104, 156, 210), 1.0, shade=0.45)
    thick_line(222, 330, 252, 320, 5, (70, 52, 44))
    thick_line(292, 320, 322, 332, 5, (70, 52, 44))
    circle(238, 362, 11, (30, 34, 44), 1.0, shade=0.5)
    circle(300, 362, 11, (30, 34, 44), 1.0, shade=0.5)
    circle(234, 358, 3.6, (240, 248, 255))
    circle(296, 358, 3.6, (240, 248, 255))
    polygon([(266, 380), (402, 398), (266, 414)],
             (248, 138, 52), (214, 96, 34))
    for x in (300, 332, 360):
        thick_line(x, 390 + (x - 300) * 0.08, x + 4, 404 + (x - 300) * 0.02,
                   3, (190, 82, 30), 0.7)
    circle(206, 404, 20, (248, 156, 150), 0.42)
    circle(330, 412, 17, (248, 156, 150), 0.38)
    arc(262, 452, 44, 26, math.pi * 1.12, math.pi * 1.88, 5, (88, 58, 52))
    for x, y in ((452, 520), (470, 548), (438, 574)):
        circle(x, y, 6, (190, 224, 252), 0.85, shade=0.4)


def rope_queue():
    for cx in (118, 448):
        ellipse(cx, 946, 42, 11, (52, 40, 36), 0.4)
        rect(cx - 6, 806, cx + 6, 944, (70, 76, 88), (44, 48, 58))
        circle(cx, 798, 15, (232, 184, 92), 1.0, shade=0.5)
    prev = None
    for s in range(81):
        t = s / 80
        x = 118 + t * 330
        y = 812 + math.sin(t * math.pi) * 46
        if prev is not None:
            thick_line(prev[0], prev[1], x, y, 7, (176, 40, 48))
            thick_line(prev[0], prev[1] - 4, x, y - 4, 2.4, (232, 110, 104), 0.8)
        prev = (x, y)
    polygon([(52, 1024), (66, 944), (176, 944), (188, 1024)],
             (84, 56, 38), (60, 40, 26))
    text(76, 956, "WAIT", 5, (250, 226, 170))
    text(76, 994, "PLEASE", 3, (250, 226, 170))


def finish():
    for i in range(26):
        alpha = 0.16 * (1 - i / 26)
        rect(i, i, W - 1 - i, i, (58, 36, 26), (58, 36, 26), alpha * 0.5)
        rect(i, H - 1 - i, W - 1 - i, H - 1 - i, (58, 36, 26),
             (58, 36, 26), alpha)
        rect(i, i, i, H - 1 - i, (58, 36, 26), (58, 36, 26), alpha * 0.7)
        rect(W - 1 - i, i, W - 1 - i, H - 1 - i, (58, 36, 26),
             (58, 36, 26), alpha * 0.7)
    speckle(0, 0, W - 1, H - 1, 5200, (255, 250, 238), 0.05)
    speckle(0, 0, W - 1, H - 1, 4200, (70, 48, 34), 0.05)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(PIX[y * W * 3:(y + 1) * W * 3])

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    room()
    window()
    chalkboard()
    counter_and_barista()
    person_back(486, (86, 138, 84), (240, 188, 74), (246, 220, 150),
                (198, 142, 104))
    person_back(596, (64, 96, 164), (206, 58, 62), (246, 220, 150),
                (244, 196, 160))
    thought_bubble()
    snowman()
    rope_queue()
    string_lights()
    finish()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    print("entry.png", size)


if __name__ == "__main__":
    main()
