"""One image: a snowman waiting in line for hot coffee.

Pure-stdlib deterministic renderer. Draws at 2x and box-downsamples to a
1024x1024 PNG at /output/entry.png. The snowman is next in line at a warm
cafe counter; the steam from the big cup on the counter curls toward his
carrot nose while meltwater drips off his near side into a puddle.
"""

import math
import os
import struct
import sys
import zlib

S = 2
W = H = 1024
SW, SH = W * S, H * S
buf = bytearray(SW * SH * 3)

INK = (24, 42, 44)
CREAM = (255, 244, 214)
SNOW = (250, 252, 255)
SNOW_SH = (214, 234, 248)
RED = (216, 44, 52)
RED_D = (164, 28, 40)
ORANGE = (244, 124, 32)
WOOD = (146, 92, 52)
WOOD_D = (104, 62, 34)
TEAL = (23, 66, 62)


def span(y, x0, x1, c):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, c):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        span(y, int(x0 * S), int(x1 * S), c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (yy / S - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, int((cx - dx) * S), int((cx + dx) * S), c)


def poly(points, c):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, int(nodes[i] * S), int(nodes[i + 1] * S), c)


def disc(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def line(x0, y0, x1, y1, w, c):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S))
    for i in range(steps + 1):
        t = i / steps
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, c)


def path(points, w, c):
    for i in range(len(points) - 1):
        line(points[i][0], points[i][1], points[i + 1][0],
             points[i + 1][1], w, c)


def bez(p0, p1, p2, p3, w, c):
    pts = []
    for i in range(41):
        t = i / 40
        mt = 1 - t
        pts.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                    + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                    mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                    + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
    path(pts, w, c)


