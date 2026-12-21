"""One image: a snowman waiting in line for hot coffee.

Pure standard library rasterizer (the grader has no Pillow): every
shape is drawn into an RGB buffer by hand and encoded as a PNG with
zlib. Deterministic: a tiny LCG seeds the snow speckles, so both
grader runs write identical bytes.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def blend(x, y, c, a):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = int(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = int(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = int(buf[i + 2] * (1 - a) + c[2] * a)


def rect(x0, y0, x1, y1, c):
    for y in range(max(0, y0), min(H, y1)):
        base = y * W * 3
        for x in range(max(0, x0), min(W, x1)):
            i = base + x * 3
            buf[i], buf[i + 1], buf[i + 2] = c


def ellipse(cx, cy, rx, ry, c, alpha=1.0):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        span = rx * math.sqrt(1 - t * t)
        for x in range(int(cx - span), int(cx + span) + 1):
            if alpha >= 1.0:
                put(x, y, c)
            else:
                blend(x, y, c, alpha)


def circle(cx, cy, r, c, alpha=1.0):
    ellipse(cx, cy, r, r, c, alpha)


def line(x0, y0, x1, y1, width, c):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for s in range(steps + 1):
        x = x0 + (x1 - x0) * s / steps
        y = y0 + (y1 - y0) * s / steps
        circle(int(x), int(y), width / 2, c)


def poly(points, c):
    ys = [p[1] for p in points]
    for y in range(min(ys), max(ys) + 1):
        nodes = []
        for i in range(len(points)):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % len(points)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(int(nodes[i]), y, int(nodes[i + 1]) + 1, y + 1, c)


# 5x7 bitmap glyphs, only the letters the signage needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    " ": ["....."] * 7,
}


def text(x, y, s, scale, c):
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "#":
                    rect(x + gx * scale, y + gy * scale,
                         x + (gx + 1) * scale, y + (gy + 1) * scale, c)
        x += 6 * scale
    return x


class Lcg:
    def __init__(self, seed):
        self.state = seed

    def next(self, n):
        self.state = (self.state * 1103515245 + 12345) % (1 << 31)
        return self.state % n


def room():
    # Warm cafe wall, lighter near the lamps.
    for y in range(0, 760):
        t = y / 760
        c = (int(246 - 40 * t), int(222 - 46 * t), int(184 - 44 * t))
        rect(0, y, W, y + 1, c)
    rect(0, 700, W, 760, (146, 96, 62))          # wainscot rail
    rect(0, 760, W, H, (112, 74, 50))            # floor
    for i in range(9):                            # floor boards
        line(0, 790 + i * 30, W, 790 + i * 30, 3, (88, 56, 38))
    for i in range(7):
        line(80 + i * 150, 760, 20 + i * 170, H, 3, (88, 56, 38))
    ellipse(500, 930, 470, 62, (150, 52, 48))     # queue rug
    ellipse(500, 930, 430, 50, (172, 66, 58))
    ellipse(500, 930, 390, 40, (150, 52, 48))


def window():
    rect(46, 66, 356, 430, (94, 58, 36))
    rect(62, 82, 340, 414, (30, 44, 84))
    rng = Lcg(7)
    for _ in range(130):
        circle(70 + rng.next(262), 90 + rng.next(315), 2 + rng.next(3),
               (235, 242, 255))
    circle(292, 140, 30, (246, 238, 200))         # moon
    circle(278, 130, 26, (30, 44, 84))
    ellipse(205, 416, 128, 26, (228, 238, 250))   # snowdrift outside
    ellipse(128, 404, 58, 18, (240, 246, 255))
    ellipse(282, 406, 52, 16, (240, 246, 255))
    rect(194, 82, 208, 414, (94, 58, 36))
    rect(62, 238, 340, 252, (94, 58, 36))
    # Frost creeping in from the corners.
    for cx, cy in ((70, 90), (332, 90), (70, 406), (332, 406)):
        ellipse(cx, cy, 46, 34, (210, 228, 246), 0.55)


def lights():
    rng = Lcg(21)
    for row, sag in ((26, 54), (96, 40)):
        prev = None
        for x in range(0, W + 1, 16):
            y = row + sag * math.sin(math.pi * (x % 256) / 256)
            if prev:
                line(prev[0], prev[1], x, int(y), 3, (70, 48, 34))
            prev = (x, int(y))
        for x in range(32, W, 64):
            y = row + sag * math.sin(math.pi * (x % 256) / 256)
            warm = [(255, 196, 92), (255, 140, 90), (255, 224, 140)][rng.next(3)]
            circle(x, int(y) + 12, 17, warm, 0.35)
            circle(x, int(y) + 12, 8, warm)


def menu_board():
    rect(596, 92, 992, 330, (58, 40, 28))
    rect(612, 108, 976, 314, (38, 66, 54))
    text(648, 132, "HOT", 9, (250, 226, 170))
    text(648, 214, "COFFEE", 9, (250, 226, 170))
    text(648, 282, "$2", 4, (255, 170, 110))
    # Little chalk cup with steam, right of the words.
    poly([(902, 196), (962, 196), (954, 248), (910, 248)], (250, 240, 220))
    ellipse(932, 196, 30, 8, (120, 74, 44))
    line(962, 206, 982, 216, 7, (250, 240, 220))
    line(982, 216, 958, 234, 7, (250, 240, 220))
    for dx in (-16, 0, 16):
        for s in range(26):
            x = 932 + dx + int(7 * math.sin(s / 6.0))
            circle(x, 182 - s * 2, 4, (230, 240, 238))


def counter_and_barista():
    # Barista behind the counter, handing a cup toward the queue.
    circle(872, 430, 52, (240, 190, 152))        # head
    ellipse(872, 392, 56, 30, (70, 44, 30))       # hair
    circle(852, 432, 5, (40, 30, 24))
    circle(892, 432, 5, (40, 30, 24))
    for s in range(13):                           # smile
        a = math.pi * (0.15 + 0.7 * s / 12)
        circle(int(872 + 20 * math.cos(a)), int(446 + 14 * math.sin(a)),
                3, (150, 80, 60))
    rect(812, 482, 932, 640, (74, 110, 96))       # shirt
    rect(838, 500, 906, 640, (240, 234, 220))     # apron
    line(820, 520, 742, 566, 26, (74, 110, 96))   # arm reaching out
    circle(736, 570, 15, (240, 190, 152))
    poly([(700, 528), (748, 528), (742, 578), (706, 578)], (252, 250, 246))
    rect(700, 528, 748, 540, (196, 84, 60))       # cup sleeve band
    ellipse(724, 528, 24, 6, (110, 66, 38))
    for dx in (-10, 8):                           # steam off the cup
        for s in range(20):
            circle(724 + dx + int(6 * math.sin(s / 5.0)), 514 - s * 2,
                   4, (255, 255, 255))
    # Counter block.
    rect(648, 612, 1024, 648, (84, 52, 34))
    rect(664, 648, 1024, 906, (122, 78, 48))
    for x in range(700, 1000, 62):
        rect(x, 668, x + 40, 886, (104, 64, 40))
    rect(648, 600, 1024, 616, (170, 120, 78))
    # Espresso machine and stacked cups on top.
    rect(916, 492, 1010, 600, (96, 100, 108))
    rect(928, 516, 998, 560, (60, 62, 70))
    circle(963, 500, 9, (210, 70, 56))
    for i in range(3):
        poly([(806, 600 - i * 26), (846, 600 - i * 26),
              (840, 576 - i * 26), (812, 576 - i * 26)], (250, 246, 238))


def person(cx, coat, hat, skin):
    ellipse(cx, 918, 62, 14, (60, 38, 26), 0.45)  # floor shadow
    poly([(cx - 52, 908), (cx - 40, 640), (cx + 40, 640), (cx + 52, 908)],
         coat)
    rect(cx - 52, 880, cx + 52, 908, tuple(max(0, v - 26) for v in coat))
    circle(cx, 596, 42, skin)
    ellipse(cx, 562, 46, 24, hat)                 # winter hat
    rect(cx - 48, 566, cx + 48, 582, hat)
    circle(cx, 540, 12, (246, 240, 230))          # pompom
    line(cx + 44, 676, cx + 74, 788, 20, coat)    # arm at their side
    circle(cx + 76, 796, 12, skin)
    rect(cx - 40, 618, cx + 40, 642, (226, 190, 120))  # scarf tail


def snowman():
    cx = 268
    ellipse(cx, 936, 168, 30, (70, 44, 30), 0.4)  # shadow
    ellipse(cx + 6, 928, 150, 26, (196, 224, 244))  # melt puddle
    ellipse(cx - 60, 940, 70, 16, (214, 234, 250))
    # Body: shaded snowballs, light from the cafe lamps above.
    circle(cx, 756, 158, (206, 226, 244))
    circle(cx - 14, 742, 152, (240, 248, 255))
    circle(cx, 540, 112, (206, 226, 244))
    circle(cx - 10, 528, 108, (244, 250, 255))
    circle(cx, 382, 88, (206, 226, 244))
    circle(cx - 8, 372, 84, (248, 252, 255))
    rng = Lcg(99)                                  # sparkle in the snow
    for _ in range(90):
        a = rng.next(628) / 100.0
        r = rng.next(140)
        x, y = int(cx + r * math.cos(a)), int(756 + r * math.sin(a) * 0.9)
        if (x - cx) ** 2 + (y - 756) ** 2 < 150 ** 2:
            circle(x, y, 3, (255, 255, 255))
    # Coal buttons.
    for y in (512, 566, 700, 762, 824):
        circle(cx + 6, y, 10, (34, 36, 44))
    # Scarf, trailing behind him toward the door.
    poly([(cx - 78, 452), (cx + 84, 440), (cx + 92, 486), (cx - 70, 500)],
         (198, 52, 52))
    poly([(cx - 70, 486), (cx - 118, 600), (cx - 74, 622), (cx - 38, 500)],
         (178, 42, 46))
    for i in range(4):
        line(cx - 112 + i * 12, 606, cx - 116 + i * 12, 634, 5, (198, 52, 52))
    rect(cx - 78, 452, cx + 84, 466, (222, 76, 70))
    # Stick arms: one clutching two coins, one raised, waving at the cup.
    line(cx - 96, 560, cx - 196, 640, 11, (96, 62, 38))
    line(cx - 196, 640, cx - 232, 606, 7, (96, 62, 38))
    line(cx - 196, 640, cx - 238, 648, 7, (96, 62, 38))
    circle(cx - 226, 660, 17, (246, 198, 84))
    circle(cx - 226, 660, 12, (252, 218, 120))
    text(cx - 232, 650, "$", 3, (170, 120, 40))
    line(cx + 98, 548, cx + 196, 452, 11, (96, 62, 38))
    line(cx + 196, 452, cx + 238, 428, 7, (96, 62, 38))
    line(cx + 196, 452, cx + 242, 466, 7, (96, 62, 38))
    circle(cx + 210, 500, 7, (190, 222, 246))     # a drip off his hand
    circle(cx + 210, 528, 5, (190, 222, 246))
    # Face: eyes locked on the coffee, brows up, mouth wobbling.
    circle(cx + 6, 364, 11, (30, 32, 40))
    circle(cx + 56, 364, 11, (30, 32, 40))
    circle(cx + 10, 360, 4, (255, 255, 255))
    circle(cx + 60, 360, 4, (255, 255, 255))
    line(cx - 12, 336, cx + 20, 326, 7, (60, 48, 40))
    line(cx + 40, 326, cx + 72, 338, 7, (60, 48, 40))
    poly([(cx + 26, 382), (cx + 132, 396), (cx + 26, 404)], (240, 122, 40))
    line(cx + 52, 390, cx + 58, 398, 4, (206, 94, 28))
    line(cx + 86, 393, cx + 92, 400, 4, (206, 94, 28))
    for s in range(25):                            # nervous wavy mouth
        x = cx - 34 + s * 4
        y = 434 + int(6 * math.sin(s / 3.2))
        circle(x, y, 4, (70, 60, 66))
    ellipse(cx - 58, 408, 20, 13, (250, 176, 170), 0.8)   # blush
    ellipse(cx + 78, 414, 16, 11, (250, 176, 170), 0.8)
    # Earmuffs instead of a hat: he dressed for the occasion.
    line(cx - 84, 352, cx, 292, 10, (52, 96, 140))
    line(cx, 292, cx + 84, 352, 10, (52, 96, 140))
    circle(cx - 86, 366, 26, (52, 96, 140))
    circle(cx + 86, 366, 26, (52, 96, 140))
    circle(cx - 86, 366, 16, (86, 140, 190))
    circle(cx + 86, 366, 16, (86, 140, 190))


def thought_bubble():
    for cx, cy, r in ((420, 300, 16), (462, 252, 24), (520, 196, 66)):
        circle(cx, cy, r, (255, 255, 255))
        circle(cx, cy, r, (255, 255, 255))
    circle(466, 158, 40, (255, 255, 255))
    circle(574, 158, 40, (255, 255, 255))
    # The cup he is dreaming about, with a heart in the steam.
    poly([(492, 196), (550, 196), (543, 246), (499, 246)], (252, 244, 228))
    rect(492, 196, 550, 210, (196, 84, 60))
    ellipse(521, 196, 29, 7, (110, 66, 38))
    line(492, 196, 499, 246, 5, (150, 110, 80))
    line(550, 196, 543, 246, 5, (150, 110, 80))
    line(499, 246, 543, 246, 5, (150, 110, 80))
    line(550, 206, 568, 216, 7, (150, 110, 80))
    line(568, 216, 546, 234, 7, (150, 110, 80))
    hx, hy = 521, 158
    circle(hx - 13, hy, 14, (226, 72, 88))
    circle(hx + 13, hy, 14, (226, 72, 88))
    poly([(hx - 26, hy + 6), (hx + 26, hy + 6), (hx, hy + 40)], (226, 72, 88))


def queue_rope():
    for x in (128, 448):
        rect(x - 6, 806, x + 6, 922, (70, 70, 78))
        circle(x, 800, 13, (196, 160, 84))
        ellipse(x, 928, 34, 9, (70, 70, 78))
    for s in range(65):
        t = s / 64
        x = 128 + 320 * t
        y = 812 + 44 * math.sin(math.pi * t)
        circle(int(x), int(y), 7, (150, 44, 52))


def floor_sign():
    poly([(96, 952), (176, 952), (188, 1024), (84, 1024)], (58, 40, 28))
    text(104, 966, "WAIT", 4, (250, 226, 170))
    text(116, 998, "PLEASE", 2, (250, 226, 170))


def main():
    room()
    window()
    menu_board()
    counter_and_barista()
    person(586, (64, 96, 140), (198, 52, 52), (226, 170, 132))
    person(472, (96, 128, 84), (240, 190, 84), (188, 130, 96))
    snowman()
    thought_bubble()
    queue_rope()
    floor_sign()
    lights()
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "entry.png")
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
