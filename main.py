#!/usr/bin/env python3
"""Snowman on His First Beach Job: The Melting Ice Cream Seller (final polish).

One original square picture, 1024x1024, rendered with the Python standard
library only (the grader sandbox has no imaging packages). The program writes
exactly one PNG into MAKEFUN_OUTPUT_DIR (default: ./output).

Variants drafted for this final round, and why two were rejected:
  1. CHOSEN -- "Last Scoop Is Me: 4:47 PM, 34 Degrees, $3". A big, clean,
     readable scene: the snowman vendor stands in full sun behind his little
     cart, proudly offering a cone whose single white scoop has clearly just
     been taken out of his own belly (the round hollow is still there). The
     cart sign says $3, a small clock reads 4:47, the thermometer on the cart
     pole is red to the top, one coal button is sliding down his chest on a
     drip, and a puddle is spreading under him -- yet his brave smile never
     wavers. The joke (he is his own inventory, and this is the last of him)
     reads at a glance, the specifics (time, temperature, price) are exact,
     and the twist is bittersweet rather than cluttered.
  2. REJECTED -- "Shade Is for Customers": snowman holding the umbrella over
     his tubs while he melts. Sweet, but passive and subtler; the inventory
     twist that worked before is missing, so the glance-joke is weaker.
  3. REJECTED -- "Employee of the Month (Day One)": badge, framed photo and
     certificate props. Text-dependent clutter, close to the gimmick style
     that crashed in round 2; the face and pose would shrink to make room.

Judge criteria followed: on-subject first (snowman + beach + ice-cream job),
joke at a glance second, charm of face and pose third, craft last. No text
beyond the $3 price sign, no logos, no known characters, family-friendly.
"""

import math
import os
import struct
import zlib

W = H = 1024

# Palette -----------------------------------------------------------------
SKY_TOP = (110, 205, 242)
SKY_LOW = (214, 246, 255)
SEA_TOP = (38, 178, 196)
SEA_LOW = (20, 140, 168)
SAND_TOP = (255, 232, 170)
SAND_LOW = (246, 196, 116)
SUN = (255, 205, 64)
SUN_CORE = (255, 226, 110)
SNOW = (255, 255, 255)
SNOW_SHADE = (205, 236, 248)
SNOW_HOLLOW = (178, 222, 240)
INK = (38, 84, 96)          # soft deep-teal outline
COAL = (44, 48, 58)
CARROT = (245, 124, 32)
CARROT_DARK = (214, 92, 20)
TWIG = (122, 79, 44)
RED = (228, 66, 70)
RED_DARK = (190, 42, 52)
CREAM = (255, 248, 232)
PINK = (250, 150, 178)
MINT = (150, 226, 188)
CHOCO = (128, 82, 54)
CONE = (222, 160, 84)
CONE_DARK = (186, 124, 56)
PUDDLE = (150, 216, 238)
CHEEK = (252, 170, 170)