def ring(cx, cy, rx, ry, w, c, a0=0, a1=360):
    pts = [(cx + rx * math.cos(math.radians(a)),
            cy + ry * math.sin(math.radians(a)))
           for a in range(a0, a1 + 1, 4)]
    path(pts, w, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        disc(cx, cy, r, c)


def outline_ellipse(cx, cy, rx, ry, w, c):
    ring(cx, cy, rx, ry, w, c)


def customer(cx, base, scale, coat, hat):
    """Bundled queue customer seen from behind: beanie, scarf, long coat."""
    head_y = base - 330 * scale
    dark = tuple(max(0, int(v * 0.72)) for v in coat)
    # coat with rounded shoulders
    ellipse(cx, head_y + 96 * scale, 58 * scale, 42 * scale, coat)
    poly([(cx - 58 * scale, head_y + 96 * scale),
          (cx + 58 * scale, head_y + 96 * scale),
          (cx + 66 * scale, base), (cx - 66 * scale, base)], coat)
    path([(cx - 58 * scale, head_y + 80 * scale),
          (cx - 66 * scale, base), (cx + 66 * scale, base),
          (cx + 58 * scale, head_y + 80 * scale)], 7 * scale, INK)
    # centre seam + hem
    line(cx, head_y + 110 * scale, cx, base - 26 * scale, 5 * scale, dark)
    line(cx - 64 * scale, base - 24 * scale, cx + 64 * scale,
         base - 24 * scale, 6 * scale, dark)
    # sleeves angled slightly forward, mittens
    line(cx - 52 * scale, head_y + 104 * scale, cx - 74 * scale,
         base - 118 * scale, 27 * scale, dark)
    line(cx + 52 * scale, head_y + 104 * scale, cx + 74 * scale,
         base - 118 * scale, 27 * scale, dark)
    disc(cx - 75 * scale, base - 108 * scale, 15 * scale, hat)
    disc(cx + 75 * scale, base - 108 * scale, 15 * scale, hat)
    # boots
    ellipse(cx - 30 * scale, base + 8 * scale, 30 * scale, 11 * scale, INK)
    ellipse(cx + 32 * scale, base + 8 * scale, 30 * scale, 11 * scale, INK)
    # head from behind (hair) + beanie + scarf
    disc(cx, head_y, 42 * scale, (92, 58, 38))
    ellipse(cx, head_y - 20 * scale, 48 * scale, 34 * scale, hat)
    rrect(cx - 50 * scale, head_y - 30 * scale, cx + 50 * scale,
          head_y - 6 * scale, 10 * scale, hat)
    disc(cx, head_y - 56 * scale, 13 * scale, CREAM)
    rrect(cx - 46 * scale, head_y + 28 * scale, cx + 46 * scale,
          head_y + 60 * scale, 14 * scale, CREAM)
    line(cx - 46 * scale, head_y + 44 * scale, cx + 46 * scale,
         head_y + 44 * scale, 5 * scale, (226, 206, 170))


def draw():
    # Wall: deep teal gradient so the white snowman pops.
    for y in range(0, 780):
        t = y / 780
        c = (int(26 + 30 * t), int(78 + 44 * t), int(74 + 36 * t))
        rect(0, y, 1024, y, c)
    # Floor: warm boards in perspective.
    rect(0, 780, 1024, 1024, (150, 98, 58))
    for i, y in enumerate((812, 852, 900, 958)):
        line(0, y, 1024, y, 5, (116, 72, 40))
    for x in (-200, 60, 320, 580, 840, 1100):
        line(512 + (x - 512) * 0.55, 780, x, 1024, 5, (116, 72, 40))
    rect(0, 772, 1024, 784, WOOD_D)

    # Window top-left with snow outside.
    rrect(48, 56, 300, 330, 18, (172, 216, 238))
    for (x, y, r) in ((90, 110, 7), (150, 80, 6), (220, 130, 8), (110, 210, 6),
                      (255, 240, 7), (180, 285, 6), (80, 300, 8), (265, 90, 6)):
        disc(x, y, r, SNOW)
    ellipse(110, 326, 86, 30, SNOW)
    ellipse(240, 328, 80, 26, SNOW)
    line(174, 56, 174, 330, 12, WOOD_D)
    line(48, 196, 300, 196, 12, WOOD_D)
    path([(48, 74), (66, 56), (282, 56), (300, 74), (300, 330),
          (48, 330), (48, 74)], 11, WOOD_D)
    rrect(34, 326, 314, 352, 10, SNOW)

    # Menu board behind the counter: one big cup icon, no words.
    rrect(672, 64, 992, 318, 16, (38, 34, 30))
    path([(672, 82), (690, 64), (974, 64), (992, 82), (992, 300),
          (974, 318), (690, 318), (672, 300), (672, 82)], 8, WOOD)
    for ly, lw in ((128, 92), (176, 72), (224, 84)):
        rrect(706, ly, 706 + lw, ly + 16, 8, (214, 196, 168))
        disc(724 + lw, ly + 8, 8, (240, 190, 70))
    poly([(836, 140), (930, 140), (916, 238), (850, 238)], CREAM)
    ring(942, 186, 28, 34, 13, CREAM, -80, 80)
    ellipse(883, 252, 72, 13, CREAM)
    bez((862, 124), (846, 104), (878, 96), (866, 78), 10, (255, 214, 150))
    bez((904, 124), (888, 104), (920, 96), (908, 78), 10, (255, 214, 150))

    # Hanging lamps.
    for x in (420, 620):
        line(x, 0, x, 74, 6, INK)
        poly([(x - 52, 128), (x + 52, 128), (x + 26, 74), (x - 26, 74)],
             (240, 166, 52))
        disc(x, 134, 17, (255, 226, 150))

    # Queue customers behind the snowman, shrinking with distance.
    customer(112, 888, 0.98, (52, 96, 140), (216, 44, 52))
    customer(272, 916, 1.12, (226, 158, 44), (36, 110, 96))

    # Rope barrier along the queue.
    for x, y in ((52, 908), (210, 934), (368, 958)):
        line(x, y - 118, x, y, 11, (70, 70, 78))
        disc(x, y - 124, 14, (240, 190, 70))
        ellipse(x, y + 4, 30, 9, (70, 70, 78))
    bez((52, 796), (130, 836), (140, 842), (210, 822), 11, RED)
    bez((210, 822), (290, 862), (300, 866), (368, 846), 11, RED)

    # Counter on the right.
    rect(694, 584, 1024, 960, WOOD)
    for x in (760, 838, 916):
        line(x, 610, x, 940, 6, WOOD_D)
    rect(694, 880, 1024, 960, WOOD_D)
    rrect(676, 552, 1024, 600, 12, (196, 140, 84))
    line(676, 600, 1024, 600, 7, INK)
    disc(859, 752, 66, CREAM)
    ring(859, 752, 66, 66, 7, WOOD_D)
    poly([(828, 740), (876, 740), (868, 782), (836, 782)], (146, 92, 52))
    ring(882, 760, 16, 18, 8, (146, 92, 52), -75, 75)
    bez((844, 728), (836, 716), (852, 712), (847, 702), 7, (146, 92, 52))
    bez((864, 728), (856, 716), (872, 712), (867, 702), 7, (146, 92, 52))
    # Shelf of coffee jars behind the counter.
    rect(884, 540, 1008, 554, WOOD_D)
    for jx, jc in ((900, (196, 84, 40)), (940, (240, 190, 70)),
                   (980, (52, 140, 120))):
        rrect(jx - 18, 462, jx + 18, 540, 7, jc)
        rect(jx - 18, 448, jx + 18, 464, WOOD_D)
        disc(jx, 502, 10, CREAM)

    # Melt puddle under the snowman (drawn before his body).
    ellipse(478, 936, 238, 40, (150, 205, 235))
    ellipse(478, 930, 190, 30, (186, 226, 246))
    ellipse(660, 952, 74, 16, (150, 205, 235))

    # --- The snowman, next in line, leaning toward the counter. ---
    cx = 472
    # Stick arms first (behind body on the left, reaching on the right).
    # Base, belly, head with cool shadow on the far side.
    ellipse(cx, 776, 196, 152, SNOW)
    ellipse(cx - 96, 806, 92, 112, SNOW_SH)
    ellipse(cx + 26, 762, 158, 138, SNOW)
    outline_ellipse(cx, 776, 196, 152, 8, INK)
    ellipse(cx, 566, 142, 128, SNOW)
    ellipse(cx - 70, 592, 66, 96, SNOW_SH)
    ellipse(cx + 22, 554, 112, 116, SNOW)
    outline_ellipse(cx, 566, 142, 128, 8, INK)
    disc(cx, 356, 116, SNOW)
    ellipse(cx - 58, 380, 56, 84, SNOW_SH)
    disc(cx + 18, 346, 100, SNOW)
    outline_ellipse(cx, 356, 116, 116, 8, INK)
    # Coal buttons.
    for y in (522, 578, 634):
        disc(cx + 34, y, 13, INK)
    for y in (726, 792):
        disc(cx + 40, y, 14, INK)
    # Left arm resting on his belly, twig fingers over the snow.
    line(cx - 96, 586, cx - 168, 656, 15, (96, 62, 34))
    line(cx - 168, 656, cx - 204, 640, 9, (96, 62, 34))
    line(cx - 168, 656, cx - 200, 678, 9, (96, 62, 34))
    # Reaching right arm, twig fingers open toward the cup.
    line(cx + 124, 548, cx + 238, 492, 15, (96, 62, 34))
    line(cx + 238, 492, cx + 282, 452, 10, (96, 62, 34))
    line(cx + 238, 492, cx + 290, 492, 10, (96, 62, 34))
    line(cx + 238, 492, cx + 276, 530, 10, (96, 62, 34))
    # Scarf: band round the neck, tail hanging down the belly.
    poly([(cx - 84, 470), (cx - 30, 486), (cx - 44, 612),
          (cx - 98, 596)], RED)
    for fy in (596, 604, 612):
        line(cx - 96, fy - 14, cx - 92, fy + 16, 7, RED_D)
        line(cx - 72, fy - 10, cx - 68, fy + 20, 7, RED_D)
        line(cx - 50, fy - 6, cx - 46, fy + 22, 7, RED_D)
    line(cx - 82, 520, cx - 34, 534, 9, RED_D)
    line(cx - 78, 562, cx - 38, 576, 9, RED_D)
    ellipse(cx, 460, 104, 27, RED)
    ellipse(cx, 452, 104, 22, (232, 72, 78))
    outline_ellipse(cx, 460, 104, 27, 6, RED_D)
    bez((cx - 90, 452), (cx - 40, 478), (cx + 50, 478), (cx + 94, 450),
        7, RED_D)
    # Face: eyes glancing right at the coffee, raised brows, hopeful smile.
    disc(cx + 34, 330, 13, INK)
    disc(cx + 88, 326, 13, INK)
    disc(cx + 39, 325, 4, SNOW)
    disc(cx + 93, 321, 4, SNOW)
    bez((cx + 12, 300), (cx + 34, 286), (cx + 52, 288), (cx + 60, 300),
        8, INK)
    bez((cx + 68, 296), (cx + 88, 282), (cx + 106, 286), (cx + 112, 298),
        8, INK)
    # Carrot nose pointing at the cup, tip drooping from the heat.
    poly([(cx + 56, 340), (cx + 210, 322), (cx + 58, 390)], ORANGE)
    line(cx + 104, 344, cx + 100, 366, 6, (196, 84, 20))
    line(cx + 142, 338, cx + 138, 356, 6, (196, 84, 20))
    disc(cx + 210, 323, 8, (150, 205, 235))
    # Smile + rosy cheeks.
    bez((cx + 14, 392), (cx + 50, 420), (cx + 90, 416), (cx + 104, 390),
        9, INK)
    ellipse(cx - 34, 386, 26, 16, (250, 168, 178))
    # Melt drip on the forehead and down the coffee side.
    poly([(cx + 64, 250), (cx + 78, 280), (cx + 50, 280)],
         (150, 205, 235))
    ellipse(cx + 64, 286, 14, 16, (150, 205, 235))
    for (x, y, s) in ((cx + 138, 520, 1.0), (cx + 178, 700, 1.25),
                      (cx + 150, 838, 1.1)):
        poly([(x, y), (x + 13 * s, y + 30 * s), (x - 13 * s, y + 30 * s)],
             (150, 205, 235))
        ellipse(x, y + 36 * s, 14 * s, 17 * s, (150, 205, 235))
        disc(x - 4 * s, y + 30 * s, 4 * s, (220, 242, 252))

    # --- The big steaming cup waiting on the counter. ---
    ring(856, 500, 36, 40, 16, CREAM, -80, 80)
    ring(856, 500, 36, 40, 5, INK, -80, 80)
    poly([(742, 452), (856, 452), (838, 552), (760, 552)], CREAM)
    path([(742, 452), (856, 452), (838, 552), (760, 552), (742, 452)],
         8, INK)
    ellipse(799, 452, 57, 14, (92, 54, 30))
    ellipse(799, 449, 44, 10, (128, 78, 42))
    rect(754, 492, 844, 522, RED)
    disc(799, 507, 13, CREAM)
    # Steam curls drifting left, straight at his nose.
    bez((766, 430), (738, 396), (786, 372), (752, 332), 16,
        (255, 240, 210))
    bez((826, 430), (800, 392), (850, 366), (818, 324), 16,
        (255, 240, 210))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        r0 = (2 * y) * SW * 3
        r1 = (2 * y + 1) * SW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) // 4)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1]
                        + buf[i1 + 4]) // 4)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2]
                        + buf[i1 + 5]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw()
    path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    size = write_png(path)
    assert size <= 1048576, size


if __name__ == "__main__":
    main()