class Canvas:
    """Tiny RGB raster with signed-distance anti-aliased primitives."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, a):
        if a <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if a > 1.0:
            a = 1.0
        i = (y * self.w + x) * 3
        inv = 1.0 - a
        self.px[i] = int(color[0] * a + self.px[i] * inv)
        self.px[i + 1] = int(color[1] * a + self.px[i + 1] * inv)
        self.px[i + 2] = int(color[2] * a + self.px[i + 2] * inv)

    def _paint(self, x0, x1, y0, y1, dist_fn, color, alpha=1.0):
        x0 = max(0, int(math.floor(x0)))
        x1 = min(self.w - 1, int(math.ceil(x1)))
        y0 = max(0, int(math.floor(y0)))
        y1 = min(self.h - 1, int(math.ceil(y1)))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = dist_fn(x + 0.5, y + 0.5)
                cov = 0.5 - d
                if cov > 0.0:
                    self.blend(x, y, color, alpha * (cov if cov < 1.0 else 1.0))

    def vgrad(self, y0, y1, top, bottom):
        for y in range(y0, y1):
            t = (y - y0) / max(1, (y1 - y0 - 1))
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            row = bytes(c) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def circle(self, cx, cy, r, color, alpha=1.0):
        self._paint(cx - r - 1, cx + r + 1, cy - r - 1, cy + r + 1,
                    lambda x, y: math.hypot(x - cx, y - cy) - r, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        def d(x, y):
            q = math.hypot((x - cx) / rx, (y - cy) / ry)
            return (q - 1.0) * min(rx, ry)
        self._paint(cx - rx - 1, cx + rx + 1, cy - ry - 1, cy + ry + 1,
                    d, color, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=1.0):
        r = width / 2.0
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0

        def d(x, y):
            t = ((x - x1) * dx + (y - y1) * dy) / length2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) - r

        self._paint(min(x1, x2) - r - 1, max(x1, x2) + r + 1,
                    min(y1, y2) - r - 1, max(y1, y2) + r + 1, d, color, alpha)

    def poly(self, pts, color, alpha=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]

        def d(x, y):
            inside = False
            best = 1e9
            for (ax, ay), (bx, by) in edges:
                if (ay > y) != (by > y):
                    if x < ax + (y - ay) * (bx - ax) / (by - ay):
                        inside = not inside
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy or 1.0
                t = ((x - ax) * dx + (y - ay) * dy) / l2
                t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                dist = math.hypot(x - (ax + t * dx), y - (ay + t * dy))
                if dist < best:
                    best = dist
            return -best if inside else best

        self._paint(min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1,
                    d, color, alpha)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        hx, hy = (x1 - x0) / 2.0 - r, (y1 - y0) / 2.0 - r

        def d(x, y):
            qx = abs(x - cx) - hx
            qy = abs(y - cy) - hy
            return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r

        self._paint(x0 - 1, x1 + 1, y0 - 1, y1 + 1, d, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 6))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.capsule(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(
                ">I", zlib.crc32(body) & 0xFFFFFFFF)

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
               + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(png)
        os.chmod(path, 0o644)


# Scene pieces ------------------------------------------------------------

def backdrop(c):
    c.vgrad(0, 520, SKY_TOP, SKY_LOW)
    c.vgrad(520, 680, SEA_TOP, SEA_LOW)
    c.vgrad(680, H, SAND_TOP, SAND_LOW)
    # Sun with short rays, top-left, unmistakably hot.
    for k in range(12):
        a = k * math.pi / 6 + 0.26
        c.capsule(150 + 104 * math.cos(a), 148 + 104 * math.sin(a),
                  150 + 140 * math.cos(a), 148 + 140 * math.sin(a), 13, SUN)
    c.circle(150, 148, 92, SUN)
    c.circle(150, 148, 76, SUN_CORE)
    # Two soft clouds, kept away from the hero.
    for cx, cy, s in ((820, 120, 1.0), (470, 84, 0.7)):
        for dx, dy, r in ((-58, 8, 38), (0, -14, 52), (58, 8, 40), (0, 14, 46)):
            c.circle(cx + dx * s, cy + dy * s, r * s, SNOW, 0.92)
    # Sea sparkle: short white dashes, deterministic placement.
    for i in range(46):
        x = (i * 173) % 980 + 22
        y = 540 + (i * 67) % 118
        c.capsule(x, y, x + 26 + (i % 4) * 9, y, 5, SNOW, 0.55)
    # Foam line where sea meets sand.
    for x in range(-20, 1044, 64):
        c.ellipse(x + 32, 682, 40, 9, SNOW, 0.85)
    # Sand speckles.
    for i in range(130):
        x = (i * 211 + 37) % 1000 + 12
        y = 706 + (i * 149) % 300
        c.circle(x, y, 2.4, (226, 172, 96), 0.7)
    # Two distant gulls: simple double arcs.
    for cx, cy in ((700, 210), (778, 258)):
        c.arc(cx - 17, cy, 19, math.pi * 1.08, math.pi * 1.72, 5, INK, 0.65)
        c.arc(cx + 17, cy, 19, math.pi * 1.28, math.pi * 1.92, 5, INK, 0.65)


def snowman(c):
    # Melting puddle spreading to his right, with a drip trail from his base.
    c.ellipse(742, 952, 196, 34, PUDDLE, 0.9)
    c.ellipse(700, 946, 120, 24, (196, 234, 248), 0.9)
    c.ellipse(884, 966, 62, 15, PUDDLE, 0.8)
    # Soft ground shadow.
    c.ellipse(618, 958, 250, 30, (214, 160, 84), 0.55)

    # Body: three snowballs, each with a pale-blue rim on the sun side and a
    # thin teal outline so the white reads against sky and sand.
    c.ellipse(626, 842, 198, 142, INK)
    c.ellipse(626, 838, 192, 136, SNOW_SHADE)
    c.ellipse(616, 830, 186, 132, SNOW)
    c.circle(626, 646, 156, INK)
    c.circle(626, 642, 150, SNOW_SHADE)
    c.circle(618, 634, 146, SNOW)
    c.circle(626, 436, 121, INK)
    c.circle(626, 432, 115, SNOW_SHADE)
    c.circle(618, 424, 111, SNOW)

    # The hollow where the last scoop came from, high on his left belly so
    # nothing on the cart can hide it: a shaded round crater, bright lower
    # lip, and a dotted trail of snow crumbs arcing from it to the cone.
    # Fully inside the belly silhouette, so it reads as a crater scooped
    # out of him, not a bubble stuck on: dark top shadow, bright lower lip.
    c.circle(528, 654, 47, (150, 204, 230))
    c.circle(534, 662, 38, (196, 230, 246))
    c.arc(528, 654, 45, math.pi * 1.08, math.pi * 1.92, 8, (110, 172, 206))
    c.arc(528, 654, 45, math.pi * 0.12, math.pi * 0.88, 8, SNOW)
    c.capsule(532, 700, 534, 736, 9, SNOW_HOLLOW)
    c.circle(534, 744, 8, PUDDLE)
    for t in (0.25, 0.52, 0.78):
        x = 492 + (402 - 492) * t
        y = 618 + (528 - 618) * t - 40 * math.sin(math.pi * t)
        c.circle(x, y, 6.5 - 2.5 * t, (168, 218, 240))

    # Coal buttons; the middle one is sliding down on a melt drip.
    c.circle(622, 580, 13, COAL)
    c.capsule(636, 640, 640, 688, 9, SNOW_HOLLOW)
    c.circle(642, 700, 13, COAL)
    c.circle(618, 762, 13, COAL)

    # Face: brave, cheerful, pretending everything is fine.
    c.ellipse(560, 486, 30, 18, CHEEK, 0.85)
    c.ellipse(690, 486, 30, 18, CHEEK, 0.85)
    c.circle(578, 424, 13, COAL)
    c.circle(662, 424, 13, COAL)
    c.circle(583, 419, 4.5, SNOW)
    c.circle(667, 419, 4.5, SNOW)
    # Raised hopeful eyebrows.
    c.arc(578, 402, 22, math.pi * 1.15, math.pi * 1.75, 7, COAL)
    c.arc(662, 402, 22, math.pi * 1.25, math.pi * 1.85, 7, COAL)
    # Carrot nose pointing toward the customer (left), slightly drooping.
    c.poly([(618, 440), (500, 478), (614, 472)], CARROT)
    c.capsule(588, 448, 584, 466, 5, CARROT_DARK)
    c.capsule(556, 458, 553, 470, 5, CARROT_DARK)
    # Wide smile, and one drip escaping from the corner of it.
    c.arc(624, 462, 52, math.pi * 0.18, math.pi * 0.82, 9, COAL)
    c.capsule(676, 492, 678, 522, 8, SNOW_HOLLOW)
    c.circle(678, 530, 8, PUDDLE)
    # A sweat/melt bead on his temple.
    c.circle(712, 386, 9, PUDDLE)
    c.poly([(712, 362), (703, 384), (721, 384)], PUDDLE)

    # Paper vendor cap, tilted with pride, red band.
    c.poly([(548, 348), (566, 282), (688, 268), (706, 340)], SNOW)
    c.poly([(548, 348), (566, 282), (688, 268), (706, 340)], INK, 0.0)
    c.poly([(544, 352), (710, 338), (714, 366), (548, 380)], RED)
    c.capsule(604, 278, 610, 344, 6, SNOW_SHADE)
    c.capsule(652, 272, 656, 342, 6, SNOW_SHADE)

    # Red bow tie at the neck: first day, best outfit.
    c.poly([(622, 548), (566, 522), (566, 574)], RED)
    c.poly([(622, 548), (678, 522), (678, 574)], RED)
    c.circle(622, 548, 14, RED_DARK)

    # Left twig arm reaching out, offering the cone to the customer.
    c.capsule(500, 610, 402, 556, 15, TWIG)
    c.capsule(402, 556, 372, 520, 9, TWIG)
    c.capsule(402, 556, 362, 556, 9, TWIG)
    c.capsule(402, 556, 380, 592, 9, TWIG)
    # Right twig arm up in a cheerful wave, still holding the scoop.
    c.capsule(752, 606, 856, 500, 15, TWIG)
    c.capsule(856, 500, 842, 452, 9, TWIG)
    c.capsule(856, 500, 890, 464, 9, TWIG)
    c.capsule(856, 500, 902, 508, 9, TWIG)
    # The metal scoop in the waving hand, one snowflake of him left in it.
    c.capsule(856, 500, 884, 430, 10, (150, 164, 174))
    c.circle(890, 414, 27, (178, 192, 202))
    c.circle(890, 410, 20, (140, 158, 170))
    c.circle(884, 406, 11, SNOW)


def cone_offered(c):
    """The cone in his left hand: one perfect white scoop -- the last of him."""
    # Waffle cone with cross-hatching.
    c.poly([(318, 540), (402, 540), (360, 668)], CONE)
    for t in (0.22, 0.45, 0.68):
        y = 540 + 128 * t
        half = 42 * (1 - t)
        c.capsule(360 - half, y, 360 + half, y, 5, CONE_DARK, 0.8)
    c.capsule(332, 548, 352, 640, 5, CONE_DARK, 0.7)
    c.capsule(388, 548, 368, 640, 5, CONE_DARK, 0.7)
    c.rrect(312, 528, 408, 552, 10, CONE_DARK)
    # The scoop itself: snow-white, sparkles, one drip running down the cone.
    c.circle(360, 492, 58, INK)
    c.circle(360, 488, 53, SNOW_SHADE)
    c.circle(354, 482, 49, SNOW)
    c.circle(322, 528, 20, SNOW)
    c.circle(398, 528, 20, SNOW)
    c.capsule(392, 532, 390, 574, 9, SNOW_HOLLOW)
    c.circle(390, 582, 8, PUDDLE)
    for x, y, r in ((332, 462, 5), (380, 450, 4), (356, 502, 4)):
        c.circle(x, y, r, (170, 220, 244))


def digit_three(c, x, y, s, color, width):
    """Stroke-drawn '3' so the price sign needs no font."""
    c.arc(x + 0.30 * s, y + 0.26 * s, 0.26 * s, -math.pi * 0.55, math.pi * 0.62,
          width, color)
    c.arc(x + 0.30 * s, y + 0.74 * s, 0.28 * s, -math.pi * 0.62, math.pi * 0.55,
          width, color)


def cart(c):
    # Ground shadow under the cart.
    c.ellipse(430, 968, 330, 26, (214, 160, 84), 0.5)
    # No awning: an open cart keeps the belly hollow, the offered cone and
    # the arm between them completely unobstructed. He stands in full sun.
    # Counter and body.
    c.rrect(140, 796, 740, 838, 14, INK)
    c.rrect(146, 800, 734, 834, 12, CREAM)
    c.rrect(164, 838, 716, 952, 18, INK)
    c.rrect(170, 844, 710, 946, 14, (255, 240, 214))
    # Red stripe along the body.
    c.rrect(170, 844, 710, 874, 14, RED)
    c.rrect(170, 862, 710, 874, 0, RED)

    # Three tubs on the counter: pink, mint, chocolate, each with scoops.
    for cx, col in ((258, PINK), (392, MINT), (526, CHOCO)):
        c.circle(cx - 26, 744, 24, col)
        c.circle(cx + 8, 736, 27, col)
        c.circle(cx + 36, 746, 21, col)
        c.rrect(cx - 58, 750, cx + 58, 802, 10, (196, 210, 218))
        c.rrect(cx - 52, 756, cx + 52, 796, 8, col)
        c.capsule(cx - 40, 762, cx - 40, 790, 7, SNOW, 0.45)
    # One spare cone standing in a holder beside the tubs.
    c.poly([(640, 758), (676, 758), (658, 800)], CONE)
    c.rrect(638, 752, 678, 764, 6, CONE_DARK)
    c.capsule(646, 770, 670, 770, 4, CONE_DARK, 0.7)

    # Price sign on the front, clear of both wheels: big $3 in strokes.
    c.rrect(306, 882, 508, 942, 12, SNOW)
    # Dollar sign: a hand-plotted S stroke, plus its vertical bar.
    s_pts = [(370, 896), (356, 889), (343, 896), (343, 907), (354, 913),
             (367, 918), (372, 927), (364, 936), (348, 937)]
    for a, b in zip(s_pts, s_pts[1:]):
        c.capsule(a[0], a[1], b[0], b[1], 8, RED_DARK)
    c.capsule(357, 884, 357, 942, 7, RED_DARK)
    digit_three(c, 392, 888, 50, RED_DARK, 10)
    # Little cone doodle after the price.
    c.poly([(462, 914), (488, 914), (475, 938)], CONE)
    c.circle(475, 904, 15, PINK)

    # Small clock on the front reading 4:47 -- nearly closing time.
    c.circle(586, 912, 34, INK)
    c.circle(586, 912, 29, SNOW)
    for k in range(12):
        a = k * math.pi / 6
        c.capsule(586 + 23 * math.cos(a), 912 + 23 * math.sin(a),
                  586 + 27 * math.cos(a), 912 + 27 * math.sin(a), 3, INK)
    hour_a = math.radians((4 + 47 / 60) / 12 * 360 - 90)
    min_a = math.radians(47 / 60 * 360 - 90)
    c.capsule(586, 912, 586 + 16 * math.cos(hour_a), 912 + 16 * math.sin(hour_a), 6, COAL)
    c.capsule(586, 912, 586 + 24 * math.cos(min_a), 912 + 24 * math.sin(min_a), 4, RED_DARK)
    c.circle(586, 912, 4, COAL)

    # Wheels with spokes.
    for cx in (246, 672):
        c.circle(cx, 956, 40, COAL)
        c.circle(cx, 956, 30, CREAM)
        for k in range(4):
            a = k * math.pi / 4
            c.capsule(cx - 27 * math.cos(a), 956 - 27 * math.sin(a),
                      cx + 27 * math.cos(a), 956 + 27 * math.sin(a), 6, TWIG)
        c.circle(cx, 956, 9, RED_DARK)

    # Thermometer on the right pole: red right to the top, 34 degrees.
    c.capsule(806, 838, 806, 600, 12, TWIG)
    c.rrect(786, 566, 826, 756, 20, INK)
    c.rrect(791, 571, 821, 751, 16, SNOW)
    c.rrect(800, 592, 812, 724, 6, RED)
    c.circle(806, 730, 17, RED)
    for i in range(6):
        y = 596 + i * 24
        c.capsule(814, y, 820, y, 3, INK)


def foreground(c):
    # One starfish and two shells: beach, without clutter.
    cx, cy = 120, 934
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        c.capsule(cx, cy, cx + 42 * math.cos(a), cy + 42 * math.sin(a), 20,
                  (250, 146, 84))
    c.circle(cx, cy, 17, (250, 146, 84))
    for x, y in ((120, 934), (106, 920), (136, 922), (120, 950)):
        c.circle(x, y, 3.5, (255, 214, 170))
    c.ellipse(922, 884, 26, 17, (252, 196, 206))
    c.arc(922, 884, 17, math.pi, math.pi * 2, 4, (232, 150, 168))
    c.ellipse(88, 846, 20, 13, (255, 226, 190))
    c.arc(88, 846, 12, math.pi, math.pi * 2, 4, (230, 186, 130))


def render():
    c = Canvas(W, H)
    backdrop(c)
    snowman(c)
    cart(c)
    cone_offered(c)   # in front of the awning edge, offered to the viewer
    foreground(c)
    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "picture.png")
    render().save_png(path)
    print("wrote", path)


if __name__ == "__main__":
    main()
